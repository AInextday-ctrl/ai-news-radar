#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/finance_news_pipeline.py
--------------------------------
Isolated Premium Economic & Financial News Pipeline for:
1. Local OKX Auto-Trading System (`data/finance/finance_signals_feed.json`,
   `data/finance/latest_finance_news.json`, `data/finance/finance_signals.jsonl`).
2. Unlisted Web Finance Desk (`public/fin-desk-9k4x7m/data/`).

Reuses the existing 11 isolated paid/premium crawlers in `crawlers/` without
touching the public AI News Radar data stores or frontend pages.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import html as html_lib
import json
import os
import re
import sys
import threading
import time
import traceback
import unicodedata
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, Iterable, Iterator, List, Optional, Set, Tuple

import feedparser

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

try:
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
        sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

from crawlers import (
    crawl_axios,
    crawl_barrons,
    crawl_bloomberg,
    crawl_businessinsider,
    crawl_cnbc,
    crawl_coindesk,
    crawl_economist,
    crawl_forbes,
    crawl_fortune,
    crawl_ft,
    crawl_marketwatch,
    crawl_nikkei,
    crawl_nyt,
    crawl_politico,
    crawl_reuters,
    crawl_semafor,
    crawl_theblock,
    crawl_wapo,
    crawl_wsj,
    is_ad_or_promo_image,
    is_axios_url,
    is_barrons_url,
    is_bloomberg_url,
    is_businessinsider_url,
    is_cnbc_url,
    is_coindesk_url,
    is_economist_url,
    is_forbes_url,
    is_fortune_url,
    is_ft_url,
    is_low_value_roundup_or_promo,
    is_marketwatch_url,
    is_nikkei_url,
    is_nyt_url,
    is_politico_url,
    is_reuters_url,
    is_semafor_url,
    is_theblock_url,
    is_wapo_url,
    is_wsj_url,
)
from crawlers.content_filters import (
    clean_article_paragraphs,
    has_paywall_or_truncation_noise,
    is_editorial_noise_or_watermark,
    is_newsletter_or_promo_noise,
    is_paywall_or_login_noise,
    is_photo_caption_or_credit,
    scrub_poisoned_news_item,
)
from crawlers.editorial_dom import (
    canonicalize_url,
    classify_playable_video_url,
    get_proxies,
    is_valid_editorial_image_bytes,
    localize_inline_images,
    resolve_google_news_url,
)
from scripts.news_quality_scorer import (
    DEFAULT_MIN_PUSH_SCORE,
    OPINION_BODY_RE,
    OPINION_TITLE_RE,
    OPINION_URL_RE,
    PRICE_STUB_BODY_RE,
    PRICE_STUB_TITLE_RE,
    PRICE_STUB_URL_RE,
    is_strictly_economic_finance_article,
    score_news_article,
)

try:
    from curl_cffi import requests as cffi_requests
    HAS_CURL_CFFI = True
except ImportError:
    cffi_requests = None
    HAS_CURL_CFFI = False

import requests

# Output & cache directories (strictly isolated from public AI News stores)
DATA_FINANCE_DIR = os.path.join(WORKSPACE_DIR, "data", "finance")
PUBLIC_DESK_SLUG = "fin-desk-9k4x7m"
PUBLIC_FINANCE_DATA_DIR = os.path.join(WORKSPACE_DIR, "public", PUBLIC_DESK_SLUG, "data")

LATEST_FINANCE_PATH = os.path.join(DATA_FINANCE_DIR, "latest_finance_news.json")
SIGNALS_FEED_PATH = os.path.join(DATA_FINANCE_DIR, "finance_signals_feed.json")
SIGNALS_JSONL_PATH = os.path.join(DATA_FINANCE_DIR, "finance_signals.jsonl")
ARCHIVE_FINANCE_PATH = os.path.join(DATA_FINANCE_DIR, "archive_finance_news.json")
FINANCE_LEDGER_PATH = os.path.join(DATA_FINANCE_DIR, "finance_ledger.json")

PUBLIC_LATEST_FINANCE_PATH = os.path.join(PUBLIC_FINANCE_DATA_DIR, "latest_finance_news.json")
PUBLIC_SIGNALS_FEED_PATH = os.path.join(PUBLIC_FINANCE_DATA_DIR, "finance_signals_feed.json")

# Local-only OKX runtime files (strictly isolated from website & public/ data)
LOCAL_OKX_SIGNALS_PATH = os.path.join(DATA_FINANCE_DIR, "local_okx_signals.json")
LOCAL_LITE_LEDGER_PATH = os.path.join(DATA_FINANCE_DIR, "local_lite_ledger.json")
LOCAL_RSS_ETAG_PATH = os.path.join(DATA_FINANCE_DIR, "local_rss_etag_cache.json")
CLOUD_RSS_ETAG_PATH = os.path.join(DATA_FINANCE_DIR, "cloud_rss_etag_cache.json")

FAST_DIRECT_RSS_SOURCES: Set[str] = {
    "Bloomberg",
    "Wall Street Journal",
    "Financial Times",
    "MarketWatch",
    "CNBC",
    "The Block",
    "CoinDesk",
    "Nikkei Asia",
}

SECONDARY_WIRE_SOURCES: Set[str] = {
    "Reuters",
    "Barron's",
    "Business Insider",
    "Semafor",
}

LOCAL_LITE_SOURCES: Set[str] = FAST_DIRECT_RSS_SOURCES | {"Reuters"}

DEFAULT_OG_IMAGE = "/images/og-default.jpg"
SCHEMA_VERSION = "1.1"
CANONICAL_ASSET_SENTIMENT_KEYS: Tuple[str, ...] = ("OIL", "GOLD", "DXY", "US10Y", "SPX", "BTC", "ETH")
ASSET_SENTIMENT_CONVENTION = "price_direction_minus1_to_plus1 (US10Y=bond_price, positive implies lower yields)"
EVIDENCE_TIERS: Tuple[str, ...] = (
    "HARD_FACT",
    "POLICY_GUIDANCE",
    "DEVELOPING_REPORT",
    "ANALYST_CALL",
    "PRICE_RECAP",
    "NOISE",
)
CRYPTO_PRIORITY_SOURCES: Set[str] = {"CoinDesk", "The Block"}
_CRYPTO_CANDIDATE_RE = re.compile(
    r"\b(?:bitcoin|btc|ethereum|eth|solana|sol|xrp|crypto|cryptocurrency|stablecoin|usdt|usdc|"
    r"spot\s+etf|crypto\s+etf|liquidation|liquidations|defi|exploit|protocol\s+hack|binance|coinbase|okx|sec\s+crypto)\b",
    re.I,
)

SOURCE_AUTHORITY: Dict[str, int] = {
    "Bloomberg": 100,
    "Wall Street Journal": 99,
    "Financial Times": 98,
    "Reuters": 97,
    "The Economist": 96,
    "The New York Times": 95,
    "Barron's": 94,
    "Nikkei Asia": 93,
    "The Washington Post": 92,
    "CNBC": 90,
    "MarketWatch": 89,
    "Politico": 88,
    "Axios": 87,
    "The Block": 87,
    "Fortune": 86,
    "Semafor": 86,
    "Forbes": 85,
    "CoinDesk": 84,
    "Business Insider": 80,
}

# Economic / Financial / Macro / Crypto discovery feeds mapped strictly to dedicated isolated crawlers
FINANCE_RSS_FEEDS: List[Dict[str, Any]] = [
    {
        "source": "Bloomberg",
        "urls": [
            "https://feeds.bloomberg.com/markets/news.rss",
            "https://feeds.bloomberg.com/economics/news.rss",
            "https://feeds.bloomberg.com/crypto/news.rss",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                "site:bloomberg.com (markets OR economy OR Fed OR rates OR bitcoin OR crypto OR treasury OR oil) when:3d"
            )
            + "&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                'site:bloomberg.com (bitcoin OR ethereum OR stablecoin OR "crypto etf" OR binance OR coinbase OR liquidation) when:2d'
            )
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Wall Street Journal",
        "urls": [
            "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
            "https://feeds.a.dj.com/rss/WSJcomUSBusiness.xml",
            "https://feeds.content.dowjones.io/public/rss/socialeconomyfeed",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                "site:wsj.com (markets OR economy OR Fed OR inflation OR stocks OR bonds OR crypto OR tariff) when:3d"
            )
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Financial Times",
        "urls": [
            "https://www.ft.com/markets?format=rss",
            "https://www.ft.com/global-economy?format=rss",
            "https://www.ft.com/currencies?format=rss",
            "https://www.ft.com/companies?format=rss",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                'site:ft.com (markets OR economy OR "central bank" OR inflation OR crypto OR dollar) when:3d'
            )
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Barron's",
        "urls": [
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                "site:barrons.com (markets OR stocks OR Fed OR bonds OR economy OR earnings OR etf OR crypto) when:3d"
            )
            + "&hl=en-US&gl=US&ceid=US:en",
            "https://www.bing.com/news/search?q="
            + urllib.parse.quote("site:barrons.com stocks OR Fed OR markets OR bonds")
            + "&format=rss",
        ],
    },
    {
        "source": "Nikkei Asia",
        "urls": [
            "https://asia.nikkei.com/rss/feed/nar",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                "site:asia.nikkei.com (economy OR markets OR BOJ OR yen OR China OR bank OR tariff OR chip) when:3d"
            )
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "The Economist",
        "urls": [
            "https://www.economist.com/finance-and-economics/rss.xml",
            "https://www.economist.com/business/rss.xml",
        ],
    },
    {
        "source": "MarketWatch",
        "urls": [
            "https://feeds.content.dowjones.io/public/rss/mw_marketpulse",
            "https://feeds.content.dowjones.io/public/rss/mw_topstories",
            "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
        ],
    },
    {
        "source": "The Block",
        "urls": [
            "https://www.theblock.co/rss.xml",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                "site:theblock.co (bitcoin OR ethereum OR solana OR etf OR stablecoin OR liquidation OR hack OR exploit OR sec OR fed OR crypto) when:2d"
            )
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Reuters",
        "urls": [
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                'site:reuters.com (markets OR economy OR "Federal Reserve" OR inflation OR bitcoin OR crypto OR oil OR gold OR tariff) when:3d'
            )
            + "&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(
                "site:reuters.com (bitcoin OR ethereum OR crypto OR stablecoin OR etf OR sec OR binance OR coinbase OR liquidation) when:2d"
            )
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "CNBC",
        "urls": [
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:cnbc.com (bitcoin OR ethereum OR crypto OR etf OR stablecoin OR sec) when:2d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "CoinDesk",
        "urls": [
            "https://www.coindesk.com/arc/outboundfeeds/rss/",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:coindesk.com (bitcoin OR ethereum OR solana OR crypto OR etf OR liquidation OR hack OR exploit OR stablecoin OR sec OR fed) when:2d")
            + "&hl=en-US&gl=US&ceid=US:en",
            "https://www.bing.com/news/search?q="
            + urllib.parse.quote("site:coindesk.com bitcoin OR crypto OR etf OR fed")
            + "&format=rss",
        ],
    },
    {
        "source": "The New York Times",
        "urls": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
            "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml",
        ],
    },
    {
        "source": "Fortune",
        "urls": [
            "https://fortune.com/feed/fortune-feeds/?id=3230629",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:fortune.com (markets OR economy OR Fed OR crypto OR finance) when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Forbes",
        "urls": [
            "https://www.forbes.com/business/feed/",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:forbes.com (markets OR economy OR bitcoin OR crypto OR Fed OR stocks) when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "The Washington Post",
        "urls": [
            "https://feeds.washingtonpost.com/rss/business",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:washingtonpost.com/business (economy OR Fed OR inflation OR markets OR tariff) when:4d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Business Insider",
        "urls": [
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:businessinsider.com (markets OR economy OR Fed OR stocks OR bitcoin OR recession) when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Politico",
        "urls": [
            "https://rss.politico.com/economy.xml",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:politico.com (Fed OR tariff OR economy OR crypto OR treasury OR inflation OR SEC) when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Semafor",
        "urls": [
            "https://www.semafor.com/rss.xml",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:semafor.com/article (markets OR economy OR Wall Street OR Fed OR finance OR crypto OR bank) when:4d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "Axios",
        "urls": [
            "https://api.axios.com/feed/",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:axios.com (markets OR economy OR Fed OR inflation OR tariff OR wall street OR crypto) when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
]

FINANCE_KEYWORDS_STRONG = {
    "fed", "federal reserve", "fomc", "ecb", "boj", "boe", "pboc", "central bank",
    "interest rate", "rate cut", "rate hike", "basis points", "bps", "inflation",
    "cpi", "pce", "ppi", "gdp", "jobs report", "nonfarm", "payroll", "unemployment",
    "treasury", "bond yield", "yields", "10-year", "2-year", "s&p 500", "nasdaq",
    "dow jones", "wall street", "stocks", "equities", "bull market", "bear market",
    "recession", "tariff", "tariffs", "trade war", "currency", "forex", "dollar",
    "dxy", "yuan", "yen", "euro", "oil", "crude", "brent", "wti", "opec", "gold",
    "silver", "commodities", "bitcoin", "btc", "ethereum", "eth", "solana", "sol",
    "crypto", "cryptocurrency", "stablecoin", "usdt", "usdc", "etf", "spot etf",
    "sec", "cftc", "defi", "tokenization", "exchange", "okx", "coinbase", "binance",
    "ipo", "merger", "acquisition", "earnings", "revenue", "guidance", "valuation",
    "hedge fund", "private credit", "liquidity", "quantitative", "stimulus", "debt",
    "deficit", "bank", "banking", "credit", "mortgage", "imf", "world bank",
}

FINANCE_NON_RELEVANT_RE = re.compile(
    r"\b(?:nfl|nba|mlb|nhl|fifa|world cup|premier league|oscars|grammys|emmys|"
    r"horoscope|crossword|wordle|recipe|restaurant review|celebrity wedding|"
    r"red carpet|box office|rotten tomatoes|movie review|tv recap|fashion week|"
    r"dating app|organ donation|my wife wants to buy|dear moneyist|the moneyist)\b",
    re.I,
)

ASSET_RULES: List[Tuple[str, re.Pattern[str]]] = [
    ("BTC", re.compile(r"\b(?:bitcoin|btc)\b", re.I)),
    ("ETH", re.compile(r"\b(?:ethereum|ether|eth)\b", re.I)),
    ("SOL", re.compile(r"\b(?:solana|sol)\b", re.I)),
    ("XRP", re.compile(r"\b(?:ripple|xrp)\b", re.I)),
    ("OKB", re.compile(r"\b(?:okx|okb)\b", re.I)),
    ("USDT", re.compile(r"\b(?:tether|usdt|stablecoin)\b", re.I)),
    ("DXY", re.compile(r"\b(?:u\.?s\.?\s*dollar|greenback|dxy|dollar index)\b", re.I)),
    ("US10Y", re.compile(r"\b(?:treasury|treasuries|10-year|2-year|bond yield|yields)\b", re.I)),
    ("SPX", re.compile(r"\b(?:s&p\s*500|spx|wall street|u\.?s\.?\s*stocks|equities)\b", re.I)),
    ("NDX", re.compile(r"\b(?:nasdaq|ndx|tech stocks|megacap)\b", re.I)),
    ("GOLD", re.compile(r"\b(?:gold|bullion|xau)\b", re.I)),
    ("OIL", re.compile(r"\b(?:oil|crude|brent|wti|opec)\b", re.I)),
    ("EUR", re.compile(r"\b(?:euro|ecb|eurozone)\b", re.I)),
    ("JPY", re.compile(r"\b(?:yen|jpy|bank of japan|boj)\b", re.I)),
    ("CNH", re.compile(r"\b(?:yuan|renminbi|rmb|cnh|pboc|china)\b", re.I)),
]

MACRO_EVENT_RULES: List[Tuple[str, re.Pattern[str]]] = [
    ("FOMC", re.compile(r"\b(?:fed|fomc|federal reserve|powell|rate cut|rate hike|central bank|ecb|boj)\b", re.I)),
    ("CPI", re.compile(r"\b(?:cpi|inflation|pce|ppi|consumer prices)\b", re.I)),
    ("NFP", re.compile(r"\b(?:nonfarm|payroll|jobs report|unemployment|labor market)\b", re.I)),
    ("TARIFF", re.compile(r"\b(?:tariff|tariffs|trade war|sanctions|export controls)\b", re.I)),
    ("ETF_FLOW", re.compile(r"\b(?:etf|inflow|outflow|blackrock|fidelity|spot bitcoin)\b", re.I)),
    ("REGULATION", re.compile(r"\b(?:sec|cftc|regulation|regulatory|lawsuit|antitrust|compliance)\b", re.I)),
    ("LIQUIDITY", re.compile(r"\b(?:liquidity|qt|qe|balance sheet|treasury auction|repo)\b", re.I)),
    ("EARNINGS", re.compile(r"\b(?:earnings|quarterly|revenue|eps|guidance|profit)\b", re.I)),
    ("GEOPOLITICS", re.compile(r"\b(?:middle east|ukraine|russia|iran|china|strait|opec|conflict)\b", re.I)),
]

BULLISH_TERMS_RE = re.compile(
    r"\b(?:surge|surges|soar|soars|rally|rallies|gain|gains|jump|jumps|climb|climbs|"
    r"beat|beats|outperform|upgrade|rate cut|stimulus|inflow|inflows|approval|approved|"
    r"record high|all-time high|rebound|recovery|boom|bullish|optimism|easing)\b",
    re.I,
)
BEARISH_TERMS_RE = re.compile(
    r"\b(?:plunge|plunges|slump|slumps|tumble|tumbles|drop|drops|fall|falls|sink|sinks|"
    r"selloff|sell-off|crash|recession|default|bankruptcy|miss|misses|downgrade|"
    r"rate hike|hawkish|outflow|outflows|crackdown|ban|tariff|tariffs|sanction|bearish|fear|risk-off)\b",
    re.I,
)

SECTOR_LABELS: Dict[str, Tuple[str, str]] = {
    "macro": ("宏观央行", "Macro & Central Banks"),
    "crypto": ("加密数字资产", "Crypto & Digital Assets"),
    "markets": ("股市与大类资产", "Equities & Global Markets"),
    "rates_fx": ("美债与外汇利率", "Rates, Bonds & FX"),
    "commodities": ("能源与大宗商品", "Energy & Commodities"),
    "deals": ("并购财报与资本", "Deals, Earnings & Capital"),
}


def load_env_file() -> None:
    """Lightweight .env loader so standalone local runs load GEMINI_API_KEY without external deps."""
    env_path = os.path.join(WORKSPACE_DIR, ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                key = k.strip()
                val = v.strip().strip('"').strip("'")
                if key and key not in os.environ and val:
                    os.environ[key] = val
    except Exception:
        pass


def atomic_write_json(path: str, payload: Any) -> None:
    """Atomically write compact JSON (`separators=(',', ':')`)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, path)


def atomic_write_jsonl(path: str, records: List[Dict[str, Any]]) -> None:
    """Atomically write compact NDJSON records."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp_path, path)


def load_json_safe(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def make_finance_id(url: str) -> str:
    return hashlib.sha256((url or "").strip().encode("utf-8")).hexdigest()[:16]


_TITLE_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "from", "into", "over", "amid", "after", "that",
    "this", "says", "said", "will", "about", "more", "than", "have", "been",
    "what", "when", "where", "how", "why", "new", "its", "are", "was", "were",
    "has", "had", "not", "but", "all", "out", "can", "could", "would", "should",
    "may", "might", "also", "other", "report", "reports", "update", "news",
}


def normalize_title_fingerprint(title: str) -> str:
    """Compact normalized alphanumeric fingerprint for exact/near-exact headline dedup."""
    cleaned = clean_rss_title(title or "").lower()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", cleaned)[:72]


def title_token_set(title: str) -> Set[str]:
    """Extract informative lowercase tokens for Jaccard cross-source headline dedup."""
    cleaned = clean_rss_title(title or "").lower()
    tokens = re.findall(r"[a-z0-9]{3,}", cleaned)
    return {tok for tok in tokens if tok not in _TITLE_STOPWORDS}


def is_duplicate_story(
    url: str,
    title: str,
    known_ids: Set[str],
    known_urls: Set[str],
    known_title_fps: Set[str],
    known_title_tokens: List[Set[str]],
) -> bool:
    """Check if (url, title) matches an already-known article across cloud/local layers."""
    if url:
        canon = canonicalize_url(url)
        if "ft.com" in canon and "?" in canon:
            canon = canon.split("?", 1)[0]
        if canon in known_urls or make_finance_id(canon) in known_ids:
            return True
    if title:
        fp = normalize_title_fingerprint(title)
        if fp and fp in known_title_fps:
            return True
        toks = title_token_set(title)
        if len(toks) >= 4:
            for existing_toks in known_title_tokens:
                if len(existing_toks) < 4:
                    continue
                inter = len(toks & existing_toks)
                if inter < 3:
                    continue
                union = len(toks | existing_toks)
                if union and (inter / float(union)) >= 0.72:
                    return True
    return False


def build_known_dedup_index(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Build in-memory dedup sets from existing signal/ledger records."""
    known_ids: Set[str] = set()
    known_urls: Set[str] = set()
    known_title_fps: Set[str] = set()
    known_title_tokens: List[Set[str]] = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        rid = str(rec.get("id") or "").strip()
        if rid:
            known_ids.add(rid)
        u = str(rec.get("url") or "").strip()
        if u:
            cu = canonicalize_url(u)
            if "ft.com" in cu and "?" in cu:
                cu = cu.split("?", 1)[0]
            known_urls.add(cu)
            known_ids.add(make_finance_id(cu))
        for tf in (rec.get("title_en"), rec.get("title")):
            if tf:
                fp = normalize_title_fingerprint(str(tf))
                if fp:
                    known_title_fps.add(fp)
                toks = title_token_set(str(tf))
                if len(toks) >= 4:
                    known_title_tokens.append(toks)
    return {
        "ids": known_ids,
        "urls": known_urls,
        "title_fps": known_title_fps,
        "title_tokens": known_title_tokens,
    }


def _record_richness_score(rec: Dict[str, Any]) -> Tuple[int, int, int, int, str]:
    ai_ok = 1 if bool(rec.get("ai_enriched")) or str(rec.get("signal_source") or "") == "gemini" else 0
    has_zh_body = 1 if (isinstance(rec.get("paragraphs_zh"), list) and len(rec.get("paragraphs_zh") or []) >= 2) else 0
    has_zh = 1 if re.search(r"[\u4e00-\u9fff]", str(rec.get("title_zh") or "")) else 0
    has_impact = 1 if (rec.get("market_impact_zh") or (rec.get("ai_analysis") or {}).get("market_impact_zh")) else 0
    pub = str(rec.get("published_at") or rec.get("raw_published_at") or "")
    return (ai_ok, has_zh_body, has_zh + has_impact, len(str(rec.get("summary_en") or "")), pub)


def merge_deduplicated_signals(
    primary: List[Dict[str, Any]],
    secondary: List[Dict[str, Any]],
    max_items: int = 150,
) -> List[Dict[str, Any]]:
    """Merge Layer A (cloud) and Layer B (local) signals with strict cross-layer dedup."""
    merged: List[Dict[str, Any]] = []
    idx = build_known_dedup_index([])
    # Sort combined pool so primary (cloud) precedes secondary on ties, keeping richer entry
    combined: List[Tuple[int, Dict[str, Any]]] = [(0, r) for r in primary if isinstance(r, dict)] + [
        (1, r) for r in secondary if isinstance(r, dict)
    ]
    for _, rec in combined:
        u = str(rec.get("url") or "").strip()
        t = str(rec.get("title_en") or rec.get("title") or "").strip()
        if not u and not t:
            continue
        # Check exact id/url/title or near-duplicate headline
        matched_pos: Optional[int] = None
        canon = canonicalize_url(u) if u else ""
        if "ft.com" in canon and "?" in canon:
            canon = canon.split("?", 1)[0]
        rec_id = str(rec.get("id") or (make_finance_id(canon) if canon else "")).strip()
        fp = normalize_title_fingerprint(t)
        toks = title_token_set(t)

        for pos, existing in enumerate(merged):
            ex_u = canonicalize_url(str(existing.get("url") or "")) if existing.get("url") else ""
            if "ft.com" in ex_u and "?" in ex_u:
                ex_u = ex_u.split("?", 1)[0]
            ex_id = str(existing.get("id") or "").strip()
            ex_t = str(existing.get("title_en") or existing.get("title") or "").strip()
            ex_fp = normalize_title_fingerprint(ex_t)
            if (rec_id and ex_id == rec_id) or (canon and ex_u == canon) or (fp and ex_fp == fp):
                matched_pos = pos
                break
            if len(toks) >= 4:
                ex_toks = title_token_set(ex_t)
                if len(ex_toks) >= 4:
                    inter = len(toks & ex_toks)
                    union = len(toks | ex_toks)
                    if inter >= 3 and union and (inter / float(union)) >= 0.72:
                        matched_pos = pos
                        break

        if matched_pos is not None:
            if _record_richness_score(rec) > _record_richness_score(merged[matched_pos]):
                merged[matched_pos] = rec
        else:
            merged.append(rec)
            if rec_id:
                idx["ids"].add(rec_id)
            if canon:
                idx["urls"].add(canon)
            if fp:
                idx["title_fps"].add(fp)
            if len(toks) >= 4:
                idx["title_tokens"].append(toks)

    merged.sort(key=lambda x: str(x.get("published_at") or x.get("raw_published_at") or ""), reverse=True)
    return merged[:max_items]


def get_finance_api_key() -> Optional[str]:
    """Return ONLY the dedicated FINANCE_API_KEY. Never falls back to GEMINI_API_KEY*."""
    key = os.environ.get("FINANCE_API_KEY", "").strip()
    if not key or "YOUR_" in key.upper() or key.startswith("AIzaSy_placeholder"):
        return None
    return key


def _call_finance_gemini(prompt: str, timeout_ms: int = 25000) -> Optional[str]:
    """Execute Gemini generation strictly with FINANCE_API_KEY (zero mixing with main AI News keys)."""
    api_key = get_finance_api_key()
    if not api_key:
        return None
    try:
        from processor import extract_interaction_text, get_gemini_model_chain, make_gemini_client, mark_gemini_model_unhealthy

        client = make_gemini_client(api_key, timeout_ms=timeout_ms)
        timeout_s = max(5.0, float(timeout_ms) / 1000.0)
        for model_name in get_gemini_model_chain():
            try:
                interaction = client.interactions.create(
                    model=model_name,
                    input=prompt,
                    response_format=[{"type": "text", "mime_type": "application/json"}],
                    store=False,
                    timeout=timeout_s,
                )
                txt = extract_interaction_text(interaction)
                if txt:
                    return txt
            except Exception as exc:
                if mark_gemini_model_unhealthy(model_name, exc):
                    continue
                err_s = str(exc).upper()
                if "LIMIT: 0" in err_s or "LIMIT:0" in err_s:
                    continue
                if "RESOURCE_EXHAUSTED" in err_s or "429" in err_s or "API_KEY_INVALID" in err_s:
                    return None
                continue
    except Exception:
        return None
    return None


def parse_rss_datetime(entry: Any) -> str:
    """Parse feedparser entry timestamp into UTC ISO-8601 string."""
    for key in ("published", "updated", "pubDate"):
        raw = entry.get(key)
        if raw:
            try:
                dt = parsedate_to_datetime(str(raw))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).isoformat()
            except Exception:
                pass
            try:
                s = str(raw).strip().replace("Z", "+00:00")
                dt = datetime.fromisoformat(s)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).isoformat()
            except Exception:
                pass
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            try:
                dt = datetime(*st[:6], tzinfo=timezone.utc)
                return dt.isoformat()
            except Exception:
                pass
    return datetime.now(timezone.utc).isoformat()


def clean_rss_title(title: str) -> str:
    t = html_lib.unescape(str(title or "")).strip()
    t = re.sub(
        r"\s*[-|–—]\s*(?:Bloomberg|WSJ|The Wall Street Journal|Financial Times|FT|Reuters|"
        r"The New York Times|NYTimes|Washington Post|The Washington Post|Fortune|Forbes|"
        r"Business Insider|CNBC|CoinDesk|Barron'?s|Nikkei Asia|The Economist|MarketWatch|"
        r"The Block|Politico|Semafor|Axios)\s*$",
        "",
        t,
        flags=re.I,
    )
    return re.sub(r"\s+", " ", t).strip()


def clean_rss_summary(raw_html: str) -> str:
    txt = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(raw_html or "")))
    return re.sub(r"\s+", " ", txt).strip()


def is_financial_economic_article(title: str, summary: str = "", url: str = "") -> bool:
    """Strictly validate that a discovered entry is genuine economic/financial/macro/market news."""
    ok, _ = is_strictly_economic_finance_article(title=title, summary=summary, url=url)
    return ok


@contextlib.contextmanager
def _suppress_crawler_image_downloads() -> Iterator[None]:
    """Temporarily disable image downloads across locked paid crawlers for zero-image local mode."""
    import crawlers.bloomberg_crawler as _bb
    import crawlers.editorial_dom as _edom
    import crawlers.forbes_crawler as _fb
    import crawlers.fortune_crawler as _ftn
    import crawlers.ft_crawler as _ft
    import crawlers.reuters_crawler as _rt
    import crawlers.wsj_crawler as _wsj

    patches = [
        (_bb, "localize_bloomberg_image", lambda *a, **kw: None),
        (_bb, "resolve_bloomberg_image_from_syndication", lambda *a, **kw: None),
        (_wsj, "_localize_wsj_image", lambda *a, **kw: None),
        (_ft, "_localize_ft_image", lambda *a, **kw: None),
        (_rt, "_localize_reuters_image", lambda *a, **kw: None),
        (_fb, "download_and_localize_forbes_image", lambda *a, **kw: None),
        (_ftn, "download_and_host_image", lambda *a, **kw: None),
        (_edom, "localize_inline_images", lambda *a, **kw: []),
    ]
    originals: List[Tuple[Any, str, Any]] = []
    for mod, attr, noop in patches:
        if hasattr(mod, attr):
            originals.append((mod, attr, getattr(mod, attr)))
            setattr(mod, attr, noop)
    try:
        yield
    finally:
        for mod, attr, orig in originals:
            setattr(mod, attr, orig)


def route_and_crawl(url: str, title: str = "", localize_cover: bool = True) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Strictly dispatch URL to its isolated paid/premium crawler module."""
    if is_bloomberg_url(url):
        return "Bloomberg", crawl_bloomberg(url, title=title)
    if is_wsj_url(url):
        return "Wall Street Journal", crawl_wsj(url, title=title)
    if is_ft_url(url):
        return "Financial Times", crawl_ft(url, title=title)
    if is_reuters_url(url):
        return "Reuters", crawl_reuters(url, title=title)
    if is_barrons_url(url):
        return "Barron's", crawl_barrons(url, title=title, localize_cover=localize_cover)
    if is_nikkei_url(url):
        return "Nikkei Asia", crawl_nikkei(url, title=title, localize_cover=localize_cover)
    if is_economist_url(url):
        return "The Economist", crawl_economist(url, title=title, localize_cover=localize_cover)
    if is_marketwatch_url(url):
        return "MarketWatch", crawl_marketwatch(url, title=title, localize_cover=localize_cover)
    if is_theblock_url(url):
        return "The Block", crawl_theblock(url, title=title, localize_cover=localize_cover)
    if is_nyt_url(url):
        return "The New York Times", crawl_nyt(url, title=title, localize_cover=localize_cover)
    if is_wapo_url(url):
        return "The Washington Post", crawl_wapo(url, title=title, localize_cover=localize_cover)
    if is_fortune_url(url):
        return "Fortune", crawl_fortune(url)
    if is_forbes_url(url):
        return "Forbes", crawl_forbes(url, title=title)
    if is_businessinsider_url(url):
        return "Business Insider", crawl_businessinsider(url, title=title, localize_cover=localize_cover)
    if is_cnbc_url(url):
        return "CNBC", crawl_cnbc(url, title=title, localize_cover=localize_cover)
    if is_coindesk_url(url):
        return "CoinDesk", crawl_coindesk(url, title=title, localize_cover=localize_cover)
    if is_politico_url(url):
        return "Politico", crawl_politico(url, title=title, localize_cover=localize_cover)
    if is_semafor_url(url):
        return "Semafor", crawl_semafor(url, title=title, localize_cover=localize_cover)
    if is_axios_url(url):
        return "Axios", crawl_axios(url, title=title, localize_cover=localize_cover)
    return "Unknown", None


def normalize_cover_image(raw_img: Optional[str]) -> str:
    """Enforce direct self-hosted or clean CDN cover URLs; zero wsrv.nl, zero ads/avatars."""
    if not raw_img or not isinstance(raw_img, str):
        return DEFAULT_OG_IMAGE
    u = raw_img.strip()
    if not u or u.lower() in {"none", "null", "undefined"}:
        return DEFAULT_OG_IMAGE
    if "wsrv.nl" in u.lower():
        return DEFAULT_OG_IMAGE
    if u.startswith("https://ainewsradar.xyz/images/"):
        u = "/images/" + u.split("https://ainewsradar.xyz/images/", 1)[1]
    elif u.startswith("http://ainewsradar.xyz/images/"):
        u = "/images/" + u.split("http://ainewsradar.xyz/images/", 1)[1]
    if is_ad_or_promo_image(u):
        return DEFAULT_OG_IMAGE
    low = u.lower()
    if any(tok in low for tok in ("bwrite-generic-profile", "author-profile", "avatar", "headshot", "width=44")):
        return DEFAULT_OG_IMAGE
    if u.startswith("/images/"):
        local_path = os.path.join(WORKSPACE_DIR, "public", u.lstrip("/").replace("/", os.sep))
        if not os.path.exists(local_path):
            return DEFAULT_OG_IMAGE
        if u != DEFAULT_OG_IMAGE:
            try:
                with open(local_path, "rb") as f:
                    if not is_valid_editorial_image_bytes(f.read(), u):
                        return DEFAULT_OG_IMAGE
            except Exception:
                return DEFAULT_OG_IMAGE
    return u


def classify_finance_sector(text: str, source: str = "") -> str:
    low = f"{text} {source}".lower()
    if source in {"CoinDesk", "The Block"} or any(k in low for k in ("bitcoin", "btc", "ethereum", "eth", "solana", "crypto", "stablecoin", "usdt", "okx", "defi", "tokenization", "spot etf")):
        return "crypto"
    if any(k in low for k in ("federal reserve", "fomc", "central bank", "ecb", "boj", "pboc", "inflation", "cpi", "pce", "gdp", "nonfarm", "payroll", "tariff", "recession")):
        return "macro"
    if any(k in low for k in ("treasury", "bond yield", "yields", "10-year", "2-year", "dollar", "dxy", "forex", "yen", "yuan", "euro", "currency")):
        return "rates_fx"
    if any(k in low for k in ("oil", "crude", "brent", "wti", "opec", "gold", "silver", "copper", "natural gas", "commodit")):
        return "commodities"
    if any(k in low for k in ("earnings", "revenue", "ipo", "merger", "acquisition", "buyout", "private credit", "hedge fund", "guidance")):
        return "deals"
    return "markets"


def extract_rule_based_signals(title: str, full_text: str, source: str) -> Dict[str, Any]:
    """Deterministic fallback signal extractor when Gemini is skipped or unavailable."""
    combined = f"{title}\n{full_text[:2500]}"
    assets: List[str] = []
    for sym, pat in ASSET_RULES:
        if pat.search(combined) and sym not in assets:
            assets.append(sym)
    if source == "CoinDesk" and "BTC" not in assets:
        assets.insert(0, "BTC")
    if not assets:
        assets.append("SPX")

    events: List[str] = []
    for ev, pat in MACRO_EVENT_RULES:
        if pat.search(combined) and ev not in events:
            events.append(ev)

    bull_hits = len(BULLISH_TERMS_RE.findall(combined))
    bear_hits = len(BEARISH_TERMS_RE.findall(combined))
    if bull_hits > bear_hits:
        sentiment = "bullish"
        score = min(0.85, round(0.2 + 0.15 * (bull_hits - bear_hits), 2))
    elif bear_hits > bull_hits:
        sentiment = "bearish"
        score = max(-0.85, round(-0.2 - 0.15 * (bear_hits - bull_hits), 2))
    elif bull_hits > 0 and bear_hits > 0:
        sentiment = "mixed"
        score = 0.0
    else:
        sentiment = "neutral"
        score = 0.0

    crypto_hits = sum(1 for a in assets if a in {"BTC", "ETH", "SOL", "XRP", "OKB", "USDT"})
    crypto_rel = 0.95 if source == "CoinDesk" else min(1.0, round(0.25 * crypto_hits + (0.3 if any(ev in events for ev in ("FOMC", "CPI", "LIQUIDITY", "ETF_FLOW")) else 0.0), 2))

    high_triggers = {"FOMC", "CPI", "NFP", "TARIFF", "ETF_FLOW", "LIQUIDITY"}
    if any(e in high_triggers for e in events) or SOURCE_AUTHORITY.get(source, 70) >= 97 and abs(score) >= 0.35:
        impact = "high"
    elif events or abs(score) >= 0.25 or crypto_rel >= 0.5:
        impact = "medium"
    else:
        impact = "low"

    return {
        "sentiment": sentiment,
        "sentiment_score": score,
        "impact_level": impact,
        "crypto_relevance": crypto_rel,
        "related_assets": assets[:6],
        "macro_events": events[:4],
    }


def _fetch_rss_bytes(
    url: str,
    proxies: Optional[Dict[str, str]],
    session: Optional[requests.Session] = None,
    etag_entry: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[bytes], bool, Optional[Dict[str, str]]]:
    """Fetch RSS bytes with conditional ETag/Last-Modified support. Returns (bytes, not_modified, new_meta)."""
    headers: Dict[str, str] = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/rss+xml, application/xml, text/xml, */*;q=0.8",
    }
    if etag_entry:
        if etag_entry.get("etag"):
            headers["If-None-Match"] = etag_entry["etag"]
        if etag_entry.get("last_modified"):
            headers["If-Modified-Since"] = etag_entry["last_modified"]

    def _extract_meta(resp_headers: Any) -> Optional[Dict[str, str]]:
        et = resp_headers.get("ETag") or resp_headers.get("etag")
        lm = resp_headers.get("Last-Modified") or resp_headers.get("last-modified")
        if et or lm:
            return {"etag": str(et or ""), "last_modified": str(lm or "")}
        return etag_entry

    if HAS_CURL_CFFI and cffi_requests is not None and session is None:
        try:
            resp = cffi_requests.get(
                url,
                headers=headers,
                proxies=proxies,
                impersonate="chrome124",
                timeout=12,
                allow_redirects=True,
            )
            if resp.status_code == 304:
                return None, True, etag_entry
            if resp.status_code == 200 and resp.content:
                return resp.content, False, _extract_meta(resp.headers)
        except Exception:
            pass
    try:
        requester = session if session is not None else requests
        resp2 = requester.get(url, headers=headers, proxies=proxies, timeout=12, allow_redirects=True)
        if resp2.status_code == 304:
            return None, True, etag_entry
        if resp2.status_code == 200 and resp2.content:
            return resp2.content, False, _extract_meta(resp2.headers)
    except Exception:
        pass
    return None, False, etag_entry


def _rewrite_feed_url_for_fast_mode(feed_url: str) -> str:
    """Tighten Google News RSS lookback window (`when:3d`/`when:4d` -> `when:12h`) for fast breaking discovery."""
    if "news.google.com/rss/search" not in feed_url:
        return feed_url
    return re.sub(r"when(?:%3A|:)[2-7]d", "when%3A12h" if "%3A" in feed_url else "when:12h", feed_url, flags=re.I)


def discover_finance_candidates(
    max_per_source: int = 5,
    max_age_days: int = 7,
    allowed_sources: Optional[Set[str]] = None,
    known_index: Optional[Dict[str, Any]] = None,
    etag_cache: Optional[Dict[str, Dict[str, str]]] = None,
    max_workers: int = 6,
    fast_mode: bool = False,
) -> List[Dict[str, Any]]:
    """Concurrently discover fresh economic & financial URLs with pre-decode dedup & ETag 304 skipping."""
    proxies = get_proxies()
    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    etag_lock = threading.Lock()
    k_ids: Set[str] = set((known_index or {}).get("ids") or set())
    k_urls: Set[str] = set((known_index or {}).get("urls") or set())
    k_fps: Set[str] = set((known_index or {}).get("title_fps") or set())
    k_toks: List[Set[str]] = list((known_index or {}).get("title_tokens") or [])

    feeds_to_scan = [
        grp for grp in FINANCE_RSS_FEEDS
        if not allowed_sources or grp["source"] in allowed_sources
    ]

    def _fetch_source_group(group: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]], int]:
        src = group["source"]
        cands: List[Dict[str, Any]] = []
        seen_urls: Set[str] = set()
        seen_titles: Set[str] = set()
        skipped_dup = 0
        raw_urls = list(group["urls"])
        direct_urls = [u for u in raw_urls if "news.google.com" not in u and "bing.com/news" not in u]
        fallback_urls = [u for u in raw_urls if u not in direct_urls]
        if fast_mode and direct_urls:
            crypto_fallback_urls = [
                u for u in fallback_urls
                if "news.google.com" in u and any(k in u.lower() for k in ("stablecoin", "liquidation", "crypto%20etf", "exploit"))
            ]
            ordered_urls = direct_urls + crypto_fallback_urls
            fallback_urls = [u for u in fallback_urls if u not in crypto_fallback_urls]
        else:
            ordered_urls = raw_urls
        sess = requests.Session()
        direct_healthy = False
        try:
            idx_u = 0
            while idx_u < len(ordered_urls) or (fast_mode and direct_urls and not direct_healthy and fallback_urls):
                if idx_u >= len(ordered_urls):
                    ordered_urls.extend(fallback_urls)
                    fallback_urls = []
                feed_url = _rewrite_feed_url_for_fast_mode(ordered_urls[idx_u]) if fast_mode else ordered_urls[idx_u]
                idx_u += 1
                is_direct = "news.google.com" not in feed_url and "bing.com/news" not in feed_url
                cached_meta = None
                if etag_cache is not None:
                    with etag_lock:
                        cached_meta = etag_cache.get(feed_url)
                raw_bytes, not_mod, new_meta = _fetch_rss_bytes(
                    feed_url, proxies, session=sess if etag_cache is not None else None, etag_entry=cached_meta
                )
                if not_mod:
                    if is_direct:
                        direct_healthy = True
                    continue
                if etag_cache is not None and new_meta:
                    with etag_lock:
                        etag_cache[feed_url] = new_meta
                if not raw_bytes:
                    continue
                if is_direct:
                    direct_healthy = True
                parsed = feedparser.parse(raw_bytes)
                for entry in parsed.get("entries", [])[:25]:
                    title = clean_rss_title(entry.get("title") or "")
                    summary = clean_rss_summary(entry.get("summary") or entry.get("description") or "")
                    if not title or len(title) < 12:
                        continue
                    if not is_financial_economic_article(title, summary, str(entry.get("link") or "")):
                        continue

                    # Pre-decode dedup by headline BEFORE slow Google News URL resolution!
                    title_fp = normalize_title_fingerprint(title)
                    if title_fp in seen_titles:
                        continue
                    if is_duplicate_story("", title, k_ids, k_urls, k_fps, k_toks):
                        skipped_dup += 1
                        continue

                    raw_link = str(entry.get("link") or "").strip()
                    if not raw_link:
                        continue
                    if "bing.com/news/apiclick" in raw_link.lower():
                        m_u = re.search(r"[?&]url=([^&]+)", raw_link)
                        if m_u:
                            raw_link = urllib.parse.unquote(m_u.group(1))
                    if "news.google.com" in raw_link:
                        decoded = resolve_google_news_url(raw_link, proxies=proxies)
                        if not decoded or "news.google.com" in decoded:
                            continue
                        raw_link = decoded
                    clean_url = canonicalize_url(raw_link)
                    if "ft.com" in clean_url and "?" in clean_url:
                        clean_url = clean_url.split("?", 1)[0]
                    if not clean_url or clean_url in seen_urls:
                        continue
                    if is_duplicate_story(clean_url, "", k_ids, k_urls, k_fps, k_toks):
                        skipped_dup += 1
                        continue

                    if not any(
                        fn(clean_url)
                        for fn in (
                            is_bloomberg_url, is_wsj_url, is_ft_url, is_reuters_url,
                            is_barrons_url, is_nikkei_url, is_economist_url,
                            is_marketwatch_url, is_theblock_url,
                            is_nyt_url, is_wapo_url, is_fortune_url, is_forbes_url,
                            is_businessinsider_url, is_cnbc_url, is_coindesk_url,
                            is_politico_url, is_semafor_url, is_axios_url,
                        )
                    ):
                        continue

                    pub_iso = parse_rss_datetime(entry)
                    try:
                        pub_dt = datetime.fromisoformat(pub_iso.replace("Z", "+00:00"))
                        if pub_dt < cutoff_dt:
                            continue
                    except Exception:
                        pass

                    seen_urls.add(clean_url)
                    if title_fp:
                        seen_titles.add(title_fp)
                    cands.append({
                        "source_hint": src,
                        "url": clean_url,
                        "title": title,
                        "rss_summary": summary,
                        "published_at": pub_iso,
                    })
                    if len(cands) >= max_per_source * 2:
                        break
                if len(cands) >= max_per_source * 2:
                    break
        finally:
            sess.close()
        return src, cands, skipped_dup

    all_candidates: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futures = [pool.submit(_fetch_source_group, grp) for grp in feeds_to_scan]
        for fut in as_completed(futures):
            try:
                src, items, skipped_dup = fut.result()
                items.sort(key=lambda x: x.get("published_at", ""), reverse=True)
                selected = items[:max_per_source]
                dup_msg = f" (dedup_skipped={skipped_dup})" if skipped_dup else ""
                print(f"  [Discovery] {src:20s} -> {len(selected)}/{len(items)} candidates{dup_msg}", flush=True)
                all_candidates.extend(selected)
            except Exception as exc:
                print(f"  [Discovery WARN] {exc}")

    # Interleave sources while preserving recency so no single source dominates
    all_candidates.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    return all_candidates


def _crawl_single_candidate(cand: Dict[str, Any], localize_cover: bool = True) -> Optional[Dict[str, Any]]:
    url = cand["url"]
    hint_title = cand.get("title", "")
    try:
        src_name, ext = route_and_crawl(url, title=hint_title, localize_cover=localize_cover)
        if not ext or not isinstance(ext, dict):
            return None

        title = clean_rss_title(ext.get("title_en") or ext.get("title") or hint_title)
        if not title or len(title) < 12:
            return None
        if is_low_value_roundup_or_promo(title=title, url=url):
            return None

        raw_paras = ext.get("paragraphs") or []
        if not raw_paras and ext.get("full_text"):
            raw_paras = [p.strip() for p in str(ext["full_text"]).split("\n\n") if p.strip()]
        # Stage-3a self-check on RAW paragraphs BEFORE clean_article_paragraphs strips `(Reuters)`/`(Bloomberg)` datelines!
        pub_check = str(ext.get("published_at") or cand.get("published_at") or "")
        raw_aligned_ok, raw_align_reason = verify_title_body_alignment(title, raw_paras, pub_iso=pub_check)
        if not raw_aligned_ok:
            print(f"  [AlignBLOCK-raw] {src_name:14s} | {raw_align_reason:28s} | {title[:50]}", flush=True)
            return None
        paras = clean_article_paragraphs(raw_paras)
        paras = [
            p for p in paras
            if p
            and not is_paywall_or_login_noise(p)
            and not is_newsletter_or_promo_noise(p)
            and not is_editorial_noise_or_watermark(p)
            and not is_photo_caption_or_credit(p)
        ]

        if len(paras) < 3 or has_paywall_or_truncation_noise(paras):
            return None

        full_text = "\n\n".join(paras)
        if len(full_text) < 320:
            return None

        canonical = canonicalize_url(ext.get("url") or url)
        # Stage-2 post-crawl purity check (reject off-topic & generic zero-data boilerplate)
        is_rel, _rel_reason = is_strictly_economic_finance_article(
            title=title,
            summary=cand.get("rss_summary", ""),
            url=canonical,
            paragraphs=paras,
        )
        if not is_rel:
            return None

        # Stage-3b self-check assertion after cleaning (guarantees cleaned lead still aligns with headline)
        aligned_ok, _align_reason = verify_title_body_alignment(title, paras, pub_iso=pub_check)
        if not aligned_ok:
            print(f"  [AlignBLOCK] {src_name:18s} | {_align_reason:28s} | {title[:50]}", flush=True)
            return None

        proxies = get_proxies() if localize_cover else None
        inline_images: List[Dict[str, Any]] = []
        if localize_cover:
            raw_img = ext.get("cover_image") or ext.get("image_url")
            cover_image = normalize_cover_image(raw_img)
            raw_inlines = ext.get("inline_images") if isinstance(ext.get("inline_images"), list) else []
            if raw_inlines:
                inline_images = localize_inline_images(
                    raw_inlines,
                    prefix="fin",
                    proxies=proxies,
                    referer=canonical,
                    strict_local=True,
                    max_images=10,
                    skip_urls=[raw_img, cover_image, DEFAULT_OG_IMAGE],
                )
            if cover_image == DEFAULT_OG_IMAGE and inline_images:
                # Promote first verified localized article photo to cover image
                cover_image = inline_images[0]["url"]
                inline_images = inline_images[1:]
        else:
            cover_image = ""

        # Extract & validate ALL playable article videos (MP4/WebM, HLS, YouTube/Vimeo/publisher embeds)
        inline_videos: List[Dict[str, Any]] = []
        seen_vurls: Set[str] = set()
        raw_vids = ext.get("inline_videos") if isinstance(ext.get("inline_videos"), list) else []
        for rv in raw_vids:
            raw_vu = rv.get("url") if isinstance(rv, dict) else (rv if isinstance(rv, str) else "")
            vinfo = classify_playable_video_url(raw_vu, base_url=canonical)
            if vinfo and vinfo["url"] not in seen_vurls:
                seen_vurls.add(vinfo["url"])
                vrec = dict(vinfo)
                if isinstance(rv, dict):
                    if rv.get("poster"):
                        vrec["poster"] = str(rv["poster"])
                    if rv.get("title"):
                        vrec["title"] = str(rv["title"])[:140]
                inline_videos.append(vrec)
                if len(inline_videos) >= 6:
                    break
        top_v = ext.get("video_url")
        if isinstance(top_v, str) and top_v.strip():
            vinfo = classify_playable_video_url(top_v, base_url=canonical)
            if vinfo and vinfo["url"] not in seen_vurls and len(inline_videos) < 6:
                seen_vurls.add(vinfo["url"])
                inline_videos.insert(0, vinfo)
        type_rank = {"mp4": 0, "hls": 1, "embed": 2}
        inline_videos.sort(key=lambda v: type_rank.get(str(v.get("type") or "embed"), 9))
        video_url = inline_videos[0]["url"] if inline_videos else ""

        pub_at = ext.get("published_at") or cand.get("published_at") or datetime.now(timezone.utc).isoformat()
        if pub_at and not re.match(r"^\d{4}-\d{2}-\d{2}T", str(pub_at)):
            pub_at = cand.get("published_at") or datetime.now(timezone.utc).isoformat()

        author = str(ext.get("author") or src_name).strip()
        if author.lower() in {"none", "null", "unknown", ""}:
            author = src_name

        nid = make_finance_id(canonical)

        return {
            "id": nid,
            "url": canonical,
            "source": src_name,
            "author": author,
            "raw_published_at": str(pub_at),
            "title": title,
            "title_en": title,
            "image_url": cover_image,
            "cover_image": cover_image,
            "inline_images": inline_images,
            "inline_videos": inline_videos,
            "video_url": video_url,
            "has_video": bool(video_url),
            "paragraphs": paras[:20],
            "paras_count": len(paras[:20]),
            "lead_paragraph": paras[0],
            "full_text": full_text,
            "article_content": full_text,
            "article_content_en": full_text,
            "rss_summary": cand.get("rss_summary", ""),
            "is_substantive": True,
            "is_paywalled": False,
        }
    except Exception as exc:
        print(f"  [Crawl WARN] {url[:70]} -> {exc}")
        return None


def enrich_with_gemini_or_fallback(
    item: Dict[str, Any],
    skip_gemini: bool = False,
    signals_only: bool = False,
) -> Dict[str, Any]:
    """Enrich crawled article using dedicated FINANCE_API_KEY or deterministic rule fallback."""
    title_en = item.get("title_en") or item.get("title") or ""
    paras = item.get("paragraphs") or []
    full_text = item.get("full_text") or "\n\n".join(paras)
    source = item.get("source") or "Wire"

    rule_signals = extract_rule_based_signals(title_en, full_text, source)
    sector = classify_finance_sector(f"{title_en} {full_text[:1200]}", source)
    sector_zh, sector_en = SECTOR_LABELS.get(sector, ("股市与大类资产", "Equities & Global Markets"))

    summary_en = item.get("rss_summary") or (paras[0][:320] if paras else title_en)
    fact_bullets_en = [p[:220] for p in paras[:3]]
    paragraphs_zh: List[str] = list(item.get("paragraphs_zh") or [])
    title_zh = str(item.get("title_zh") or title_en)
    summary_zh = str(item.get("summary_zh") or summary_en)
    fact_bullets_zh = list(item.get("fact_bullets_zh") or fact_bullets_en)
    briefing_en = summary_en
    briefing_zh = summary_zh
    market_impact_en = f"Monitor {', '.join(rule_signals['related_assets'][:3])} price action and macro liquidity reaction."
    market_impact_zh = f"关注 {', '.join(rule_signals['related_assets'][:3])} 价格波动及流动性传导效应。"
    signals = dict(rule_signals)
    ai_enriched = False

    # Mandatory Gemini enrichment (SINGLE-CALL INVARIANT: title_zh, summary_en/zh & sentiment all come from this exact article's body)
    # Pre-check: never ask Gemini to summarize a mismatched body or conflicting URL slug
    integrity_flags: List[str] = []
    pub_iso_val = str(item.get("raw_published_at") or item.get("published_at") or "")
    item_url = str(item.get("url") or "")
    body_aligned, body_align_reason = verify_title_body_alignment(
        title_en, paras, pub_iso=pub_iso_val
    )
    url_slug_conflict, url_conflict_reason = detect_url_slug_action_conflict(item_url, title_en)
    if url_slug_conflict:
        integrity_flags.append(url_conflict_reason)
    summary_mismatch_blocked = (not body_aligned) or url_slug_conflict
    if not body_aligned:
        integrity_flags.append(body_align_reason)
    if summary_mismatch_blocked:
        summary_en = ""
        summary_zh = ""
        briefing_en = ""
        briefing_zh = ""
        signals["sentiment"] = "neutral"
        signals["sentiment_score"] = 0.0
        signals["impact_level"] = "low"
        reason_lbl = body_align_reason if not body_aligned else url_conflict_reason
        print(f"  [EnrichBLOCK] {item.get('id')} ({source}) {reason_lbl}: {title_en[:55]}", flush=True)

    should_call_gemini = (not skip_gemini) and (not summary_mismatch_blocked) and (get_finance_api_key() is not None)
    ai_asset_sentiment: Optional[Dict[str, Any]] = None
    ai_evidence_tier: str = ""
    ai_issuer_entity: str = ""
    ai_event_time_utc: str = ""

    if should_call_gemini:
        integrity_rules = (
            "STRICT INTEGRITY RULES:\n"
            "- NEVER translate 'Fed rate path' / 'Fed-rate bets' / 'interest rate path' as '降息' unless the source text explicitly says cut/easing/dovish/lower rates.\n"
            "- Summary and title_zh MUST match the exact country, central bank, speaker name, and numeric figures (¥/%/$) in the provided article.\n"
            "- sentiment and sentiment_score signs MUST match (bullish > 0, bearish < 0, neutral in [-0.15, 0.15]).\n"
            "- asset_sentiment MUST use PRICE direction (-1.0 to 1.0) per asset (e.g., Iran oil blockade => OIL positive even if SPX negative; US10Y = bond price, positive => lower yields).\n"
            "- evidence_tier: HARD_FACT | POLICY_GUIDANCE | DEVELOPING_REPORT | ANALYST_CALL (e.g. GSAM/bank forecast!) | PRICE_RECAP | NOISE.\n"
        )
        if signals_only:
            paras_for_tx = paras[:5]
            prompt = (
                "You are a macro-financial & crypto quant analyst for an OKX automated trading desk.\n"
                f"{integrity_rules}"
                "Analyze this article and return STRICT valid JSON (no markdown) with these keys:\n"
                "{\n"
                '  "title_zh": "Concise Simplified Chinese headline",\n'
                '  "summary_zh": "1-2 sentence Simplified Chinese summary with numbers/entities",\n'
                '  "summary_en": "1-2 sentence English summary with numbers/entities",\n'
                '  "market_impact_zh": "1-2 sentence trading impact in Chinese (equities, yields, USD, crypto/BTC/ETH)",\n'
                '  "market_impact_en": "1-2 sentence trading impact in English (equities, yields, USD, crypto/BTC/ETH)",\n'
                '  "sector": "one of: macro | crypto | markets | rates_fx | commodities | deals",\n'
                '  "sentiment": "one of: bullish | bearish | neutral | mixed",\n'
                '  "sentiment_score": float between -1.0 and 1.0,\n'
                '  "asset_sentiment": {"OIL": 0.0, "GOLD": 0.0, "DXY": 0.0, "US10Y": 0.0, "SPX": 0.0, "BTC": 0.0, "ETH": 0.0},\n'
                '  "evidence_tier": "HARD_FACT | POLICY_GUIDANCE | DEVELOPING_REPORT | ANALYST_CALL | PRICE_RECAP | NOISE",\n'
                '  "issuer_entity": "Primary actor/institution/bank/speaker (e.g. Goldman Sachs Asset Management, Bank of Canada)",\n'
                '  "event_time_utc": "ISO-8601 UTC date of underlying event if stated, else empty string",\n'
                '  "impact_level": "one of: high | medium | low",\n'
                '  "crypto_relevance": float between 0.0 and 1.0,\n'
                '  "related_assets": ["BTC", "ETH", "SOL", "OKB", "DXY", "US10Y", "SPX", "NDX", "GOLD", "OIL"],\n'
                '  "macro_events": ["FOMC", "CPI", "NFP", "TARIFF", "ETF_FLOW", "REGULATION", "LIQUIDITY", "EARNINGS", "GEOPOLITICS"]\n'
                "}\n\n"
                f"Source: {source}\nTitle: {title_en}\nLead:\n" + json.dumps(paras_for_tx, ensure_ascii=False)
            )
        else:
            paras_for_tx = paras[:8]
            prompt = (
                "You are a senior macro-financial & crypto quant analyst supporting an OKX automated trading desk.\n"
                f"{integrity_rules}"
                "Analyze the verified financial news article below and return STRICT valid JSON (no markdown fences) with these exact keys:\n"
                "{\n"
                '  "title_zh": "Concise, accurate Simplified Chinese headline",\n'
                '  "summary_zh": "2-3 sentence objective Simplified Chinese executive summary with concrete numbers/entities",\n'
                '  "summary_en": "2-3 sentence objective English executive summary with concrete numbers/entities",\n'
                '  "fact_bullets_zh": ["fact 1 in Chinese", "fact 2 in Chinese", "fact 3 in Chinese"],\n'
                '  "fact_bullets_en": ["fact 1 in English", "fact 2 in English", "fact 3 in English"],\n'
                '  "briefing_zh": "Concise 5W1H briefing in Simplified Chinese",\n'
                '  "briefing_en": "Concise 5W1H briefing in English",\n'
                '  "market_impact_zh": "1-2 sentence actionable trading/macro impact in Chinese (equities, yields, USD, crypto/BTC/ETH)",\n'
                '  "market_impact_en": "1-2 sentence actionable trading/macro impact in English (equities, yields, USD, crypto/BTC/ETH)",\n'
                '  "paragraphs_zh": ["Natural Simplified Chinese translation for each input paragraph in order"],\n'
                '  "sector": "one of: macro | crypto | markets | rates_fx | commodities | deals",\n'
                '  "sentiment": "one of: bullish | bearish | neutral | mixed",\n'
                '  "sentiment_score": float between -1.0 and 1.0,\n'
                '  "asset_sentiment": {"OIL": 0.0, "GOLD": 0.0, "DXY": 0.0, "US10Y": 0.0, "SPX": 0.0, "BTC": 0.0, "ETH": 0.0},\n'
                '  "evidence_tier": "HARD_FACT | POLICY_GUIDANCE | DEVELOPING_REPORT | ANALYST_CALL | PRICE_RECAP | NOISE",\n'
                '  "issuer_entity": "Primary actor/institution/bank/speaker (e.g. Goldman Sachs Asset Management, Bank of Canada)",\n'
                '  "event_time_utc": "ISO-8601 UTC date of underlying event if stated, else empty string",\n'
                '  "impact_level": "one of: high | medium | low",\n'
                '  "crypto_relevance": float between 0.0 and 1.0,\n'
                '  "related_assets": ["tickers like BTC, ETH, SOL, OKB, DXY, US10Y, SPX, NDX, GOLD, OIL"],\n'
                '  "macro_events": ["tags like FOMC, CPI, NFP, TARIFF, ETF_FLOW, REGULATION, LIQUIDITY, EARNINGS, GEOPOLITICS"]\n'
                "}\n\n"
                f"Source: {source}\n"
                f"Title: {title_en}\n"
                f"Paragraphs ({len(paras_for_tx)} items):\n"
                + json.dumps(paras_for_tx, ensure_ascii=False)
            )
        raw_txt = _call_finance_gemini(prompt, timeout_ms=25000)
        if raw_txt:
            try:
                raw_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_txt, flags=re.I).strip()
                parsed = json.loads(raw_txt)
                if isinstance(parsed, dict):
                    title_zh = str(parsed.get("title_zh") or title_zh).strip()
                    summary_zh = str(parsed.get("summary_zh") or summary_zh).strip()
                    summary_en = str(parsed.get("summary_en") or summary_en).strip()
                    fb_zh = parsed.get("fact_bullets_zh")
                    fb_en = parsed.get("fact_bullets_en")
                    if isinstance(fb_zh, list) and len(fb_zh) >= 3:
                        fact_bullets_zh = [str(x).strip() for x in fb_zh[:4] if str(x).strip()]
                    if isinstance(fb_en, list) and len(fb_en) >= 3:
                        fact_bullets_en = [str(x).strip() for x in fb_en[:4] if str(x).strip()]
                    briefing_zh = str(parsed.get("briefing_zh") or summary_zh).strip()
                    briefing_en = str(parsed.get("briefing_en") or summary_en).strip()
                    market_impact_zh = str(parsed.get("market_impact_zh") or market_impact_zh).strip()
                    market_impact_en = str(parsed.get("market_impact_en") or market_impact_en).strip()
                    p_zh = parsed.get("paragraphs_zh")
                    if isinstance(p_zh, list) and p_zh:
                        paragraphs_zh = [str(x).strip() for x in p_zh if str(x).strip()]

                    cand_sector = str(parsed.get("sector") or "").strip().lower()
                    if cand_sector in SECTOR_LABELS:
                        sector = cand_sector
                        sector_zh, sector_en = SECTOR_LABELS[sector]

                    sent = str(parsed.get("sentiment") or signals["sentiment"]).lower()
                    if sent in {"bullish", "bearish", "neutral", "mixed"}:
                        signals["sentiment"] = sent
                    try:
                        signals["sentiment_score"] = max(-1.0, min(1.0, round(float(parsed.get("sentiment_score", signals["sentiment_score"])), 2)))
                    except Exception:
                        pass
                    imp = str(parsed.get("impact_level") or signals["impact_level"]).lower()
                    if imp in {"high", "medium", "low"}:
                        signals["impact_level"] = imp
                    try:
                        signals["crypto_relevance"] = max(0.0, min(1.0, round(float(parsed.get("crypto_relevance", signals["crypto_relevance"])), 2)))
                    except Exception:
                        pass
                    if isinstance(parsed.get("related_assets"), list) and parsed["related_assets"]:
                        signals["related_assets"] = [str(a).upper().strip() for a in parsed["related_assets"][:6] if str(a).strip()]
                    if isinstance(parsed.get("macro_events"), list):
                        signals["macro_events"] = [str(e).upper().strip() for e in parsed["macro_events"][:4] if str(e).strip()]
                    if isinstance(parsed.get("asset_sentiment"), dict):
                        ai_asset_sentiment = parsed["asset_sentiment"]
                    cand_tier = str(parsed.get("evidence_tier") or "").strip().upper()
                    if cand_tier in EVIDENCE_TIERS:
                        ai_evidence_tier = cand_tier
                    ai_issuer_entity = str(parsed.get("issuer_entity") or "").strip()[:80]
                    cand_evt = str(parsed.get("event_time_utc") or "").strip()
                    if cand_evt and _extract_iso_date(cand_evt) is not None:
                        ai_event_time_utc = _extract_iso_date(cand_evt).isoformat()  # type: ignore[union-attr]
                    ai_enriched = True
            except Exception as exc:
                print(f"  [FinanceGemini parse fallback] {item['id']} ({source}): {str(exc)[:100]}")

    # Lightweight self-check assertion: zero overlap, stale date, CB/country, key number, speaker, or URL slug conflict -> fail closed
    if summary_en and not summary_mismatch_blocked:
        sum_ok, sum_reason = verify_title_summary_alignment(
            title_en, summary_en, pub_iso=pub_iso_val, url=item_url
        )
        if not sum_ok:
            print(f"  [SummaryBLOCK] {item.get('id')} ({source}) {sum_reason}: {title_en[:55]}", flush=True)
            integrity_flags.append(sum_reason)
            summary_en = ""
            summary_zh = ""
            briefing_en = ""
            briefing_zh = ""
            ai_enriched = False
            summary_mismatch_blocked = True
            signals["sentiment"] = "neutral"
            signals["sentiment_score"] = 0.0
            signals["impact_level"] = "low"

    # Reconcile sentiment label <-> score sign contradiction deterministically
    clean_sent, clean_score, sent_flags = reconcile_sentiment_label_and_score(
        signals.get("sentiment", "neutral"),
        float(signals.get("sentiment_score") or 0.0),
    )
    signals["sentiment"] = clean_sent
    signals["sentiment_score"] = clean_score
    integrity_flags.extend(sent_flags)

    # Guard against hallucinated '降息' / '加息' in Chinese headline without EN source evidence
    title_zh, zh_flags = sanitize_title_zh_rate_hallucination(title_zh, title_en, summary_en, paras)
    integrity_flags.extend(zh_flags)

    auth = SOURCE_AUTHORITY.get(source, 75)
    impact_bonus = {"high": 2, "medium": 1, "low": 0}.get(signals["impact_level"], 0)
    hot_score = min(5, max(2, (3 if auth >= 95 else 2) + impact_bonus))

    enriched = dict(item)
    enriched.update({
        "category": "finance",
        "sector": sector,
        "sector_zh": sector_zh,
        "sector_en": sector_en,
        "title_zh": title_zh,
        "title_en": title_en,
        "summary_zh": summary_zh,
        "summary_en": summary_en,
        "content_snippet": summary_en[:280],
        "content_snippet_zh": summary_zh[:280],
        "fact_bullets_zh": fact_bullets_zh,
        "fact_bullets_en": fact_bullets_en,
        "paragraphs_zh": paragraphs_zh,
        "article_content_zh": "\n\n".join(paragraphs_zh) if paragraphs_zh else summary_zh,
        "ai_analysis": {
            "briefing_zh": briefing_zh,
            "briefing_en": briefing_en,
            "market_impact_zh": market_impact_zh,
            "market_impact_en": market_impact_en,
        },
        "trading_signals": signals,
        "ai_enriched": ai_enriched,
        "summary_mismatch_blocked": summary_mismatch_blocked,
        "url_slug_conflict": url_slug_conflict,
        "integrity_flags": sorted(set(f for f in integrity_flags if f)),
        "hot_score": hot_score,
        "is_major_breaking": False,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    })
    scrub_poisoned_news_item(enriched)
    # Attach pure journalistic quality score (0-100, decoupled from crypto/trading)
    q_meta = score_news_article(enriched)
    enriched["quality_score"] = q_meta["quality_score"]
    enriched["quality_grade"] = q_meta["quality_grade"]
    enriched["quality_breakdown"] = q_meta["quality_breakdown"]
    # Attach Schema v1.1 structured metadata (asset_sentiment, evidence_tier, issuer_entity, event_time_utc, flags)
    q_metrics = q_meta["quality_breakdown"].get("metrics") or {}
    enriched["is_price_stub"] = bool(q_metrics.get("is_price_stub", False))
    enriched["is_opinion_or_video"] = bool(q_metrics.get("is_opinion_or_video", False))
    enriched["asset_sentiment"] = compute_asset_sentiment(
        title=title_en,
        summary=summary_en,
        paragraphs=paras,
        sentiment=signals["sentiment"],
        sentiment_score=float(signals["sentiment_score"]),
        related_assets=signals.get("related_assets") or [],
        ai_asset_sentiment=ai_asset_sentiment,
        blocked=summary_mismatch_blocked,
    )
    enriched["evidence_tier"] = infer_evidence_tier(enriched, ai_tier=ai_evidence_tier)
    enriched["issuer_entity"] = extract_issuer_entity(enriched, ai_issuer=ai_issuer_entity)
    enriched["event_time_utc"] = ai_event_time_utc or extract_event_time_utc(title_en, paras, pub_iso_val)
    return enriched


def compute_market_pulse(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute aggregate macro & crypto sentiment metrics for OKX and Web Desk header."""
    if not items:
        return {
            "total_items": 0,
            "high_impact_count": 0,
            "crypto_relevant_count": 0,
            "bullish_count": 0,
            "bearish_count": 0,
            "neutral_count": 0,
            "sentiment_avg": 0.0,
            "crypto_sentiment_avg": 0.0,
            "top_assets": [],
            "sources_breakdown": {},
        }

    scores: List[float] = []
    crypto_scores: List[float] = []
    asset_counts: Dict[str, int] = {}
    src_counts: Dict[str, int] = {}
    bull = bear = neut = high_imp = crypto_cnt = 0

    for it in items:
        sig = it.get("trading_signals") or {}
        sc = float(sig.get("sentiment_score") or 0.0)
        scores.append(sc)
        sent = sig.get("sentiment", "neutral")
        if sent == "bullish":
            bull += 1
        elif sent == "bearish":
            bear += 1
        else:
            neut += 1
        if sig.get("impact_level") == "high":
            high_imp += 1
        if float(sig.get("crypto_relevance") or 0.0) >= 0.4 or it.get("sector") == "crypto":
            crypto_cnt += 1
            crypto_scores.append(sc)
        for asset in sig.get("related_assets") or []:
            asset_counts[asset] = asset_counts.get(asset, 0) + 1
        src = it.get("source") or "Unknown"
        src_counts[src] = src_counts.get(src, 0) + 1

    top_assets = [k for k, _ in sorted(asset_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]]
    return {
        "total_items": len(items),
        "high_impact_count": high_imp,
        "crypto_relevant_count": crypto_cnt,
        "bullish_count": bull,
        "bearish_count": bear,
        "neutral_count": neut,
        "sentiment_avg": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "crypto_sentiment_avg": round(sum(crypto_scores) / len(crypto_scores), 3) if crypto_scores else 0.0,
        "top_assets": top_assets,
        "sources_breakdown": src_counts,
    }


TIER1_SHORT_NAMES: Dict[str, str] = {
    "Bloomberg": "Bloomberg",
    "Wall Street Journal": "WSJ",
    "Financial Times": "FT",
    "Reuters": "Reuters",
    "The Economist": "Economist",
    "The New York Times": "NYT",
    "Barron's": "Barron's",
    "Nikkei Asia": "Nikkei Asia",
    "The Washington Post": "WaPo",
}

_MONTH_NUM_MAP: Dict[str, int] = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

_GENERIC_CLUSTER_TOKENS: Set[str] = {
    "market", "markets", "stock", "stocks", "share", "shares", "investor", "investors",
    "price", "prices", "trade", "traders", "trading", "wall", "street", "wrap", "news",
    "report", "reports", "says", "said", "year", "week", "month", "today", "amid", "after",
    "before", "over", "into", "from", "with", "global", "world", "economy", "economic",
    "financial", "finance", "deal", "deals", "new", "more", "most", "high", "low",
    "billion", "million", "trillion", "percent", "watch", "why", "how", "what", "could",
    "may", "will", "should", "risk", "risks", "first", "next", "back", "still", "even",
    "steady", "higher", "lower", "mostly", "treasury", "treasuries", "bond", "bonds",
    "yield", "yields", "european", "data", "ahead", "fear", "renewed", "firms", "likely",
    "again", "remain", "remained", "remains", "hold", "holds", "near", "keep", "keeps",
    "offer", "offers", "clue", "clues", "bet", "bets", "gain", "gains", "fall", "falls",
    "rise", "rises", "hit", "hits", "three", "four", "two", "five", "key", "measure",
    "gauge", "policy", "rate", "rates", "interest", "bank", "central", "inflation",
}

_NON_ACTIONABLE_TITLE_RE = re.compile(
    r"(?:\b\d+\s+charts?\s+that\s+explain\b|\bhow\s+did\s+my\s+20\d{2}\s+predictions?\b|"
    r"\bbox\s+office\b|\bavengers\b|\bdoomsday\b|\bdisney['’]s\s+ageing\b|"
    r"\bphoto(?:graph)?\s+(?:gallery|essay|roundup)\b|\bwho\s+died\b|\bobituary\b|"
    r"\bfuneral\b|\bpersonal\s+essay\b|\bmy\s+week\s+in\b|\bpodcast\s+transcript\b|"
    r"\b(?:202[7-9]|203\d)\+?\s+(?:[a-z]+\s+){0,2}outlook\b|\boutlook\s+(?:for\s+)?(?:202[7-9]|203\d)\b|"
    r"\bour\s+best\s+[a-z]+\s+ideas\s+for\s+(?:202[7-9]|203\d)\b|"
    r"\b\d+\s+stock\s+market\s+wishes\s+for\s+(?:202[7-9]|203\d)\b|"
    r"\bcurrent\s+price\s+of\s+(?:bitcoin|btc|ethereum|eth|solana|sol|gold|silver)\b|"
    r"\bwhy\s+20\d{2}\s+is\s+the\s+year\s+to\s+(?:buy|sell|invest|own)\b|"
    r"\bdon['’]t\s+give\s+my\b|\buniversal\s+epic\s+income\b)",
    re.I,
)

_CLUSTER_SYNONYM_MAP: Dict[str, str] = {
    "curb": "control", "curbs": "control", "curbing": "control",
    "restrict": "control", "restricts": "control", "restricting": "control",
    "restriction": "control", "restrictions": "control", "controls": "control",
    "rule": "control", "rules": "control",
    "bills": "bill", "exports": "export", "exporting": "export",
    "chips": "chip", "chipmaker": "chip", "chipmakers": "chip",
    "passes": "pass", "passed": "pass", "passe": "pass",
    "futures": "future", "futur": "future",
}

_STAGE_UPDATE_VERB_RE = re.compile(
    r"\b(?:house\s+passes|senate\s+passes|congress\s+passes|signed\s+into\s+law|vetoed|vetoes|"
    r"approved|approves|rejected|rejects|revised\s+(?:up|down)|settled|settles|indicted|"
    r"charged|launches|launched|cuts?\s+rates?|hikes?\s+rates?|halts?|suspends?|resigns?|"
    r"reinstated|bankruptcy|defaults?|preliminary\s+injunction|summons)\b",
    re.I,
)

_CLUSTER_ENTITY_RE = re.compile(r"(?:\$|€|£)?\d+(?:\.\d+)?%?(?:\s*(?:bps|billion|million|trillion))?", re.I)


def _extract_iso_date(iso_str: str) -> Optional[datetime]:
    raw = str(iso_str or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


_MONTH_NAME_ALT = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)


def _best_calendar_day_diff(pub_d: Any, m_num: int, d_num: int) -> Optional[int]:
    diffs: List[int] = []
    for off in (-1, 0, 1):
        try:
            cand_d = pub_d.replace(year=pub_d.year + off, month=m_num, day=d_num)
            diffs.append(abs((cand_d - pub_d).days))
        except ValueError:
            continue
    return min(diffs) if diffs else None


def _has_stale_month_reference(
    lead_text: str,
    pub_iso: str,
    max_days: int = 1,
    narrative_max_days: int = 28,
    explicit_lead_max_days: int = 7,
    check_bare_month: bool = True,
) -> Tuple[bool, str]:
    """Detect syndicated body leads/summaries anchored to a stale calendar date.

    - Explicit wire datelines (``Jan 13 (Reuters)``, ``Oct 12 (Bloomberg)``) enforce ``max_days`` (±1 day).
    - Standalone explicit-year dates near the start of ``paras[0]`` (month-first ``Aug 26, 2026`` /
      ``week ending May 9, 2026`` OR day-first ``5 Nov 2026`` / ``7 December 2026``) enforce
      ``explicit_lead_max_days`` (7 days) when the year matches ``pub_d.year``.
    - Non-dateline narrative dates (``on September 29``, ``Friday, June 12``) enforce
      ``narrative_max_days`` (28 days) and skip future/past years and future-effective clauses.
    """
    pub_dt = _extract_iso_date(pub_iso)
    if not pub_dt or not lead_text:
        return False, ""
    head = lead_text[:900]
    pub_d = pub_dt.date()

    future_effective_ctx_re = re.compile(
        r"\b(?:by|until|through|next|coming|upcoming|since|before|after|last|"
        r"scheduled|set\s+for|starting|beginning|effective|takes?\s+effect|"
        r"due\s+to\s+be|expires?|matur(?:es?|ing)|deadline|as\s+of\s+the\s+end)\b",
        re.I,
    )
    future_effective_wide_re = re.compile(
        r"\b(?:takes?\s+effect|set\s+to\s+take\s+effect|effective\s+(?:at|on|from)|"
        r"due\s+to\s+be\s+\w+|scheduled\s+(?:to|for)|expires?\s+(?:at|on)|will\s+extend)\b",
        re.I,
    )

    # 1. Month-first patterns: "Aug 26, 2026", "on September 29", "Oct 12 (Reuters)"
    for m in re.finditer(
        rf"\b(?:on\s+|(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*,\s*)?({_MONTH_NAME_ALT})\.?\s+(\d{{1,2}})\b(?!\s*%)",
        head,
        re.I,
    ):
        prefix_ctx = head[max(0, m.start() - 28):m.start()].lower()
        prefix_wide = head[max(0, m.start() - 72):m.start()].lower()
        tail_ctx = head[m.end():m.end() + 18].lower()
        is_dateline = "(reuters)" in tail_ctx or "(bloomberg)" in tail_ctx
        yr_m = re.match(r"\s*,?\s*(20\d{2})\b", head[m.end():m.end() + 10])
        same_year_explicit = bool(yr_m and int(yr_m.group(1)) == pub_d.year)
        if yr_m and int(yr_m.group(1)) != pub_d.year:
            continue

        is_lead_explicit = bool(check_bare_month and same_year_explicit and m.start() <= 220)
        if not is_dateline:
            if future_effective_ctx_re.search(prefix_ctx) or future_effective_wide_re.search(prefix_wide):
                continue
        is_issued_on = bool(
            re.search(
                r"\b(?:issued|reported|published|debut(?:\s+\w+){0,3}\s+on|trading\s+on|"
                r"warning\s+on|warned\s+on|week\s+ending|on)\s*$",
                prefix_ctx,
            )
        ) or m.group(0).lower().startswith("on ")
        if not (is_dateline or is_issued_on or is_lead_explicit):
            continue
        m_num = _MONTH_NUM_MAP.get(m.group(1).lower())
        d_num = int(m.group(2))
        if not m_num or not (1 <= d_num <= 31):
            continue
        best_diff = _best_calendar_day_diff(pub_d, m_num, d_num)
        if best_diff is None:
            continue
        threshold = max_days if is_dateline else (explicit_lead_max_days if is_lead_explicit else narrative_max_days)
        if best_diff > threshold:
            return True, f"stale_body_date:{m.group(0)}"

    # 2. Day-first patterns with explicit year: "5 Nov 2026", "7 December 2026", "Thursday, 5 Nov 2026"
    for m_df in re.finditer(
        rf"\b(\d{{1,2}})\s+({_MONTH_NAME_ALT})\.?\s+(20\d{{2}})\b",
        head[:360] if check_bare_month else head[:240],
        re.I,
    ):
        if int(m_df.group(3)) != pub_d.year:
            continue
        prefix_ctx = head[max(0, m_df.start() - 28):m_df.start()].lower()
        prefix_wide = head[max(0, m_df.start() - 72):m_df.start()].lower()
        if future_effective_ctx_re.search(prefix_ctx) or future_effective_wide_re.search(prefix_wide):
            continue
        m_num = _MONTH_NUM_MAP.get(m_df.group(2).lower())
        d_num = int(m_df.group(1))
        if not m_num or not (1 <= d_num <= 31):
            continue
        best_diff = _best_calendar_day_diff(pub_d, m_num, d_num)
        if best_diff is not None and best_diff > explicit_lead_max_days:
            return True, f"stale_body_date:{m_df.group(0)}"

    # 3. Bare stale past month reporting ("subdued in July", "data in June") only on lead paragraph
    if check_bare_month:
        cur_month_name = pub_d.strftime("%B").lower()[:3]
        for m2 in re.finditer(
            r"\b(?:in|during)\s+(January|February|March|April|May|June|July|August|September|October|November|December)\b(?!\s+20\d{2})",
            head[:240],
            re.I,
        ):
            m_num = _MONTH_NUM_MAP.get(m2.group(1).lower())
            if not m_num:
                continue
            month_dist = min(abs(m_num - pub_d.month), 12 - abs(m_num - pub_d.month))
            if month_dist >= 2 and cur_month_name not in head[:240].lower():
                return True, f"stale_body_month:{m2.group(1)}"

    return False, ""


def _fold_ascii(text: str) -> str:
    """Fold Unicode diacritics (e.g. 'Šimkus' -> 'simkus') for robust entity matching."""
    nfkd = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


_SOVEREIGN_CB_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("seychelles", re.compile(r"\bseychelles\b", re.I)),
    ("pakistan", re.compile(r"\b(?:pakistan|state\s+bank\s+of\s+pakistan|\bsbp\b)\b", re.I)),
    ("japan", re.compile(r"\b(?:japan|japanese|bank\s+of\s+japan|\bboj\b)\b", re.I)),
    ("china", re.compile(r"\b(?:china|chinese|\bpboc\b|people['’]s\s+bank\s+of\s+china)\b", re.I)),
    ("india", re.compile(r"\b(?:india|indian|reserve\s+bank\s+of\s+india|\brbi\b)\b", re.I)),
    ("canada", re.compile(r"\b(?:canada|canadian|bank\s+of\s+canada|\bboc\b)\b", re.I)),
    ("australia", re.compile(r"\b(?:australia|australian|reserve\s+bank\s+of\s+australia|\brba\b)\b", re.I)),
    ("new_zealand", re.compile(r"\b(?:new\s+zealand|\brbnz\b)\b", re.I)),
    ("switzerland", re.compile(r"\b(?:switzerland|swiss|\bsnb\b)\b", re.I)),
    ("uk", re.compile(r"\b(?:u\.?k\.?|britain|british|bank\s+of\s+england|\bboe\b)\b", re.I)),
    ("eurozone", re.compile(r"\b(?:eurozone|euro\s+area|\becb\b|european\s+central\s+bank)\b", re.I)),
    ("us_fed", re.compile(r"\b(?:federal\s+reserve|\bfomc\b|\bfed\b)\b", re.I)),
    ("turkey", re.compile(r"\b(?:turkey|turkiye|turkish|\bcbrt\b)\b", re.I)),
    ("brazil", re.compile(r"\b(?:brazil|brazilian|banco\s+central)\b", re.I)),
    ("mexico", re.compile(r"\b(?:mexico|mexican|banxico)\b", re.I)),
    ("russia", re.compile(r"\b(?:russia|russian)\b", re.I)),
    ("south_africa", re.compile(r"\b(?:south\s+africa|south\s+african|\bsarb\b)\b", re.I)),
    ("singapore", re.compile(r"\b(?:singapore|\bmas\b)\b", re.I)),
    ("south_korea", re.compile(r"\b(?:south\s+korea|south\s+korean|bank\s+of\s+korea|\bbok\b)\b", re.I)),
    ("thailand", re.compile(r"\b(?:thailand|thai|bank\s+of\s+thailand|\bbot\b)\b", re.I)),
    ("indonesia", re.compile(r"\b(?:indonesia|indonesian|bank\s+indonesia)\b", re.I)),
    ("sweden", re.compile(r"\b(?:sweden|swedish|riksbank)\b", re.I)),
    ("norway", re.compile(r"\b(?:norway|norwegian|norges\s+bank)\b", re.I)),
    ("poland", re.compile(r"\b(?:poland|polish|\bnbp\b)\b", re.I)),
    ("hungary", re.compile(r"\b(?:hungary|hungarian)\b", re.I)),
    ("philippines", re.compile(r"\b(?:philippines|philippine|\bbsp\b)\b", re.I)),
    ("taiwan", re.compile(r"\b(?:taiwan|taiwanese)\b", re.I)),
    ("israel", re.compile(r"\b(?:israel|israeli|bank\s+of\s+israel)\b", re.I)),
)

_NON_SPEAKER_WORDS: Set[str] = {
    "fed", "ecb", "boj", "boe", "boc", "rba", "snb", "pboc", "imf", "opec", "sec", "cftc",
    "sources", "officials", "traders", "analysts", "investors", "economists", "strategists",
    "bank", "banks", "report", "data", "poll", "survey", "study", "court", "china", "japan",
    "india", "canada", "britain", "europe", "russia", "iran", "market", "markets", "stocks",
    "index", "minister", "president", "governor", "chair", "lawmakers", "senate", "house",
    "congress", "minutes", "deliberations", "filing", "goldman", "jpmorgan", "blackrock",
    "ubs", "citi", "morgan", "bofa", "barclays", "hsbc", "treasury", "white", "company",
    "firms", "ceo", "cfo", "spokesman", "spokesperson", "who", "what", "he", "she", "they",
    "wall", "street", "bloomberg", "reuters", "ft", "wsj", "moody", "fitch", "economist",
    "watch", "crypto", "bitcoin", "ether", "dollar", "oil", "gold", "bond", "yield",
}

_CURRENCY_SCALE_RE = re.compile(
    r"(¥|￥|\$|€|£|US\$)\s*(\d+(?:\.\d+)?)\s*(trillion|billion|million)\b",
    re.I,
)
_RATE_PCT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*%", re.I)


def _extract_sovereign_cb_set(text: str) -> Set[str]:
    return {cid for cid, pat in _SOVEREIGN_CB_PATTERNS if pat.search(text or "")}


def _detect_country_cb_mismatch(title: str, target_text: str) -> Tuple[bool, str]:
    t_anchors = _extract_sovereign_cb_set(title)
    if not t_anchors:
        return False, ""
    b_anchors = _extract_sovereign_cb_set(target_text[:700])
    if b_anchors and not (t_anchors & b_anchors):
        return True, f"country_cb_mismatch:{sorted(t_anchors)[0]}_vs_{sorted(b_anchors)[0]}"
    return False, ""


def _detect_headline_number_mismatch(title: str, target_text: str) -> Tuple[bool, str]:
    # 1. Currency + scale mismatch (e.g. ¥34.7 trillion vs ¥36.6 trillion)
    t_vals = _CURRENCY_SCALE_RE.findall(title or "")
    if t_vals:
        b_vals = _CURRENCY_SCALE_RE.findall(target_text or "")
        for cur, num_s, scale in t_vals:
            cur_norm = "¥" if cur in ("¥", "￥") else ("$" if cur.upper() in ("$", "US$") else cur)
            scale_norm = scale.lower()
            try:
                t_num = float(num_s)
            except ValueError:
                continue
            same_bucket = [
                float(bn) for bc, bn, bs in b_vals
                if ("¥" if bc in ("¥", "￥") else ("$" if bc.upper() in ("$", "US$") else bc)) == cur_norm
                and bs.lower() == scale_norm
            ]
            if same_bucket and all(abs(bn - t_num) / max(t_num, 0.001) > 0.02 for bn in same_bucket):
                return True, f"number_mismatch:{cur_norm}{num_s}{scale_norm[0]}_vs_{cur_norm}{same_bucket[0]}{scale_norm[0]}"

    # 2. Central-bank headline policy rate % mismatch (e.g. 1.75% vs 12%)
    if re.search(r"\b(?:central\s+bank|interest\s+rate|policy\s+rate|key\s+rate|holds?\s+.*\brate)\b", title or "", re.I):
        t_rates = [float(x) for x in _RATE_PCT_RE.findall(title or "")]
        if t_rates:
            lead_head = (target_text or "")[:500]
            b_rates = [float(x) for x in _RATE_PCT_RE.findall(lead_head)]
            if b_rates and re.search(r"\b(?:policy\s+rate|interest\s+rate|key\s+rate|benchmark\s+rate|bank\s+rate|holds?|unchanged|at)\b", lead_head, re.I):
                for tr in t_rates:
                    if tr not in b_rates and all(abs(br - tr) > 0.25 for br in b_rates):
                        return True, f"rate_pct_mismatch:{tr}%_vs_{b_rates[0]}%"
    return False, ""


def _detect_speaker_mismatch(title: str, target_text: str) -> Tuple[bool, str]:
    t = str(title or "").strip()
    if not t:
        return False, ""
    candidates: List[str] = []
    for m in re.finditer(r",\s*([A-Z\u00c0-\u024f][A-Za-z\u00c0-\u024f'\-]{2,20})\s+(?:Says|Warns|Notes|Sees|Urges|Signals|Tells|Vows)\b", t):
        candidates.append(m.group(1))
    m2 = re.match(r"^(?:Watch\s+)?(?:de\s+|van\s+)?([A-Z\u00c0-\u024f][A-Za-z\u00c0-\u024f'\-]{2,20})\s+(?:Says|Warns|Notes|Sees|Urges|Signals|Tells)\b", t)
    if m2:
        candidates.append(m2.group(1))
    body_fold = _fold_ascii(target_text)
    for raw_name in candidates:
        low = _fold_ascii(raw_name)
        if len(low) < 4 or low in _NON_SPEAKER_WORDS:
            continue
        if not re.search(rf"\b{re.escape(low)}\b", body_fold):
            return True, f"speaker_mismatch:{low}"
    return False, ""


def detect_url_slug_action_conflict(url: str, title: str, summary: str = "") -> Tuple[bool, str]:
    """Detect direct action-polarity contradictions between URL slug and title (e.g. cut vs raise/hike)."""
    u = str(url or "").strip().lower()
    if not u:
        return False, ""
    path = urllib.parse.urlparse(u).path
    slug = path.rstrip("/").split("/")[-1]
    if not slug or len(slug) < 8:
        return False, ""
    slug_tokens = set(re.findall(r"[a-z]+", slug))
    text_blob = f"{title} {summary}".lower()
    slug_cut = bool({"cut", "cuts", "cutting"} & slug_tokens) and bool({"rate", "rates", "interest"} & slug_tokens)
    slug_hike = bool({"raise", "raises", "hike", "hikes", "hiking"} & slug_tokens) and bool({"rate", "rates", "interest"} & slug_tokens)
    text_hike = bool(re.search(r"\b(?:raise|raises|raising|hike|hikes|hiking)\s+(?:the\s+|its\s+|key\s+|policy\s+)?interest\s+rates?\b|\brate\s+hikes?\b", text_blob))
    text_cut = bool(re.search(r"\b(?:cut|cuts|cutting|lower|lowers|trim|trims)\s+(?:the\s+|its\s+|key\s+|policy\s+)?interest\s+rates?\b|\brate\s+cuts?\b", text_blob))
    if slug_cut and text_hike and not text_cut:
        return True, "url_slug_action_conflict:cut_vs_raise"
    if slug_hike and text_cut and not text_hike:
        return True, "url_slug_action_conflict:raise_vs_cut"
    return False, ""


def reconcile_sentiment_label_and_score(sentiment: Any, score: Any) -> Tuple[str, float, List[str]]:
    """Enforce strict mathematical sign consistency between sentiment enum and sentiment_score."""
    label = str(sentiment or "neutral").strip().lower()
    if label not in {"bullish", "bearish", "neutral", "mixed"}:
        label = "neutral"
    try:
        val = max(-1.0, min(1.0, round(float(score or 0.0), 2)))
    except Exception:
        val = 0.0
    flags: List[str] = []
    if label == "bearish" and val > 0.05:
        return "mixed", 0.0, ["sentiment_sign_conflict"]
    if label == "bullish" and val < -0.05:
        return "mixed", 0.0, ["sentiment_sign_conflict"]
    if label == "neutral":
        if abs(val) >= 0.25:
            return ("bullish" if val > 0 else "bearish"), val, ["sentiment_label_aligned"]
        if abs(val) > 0.15:
            return "neutral", round(max(-0.15, min(0.15, val)), 2), ["sentiment_score_clamped_neutral"]
    if label == "bullish" and val <= 0.0:
        return "neutral", 0.0, ["sentiment_zero_aligned"]
    if label == "bearish" and val >= 0.0:
        return "neutral", 0.0, ["sentiment_zero_aligned"]
    if label == "mixed":
        val = round(max(-0.35, min(0.35, val)), 2)
    return label, val, flags


_EN_DOVISH_CUT_RE = re.compile(
    r"\b(?:rate[- ]cuts?|cuts?\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"cutting\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"monetary\s+easing|policy\s+easing|easing\s+cycle|dovish|"
    r"lower\s+(?:its\s+|the\s+|interest\s+|policy\s+)?rates?|trim\s+(?:its\s+|the\s+)?rates?|"
    r"pivot\s+to\s+cuts?|cut\s+borrowing\s+costs?)\b",
    re.I,
)
_EN_HAWKISH_HIKE_RE = re.compile(
    r"\b(?:rate[- ]hikes?|hikes?\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"hiking\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"raise\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"raises?\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"raising\s+(?:its\s+|the\s+|key\s+|policy\s+|interest\s+)?rates?|"
    r"tighten(?:ing)?\s+(?:monetary\s+)?policy|monetary\s+tightening|hawkish|"
    r"higher\s+(?:interest\s+|policy\s+)?rates?|hike\s+expectations?)\b",
    re.I,
)


def sanitize_title_zh_rate_hallucination(
    title_zh: str,
    title_en: str,
    summary_en: str = "",
    paragraphs: Optional[Iterable[Any]] = None,
) -> Tuple[str, List[str]]:
    """Prevent hallucinated '降息' / '加息' in Chinese titles lacking English source evidence."""
    zh = str(title_zh or "").strip()
    if not zh:
        return zh, []
    p_head = " ".join(str(p or "") for p in list(paragraphs or [])[:4])
    en_blob = f"{title_en} {summary_en} {p_head}"
    flags: List[str] = []
    if "降息" in zh and not _EN_DOVISH_CUT_RE.search(en_blob):
        zh = zh.replace("降息预期", "利率预期").replace("降息路径", "利率路径").replace("降息", "利率")
        flags.append("title_zh_cut_hallucination_fixed")
    if "加息" in zh and not _EN_HAWKISH_HIKE_RE.search(en_blob):
        zh = zh.replace("加息预期", "利率预期").replace("加息路径", "利率路径").replace("加息", "利率")
        flags.append("title_zh_hike_hallucination_fixed")
    return zh, flags


def _distinctive_tokens(text: str) -> Set[str]:
    from crawlers.content_filters import extract_semantic_tokens
    return {t for t in extract_semantic_tokens(text) if t not in _GENERIC_CLUSTER_TOKENS and len(t) >= 3}


def verify_title_body_alignment(
    title: str,
    paragraphs: Iterable[Any],
    pub_iso: str = "",
) -> Tuple[bool, str]:
    """Self-check assertion: verify headline and body (first 3 paras) belong to the same event, entities, numbers & timeframe."""
    from crawlers.content_filters import extract_semantic_tokens, semantic_overlap_ratio

    t = str(title or "").strip()
    p_list = [str(p or "").strip() for p in (paragraphs or []) if str(p or "").strip()]
    if not t or not p_list:
        return False, "empty_title_or_body"
    # Also reject scraped AI-widget text inside verify_title_body_alignment
    if re.search(r"\bthis\s+score\s+is\s+generated\s+through\s+ai-driven\s+analysis\b", p_list[0], re.I):
        return False, "ai_widget_boilerplate"
    if re.search(r"^\s*the\s+morning\s+bull\s*[-–—]\s*[a-z\s]{0,20}market\s+morning\s+update\b", p_list[0], re.I):
        return False, "syndicated_newsletter_mismatch"
    for idx_p, p_txt in enumerate(p_list[:3]):
        stale, stale_reason = _has_stale_month_reference(p_txt, pub_iso, check_bare_month=(idx_p == 0))
        if stale:
            return False, stale_reason
    lead_block = " ".join(p_list[:3])
    full_lead = " ".join(p_list[:5])

    cb_bad, cb_reason = _detect_country_cb_mismatch(t, lead_block)
    if cb_bad:
        return False, cb_reason
    num_bad, num_reason = _detect_headline_number_mismatch(t, full_lead)
    if num_bad:
        return False, num_reason
    spk_bad, spk_reason = _detect_speaker_mismatch(t, full_lead)
    if spk_bad:
        return False, spk_reason

    ref_toks = extract_semantic_tokens(t)
    if len(ref_toks) >= 3:
        ov, shared = semantic_overlap_ratio(ref_toks, lead_block)
        if shared == 0:
            return False, "zero_title_body_overlap"
        if len(ref_toks) >= 5 and shared < 2:
            return False, f"low_title_body_overlap:{shared}/{len(ref_toks)}"
        dist_ref = _distinctive_tokens(t)
        if len(dist_ref) >= 3:
            dist_body = _distinctive_tokens(lead_block)
            dist_shared = len(dist_ref & dist_body)
            if dist_shared == 0:
                return False, "zero_distinctive_overlap"
            if (dist_shared / float(len(dist_ref))) < 0.20:
                return False, f"low_distinctive_overlap:{dist_shared}/{len(dist_ref)}"
    return True, ""


def verify_title_summary_alignment(
    title: str,
    summary: str,
    pub_iso: str = "",
    url: str = "",
) -> Tuple[bool, str]:
    """Lightweight assertion: overlap, stale date, CB/country, key number, speaker, or URL slug conflict -> fail closed."""
    from crawlers.content_filters import extract_semantic_tokens, semantic_overlap_ratio

    t = str(title or "").strip()
    s = str(summary or "").strip()
    if url:
        slug_bad, slug_reason = detect_url_slug_action_conflict(url, t, s)
        if slug_bad:
            return False, slug_reason
    if not t or not s:
        return True, ""
    if pub_iso:
        stale_s, stale_sr = _has_stale_month_reference(s, pub_iso, check_bare_month=False)
        if stale_s:
            return False, f"summary_{stale_sr}"
    cb_bad, cb_reason = _detect_country_cb_mismatch(t, s)
    if cb_bad:
        return False, f"summary_{cb_reason}"
    num_bad, num_reason = _detect_headline_number_mismatch(t, s)
    if num_bad:
        return False, f"summary_{num_reason}"
    spk_bad, spk_reason = _detect_speaker_mismatch(t, s)
    if spk_bad:
        return False, f"summary_{spk_reason}"
    ref_toks = extract_semantic_tokens(t)
    if len(ref_toks) < 3:
        return True, ""
    ov, shared = semantic_overlap_ratio(ref_toks, s)
    if shared == 0:
        return False, "zero_title_summary_overlap"
    dist_ref = _distinctive_tokens(t)
    if len(dist_ref) >= 3:
        dist_sum = _distinctive_tokens(s)
        if len(dist_ref & dist_sum) == 0 and ov < 0.30:
            return False, "zero_distinctive_summary_overlap"
    return True, ""


def compute_asset_sentiment(
    title: str,
    summary: str,
    paragraphs: Optional[Iterable[Any]],
    sentiment: str,
    sentiment_score: float,
    related_assets: Iterable[str],
    ai_asset_sentiment: Optional[Dict[str, Any]] = None,
    blocked: bool = False,
) -> Dict[str, float]:
    """Compute per-asset PRICE directional sentiment map for canonical OKX trading factors."""
    out: Dict[str, float] = {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}
    if blocked:
        return out

    has_ai_signal = False
    if isinstance(ai_asset_sentiment, dict):
        for k in CANONICAL_ASSET_SENTIMENT_KEYS:
            if k in ai_asset_sentiment:
                try:
                    v = max(-1.0, min(1.0, round(float(ai_asset_sentiment[k]), 2)))
                    out[k] = v
                    if abs(v) >= 0.05:
                        has_ai_signal = True
                except Exception:
                    pass
    if has_ai_signal:
        return out

    p_head = " ".join(str(p or "") for p in list(paragraphs or [])[:3])
    blob = f"{title} {summary} {p_head}".lower()
    rel = {str(a).upper().strip() for a in (related_assets or [])}
    base = max(-1.0, min(1.0, float(sentiment_score or 0.0)))

    # 1. Oil supply shock (blockade / sanctions / outage => bullish OIL, mild risk-off SPX)
    if re.search(r"\b(?:oil|crude|brent|wti|opec)\b", blob) and re.search(
        r"\b(?:blockade|crushed\s+.*exports?|embargo|sanctions?|supply\s+shock|output\s+cut|production\s+cut|refiner(?:y|ies)\s+attack|hormuz)\b",
        blob,
    ):
        out["OIL"] = 0.65
        out["GOLD"] = 0.30
        out["DXY"] = 0.15
        out["SPX"] = -0.25
        out["US10Y"] = -0.15
        return out

    # 2. Buy-bonds / 5% yield attraction => bullish US10Y bond price, NOT automatically bullish SPX/BTC
    if re.search(r"\b(?:buy\s+bonds?|bonds?\s+again|portfolio\s+protection|bond[- ]buying|safe\s+haven\s+in\s+bonds?)\b", title.lower()):
        out["US10Y"] = 0.45
        out["SPX"] = -0.10
        out["GOLD"] = 0.15
        return out

    # 3. Hawkish Fed / sticky inflation / rate-hike expectations
    if re.search(r"\b(?:fed|fomc|u\.?s\.?\s*inflation|core\s+pce|pce\s+inflation|favored\s+inflation|preferred\s+inflation|inflation\s+problem|key\s+inflation\s+measure)\b", blob) and re.search(
        r"\b(?:rate\s+hike|hike\s+expectations?|hawkish|sticky\s+.*inflation|hot\s+.*inflation|elevated|three-year\s+high|3-year\s+high|keeps\s+fed\s+on\s+track)\b",
        blob,
    ):
        out["DXY"] = 0.45
        out["US10Y"] = -0.45
        out["SPX"] = -0.35
        out["BTC"] = -0.35
        out["ETH"] = -0.35
        out["GOLD"] = -0.20
        return out

    # 4. US-China trade truce extension / easing tensions (title-anchored so rare-earth fears mentioning a fragile truce stay bearish!)
    t_low_as = title.lower()
    if re.search(r"\btrade\s+truce\b", t_low_as) and re.search(r"\b(?:agree|extend|extension|six-month|6-month)\b", t_low_as) and not re.search(r"\b(?:fear|restrict|ban|threat|tested|fragile|collapse|end)\b", t_low_as):
        out["SPX"] = 0.45
        out["BTC"] = 0.35
        out["ETH"] = 0.35
        out["GOLD"] = -0.15
        out["DXY"] = -0.10
        return out

    # 5. Dovish / rate cut
    if re.search(r"\b(?:rate\s+cut|cuts?\s+.*rate|dovish|easing\s+cycle|stimulus)\b", title.lower()):
        out["US10Y"] = 0.40
        out["DXY"] = -0.40
        out["SPX"] = 0.45
        out["BTC"] = 0.45
        out["ETH"] = 0.45
        out["GOLD"] = 0.35
        return out

    # 6. General fallback mapped strictly onto mentioned assets
    if abs(base) >= 0.05:
        for k in CANONICAL_ASSET_SENTIMENT_KEYS:
            if k in rel:
                out[k] = round(base, 2)
    return out


_ISSUER_ENTITY_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Goldman Sachs Asset Management", re.compile(r"\bgoldman\s+sachs\s+asset\s+management|\bgsam\b", re.I)),
    ("Goldman Sachs", re.compile(r"\bgoldman\s+sachs|\bgoldman\s+traders\b", re.I)),
    ("JPMorgan", re.compile(r"\bjpmorgan|jp\s+morgan\b", re.I)),
    ("Morgan Stanley", re.compile(r"\bmorgan\s+stanley\b", re.I)),
    ("Bank of America", re.compile(r"\bbank\s+of\s+america|\bbofa\b", re.I)),
    ("Citigroup", re.compile(r"\bcitigroup|\bcitibank\b", re.I)),
    ("BlackRock", re.compile(r"\bblackrock\b", re.I)),
    ("DTCC / CME Group", re.compile(r"\bdtcc\b.*\bcme\b|\bcme\b.*\bdtcc\b", re.I)),
    ("Ethereum Foundation", re.compile(r"\bethereum\s+foundation\b", re.I)),
    ("World Liberty Financial", re.compile(r"\bworld\s+liberty\s+financial\b", re.I)),
    ("State Bank of Pakistan", re.compile(r"\bstate\s+bank\s+of\s+pakistan|\bsbp\b", re.I)),
    ("Central Bank of Seychelles", re.compile(r"\bseychelles\s+central\s+bank\b", re.I)),
    ("Bank of Canada", re.compile(r"\bbank\s+of\s+canada|\bboc\b", re.I)),
    ("Bank of England", re.compile(r"\bbank\s+of\s+england|\bboe\b", re.I)),
    ("Bank of Japan", re.compile(r"\bbank\s+of\s+japan|\bboj\b", re.I)),
    ("European Central Bank", re.compile(r"\beuropean\s+central\s+bank|\becb\b", re.I)),
    ("People's Bank of China", re.compile(r"\bpeople['’]s\s+bank\s+of\s+china|\bpboc\b", re.I)),
    ("Federal Reserve", re.compile(r"\bfederal\s+reserve|\bfomc\b|\bbostic\b|\bpowell\b", re.I)),
    ("U.S. Treasury", re.compile(r"\bu\.?s\.?\s+treasury|treasury\s+secretary|scott\s+bessent\b", re.I)),
    ("Japan Finance Ministry", re.compile(r"\bjapan['’]s?\s+finance\s+ministry|finance\s+ministry\b", re.I)),
    ("China Commerce Ministry", re.compile(r"\bchina['’]s?\s+commerce\s+ministry|ministry\s+of\s+commerce\b", re.I)),
    ("U.S. Congress", re.compile(r"\bu\.?s\.?\s+(?:senate|house|congress)\b", re.I)),
    ("SEC", re.compile(r"\bsecurities\s+and\s+exchange\s+commission|\bsec\b", re.I)),
    ("OPEC", re.compile(r"\bopec\+?\b", re.I)),
)


def extract_issuer_entity(item: Dict[str, Any], ai_issuer: str = "") -> str:
    if ai_issuer and ai_issuer.strip():
        return ai_issuer.strip()[:80]
    title = str(item.get("title_en") or item.get("title") or "")
    summary = str(item.get("summary_en") or "")
    paras = item.get("paragraphs") or []
    blob = f"{title} {summary} {' '.join(str(p or '') for p in paras[:3])}"
    for name, pat in _ISSUER_ENTITY_PATTERNS:
        if pat.search(blob):
            return name
    return str(item.get("source") or "Wire").strip()


def infer_evidence_tier(item: Dict[str, Any], ai_tier: str = "") -> str:
    """Classify article into 6 deterministic evidence tiers, checking body for analyst calls."""
    if item.get("summary_mismatch_blocked"):
        return "NOISE"
    title = str(item.get("title_en") or item.get("title") or "").strip()
    summary = str(item.get("summary_en") or "").strip()
    url_str = str(item.get("url") or "").strip()
    paras = [str(p or "") for p in (item.get("paragraphs") or [])[:4]]
    lead_blob = f"{title} {summary} {' '.join(paras[:3])}"

    if item.get("is_price_stub") or PRICE_STUB_TITLE_RE.search(title) or PRICE_STUB_URL_RE.search(url_str):
        return "PRICE_RECAP"
    if (
        OPINION_TITLE_RE.search(title)
        or OPINION_URL_RE.search(url_str)
        or OPINION_BODY_RE.search(lead_blob)
        or _NON_ACTIONABLE_TITLE_RE.search(title)
        or bool(re.match(r"^\s*watch\b", title, re.I))
        or bool(re.search(r"/news/videos?/", url_str, re.I))
    ):
        return "NOISE"
    if re.search(
        r"\b(?:goldman\s+sachs\s+asset\s+management|\bgsam\b|goldman\s+traders\s+see|"
        r"morgan\s+stanley\s+(?:expects?|says?|sees?)|jpmorgan\s+(?:expects?|says?|sees?)|"
        r"citigroup\s+(?:expects?|says?|sees?)|bank\s+of\s+america\s+(?:expects?|says?|sees?)|"
        r"central\s+scenario|strategists?\s+(?:say|expect|see)|analysts?\s+(?:say|expect|warn|see)|"
        r"economists?\s+(?:expect|say|forecast))\b",
        lead_blob,
        re.I,
    ) and not re.search(r"\b(?:deliberations?\s+show|minutes\s+show|official\s+data|third\s+estimate|grew\s+at)\b", title, re.I):
        return "ANALYST_CALL"
    if ai_tier and ai_tier.upper() in EVIDENCE_TIERS:
        return ai_tier.upper()
    if re.search(
        r"\b(?:stocks?\s+market\s+winners\s+and\s+losers|clings\s+to\s+santa\s+rally|"
        r"holds?\s+gain|holds?\s+ground|just\s+shy\s+of|mixed\s+ahead\s+of|steady\s+as\s+traders\s+await)\b",
        title,
        re.I,
    ):
        return "PRICE_RECAP"
    if re.search(
        r"\b(?:deliberations?\s+show|minutes\s+show|governing\s+council|policy\s+guidance|"
        r"bostic\s+says|simkus\s+says|moulin|powell\s+says|lagarde\s+says|ueda\s+says|"
        r"speech|remarks|we\s+have\s+an\s+inflation\s+problem)\b",
        lead_blob,
        re.I,
    ):
        return "POLICY_GUIDANCE"
    if re.search(
        r"\b(?:said\s+to|people\s+familiar|sources?\s+say|considering|in\s+talks|"
        r"fears?\s+renewed|could\s+ban|braces?\s+for|poised\s+for|risks?\s+a|"
        r"tests?\s+whether|pending\s+regulatory|may\s+need\s+to|expected\s+to)\b",
        title,
        re.I,
    ):
        return "DEVELOPING_REPORT"
    return "HARD_FACT"


_WEEKDAY_MAP: Dict[str, int] = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def extract_event_time_utc(title: str, paragraphs: Optional[Iterable[Any]], pub_iso: str) -> str:
    """Extract the underlying event UTC date (distinct from article published_at) when explicitly stated."""
    pub_dt = _extract_iso_date(pub_iso)
    if not pub_dt:
        return ""
    head = f"{title} {' '.join(str(p or '') for p in list(paragraphs or [])[:3])}"[:700]
    m = re.search(
        rf"\b(?:on\s+|at\s+its\s+)({_MONTH_NAME_ALT})\.?\s+(\d{{1,2}})(?:\s*,\s*(20\d{{2}}))?\b",
        head,
        re.I,
    )
    if m:
        ctx_before = head[max(0, m.start() - 28):m.start()].lower()
        ctx_after = head[m.end():m.end() + 14].lower()
        if not re.search(r"\b(?:expir(?:ation|es|ing)|due|scheduled|until|through|effective)\b", ctx_before) and "next year" not in ctx_after:
            m_num = _MONTH_NUM_MAP.get(m.group(1).lower())
            d_num = int(m.group(2))
            yr = int(m.group(3)) if m.group(3) else pub_dt.year
            if m_num and 1 <= d_num <= 31:
                try:
                    cand = datetime(yr, m_num, d_num, tzinfo=timezone.utc)
                    if not m.group(3) and (cand - pub_dt).days > 180:
                        cand = cand.replace(year=yr - 1)
                    return cand.isoformat()
                except ValueError:
                    pass
    m_ord = re.search(r"\bon\s+the\s+(\d{1,2})(?:st|nd|rd|th)\b", head, re.I)
    if m_ord:
        d_num = int(m_ord.group(1))
        if 1 <= d_num <= 31:
            try:
                cand = datetime(pub_dt.year, pub_dt.month, d_num, tzinfo=timezone.utc)
                if (cand - pub_dt).days > 3:
                    pm = 12 if pub_dt.month == 1 else pub_dt.month - 1
                    py = pub_dt.year - 1 if pub_dt.month == 1 else pub_dt.year
                    cand = datetime(py, pm, d_num, tzinfo=timezone.utc)
                return cand.isoformat()
            except ValueError:
                pass
    m_wd = re.search(r"\bon\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b", head, re.I)
    if m_wd:
        target_wd = _WEEKDAY_MAP[m_wd.group(1).lower()]
        delta_days = (pub_dt.weekday() - target_wd) % 7
        cand = (pub_dt - timedelta(days=delta_days)).replace(hour=0, minute=0, second=0, microsecond=0)
        return cand.isoformat()
    m_mon = re.search(r"\b(?:remained\s+elevated|rose|fell|stood|grew|sales|inflation|data|minutes)\b.{0,35}\bin\s+(January|February|March|April|May|June|July|August|September|October|November|December)\b", head, re.I)
    if m_mon:
        m_num = _MONTH_NUM_MAP.get(m_mon.group(1).lower())
        if m_num:
            yr = pub_dt.year if m_num <= pub_dt.month else pub_dt.year - 1
            return datetime(yr, m_num, 1, tzinfo=timezone.utc).isoformat()
    return ""


def detect_market_actionable(item: Dict[str, Any]) -> bool:
    """Flag photo roundups, prediction retrospectives, price stubs, opinions & mismatched stubs as non-actionable."""
    if item.get("summary_mismatch_blocked"):
        return False
    if item.get("is_price_stub"):
        return False
    title = str(item.get("title_en") or item.get("title") or "").strip()
    url_str = str(item.get("url") or "").strip()
    if PRICE_STUB_TITLE_RE.search(title) or PRICE_STUB_URL_RE.search(url_str):
        return False
    if OPINION_TITLE_RE.search(title) or OPINION_URL_RE.search(url_str):
        return False
    if _NON_ACTIONABLE_TITLE_RE.search(title):
        return False
    sig = item.get("trading_signals") if isinstance(item.get("trading_signals"), dict) else {}
    impact = str(sig.get("impact_level") or item.get("impact_level") or "low").lower()
    sent_score = abs(float((sig.get("sentiment_score") if sig else item.get("sentiment_score")) or 0.0))
    crypto_rel = float((sig.get("crypto_relevance") if sig else item.get("crypto_relevance")) or 0.0)
    sector = str(item.get("sector") or "").lower()
    if impact == "low" and sent_score < 0.15 and crypto_rel < 0.25 and sector not in {"macro", "crypto", "rates_fx", "commodities"}:
        return False
    return True


def _short_source_name(src: str) -> str:
    return TIER1_SHORT_NAMES.get(src, src)


def _cluster_tokens(text: str) -> Set[str]:
    return {_CLUSTER_SYNONYM_MAP.get(t, t) for t in _distinctive_tokens(text)}


def _make_cluster_slug(tokens: Set[str], date_str: str = "") -> str:
    """Build stable topic-level event_cluster_id without date suffix for cross-day corroboration."""
    ordered = sorted((t for t in tokens if len(t) >= 3), key=lambda x: (-len(x), x))[:5]
    if not ordered:
        ordered = ["finance", "event"]
    return "_".join(ordered)


_FOREIGN_INFLATION_EXCLUDE_RE = re.compile(
    r"\b(?:singapore|south\s+africa|south\s+african|rand|uk|britain|british|boe|eurozone|ecb|"
    r"japan|boj|india|rbi|china|pboc|canada|boc|australia|rba|turkey|brazil|mexico|russia|korea|thailand|indonesia|seychelles|pakistan)\b",
    re.I,
)


def _canonical_event_anchor(title: str, summary: str, pub_dt: Optional[datetime]) -> str:
    """Map multi-outlet phrasing variants of the same major macro/geopolitical release to one canonical cluster key."""
    t_low = str(title or "").lower()
    s_low = str(summary or "").lower()
    blob = f"{t_low} {s_low}"
    if PRICE_STUB_TITLE_RE.search(t_low) or OPINION_TITLE_RE.search(t_low):
        return ""
    ym = f"{pub_dt.year}{(pub_dt.month - 1 if pub_dt.month > 1 else 12):02d}" if pub_dt else ""
    if pub_dt and pub_dt.month == 1:
        ym = f"{pub_dt.year - 1}12"

    # 1. US PCE inflation release (headline-anchored so home-sales / industrial-metals stories mentioning PCE in passing stay separate!)
    if not _FOREIGN_INFLATION_EXCLUDE_RE.search(t_low):
        if (
            re.search(r"\b(?:core\s+pce|pce\s+inflation|pce\s+price\s+index|personal\s+consumption\s+expenditures)\b", t_low)
            or re.search(r"\b(?:fed'?s?\s+)?(?:favored|preferred)\s+inflation\s+(?:gauge|measure)\b", t_low)
            or re.search(r"\bkey\s+inflation\s+measure\s+hits\s+(?:3|three)-?year\s+high\b", t_low)
            or re.search(r"\b(?:sticky|hot)\s+u\.?s\.?\s+inflation\b", t_low)
            or (re.search(r"\binflation\s+data\b", t_low) and re.search(r"\b(?:fed|u\.?s\.?|pce)\b", blob))
            or (re.search(r"\btraders\s+eye\s+inflation\b", t_low) and re.search(r"\b(?:u\.?s\.?|dollar|fed|pce)\b", blob))
            or (re.search(r"\bawait\s+u\.?s\.?\s+inflation\s+data\b", t_low))
        ):
            if not re.search(r"\b(?:cpi|ppi)\b", t_low):
                return f"us_pce_inflation_{ym}" if ym else "us_pce_inflation"

    # 2. US-China trade truce extension
    if re.search(r"\b(?:us|u\.s\.|china).{0,45}\btrade\s+truce\b", t_low) and re.search(r"\b(?:agree|extend|extension|six-month|6-month)\b", t_low):
        return "us_china_trade_truce"

    # 3. US GDP release
    if re.search(r"\b(?:third-quarter|q[1-4])\s+u\.?s\.?\s+gdp\b", t_low):
        return f"us_gdp_release_{pub_dt.year if pub_dt else 'latest'}"

    # 4. US New Home Sales
    if re.search(r"\bu\.?s\.?\s+new[- ]home\s+sales\b", t_low):
        return f"us_new_home_sales_{ym}" if ym else "us_new_home_sales"

    # 5. Iran oil export blockade
    if re.search(r"\biran\b", t_low) and re.search(r"\bblockade\b", t_low) and re.search(r"\boil\b", t_low):
        return "iran_oil_blockade"

    return ""


def _is_country_event_conflict(title_a: str, title_b: str) -> bool:
    """Prevent merging enforcement actions against one country (e.g. China fines Japan) with US policy fears."""
    ta, tb = title_a.lower(), title_b.lower()
    a_japan_fine = bool(re.search(r"\bjapan(?:ese)?\b", ta) and re.search(r"\bfines?|violations?\b", ta))
    b_japan_fine = bool(re.search(r"\bjapan(?:ese)?\b", tb) and re.search(r"\bfines?|violations?\b", tb))
    if a_japan_fine != b_japan_fine:
        return True
    return False


_M2V_LOCK = threading.Lock()
_M2V_MODEL: Any = None
_M2V_TRIED: bool = False


def _get_model2vec_encoder() -> Any:
    """Lazy-load compact CPU static embedding model (`minishlab/potion-base-8M`) for universal event clustering."""
    global _M2V_MODEL, _M2V_TRIED
    if os.environ.get("DISABLE_MODEL2VEC", "").strip() in ("1", "true", "yes"):
        return None
    if _M2V_TRIED:
        return _M2V_MODEL
    with _M2V_LOCK:
        if _M2V_TRIED:
            return _M2V_MODEL
        _M2V_TRIED = True
        try:
            from model2vec import StaticModel  # type: ignore

            _M2V_MODEL = StaticModel.from_pretrained("minishlab/potion-base-8M")
        except Exception:
            _M2V_MODEL = None
    return _M2V_MODEL


def _encode_titles_normalized(titles: List[str]) -> Optional[Any]:
    """Encode headlines into L2-normalized float vectors on CPU (returns None if model2vec unavailable)."""
    enc = _get_model2vec_encoder()
    if enc is None or not titles:
        return None
    try:
        import numpy as np  # type: ignore

        vecs = enc.encode(titles)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs / np.clip(norms, 1e-8, None)
    except Exception:
        return None


def assign_event_clusters(items: List[Dict[str, Any]], window_hours: float = 96.0) -> List[Dict[str, Any]]:
    """
    Group semantically overlapping stories across outlets into canonical event clusters.
    - Tier 1: Canonical macro/geopolitical event anchor (e.g. `us_pce_inflation_202611`).
    - Tier 2: Pure-CPU `model2vec` cosine similarity (>= 0.52) with country/polarity/foreign-inflation guards,
      falling back seamlessly to token-overlap Jaccard when `model2vec` is unavailable or disabled.
    - Isolates opinion essays, annual outlooks & daily price stubs into singleton clusters (`is_stage_update=False`).
    """
    if not items:
        return items

    clusters: List[Dict[str, Any]] = []
    anchor_clusters: Dict[str, Dict[str, Any]] = {}
    indexed = list(enumerate(items))
    indexed.sort(key=lambda pair: str(pair[1].get("raw_published_at") or pair[1].get("published_at") or ""))

    # Pre-encode all headlines in a single fast CPU batch (~100ms for 160 titles)
    title_list = [str(it.get("title_en") or it.get("title") or "") for _, it in indexed]
    title_embs = _encode_titles_normalized(title_list)

    for pos_idx, (orig_idx, it) in enumerate(indexed):
        title = title_list[pos_idx]
        summary = str(it.get("summary_en") or "")
        pub_raw = str(it.get("raw_published_at") or it.get("published_at") or "")
        pub_dt = _extract_iso_date(pub_raw)
        url_str = str(it.get("url") or "")
        emb_vec = title_embs[pos_idx] if title_embs is not None else None
        is_singleton_only = bool(
            it.get("is_price_stub")
            or it.get("summary_mismatch_blocked")
            or PRICE_STUB_TITLE_RE.search(title)
            or PRICE_STUB_URL_RE.search(url_str)
            or OPINION_TITLE_RE.search(title)
            or OPINION_URL_RE.search(url_str)
        )
        if is_singleton_only:
            clusters.append({
                "anchor_key": f"singleton_{it.get('id') or orig_idx}",
                "tokens": _cluster_tokens(title),
                "anchor_dt": pub_dt,
                "anchor_date": pub_raw[:10],
                "lead_title": title,
                "anchor_emb": emb_vec,
                "members": [(orig_idx, it)],
                "singleton": True,
            })
            continue

        anchor_key = _canonical_event_anchor(title, summary, pub_dt)
        if anchor_key:
            cl = anchor_clusters.get(anchor_key)
            if cl is None:
                cl = {
                    "anchor_key": anchor_key,
                    "tokens": _cluster_tokens(title),
                    "anchor_dt": pub_dt,
                    "anchor_date": pub_raw[:10],
                    "lead_title": title,
                    "anchor_emb": emb_vec,
                    "members": [],
                    "singleton": False,
                }
                anchor_clusters[anchor_key] = cl
                clusters.append(cl)
            cl["members"].append((orig_idx, it))
            continue

        toks = _cluster_tokens(title)
        t_foreign = _extract_sovereign_cb_set(title) - {"us_fed"}
        best_cl: Optional[Dict[str, Any]] = None
        best_sim = 0.0
        for cl in clusters:
            if cl.get("singleton") or cl.get("anchor_key"):
                continue
            anchor_dt = cl["anchor_dt"]
            if pub_dt and anchor_dt and abs((pub_dt - anchor_dt).total_seconds()) > window_hours * 3600.0:
                continue
            if _is_country_event_conflict(cl.get("lead_title", ""), title):
                continue
            cl_foreign = cl.get("foreign_cbs") or set()
            if t_foreign and cl_foreign and not (t_foreign & cl_foreign):
                continue

            # Signal A: model2vec dense cosine similarity (pure CPU, catches paraphrased breaking stories!)
            sem_match = False
            sem_score = 0.0
            if emb_vec is not None and cl.get("anchor_emb") is not None:
                try:
                    cos_v = float(emb_vec @ cl["anchor_emb"])
                    if cos_v >= 0.56:
                        sem_match = True
                        sem_score = cos_v
                except Exception:
                    pass

            # Signal B: token-overlap fallback / precision corroborator
            tok_match = False
            tok_score = 0.0
            cl_toks = cl["tokens"]
            if len(toks) >= 2 and cl_toks:
                shared = len(toks & cl_toks)
                if shared >= 2:
                    union = len(toks | cl_toks)
                    min_len = min(len(toks), len(cl_toks))
                    jac = shared / float(union) if union else 0.0
                    ov_coef = shared / float(min_len) if min_len else 0.0
                    if (shared >= 3 and (jac >= 0.25 or ov_coef >= 0.55)) or (shared >= 2 and jac >= 0.50):
                        tok_match = True
                        tok_score = max(jac, ov_coef * 0.85)

            if sem_match or tok_match:
                score = max(sem_score, tok_score)
                if score > best_sim:
                    best_sim = score
                    best_cl = cl

        if best_cl is None:
            best_cl = {
                "anchor_key": "",
                "tokens": set(toks),
                "anchor_dt": pub_dt,
                "anchor_date": pub_raw[:10],
                "lead_title": title,
                "anchor_emb": emb_vec,
                "foreign_cbs": set(t_foreign),
                "members": [],
                "singleton": False,
            }
            clusters.append(best_cl)
        else:
            best_cl["tokens"] = best_cl["tokens"] | (toks & best_cl["tokens"])
        best_cl["members"].append((orig_idx, it))

    for cl in clusters:
        members = cl["members"]
        lead_pair = max(
            members,
            key=lambda p: (
                1 if detect_market_actionable(p[1]) else 0,
                float(p[1].get("quality_score") or 0.0),
                SOURCE_AUTHORITY.get(str(p[1].get("source") or ""), 70),
                len(p[1].get("paragraphs") or []),
                str(p[1].get("raw_published_at") or p[1].get("published_at") or ""),
            ),
        )
        lead_id = lead_pair[1].get("id")

        all_sources = {str(p[1].get("source") or "").strip() for p in members if str(p[1].get("source") or "").strip()}
        tier1_list = sorted(
            {s for s in all_sources if SOURCE_AUTHORITY.get(s, 0) >= 92},
            key=lambda s: -SOURCE_AUTHORITY.get(s, 0),
        )
        tier1_short = [_short_source_name(s) for s in tier1_list]
        cid = cl["anchor_key"] or _make_cluster_slug(cl["tokens"], cl["anchor_date"])

        seen_nums: Set[str] = set()
        seen_verbs: Set[str] = set()
        for idx_in_cl, (_, m_it) in enumerate(members):
            t_str = str(m_it.get("title_en") or m_it.get("title") or "")
            nums = {re.sub(r"\s+", "", n.lower()) for n in _CLUSTER_ENTITY_RE.findall(t_str)}
            verbs = {v.lower() for v in _STAGE_UPDATE_VERB_RE.findall(t_str)}
            is_stage = False
            if not cl.get("singleton") and idx_in_cl > 0:
                new_nums = nums - seen_nums
                new_verbs = verbs - seen_verbs
                if new_nums or new_verbs:
                    is_stage = True
            seen_nums |= nums
            seen_verbs |= verbs

            m_it["event_cluster_id"] = cid
            m_it["source_count"] = max(1, len(all_sources))
            m_it["tier1_sources"] = tier1_short
            m_it["is_cluster_lead"] = (m_it.get("id") == lead_id)
            m_it["is_stage_update"] = is_stage
            m_it["is_market_actionable"] = detect_market_actionable(m_it)

    return items


def _select_candidates_with_crypto_quota(
    candidates: List[Dict[str, Any]],
    total_limit: int,
) -> List[Dict[str, Any]]:
    """Reserve fresh crypto-native slots inside total_limit so macro bursts never starve BTC/ETH coverage."""
    if total_limit <= 0 or len(candidates) <= total_limit:
        return candidates
    crypto_quota = min(8, max(5, total_limit // 4))
    crypto_cands: List[Dict[str, Any]] = []
    for c in candidates:
        blob = f"{c.get('title', '')} {c.get('rss_summary', '')}"
        if c.get("source_hint") in CRYPTO_PRIORITY_SOURCES or _CRYPTO_CANDIDATE_RE.search(blob):
            crypto_cands.append(c)
    picked_crypto = crypto_cands[:crypto_quota]
    picked_ids = {id(c) for c in picked_crypto}
    remainder = [c for c in candidates if id(c) not in picked_ids][: max(0, total_limit - len(picked_crypto))]
    combined = picked_crypto + remainder
    combined.sort(key=lambda x: str(x.get("published_at") or ""), reverse=True)
    return combined


def build_okx_signal_record(it: Dict[str, Any]) -> Dict[str, Any]:
    """Build Schema v1.1 structured signal record for OKX auto-trading consumption (100% backward compatible)."""
    sig = dict(it.get("trading_signals") or {})
    ai = it.get("ai_analysis") or {}
    q_bd = it.get("quality_breakdown") if isinstance(it.get("quality_breakdown"), dict) else {}
    q_metrics = q_bd.get("metrics") if isinstance(q_bd.get("metrics"), dict) else {}
    title_en = str(it.get("title_en") or it.get("title") or "")
    summary_en = str(it.get("summary_en") or "")
    paras = it.get("paragraphs") or []
    item_url = str(it.get("url") or "")
    pub_iso = str(it.get("raw_published_at") or it.get("published_at") or "")
    blocked = bool(it.get("summary_mismatch_blocked", False))

    flags: List[str] = list(it.get("integrity_flags") or [])
    url_slug_conflict = bool(it.get("url_slug_conflict", False))
    if not url_slug_conflict and item_url:
        c_bad, c_reason = detect_url_slug_action_conflict(item_url, title_en, summary_en)
        if c_bad:
            url_slug_conflict = True
            blocked = True
            flags.append(c_reason)

    raw_sent = "neutral" if blocked else sig.get("sentiment", "neutral")
    raw_score = 0.0 if blocked else float(sig.get("sentiment_score") or 0.0)
    clean_sent, clean_score, s_flags = reconcile_sentiment_label_and_score(raw_sent, raw_score)
    flags.extend(s_flags)

    raw_title_zh = str(it.get("title_zh") or "")
    clean_title_zh, zh_flags = sanitize_title_zh_rate_hallucination(raw_title_zh, title_en, summary_en, paras)
    flags.extend(zh_flags)

    is_price_stub = bool(it.get("is_price_stub") if "is_price_stub" in it else q_metrics.get("is_price_stub", False))
    is_opinion_or_video = bool(
        it.get("is_opinion_or_video")
        if "is_opinion_or_video" in it
        else q_metrics.get("is_opinion_or_video", False)
    )
    asset_sent = compute_asset_sentiment(
        title=title_en,
        summary=summary_en,
        paragraphs=paras,
        sentiment=clean_sent,
        sentiment_score=clean_score,
        related_assets=sig.get("related_assets") or [],
        ai_asset_sentiment=it.get("asset_sentiment") if isinstance(it.get("asset_sentiment"), dict) else None,
        blocked=blocked,
    )
    evidence_tier = str(it.get("evidence_tier") or infer_evidence_tier({**it, "is_price_stub": is_price_stub, "summary_mismatch_blocked": blocked}))
    issuer_entity = str(it.get("issuer_entity") or extract_issuer_entity(it))
    event_time_utc = str(it.get("event_time_utc") if it.get("event_time_utc") is not None else extract_event_time_utc(title_en, paras, pub_iso))

    return {
        "id": it.get("id"),
        "published_at": pub_iso,
        "event_time_utc": event_time_utc,
        "source": it.get("source"),
        "issuer_entity": issuer_entity,
        "sector": it.get("sector"),
        "evidence_tier": evidence_tier,
        "quality_score": float(it.get("quality_score") or 0.0),
        "quality_grade": str(it.get("quality_grade") or ""),
        "ai_enriched": False if blocked else bool(it.get("ai_enriched", False)),
        "signal_source": "gemini" if (not blocked and bool(it.get("ai_enriched", False))) else "rule_fallback",
        "summary_mismatch_blocked": blocked,
        "url_slug_conflict": url_slug_conflict,
        "integrity_flags": sorted(set(f for f in flags if f)),
        "is_major_breaking": bool(it.get("is_major_breaking", False)),
        "is_watch_stub": bool(q_metrics.get("is_watch_stub", False)),
        "is_price_stub": is_price_stub,
        "is_opinion_or_video": is_opinion_or_video,
        "title_en": title_en,
        "title_zh": clean_title_zh,
        "summary_en": "" if blocked else summary_en,
        "summary_zh": "" if blocked else str(it.get("summary_zh") or ""),
        "market_impact_en": "" if blocked else ai.get("market_impact_en", ""),
        "market_impact_zh": "" if blocked else ai.get("market_impact_zh", ""),
        "url": item_url,
        "sentiment": clean_sent,
        "sentiment_score": clean_score,
        "asset_sentiment": asset_sent,
        "impact_level": "low" if blocked else sig.get("impact_level", "low"),
        "crypto_relevance": float(sig.get("crypto_relevance") or 0.0),
        "related_assets": sig.get("related_assets") or [],
        "macro_events": sig.get("macro_events") or [],
        "event_cluster_id": str(it.get("event_cluster_id") or ""),
        "source_count": int(it.get("source_count") or 1),
        "tier1_sources": list(it.get("tier1_sources") or []),
        "is_stage_update": bool(it.get("is_stage_update", False)),
        "is_cluster_lead": bool(it.get("is_cluster_lead", True)),
        "is_market_actionable": False if (blocked or is_price_stub) else bool(it.get("is_market_actionable", detect_market_actionable(it))),
    }


def build_web_item(it: Dict[str, Any]) -> Dict[str, Any]:
    """Build web payload item (bounded paragraphs for fast static page load)."""
    web = dict(it)
    web["paragraphs"] = (it.get("paragraphs") or [])[:12]
    web["paragraphs_zh"] = (it.get("paragraphs_zh") or [])[:12]
    for heavy_key in ("article_content", "article_content_en", "article_content_zh", "full_text", "rss_summary"):
        web.pop(heavy_key, None)
    return web


def run_finance_pipeline(
    max_per_source: int = 5,
    total_limit: int = 45,
    skip_gemini: bool = False,
    fast_cloud: bool = False,
    allowed_sources: Optional[Set[str]] = None,
    signals_only: bool = False,
    skip_archive_write: bool = False,
) -> Dict[str, Any]:
    """Execute end-to-end discovery, locked crawling, enrichment, and dual persistence for website & CI."""
    load_env_file()
    os.makedirs(DATA_FINANCE_DIR, exist_ok=True)
    os.makedirs(PUBLIC_FINANCE_DATA_DIR, exist_ok=True)

    ledger: Dict[str, Dict[str, Any]] = load_json_safe(FINANCE_LEDGER_PATH, {})
    if not isinstance(ledger, dict):
        ledger = {}

    existing_latest = load_json_safe(LATEST_FINANCE_PATH, {})
    prev_items = existing_latest.get("items", []) if isinstance(existing_latest, dict) else []

    etag_cache: Optional[Dict[str, Dict[str, str]]] = None
    if fast_cloud:
        loaded_etag = load_json_safe(CLOUD_RSS_ETAG_PATH, {})
        etag_cache = loaded_etag if isinstance(loaded_etag, dict) else {}

    known_idx = build_known_dedup_index(list(ledger.values()) + prev_items)
    mode_tag = "FAST-CLOUD" if fast_cloud else "FULL"
    print(f"[FinancePipeline:{mode_tag}] Discovering economic & financial articles (ETag={fast_cloud}, signals_only={signals_only})...")
    candidates = discover_finance_candidates(
        max_per_source=max_per_source,
        max_age_days=2 if fast_cloud else 7,
        allowed_sources=allowed_sources,
        known_index=known_idx,
        etag_cache=etag_cache,
        max_workers=6,
        fast_mode=fast_cloud,
    )
    if total_limit > 0:
        candidates = _select_candidates_with_crypto_quota(candidates, total_limit)

    reused_items: List[Dict[str, Any]] = []
    re_enrich_items: List[Dict[str, Any]] = []
    to_crawl: List[Dict[str, Any]] = []
    has_fin_key = get_finance_api_key() is not None
    prev_by_id = {str(p.get("id")): p for p in prev_items if isinstance(p, dict) and p.get("id")}
    for c in candidates:
        cid = make_finance_id(canonicalize_url(c["url"]))
        cached = ledger.get(cid) or prev_by_id.get(cid)
        if isinstance(cached, dict) and cached.get("is_substantive") and len(cached.get("paragraphs") or []) >= 3:
            # Never re-crawl URL when cached body exists; retry Gemini if previously fallback or missing ZH body (full mode)
            needs_enrich = (not cached.get("ai_enriched")) or (not signals_only and not cached.get("paragraphs_zh"))
            if not skip_gemini and has_fin_key and needs_enrich:
                re_enrich_items.append(cached)
            else:
                reused_items.append(cached)
        else:
            to_crawl.append(c)

    # Also auto-heal recent rule_fallback items sitting in latest_finance_news.json when Gemini is healthy
    if not skip_gemini and has_fin_key:
        queued_ids = {str(x.get("id")) for x in re_enrich_items}
        for p_it in prev_items[:40]:
            if (
                isinstance(p_it, dict)
                and p_it.get("id")
                and str(p_it["id"]) not in queued_ids
                and not p_it.get("ai_enriched")
                and len(p_it.get("paragraphs") or []) >= 3
            ):
                re_enrich_items.append(p_it)
                queued_ids.add(str(p_it["id"]))

    print(
        f"[FinancePipeline:{mode_tag}] Candidates: {len(candidates)} | Cached: {len(reused_items)} | "
        f"Re-enrich: {len(re_enrich_items)} | Crawling: {len(to_crawl)}",
        flush=True,
    )

    if etag_cache is not None:
        atomic_write_json(CLOUD_RSS_ETAG_PATH, etag_cache)

    crawled_items: List[Dict[str, Any]] = []
    if to_crawl:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(_crawl_single_candidate, c, True) for c in to_crawl]
            for fut in as_completed(futs):
                res = fut.result()
                if res:
                    crawled_items.append(res)
                    print(f"  [Crawled] {res['source']:20s} | {res['paras_count']:2d} paras | {res['title'][:55]}", flush=True)

    to_enrich = crawled_items + re_enrich_items
    enriched_new: List[Dict[str, Any]] = []
    if to_enrich:
        print(f"[FinancePipeline:{mode_tag}] Enriching {len(to_enrich)} articles (FINANCE_API_KEY={'SET' if has_fin_key else 'RULE_ONLY'})...", flush=True)
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(enrich_with_gemini_or_fallback, it, skip_gemini, signals_only) for it in to_enrich]
            for fut in as_completed(futs):
                try:
                    enriched = fut.result()
                    enriched_new.append(enriched)
                    existing_led = ledger.get(enriched["id"])
                    if not isinstance(existing_led, dict) or _record_richness_score(enriched) >= _record_richness_score(existing_led):
                        ledger[enriched["id"]] = enriched
                except Exception as exc:
                    print(f"  [Enrich WARN] {exc}", flush=True)

    existing_feed = load_json_safe(SIGNALS_FEED_PATH, {})
    schema_needs_upgrade = (not isinstance(existing_feed, dict)) or (str(existing_feed.get("schema_version") or "") != SCHEMA_VERSION)
    if fast_cloud and not enriched_new and not schema_needs_upgrade and os.path.exists(SIGNALS_FEED_PATH) and os.path.exists(LATEST_FINANCE_PATH):
        print(f"[FinancePipeline:{mode_tag}] 0 new/upgraded articles; skipped file rewrite & deploy.", flush=True)
        out_unchanged = dict(existing_latest)
        out_unchanged["new_count"] = 0
        return out_unchanged

    by_id: Dict[str, Dict[str, Any]] = {}
    for it in prev_items + reused_items + enriched_new:
        if not isinstance(it, dict) or not it.get("id"):
            continue
        if is_low_value_roundup_or_promo(
            title=str(it.get("title_en") or it.get("title") or ""),
            url=str(it.get("url") or ""),
        ):
            continue
        # Check alignment BEFORE scrub_poisoned_news_item strips raw `(Reuters)`/`(Bloomberg)` datelines!
        it_pub = str(it.get("raw_published_at") or it.get("published_at") or "")
        it_title = str(it.get("title_en") or it.get("title") or "")
        ok_align_pre, _ = verify_title_body_alignment(it_title, it.get("paragraphs") or [], pub_iso=it_pub)
        if not ok_align_pre:
            continue
        scrub_poisoned_news_item(it)
        if len(it.get("paragraphs") or []) < 3:
            continue
        ok_rel, _ = is_strictly_economic_finance_article(
            title=it_title,
            summary=str(it.get("rss_summary") or it.get("summary_en") or ""),
            url=str(it.get("url") or ""),
            paragraphs=it.get("paragraphs") or [],
        )
        if not ok_rel:
            continue
        ok_align, _ = verify_title_body_alignment(it_title, it.get("paragraphs") or [], pub_iso=it_pub)
        if not ok_align:
            continue
        ok_sum, sum_reason = verify_title_summary_alignment(
            it_title, str(it.get("summary_en") or ""), pub_iso=it_pub, url=str(it.get("url") or "")
        )
        if not ok_sum:
            it["summary_en"] = ""
            it["summary_zh"] = ""
            it["ai_enriched"] = False
            it["summary_mismatch_blocked"] = True
            if "url_slug_action_conflict" in sum_reason:
                it["url_slug_conflict"] = True
            cur_flags = list(it.get("integrity_flags") or [])
            if sum_reason and sum_reason not in cur_flags:
                cur_flags.append(sum_reason)
            it["integrity_flags"] = cur_flags
            if isinstance(it.get("trading_signals"), dict):
                it["trading_signals"]["sentiment"] = "neutral"
                it["trading_signals"]["sentiment_score"] = 0.0
                it["trading_signals"]["impact_level"] = "low"
        if isinstance(it.get("trading_signals"), dict):
            cs, csc, s_flags = reconcile_sentiment_label_and_score(
                it["trading_signals"].get("sentiment", "neutral"),
                float(it["trading_signals"].get("sentiment_score") or 0.0),
            )
            it["trading_signals"]["sentiment"] = cs
            it["trading_signals"]["sentiment_score"] = csc
            if s_flags:
                it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + s_flags))
        czh, zh_flags = sanitize_title_zh_rate_hallucination(
            str(it.get("title_zh") or ""), it_title, str(it.get("summary_en") or ""), it.get("paragraphs") or []
        )
        if zh_flags:
            it["title_zh"] = czh
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + zh_flags))
        q_meta = score_news_article(it)
        it["quality_score"] = q_meta["quality_score"]
        it["quality_grade"] = q_meta["quality_grade"]
        it["quality_breakdown"] = q_meta["quality_breakdown"]
        q_metrics = q_meta["quality_breakdown"].get("metrics") or {}
        it["is_price_stub"] = bool(q_metrics.get("is_price_stub", False))
        it["is_opinion_or_video"] = bool(q_metrics.get("is_opinion_or_video", False))
        ts_obj = it.get("trading_signals") if isinstance(it.get("trading_signals"), dict) else {}
        it["asset_sentiment"] = compute_asset_sentiment(
            title=it_title,
            summary=str(it.get("summary_en") or ""),
            paragraphs=it.get("paragraphs") or [],
            sentiment=str(ts_obj.get("sentiment") or "neutral"),
            sentiment_score=float(ts_obj.get("sentiment_score") or 0.0),
            related_assets=ts_obj.get("related_assets") or [],
            ai_asset_sentiment=it.get("asset_sentiment") if isinstance(it.get("asset_sentiment"), dict) else None,
            blocked=bool(it.get("summary_mismatch_blocked", False)),
        )
        it["evidence_tier"] = infer_evidence_tier(it)
        it["issuer_entity"] = extract_issuer_entity(it)
        it["event_time_utc"] = extract_event_time_utc(it_title, it.get("paragraphs") or [], it_pub)
        iid = str(it["id"])
        if iid not in by_id or _record_richness_score(it) >= _record_richness_score(by_id[iid]):
            by_id[iid] = it

    # Exact normalized-title deduplication: keep higher quality_score -> crypto_relevance -> impact -> body depth
    _imp_rank = {"high": 3, "medium": 2, "low": 1}
    by_norm_title: Dict[str, Dict[str, Any]] = {}
    deduped_items: List[Dict[str, Any]] = []
    for it in sorted(
        by_id.values(),
        key=lambda x: (
            float(x.get("quality_score") or 0.0),
            float((x.get("trading_signals") or {}).get("crypto_relevance") or 0.0),
            _imp_rank.get(str((x.get("trading_signals") or {}).get("impact_level") or "low").lower(), 1),
            len(x.get("paragraphs") or []),
            str(x.get("raw_published_at") or ""),
        ),
        reverse=True,
    ):
        t_norm = re.sub(r"\s+", " ", str(it.get("title_en") or it.get("title") or "").strip().lower())
        if t_norm and t_norm in by_norm_title:
            continue
        if t_norm:
            by_norm_title[t_norm] = it
        deduped_items.append(it)

    merged_items = sorted(
        deduped_items,
        key=lambda x: str(x.get("raw_published_at") or ""),
        reverse=True,
    )[:160]

    now_utc = datetime.now(timezone.utc)
    marked_breaking = False
    for it in merged_items:
        it["is_major_breaking"] = False
        if not marked_breaking:
            try:
                dt = datetime.fromisoformat(str(it.get("raw_published_at") or "").replace("Z", "+00:00"))
                if (now_utc - dt).total_seconds() <= 86400 and (
                    (it.get("trading_signals") or {}).get("impact_level") == "high" or it.get("hot_score", 0) >= 4
                ):
                    it["is_major_breaking"] = True
                    marked_breaking = True
            except Exception:
                pass
    if merged_items and not marked_breaking:
        merged_items[0]["is_major_breaking"] = True

    assign_event_clusters(merged_items)

    updated_at = now_utc.isoformat()
    market_pulse = compute_market_pulse(merged_items)

    latest_payload = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": updated_at,
        "total_count": len(merged_items),
        "market_pulse": market_pulse,
        "items": merged_items,
    }

    # Fold pure paraphrase duplicates into the cluster lead, keep stage updates, and strictly enforce <=24h push window
    # (Full clean history remains preserved in latest_finance_news.json & archive_finance_news.json for web/Telegram lookup!)
    push_cutoff = now_utc - timedelta(hours=24)

    def _is_within_push_window(item_obj: Dict[str, Any]) -> bool:
        dt_val = _extract_iso_date(str(item_obj.get("raw_published_at") or item_obj.get("published_at") or ""))
        if dt_val is None:
            return False
        return dt_val >= push_cutoff

    clustered_reps = [
        it for it in merged_items
        if (it.get("is_cluster_lead", True) or it.get("is_stage_update", False))
        and not it.get("summary_mismatch_blocked")
        and _is_within_push_window(it)
    ]
    signal_records = [build_okx_signal_record(it) for it in clustered_reps]
    signals_payload = {
        "schema_version": SCHEMA_VERSION,
        "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
        "updated_at": updated_at,
        "push_window_hours": 24,
        "total_count": len(signal_records),
        "market_pulse": market_pulse,
        "signals": signal_records,
    }

    web_payload = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": updated_at,
        "total_count": len(merged_items),
        "market_pulse": market_pulse,
        "items": [build_web_item(it) for it in merged_items],
    }

    atomic_write_json(LATEST_FINANCE_PATH, latest_payload)
    atomic_write_json(SIGNALS_FEED_PATH, signals_payload)
    atomic_write_jsonl(SIGNALS_JSONL_PATH, signal_records[:500])
    atomic_write_json(PUBLIC_LATEST_FINANCE_PATH, web_payload)
    atomic_write_json(PUBLIC_SIGNALS_FEED_PATH, signals_payload)

    if not skip_archive_write:
        archive_items = load_json_safe(ARCHIVE_FINANCE_PATH, [])
        if not isinstance(archive_items, list):
            archive_items = []
        arch_map: Dict[str, Dict[str, Any]] = {}
        for it in archive_items:
            if not isinstance(it, dict) or not it.get("id"):
                continue
            if is_low_value_roundup_or_promo(
                title=str(it.get("title_en") or it.get("title") or ""),
                url=str(it.get("url") or ""),
            ):
                continue
            scrub_poisoned_news_item(it)
            if len(it.get("paragraphs") or []) < 3:
                continue
            arch_map[it["id"]] = it
        for it in merged_items:
            arch_map[it["id"]] = it
        archive_sorted = sorted(arch_map.values(), key=lambda x: str(x.get("raw_published_at") or ""), reverse=True)[:600]

        ledger_sorted_keys = sorted(
            ledger.keys(),
            key=lambda k: str((ledger.get(k) or {}).get("raw_published_at") or ""),
            reverse=True,
        )[:600]
        pruned_ledger = {k: ledger[k] for k in ledger_sorted_keys}
        atomic_write_json(ARCHIVE_FINANCE_PATH, archive_sorted)
        atomic_write_json(FINANCE_LEDGER_PATH, pruned_ledger)

    latest_payload["new_count"] = max(1, len(enriched_new)) if schema_needs_upgrade else len(enriched_new)
    print(
        f"[FinancePipeline:{mode_tag}] Done: {len(merged_items)} total items "
        f"(new={len(enriched_new)}, schema_upgraded={schema_needs_upgrade}, high_impact={market_pulse['high_impact_count']}, "
        f"crypto={market_pulse['crypto_relevant_count']})"
    )
    return latest_payload


def run_local_lite_finance_crawl(
    max_per_source: int = 3,
    total_limit: int = 18,
    skip_gemini: bool = False,
    allowed_sources: Optional[Set[str]] = None,
    signals_only: bool = True,
) -> Dict[str, Any]:
    """
    Zero-image, low-CPU local failover crawl for OKX Auto Trader.
    Strictly isolated from `public/` & `public/images/`, deduplicated across cloud & local stores.
    """
    load_env_file()
    os.makedirs(DATA_FINANCE_DIR, exist_ok=True)
    target_sources = allowed_sources or LOCAL_LITE_SOURCES

    existing_local = load_json_safe(LOCAL_OKX_SIGNALS_PATH, {})
    local_signals = list(existing_local.get("signals") or []) if isinstance(existing_local, dict) else []
    cloud_feed = load_json_safe(SIGNALS_FEED_PATH, {})
    cloud_signals = list(cloud_feed.get("signals") or []) if isinstance(cloud_feed, dict) else []
    lite_ledger: Dict[str, Dict[str, Any]] = load_json_safe(LOCAL_LITE_LEDGER_PATH, {})
    if not isinstance(lite_ledger, dict):
        lite_ledger = {}
    etag_cache: Dict[str, Dict[str, str]] = load_json_safe(LOCAL_RSS_ETAG_PATH, {})
    if not isinstance(etag_cache, dict):
        etag_cache = {}

    known_idx = build_known_dedup_index(local_signals + cloud_signals + list(lite_ledger.values()))
    print(f"[LocalLite] Scanning {len(target_sources)} core sources (no images, ETag+Title dedup)...", flush=True)
    candidates = discover_finance_candidates(
        max_per_source=max_per_source,
        max_age_days=2,
        allowed_sources=target_sources,
        known_index=known_idx,
        etag_cache=etag_cache,
        max_workers=3,
        fast_mode=True,
    )
    if total_limit > 0:
        candidates = _select_candidates_with_crypto_quota(candidates, total_limit)

    re_enrich_items: List[Dict[str, Any]] = []
    to_crawl: List[Dict[str, Any]] = []
    has_fin_key = get_finance_api_key() is not None
    for c in candidates:
        cid = make_finance_id(canonicalize_url(c["url"]))
        cached = lite_ledger.get(cid)
        if isinstance(cached, dict) and cached.get("is_substantive") and len(cached.get("paragraphs") or []) >= 3:
            if not skip_gemini and has_fin_key and not cached.get("ai_enriched"):
                re_enrich_items.append(cached)
        else:
            to_crawl.append(c)

    print(f"[LocalLite] New candidates: {len(candidates)} | Re-enrich: {len(re_enrich_items)} | Crawling: {len(to_crawl)}", flush=True)

    crawled_items: List[Dict[str, Any]] = []
    if to_crawl:
        with _suppress_crawler_image_downloads():
            with ThreadPoolExecutor(max_workers=3) as pool:
                futs = [pool.submit(_crawl_single_candidate, c, False) for c in to_crawl]
                for fut in as_completed(futs):
                    res = fut.result()
                    if res:
                        crawled_items.append(res)

    to_enrich = crawled_items + re_enrich_items
    new_signals: List[Dict[str, Any]] = []
    if to_enrich:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = [pool.submit(enrich_with_gemini_or_fallback, it, skip_gemini, signals_only) for it in to_enrich]
            for fut in as_completed(futs):
                try:
                    enriched = fut.result()
                    lite_ledger[enriched["id"]] = enriched
                    new_signals.append(build_okx_signal_record(enriched))
                except Exception as exc:
                    print(f"  [LocalLite Enrich WARN] {exc}", flush=True)

    atomic_write_json(LOCAL_RSS_ETAG_PATH, etag_cache)
    if to_enrich:
        pruned_keys = sorted(
            lite_ledger.keys(),
            key=lambda k: str((lite_ledger.get(k) or {}).get("raw_published_at") or ""),
            reverse=True,
        )[:400]
        atomic_write_json(LOCAL_LITE_LEDGER_PATH, {k: lite_ledger[k] for k in pruned_keys})

    if not new_signals and os.path.exists(LOCAL_OKX_SIGNALS_PATH):
        print("[LocalLite] 0 new stories; skipped signal file rewrite.", flush=True)
        return existing_local if isinstance(existing_local, dict) else {"signals": local_signals}

    merged_signals = merge_deduplicated_signals(local_signals, cloud_signals + new_signals, max_items=150)
    assign_event_clusters(merged_signals)
    updated_at_dt = datetime.now(timezone.utc)
    push_cutoff_local = updated_at_dt - timedelta(hours=24)
    merged_signals = [
        s for s in merged_signals
        if (s.get("is_cluster_lead", True) or s.get("is_stage_update", False))
        and not s.get("summary_mismatch_blocked")
        and (_extract_iso_date(str(s.get("published_at") or s.get("raw_published_at") or "")) or datetime.min.replace(tzinfo=timezone.utc)) >= push_cutoff_local
    ]
    updated_at = updated_at_dt.isoformat()
    pseudo_items = [
        {
            "source": s.get("source"),
            "sector": s.get("sector"),
            "trading_signals": {
                "sentiment": s.get("sentiment"),
                "sentiment_score": s.get("sentiment_score"),
                "impact_level": s.get("impact_level"),
                "crypto_relevance": s.get("crypto_relevance"),
                "related_assets": s.get("related_assets") or [],
            },
        }
        for s in merged_signals
    ]
    payload = {
        "schema_version": SCHEMA_VERSION,
        "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
        "updated_at": updated_at,
        "sync_source": "local_lite_failover",
        "total_count": len(merged_signals),
        "market_pulse": compute_market_pulse(pseudo_items),
        "signals": merged_signals,
    }
    atomic_write_json(LOCAL_OKX_SIGNALS_PATH, payload)
    print(f"[LocalLite] Saved {len(merged_signals)} deduped signals (new={len(new_signals)}, zero images).", flush=True)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl paid financial news for local OKX trading & unlisted web desk.")
    parser.add_argument("--max-per-source", type=int, default=5, help="Max candidates per paid source (default: 5)")
    parser.add_argument("--total-limit", type=int, default=45, help="Max total candidates to crawl per run (default: 45)")
    parser.add_argument("--skip-gemini", action="store_true", help="Skip FINANCE_API_KEY Gemini call and use rule-based signals")
    parser.add_argument("--local-lite", action="store_true", help="Run zero-image low-CPU local failover crawl isolated from public/")
    parser.add_argument("--fast-cloud", action="store_true", help="Fast cloud wire mode: ETag RSS + mandatory Gemini signals_only + skip 29MB archive/ledger churn")
    parser.add_argument("--signals-only", action="store_true", help="Use compact signal-only prompt (default in --local-lite / --fast-cloud)")
    parser.add_argument("--sources", type=str, default="", help="Comma-separated source names filter")
    parser.add_argument("--watch", action="store_true", help="Run continuously on an interval")
    parser.add_argument("--interval-minutes", type=float, default=30.0, help="Watch interval in minutes (default: 30)")
    args = parser.parse_args()

    src_filter = {s.strip() for s in args.sources.split(",") if s.strip()} if args.sources else None

    def _run_once() -> None:
        if args.local_lite:
            run_local_lite_finance_crawl(
                max_per_source=min(args.max_per_source, 3) if args.max_per_source == 5 else args.max_per_source,
                total_limit=min(args.total_limit, 18) if args.total_limit == 45 else args.total_limit,
                skip_gemini=args.skip_gemini,
                allowed_sources=src_filter or LOCAL_LITE_SOURCES,
                signals_only=True,
            )
        elif args.fast_cloud:
            res = run_finance_pipeline(
                max_per_source=min(args.max_per_source, 4) if args.max_per_source == 5 else args.max_per_source,
                total_limit=min(args.total_limit, 24) if args.total_limit == 45 else args.total_limit,
                skip_gemini=args.skip_gemini,
                fast_cloud=True,
                allowed_sources=src_filter,
                signals_only=True,
                skip_archive_write=True,
            )
            gh_out = os.environ.get("GITHUB_OUTPUT")
            if gh_out:
                try:
                    with open(gh_out, "a", encoding="utf-8") as gf:
                        gf.write(f"new_count={int(res.get('new_count') or 0)}\n")
                except Exception:
                    pass
        else:
            run_finance_pipeline(
                max_per_source=args.max_per_source,
                total_limit=args.total_limit,
                skip_gemini=args.skip_gemini,
                allowed_sources=src_filter,
                signals_only=args.signals_only,
            )

    if args.watch:
        interval_sec = max(60.0, float(args.interval_minutes) * 60.0)
        while True:
            try:
                _run_once()
            except BaseException as exc:
                print(f"[FinancePipeline WATCH ERROR] {exc}")
                traceback.print_exc()
            time.sleep(interval_sec)
    else:
        _run_once()


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(f"[FinancePipeline FATAL SELF-HEAL] {exc}")
        traceback.print_exc()
        sys.exit(0)
