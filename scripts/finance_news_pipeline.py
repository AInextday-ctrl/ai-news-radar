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
    NON_MARKET_STORY_RE,
    OPINION_BODY_RE,
    OPINION_TITLE_RE,
    OPINION_URL_RE,
    PRICE_STUB_BODY_RE,
    PRICE_STUB_TITLE_RE,
    PRICE_STUB_URL_RE,
    RETROSPECTIVE_ROUNDUP_SUMMARY_RE,
    RETROSPECTIVE_ROUNDUP_TITLE_RE,
    SCENARIO_FORECAST_BODY_RE,
    SCENARIO_FORECAST_TITLE_RE,
    is_section_index_or_hub_page,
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
ASSET_SENTIMENT_ENGINE_VERSION = "v2"
CANONICAL_ASSET_SENTIMENT_KEYS: Tuple[str, ...] = ("OIL", "GOLD", "DXY", "US10Y", "SPX", "BTC", "ETH")
ASSET_SENTIMENT_CONVENTION: Dict[str, str] = {
    "scale": "[-1.0, 1.0] price direction (0.0 = neutral or no direct transmission)",
    "scalar_sentiment": "primary_asset_price_direction",
    "scalar_sentiment_definition": (
        "Scalar sentiment / sentiment_score always represents the price direction of "
        "related_assets[0] when present in asset_sentiment and non-zero "
        "(e.g. OIL=+0.80 => bullish for oil, OIL=-0.30 => bearish for oil); "
        "falls back to SPX/BTC/ETH macro risk-on direction only when related_assets[0] "
        "has no direct score; strictly 0.0/neutral when non-actionable or NOISE."
    ),
    "OIL": "spot_crude_price_direction (+1=higher oil price, -1=lower oil price)",
    "GOLD": "spot_gold_price_direction (+1=higher gold price, -1=lower gold price)",
    "DXY": "usd_index_price_direction (+1=stronger USD, -1=weaker USD)",
    "US10Y": "bond_price_direction (+1=higher bond price / lower yields, -1=lower bond price / higher yields)",
    "SPX": "equity_index_price_direction (+1=risk-on higher SPX, -1=risk-off lower SPX)",
    "BTC": "spot_btc_price_direction (+1=bullish BTC, -1=bearish BTC)",
    "ETH": "spot_eth_price_direction (+1=bullish ETH, -1=bearish ETH)",
}
EVIDENCE_TIERS: Tuple[str, ...] = (
    "HARD_FACT",
    "POLICY_GUIDANCE",
    "DEVELOPING_REPORT",
    "ANALYST_CALL",
    "PRICE_RECAP",
    "NOISE",
)
CRYPTO_PRIORITY_SOURCES: Set[str] = {"CoinDesk", "The Block", "DL News", "CryptoSlate"}
MIN_TRADABLE_QUALITY_SCORE: float = 60.0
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
    "DL News": 83,
    "Business Insider": 80,
    "CryptoSlate": 79,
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
        "source": "DL News",
        "urls": [
            "https://www.dlnews.com/arc/outboundfeeds/rss/",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:dlnews.com (bitcoin OR ethereum OR solana OR etf OR stablecoin OR hack OR exploit OR sec OR regulation) when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ],
    },
    {
        "source": "CryptoSlate",
        "urls": [
            "https://cryptoslate.com/feed/",
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("site:cryptoslate.com (bitcoin OR ethereum OR etf OR stablecoin OR regulation OR hack OR macro) when:2d")
            + "&hl=en-US&gl=US&ceid=US:en",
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


def _crawl_crypto_editorial_url(url: str, title: str, source_name: str, domain: str, localize_cover: bool = True) -> Optional[Dict[str, Any]]:
    """Lightweight editorial extractor for secondary institutional crypto sources (DL News / CryptoSlate)."""
    from crawlers.editorial_dom import extract_structured_article, fetch_html_multi_tier

    html_text = fetch_html_multi_tier(url, timeout=12)
    if not html_text:
        return None
    art = extract_structured_article(
        html_text=html_text,
        url=url,
        source_name=source_name,
        domain=domain,
        body_selectors=("article p", ".article-body p", ".post__article p", ".article-content p", "main p"),
        title_suffix_patterns=(rf"\s*[-|—]\s*{re.escape(source_name)}\s*$",),
        decompose_selectors=("nav", "header", "footer", "aside", ".newsletter", ".related-posts"),
    )
    paras = art.get("paragraphs") or []
    if len(paras) < 3:
        return None
    return {
        "url": url,
        "source": source_name,
        "title": art.get("title") or title,
        "author": art.get("author") or source_name,
        "published_at": art.get("published_at") or "",
        "paragraphs": paras,
        "paras_count": len(paras),
        "cover_image": art.get("cover_image") if localize_cover else "",
        "image_url": art.get("cover_image") if localize_cover else "",
        "is_substantive": True,
    }


def route_and_crawl(url: str, title: str = "", localize_cover: bool = True) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Strictly dispatch URL to its isolated paid/premium crawler module."""
    if "dlnews.com/" in str(url or "").lower():
        return "DL News", _crawl_crypto_editorial_url(url, title, "DL News", "dlnews.com", localize_cover=localize_cover)
    if "cryptoslate.com/" in str(url or "").lower():
        return "CryptoSlate", _crawl_crypto_editorial_url(url, title, "CryptoSlate", "cryptoslate.com", localize_cover=localize_cover)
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
    if source in {"CoinDesk", "The Block", "DL News", "CryptoSlate"} or any(k in low for k in ("bitcoin", "btc", "ethereum", "eth", "solana", "crypto", "stablecoin", "usdt", "okx", "defi", "tokenization", "spot etf")):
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
                    if not is_financial_economic_article(title, summary, clean_url):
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
        paras = _strip_verbatim_title_paras(clean_article_paragraphs(raw_paras), title)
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
            "- NEVER shift dollar magnitudes in Chinese (e.g. $300,000 = 30万美元 NOT 300万美元; $18.6bn = 186亿美元 NOT 18.6亿美元; 'Santa Rally' = 圣诞行情 NOT 圣迭戈反弹).\n"
            "- sentiment and sentiment_score signs MUST match (bullish > 0, bearish < 0, neutral in [-0.15, 0.15]).\n"
            "- asset_sentiment MUST use PRICE direction (-1.0 to 1.0) per asset (e.g., Iran oil blockade => OIL positive even if SPX negative; US10Y = bond price, positive => lower yields; do NOT broadcast sentiment_score to unrelated assets).\n"
            "- evidence_tier: HARD_FACT | POLICY_GUIDANCE (central bank OR finance ministry forward guidance/plans/likely/warns!) | DEVELOPING_REPORT (in discussions/talks/weighs/mulls bill/unfinalized project!) | ANALYST_CALL (bank forecast/scenarios/question!) | PRICE_RECAP (market preview/week ahead/close out year!) | NOISE (annual retrospective/listicle/biographical anecdote/demographic trend/watch stub!).\n"
            "- Tradability vs fluff: NEVER mark annual retrospectives ('12 biggest stories of 2026', 'Reviewing...', annual style recaps), ranking trivia ('Top 10 countries with lowest debt'), stock-pick listicles ('9 tech stocks to buy'), section index/hub pages ('All Fixed Income Insights'), personal travel/consumer/product reviews ('I flew... review'), biographical anecdotes, or multi-year demographic trends as HARD_FACT or actionable — set evidence_tier='NOISE', impact_level='low', related_assets=[], sentiment='neutral', sentiment_score=0.0, all asset_sentiment=0.0.\n"
            "- Talks/plans guard: If summary/title says 'in discussions', 'talks', 'no final agreement', 'weighs', 'could', 'eye', or 'plans to' WITHOUT a finalized decision/data release, NEVER return HARD_FACT.\n"
            "- Asset grounding: related_assets MUST only contain tickers directly supported by the headline or primary event (e.g. NEVER tag OIL for AI/electronics imports).\n"
            "- Legislation accuracy: NEVER describe a proposed/weighing/draft bill as 'passed' or 'enacted' into law; preserve exact stage (proposed / weighing / passed_house / passed_senate / enacted).\n"
            "- Summary separation: keep primary headline event first; put unrelated macro backdrop only after 'Meanwhile,' or 'Separately,'.\n"
            "- issuer_entity: Original releasing agency/bank/speaker ONLY (e.g. U.S. Commerce Department for PCE/GDP, NOT Federal Reserve; else empty string).\n"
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

    # Lightweight three-way self-check assertion: overlap, leader injection, counterfactual drop, stale date, CB/country, key number, speaker, or URL slug conflict -> fail closed
    if (summary_en or title_zh) and not summary_mismatch_blocked:
        sum_ok, sum_reason = verify_three_way_alignment(
            title_en, summary_en, title_zh=title_zh, paragraphs=paras, pub_iso=pub_iso_val, url=item_url
        )
        if not sum_ok:
            print(f"  [SummaryBLOCK] {item.get('id')} ({source}) {sum_reason}: {title_en[:55]}", flush=True)
            integrity_flags.append(sum_reason)
            summary_en = ""
            summary_zh = ""
            market_impact_en = ""
            market_impact_zh = ""
            briefing_en = ""
            briefing_zh = ""
            ai_enriched = False
            summary_mismatch_blocked = True
            signals["sentiment"] = "neutral"
            signals["sentiment_score"] = 0.0
            signals["impact_level"] = "low"
        else:
            warn_flags = detect_summary_number_warnings(summary_en, paras)
            integrity_flags.extend(warn_flags)

    # Reconcile sentiment label <-> score sign contradiction deterministically
    clean_sent, clean_score, sent_flags = reconcile_sentiment_label_and_score(
        signals.get("sentiment", "neutral"),
        float(signals.get("sentiment_score") or 0.0),
    )
    signals["sentiment"] = clean_sent
    signals["sentiment_score"] = clean_score
    integrity_flags.extend(sent_flags)

    # Guard against hallucinated '降息'/'加息' AND 10x numeric scale / proper-noun errors in ZH fields
    en_ref = f"{title_en}\n{summary_en}\n{' '.join(str(p or '') for p in paras[:4])}"
    title_zh, zh_flags = sanitize_title_zh_rate_hallucination(title_zh, title_en, summary_en, paras)
    integrity_flags.extend(zh_flags)
    title_zh, zh_num_t = sanitize_zh_translation(title_zh, title_en, is_title=True)
    summary_zh, zh_num_s = sanitize_zh_translation(summary_zh, en_ref, is_title=False)
    market_impact_zh, zh_num_m = sanitize_zh_translation(market_impact_zh, f"{market_impact_en}\n{en_ref}", is_title=False)
    integrity_flags.extend(zh_num_t + zh_num_s + zh_num_m)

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
    # Single-source fail-closed admission check (blocks ETF cards, bad domains, reversed text, mismatched bodies)
    try:
        from pipeline_gate import admit_item as _admit_fin
        _fin_ok, _fin_reason = _admit_fin(enriched, track="finance", category="finance", check_relevance=False, scrub_in_place=True)
        if not _fin_ok:
            integrity_flags.append(f"gate_rejected:{_fin_reason}")
            enriched["is_filtered_out"] = True
            enriched["trading_signals"]["impact_level"] = "low"
            enriched["is_major_breaking"] = False
    except Exception:
        pass
    # Attach pure journalistic quality score (0-100, decoupled from crypto/trading)
    q_meta = score_news_article(enriched)
    enriched["quality_score"] = q_meta["quality_score"]
    enriched["quality_grade"] = q_meta["quality_grade"]
    enriched["quality_breakdown"] = q_meta["quality_breakdown"]
    # Attach Schema v1.1 structured metadata (primary_country, is_forecast_or_scenario, v2 asset_sentiment, evidence_tier, issuer_entity, event_time_utc, flags)
    q_metrics = q_meta["quality_breakdown"].get("metrics") or {}
    is_watch_stub = bool(q_metrics.get("is_watch_stub", False))
    is_price_stub = bool(q_metrics.get("is_price_stub", False))
    is_opinion_or_video = bool(q_metrics.get("is_opinion_or_video", False))
    is_forecast_or_scenario = bool(q_metrics.get("is_forecast_or_scenario", False))
    is_retrospective_or_roundup = bool(q_metrics.get("is_retrospective_or_roundup", False)) or is_retrospective_or_roundup_article(title_en, summary_en, paras)
    is_non_market_story = bool(q_metrics.get("is_non_market_story", False)) or is_non_market_anecdote_or_trend(title_en, summary_en, item_url, market_impact_en)
    enriched["is_watch_stub"] = is_watch_stub
    enriched["is_price_stub"] = is_price_stub
    enriched["is_opinion_or_video"] = is_opinion_or_video
    enriched["is_forecast_or_scenario"] = is_forecast_or_scenario
    enriched["is_retrospective_or_roundup"] = is_retrospective_or_roundup
    enriched["is_non_market_story"] = is_non_market_story
    enriched["primary_country"] = extract_primary_country(title_en, summary_en, paras)
    pes_en, mbn_en = split_primary_event_and_backdrop("" if summary_mismatch_blocked else summary_en)
    enriched["primary_event_summary"] = pes_en
    enriched["macro_backdrop_note"] = mbn_en
    if is_forecast_or_scenario and enriched["trading_signals"].get("impact_level") == "high":
        enriched["trading_signals"]["impact_level"] = "low"
    if is_retrospective_or_roundup or is_non_market_story or is_price_stub or is_watch_stub or url_slug_conflict or summary_mismatch_blocked:
        enriched["trading_signals"]["impact_level"] = "low"
        enriched["is_major_breaking"] = False
    enriched["evidence_tier"] = infer_evidence_tier(enriched, ai_tier=ai_evidence_tier)
    enriched["issuer_entity"] = extract_issuer_entity(enriched, ai_issuer=ai_issuer_entity)
    if enriched["evidence_tier"] in ("ANALYST_CALL", "PRICE_RECAP", "NOISE") or is_retrospective_or_roundup or is_forecast_or_scenario or is_price_stub or is_watch_stub:
        enriched["event_time_utc"] = ""
    else:
        evt_cand = ai_event_time_utc or extract_event_time_utc(title_en, paras, pub_iso_val)
        if _is_suspicious_month_first_day(evt_cand, title_en, paras) or _is_stale_event_time(evt_cand, pub_iso_val, max_past_days=7):
            evt_cand = ""
        enriched["event_time_utc"] = evt_cand
    enriched["trading_signals"]["related_assets"] = validate_related_assets(
        signals.get("related_assets") or [], title_en, pes_en, market_impact_en
    )
    must_zero_en = bool(
        summary_mismatch_blocked or url_slug_conflict or is_retrospective_or_roundup
        or is_price_stub or is_watch_stub or is_non_market_story
        or enriched["evidence_tier"] == "NOISE"
        or bool(_PREVIEW_WRAP_TITLE_RE.search(f"{title_en} {item_url}"))
    )
    if must_zero_en:
        enriched["trading_signals"]["sentiment"] = "neutral"
        enriched["trading_signals"]["sentiment_score"] = 0.0
    enriched["asset_sentiment"] = compute_asset_sentiment(
        title=title_en,
        summary=pes_en,
        paragraphs=paras,
        sentiment=enriched["trading_signals"]["sentiment"],
        sentiment_score=float(enriched["trading_signals"]["sentiment_score"]),
        related_assets=enriched["trading_signals"]["related_assets"],
        ai_asset_sentiment=ai_asset_sentiment,
        blocked=must_zero_en,
        market_impact_en=market_impact_en,
        impact_level=str(enriched["trading_signals"].get("impact_level") or "low"),
        evidence_tier=enriched["evidence_tier"],
        primary_country=enriched["primary_country"],
    )
    c_sent_e, c_score_e, conv_flags_e = converge_sentiment_to_assets(
        enriched["trading_signals"]["sentiment"],
        float(enriched["trading_signals"]["sentiment_score"]),
        enriched["asset_sentiment"],
        evidence_tier=enriched["evidence_tier"],
        is_actionable=not must_zero_en,
        related_assets=enriched["trading_signals"]["related_assets"],
    )
    enriched["trading_signals"]["sentiment"] = c_sent_e
    enriched["trading_signals"]["sentiment_score"] = c_score_e
    if conv_flags_e:
        enriched["integrity_flags"] = sorted(set(list(enriched.get("integrity_flags") or []) + conv_flags_e))
    enriched["asset_sentiment_engine"] = ASSET_SENTIMENT_ENGINE_VERSION
    enriched["is_market_actionable"] = False if must_zero_en else detect_market_actionable(enriched)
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

# Ultra-generic trading verbs & asset names excluded ONLY from event_cluster_id slugs
# (MUST stay separate from _GENERIC_CLUSTER_TOKENS so title-summary alignment keeps "bitcoin"/"crypto"!)
_CLUSTER_SLUG_STOP_TOKENS: Set[str] = _GENERIC_CLUSTER_TOKENS | {
    "buy", "sell", "sells", "sale", "sales", "sold", "bought", "crypto", "cryptocurrency",
    "bitcoin", "btc", "ethereum", "eth", "biggest", "story", "stories", "top", "list",
    "review", "reviewing", "growth", "drop", "drops", "surge", "jump", "plan", "plans",
    "prop", "eye", "eyes", "close", "open", "opens", "door", "behind", "helped",
    "record", "records", "boom", "boost",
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
    r"charged|cuts?\s+rates?|hikes?\s+rates?|rate\s+decision|military\s+strike|missile\s+strike|"
    r"naval\s+blockade|resigns?|reinstated|bankruptcy|defaults?|preliminary\s+injunction|summons)\b",
    re.I,
)

# Capture concrete financial metrics / votes, explicitly excluding bare calendar years (e.g. 2027)
_CLUSTER_ENTITY_RE = re.compile(
    r"(?:\$|€|£|¥)\s*\d+(?:\.\d+)?(?:\s*(?:bps|billion|million|trillion|bn|mn))?|"
    r"\b\d+(?:\.\d+)?\s*(?:%|bps|basis\s+points?|billion|million|trillion)\b|"
    r"\b\d{2,4}\s*-\s*\d{1,4}\b",
    re.I,
)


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
        is_paren_date = bool(
            check_bare_month
            and m.start() <= 320
            and prefix_ctx.rstrip().endswith("(")
            and head[m.end():m.end() + 2].lstrip().startswith(")")
        )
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
        if not (is_dateline or is_issued_on or is_lead_explicit or is_paren_date):
            continue
        m_num = _MONTH_NUM_MAP.get(m.group(1).lower())
        d_num = int(m.group(2))
        if not m_num or not (1 <= d_num <= 31):
            continue
        best_diff = _best_calendar_day_diff(pub_d, m_num, d_num)
        if best_diff is None:
            continue
        threshold = (
            max_days
            if is_dateline
            else (explicit_lead_max_days if (is_lead_explicit or is_paren_date) else narrative_max_days)
        )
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
        # 2b. Bare ordinal day in lead paragraph ("put to a vote on the 14th") without month name
        for m_ord in re.finditer(r"\bon\s+the\s+(\d{1,2})(?:st|nd|rd|th)\b(?!\s+(?:of\s+)?(?:[A-Za-z]{3,9}|quarter|year|day|floor|street|side|amendment|anniversary))", head[:300], re.I):
            d_ord = int(m_ord.group(1))
            if not (1 <= d_ord <= 31):
                continue
            prefix_ord = head[max(0, m_ord.start() - 28):m_ord.start()].lower()
            prefix_ord_wide = head[max(0, m_ord.start() - 72):m_ord.start()].lower()
            if future_effective_ctx_re.search(prefix_ord) or future_effective_wide_re.search(prefix_ord_wide):
                continue
            diffs_ord: List[int] = []
            for m_off in (-1, 0, 1):
                yy, mm = pub_d.year, pub_d.month + m_off
                if mm < 1:
                    yy, mm = yy - 1, 12
                elif mm > 12:
                    yy, mm = yy + 1, 1
                try:
                    diffs_ord.append(abs((pub_d.replace(year=yy, month=mm, day=d_ord) - pub_d).days))
                except ValueError:
                    continue
            if diffs_ord and min(diffs_ord) > explicit_lead_max_days:
                return True, f"stale_body_date:on_the_{d_ord}"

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


_PROMINENT_LEADER_PATTERNS: Tuple[Tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    ("trump", re.compile(r"\btrump\b", re.I), re.compile(r"特朗普|川普")),
    ("zelenskyy", re.compile(r"\bzelensk(?:yy|y|i)\b", re.I), re.compile(r"泽连斯基")),
    ("putin", re.compile(r"\bputin\b", re.I), re.compile(r"普京")),
    ("xi_jinping", re.compile(r"\b(?:[Xx]i\s+[Jj]inping|[Pp]resident\s+[Xx]i|Xi(?:'s)?)\b"), re.compile(r"习近平")),
    ("biden", re.compile(r"\bbiden\b", re.I), re.compile(r"拜登")),
    ("macron", re.compile(r"\bmacron\b", re.I), re.compile(r"马克龙")),
    ("modi", re.compile(r"\bmodi\b", re.I), re.compile(r"莫迪")),
    ("netanyahu", re.compile(r"\bnetanyahu\b", re.I), re.compile(r"内塔尼亚胡")),
    ("starmer", re.compile(r"\bstarmer\b", re.I), re.compile(r"斯塔默")),
    ("takaichi", re.compile(r"\btakaichi\b", re.I), re.compile(r"高市")),
)


def _first_sentence(text: str) -> str:
    s = str(text or "").strip()
    if not s:
        return ""
    m = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", s, maxsplit=1)
    return m[0] if m else s


def _detect_injected_leader(title_en: str, summary_en: str, title_zh: str = "", lead_para: str = "") -> Tuple[bool, str]:
    """Catch cross-article mismatches where a head-of-state appears in summary first sentence or title_zh but not title_en."""
    t_en = str(title_en or "")
    s_first = _first_sentence(summary_en)
    zh_t = str(title_zh or "")
    p_first = _first_sentence(lead_para)
    t_dist = _distinctive_tokens(t_en)
    if not t_en:
        return False, ""
    for key, en_re, zh_re in _PROMINENT_LEADER_PATTERNS:
        if en_re.search(t_en):
            continue
        in_sum = bool(s_first and en_re.search(s_first))
        in_lead = bool(p_first and en_re.search(p_first))
        in_zh = bool(zh_t and zh_re.search(zh_t))
        if in_zh and (in_sum or in_lead or not re.search(r"\b(?:president|white\s+house|administration)\b", t_en, re.I)):
            return True, f"entity_injection:{key}_in_title_zh"
        if in_sum or (in_lead and not s_first):
            ref_txt = s_first if in_sum else p_first
            ov = (len(t_dist & _distinctive_tokens(ref_txt)) / float(len(t_dist))) if t_dist else 0.0
            if ov < 0.65:
                return True, f"entity_injection:{key}_in_summary"
    return False, ""


def _detect_counterfactual_or_figure_drop(title_en: str, summary_en: str, paragraphs: Optional[Iterable[Any]] = None) -> Tuple[bool, str]:
    """Catch cases where a counterfactual/index-level headline (e.g. 'would be trading at 3,290') is paired with an unrelated Fed summary."""
    t = str(title_en or "").strip()
    s = str(summary_en or "").strip()
    if not t or not s:
        return False, ""
    t_cf = bool(re.search(r"\bwould\s+be\s+(?:trading|worth|at)\b|\bif\s+you\s+take\s+out\b", t, re.I))
    if not t_cf:
        return False, ""
    p_blob = " ".join(str(p or "") for p in list(paragraphs or [])[:3])
    check_blob = f"{s} {p_blob}".lower()
    m_lvl = re.search(r"\b(\d{1,2},\d{3}(?:\.\d+)?)\b", t)
    if m_lvl:
        fig = m_lvl.group(1)
        if fig not in check_blob and fig.replace(",", "") not in check_blob:
            return True, f"headline_thesis_mismatch:missing_{fig.replace(',', '')}"
    if not re.search(r"\b(?:take\s+out|exclud(?:e|ing)|without\s+(?:all\s+)?fed|hypothetical|counterfactual|decision\s+days?)\b", s.lower()):
        return True, "headline_thesis_mismatch:counterfactual_dropped"
    return False, ""


def _detect_bond_vs_tax_mismatch(title_en: str, text: str) -> Tuple[bool, str]:
    """Catch token-collision cross-article swaps between sovereign bond sales headlines and consumption/sales tax bodies."""
    t = str(title_en or "")
    b = str(text or "")
    if not t or not b:
        return False, ""
    if re.search(r"\b(?:(?:2|5|10|20|30)[- ]year\s+(?:sales|bonds?|auction|notes?)|retail\s+bonds?)\b", t, re.I):
        if re.search(r"\b(?:consumption\s+tax|sales\s+tax\s+reduction|food\s+and\s+beverages?\s+from\s+\d+%)\b", b, re.I):
            if not re.search(r"\b(?:(?:2|5|10|20|30)[- ]year|two[- ]year\s+note|retail\s+bond|jgb|treasury\s+bond|bond\s+sale|bond\s+auction)\b", b, re.I):
                return True, "headline_thesis_mismatch:bond_vs_tax"
    return False, ""


def detect_summary_number_warnings(
    summary_en: str,
    paragraphs: Optional[Iterable[Any]] = None,
    title_en: str = "",
) -> List[str]:
    """Flag suspicious Treasury-yield numeric discrepancies or headline drivers absent from article body."""
    s = str(summary_en or "")
    p_list = [str(p or "") for p in list(paragraphs or [])[:12]]
    p_blob = " ".join(p_list)
    warnings: List[str] = []
    if s and p_blob:
        sum_yields = [float(x) for x in re.findall(r"(?:10-year|us10y|ten-year)[^.\n]{0,40}?(\d+(?:\.\d+)?)\s*%", s, re.I)]
        body_yields = [float(x) for x in re.findall(r"(?:10-year|us10y|ten-year)[^.\n]{0,40}?(\d+(?:\.\d+)?)\s*%", p_blob, re.I)]
        if sum_yields and body_yields:
            for sy in sum_yields:
                if all(abs(sy - by) >= 0.15 for by in body_yields):
                    warnings.append(f"summary_yield_number_mismatch:{sy}%_vs_{body_yields[0]}%")
                    break
    if title_en and p_blob:
        if re.search(r"\boil\s+(?:drops?|rises?|falls?|jumps?|surges?|slumps?|slides?|climbs?)\b", str(title_en), re.I):
            if not re.search(r"\b(?:oil|crude|brent|wti)\b", p_blob, re.I):
                warnings.append("headline_oil_not_in_body")
    return warnings


def _sanitize_en_cjk_leak(it: Dict[str, Any]) -> bool:
    """Repair stray CJK tokens emitted by LLMs inside English finance fields (e.g. 'second季度' -> 'second quarter')."""
    changed = False
    for ek in ("summary_en", "content_snippet", "lead_paragraph"):
        val = it.get(ek)
        if not isinstance(val, str) or not val or not re.search(r"[\u4e00-\u9fff]", val):
            continue
        nv = (
            val.replace("季度", " quarter")
            .replace("年", " year")
            .replace("美元", " USD")
            .replace("欧元", " EUR")
            .replace("英镑", " GBP")
            .replace("亿", "00M")
        )
        nv = re.sub(r"\s{2,}", " ", re.sub(r"[\u4e00-\u9fff]+", "", nv)).strip()
        if nv != val:
            it[ek] = nv
            changed = True
    return changed


def sanitize_zh_translation(text_zh: str, en_ref: str = "", is_title: bool = False) -> Tuple[str, List[str]]:
    """Deterministically fix known Chinese 10x numeric scale errors and proper-noun mistranslations."""
    zh = str(text_zh or "").strip()
    en = str(en_ref or "")
    if not zh:
        return zh, []
    flags: List[str] = []

    # 1. 'Santa Rally' mistranslated as '圣迭戈反弹行情' (San Diego!)
    if re.search(r"\bsanta(?:\s+claus)?\s+rally\b", en, re.I) or re.search(r"圣迭戈|圣地亚哥", zh):
        new_zh = re.sub(r"(?:圣迭戈|圣地亚哥)(?:老人)?(?:反弹行情|反弹|行情)", "圣诞行情", zh)
        if new_zh != zh:
            zh = new_zh
            flags.append("zh_santa_rally_fixed")

    # 2. '$300,000' erroneously translated as '300万美元' (10x error -> '30万美元')
    for m_k in re.finditer(r"\$\s*(\d{1,3}),(\d{3})\b(?!\s*,)", en):
        val = int(m_k.group(1)) * 1000 + int(m_k.group(2))
        if val < 10000 or val % 1000 != 0:
            continue
        wrong_wan = f"{val // 1000}万美元"
        right_val = val / 10000.0
        right_wan = f"{int(right_val) if right_val.is_integer() else round(right_val, 1)}万美元"
        if wrong_wan in zh and right_wan not in zh:
            zh = zh.replace(wrong_wan, right_wan)
            flags.append(f"zh_usd_scale_fixed:{wrong_wan}->{right_wan}")

    # 3. '$18.6 billion' / '£30.2 billion' / '€12.5 billion' erroneously translated without 10x scale or missing '亿'
    _cur_map = (
        (r"(?:\$|US\$)", "美元", "zh_bn_scale_fixed"),
        (r"£", "英镑", "zh_gbp_bn_scale_fixed"),
        (r"€", "欧元", "zh_eur_bn_scale_fixed"),
    )
    for sym_re, unit_zh, flag_prefix in _cur_map:
        for m_bn in re.finditer(rf"{sym_re}\s*(\d+(?:\.\d+)?)\s*(?:billion|bn)\b", en, re.I):
            raw_num = m_bn.group(1)
            try:
                f_val = float(raw_num)
            except ValueError:
                continue
            if f_val <= 0 or f_val >= 1000:
                continue
            right_f = round(f_val * 10.0, 2)
            right_str = str(int(right_f)) if float(right_f).is_integer() else f"{right_f:g}"
            right_yi = f"{right_str}亿{unit_zh}"
            if right_yi in zh or f"{right_str} 亿{unit_zh}" in zh or f"{right_str} 亿 {unit_zh}" in zh:
                continue
            # Case A: missing '亿' after already multiplied value (e.g. '£30.2 billion' -> '302 英镑' -> '302亿英镑')
            miss_yi_re = re.compile(rf"(?<!\d){re.escape(right_str)}\s*{unit_zh}")
            if miss_yi_re.search(zh):
                zh = miss_yi_re.sub(right_yi, zh)
                flags.append(f"{flag_prefix}:{right_str}{unit_zh}->{right_yi}")
                continue
            # Case B: raw float copied before '亿<unit>' (e.g. '18.6亿美元' -> '186亿美元')
            wrong_yi_re = re.compile(rf"(?<!\d){re.escape(raw_num)}\s*亿\s*{unit_zh}")
            if wrong_yi_re.search(zh):
                wrong_yi = f"{raw_num}亿{unit_zh}"
                zh = wrong_yi_re.sub(right_yi, zh)
                flags.append(f"{flag_prefix}:{wrong_yi}->{right_yi}")

    # 3b. Generic English thousand/NNN,000, million, billion & trillion scale checks with common units
    # Format helper to strip trailing '.0'
    def _fmt_num(x: float) -> str:
        xr = round(x, 2)
        return str(int(xr)) if float(xr).is_integer() else f"{xr:g}"

    _unit_specs: Tuple[Tuple[str, str, str], ...] = (
        (r"barrels?(?:\s+(?:of\s+crude(?:\s+oil)?|of\s+oil|daily|per\s+day|a\s+day))?|bpd", r"桶", "barrels"),
        (r"metric\s+tons?|tonnes?|tons?", r"(?:公)?吨", "tonnes"),
        (r"ounces?|oz\b", r"盎司", "ounces"),
        (r"jobs?|workers?", r"(?:个)?(?:就业)?(?:岗位|工作|职位|名工人)", "jobs"),
        (r"users?", r"(?:名|位|个)?用户", "users"),
        (r"kids?|children", r"(?:名|个)?(?:儿童|孩子|小孩)", "kids"),
        (r"accounts?", r"(?:个|户)?账户", "accounts"),
        (r"shares?", r"股", "shares"),
        (r"units?", r"(?:个|台|套|辆|件)", "units"),
        (r"homes?|houses?", r"(?:套|栋)?(?:住房|住宅|房屋)", "homes"),
        (r"vehicles?|cars?", r"辆(?:汽车|车)?", "vehicles"),
        (r"dollars?", r"美元", "dollars"),
        (r"euros?", r"欧元", "euros"),
        (r"pounds?", r"英镑", "pounds"),
        (r"yen\b", r"日元", "yen"),
        (r"yuan\b", r"(?:人民币|元)", "yuan"),
    )
    # Build sets of all parsed absolute numeric values per unit in English (prevents false rewrites when EN contains both e.g. 700,000 and 70,000 barrels)
    _en_unit_vals: Dict[str, Set[float]] = {}
    _mult_map = {"thousand": 1e3, "million": 1e6, "mn": 1e6, "billion": 1e9, "bn": 1e9, "trillion": 1e12, "tn": 1e12}
    _all_en_abs_vals: Set[float] = set()
    for m_any in re.finditer(r"(?<![A-Za-z\d])(\d+(?:,\d{3})+|\d+(?:\.\d+)?)\s*(thousand|million|mn|billion|bn|trillion|tn)?\b", en, re.I):
        raw_s = m_any.group(1).replace(",", "")
        mk = (m_any.group(2) or "").lower()
        try:
            bv = float(raw_s) * _mult_map.get(mk, 1.0)
            if bv >= 1000:
                _all_en_abs_vals.add(round(bv, 2))
        except ValueError:
            pass

    for en_u_re, zh_u_re, u_label in _unit_specs:
        # Case I: NNN,000 <unit> or N thousand <unit> -> right_wan = val / 10000 万<unit>
        for m_th in re.finditer(rf"(?<![\d$£€])(\d{{1,3}}(?:,\d{{3}})(?!\s*,)|\d+(?:\.\d+)?\s*thousand)\s+(?:{en_u_re})\b", en, re.I):
            tok = m_th.group(1).strip()
            if "thousand" in tok.lower():
                try:
                    val = float(re.sub(r"thousand", "", tok, flags=re.I).strip()) * 1000.0
                except ValueError:
                    continue
            else:
                val = float(tok.replace(",", ""))
            if val < 10000:
                continue
            _en_unit_vals.setdefault(u_label, set()).add(round(val, 2))
            right_wan_s = _fmt_num(val / 10000.0)
            if re.search(rf"(?<!\d){re.escape(right_wan_s)}\s*万\s*{zh_u_re}", zh):
                continue
            for factor, tag in ((0.1, "10x_low"), (10.0, "10x_high")):
                wrong_val = round(val * factor, 2)
                if wrong_val in _en_unit_vals.get(u_label, set()) or wrong_val in _all_en_abs_vals:
                    continue
                w_num = wrong_val / 10000.0
                if w_num < 1:
                    continue
                w_s = _fmt_num(w_num)
                pat = re.compile(rf"(?<!\d)({re.escape(w_s)}\s*万(\s*{zh_u_re}))")
                m_hit = pat.search(zh)
                if m_hit:
                    old_frag = m_hit.group(1)
                    new_frag = f"{right_wan_s}万{m_hit.group(2)}"
                    zh = zh.replace(old_frag, new_frag, 1)
                    flags.append(f"zh_scale_fixed:{old_frag}->{new_frag}")
                    break

        # Case II: N million/mn <unit> -> right_wan = N*100 万 (or N/100 亿 if >= 100)
        for m_mn in re.finditer(rf"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:million|mn)\s+(?:{en_u_re})\b", en, re.I):
            try:
                f_val = float(m_mn.group(1))
            except ValueError:
                continue
            val = round(f_val * 1e6, 2)
            _en_unit_vals.setdefault(u_label, set()).add(val)
            right_wan_s = _fmt_num(f_val * 100.0)
            right_yi_s = _fmt_num(f_val / 100.0) if f_val >= 100 else ""
            if re.search(rf"(?<!\d){re.escape(right_wan_s)}\s*万\s*{zh_u_re}", zh) or (
                right_yi_s and re.search(rf"(?<!\d){re.escape(right_yi_s)}\s*亿\s*{zh_u_re}", zh)
            ):
                continue
            for wrong_wan_num in (f_val * 10.0, f_val, f_val * 1000.0):
                if wrong_wan_num < 1:
                    continue
                w_abs = round(wrong_wan_num * 10000.0, 2)
                if w_abs in _all_en_abs_vals:
                    continue
                w_s = _fmt_num(wrong_wan_num)
                if w_s == right_wan_s:
                    continue
                pat = re.compile(rf"(?<!\d)({re.escape(w_s)}\s*万(\s*{zh_u_re}))")
                m_hit = pat.search(zh)
                if m_hit:
                    old_frag = m_hit.group(1)
                    new_frag = f"{right_wan_s}万{m_hit.group(2)}"
                    zh = zh.replace(old_frag, new_frag, 1)
                    flags.append(f"zh_scale_fixed:{old_frag}->{new_frag}")
                    break

        # Case III: N billion/bn <unit> (non-currency already skipped if currency regex already fixed it)
        if u_label not in ("dollars", "euros", "pounds"):
            for m_bn2 in re.finditer(rf"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:billion|bn)\s+(?:{en_u_re})\b", en, re.I):
                try:
                    f_val = float(m_bn2.group(1))
                except ValueError:
                    continue
                if f_val <= 0 or f_val >= 1000:
                    continue
                right_yi_s = _fmt_num(f_val * 10.0)
                if re.search(rf"(?<!\d){re.escape(right_yi_s)}\s*亿\s*{zh_u_re}", zh):
                    continue
                for w_yi in (f_val, f_val * 100.0):
                    w_abs = round(w_yi * 1e8, 2)
                    if w_abs in _all_en_abs_vals:
                        continue
                    w_s = _fmt_num(w_yi)
                    if w_s == right_yi_s:
                        continue
                    pat = re.compile(rf"(?<!\d)({re.escape(w_s)}\s*亿(\s*{zh_u_re}))")
                    m_hit = pat.search(zh)
                    if m_hit:
                        old_frag = m_hit.group(1)
                        new_frag = f"{right_yi_s}亿{m_hit.group(2)}"
                        zh = zh.replace(old_frag, new_frag, 1)
                        flags.append(f"zh_scale_fixed:{old_frag}->{new_frag}")
                        break

        # Case IV: N trillion/tn <unit> -> right = N 万亿<unit>
        for m_tr in re.finditer(rf"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:trillion|tn)\s+(?:{en_u_re})\b", en, re.I):
            try:
                f_val = float(m_tr.group(1))
            except ValueError:
                continue
            if f_val <= 0 or f_val >= 1000:
                continue
            if re.search(rf"(?<!\d){re.escape(_fmt_num(f_val))}\s*万亿\s*{zh_u_re}", zh):
                continue
            for w_yi in (f_val, f_val * 10.0, f_val * 100.0):
                w_abs = round(w_yi * 1e8, 2)
                if w_abs in _all_en_abs_vals:
                    continue
                w_s = _fmt_num(w_yi)
                pat = re.compile(rf"(?<!\d)({re.escape(w_s)}\s*亿(\s*{zh_u_re}))")
                m_hit = pat.search(zh)
                if m_hit:
                    old_frag = m_hit.group(1)
                    new_frag = f"{_fmt_num(f_val)}万亿{m_hit.group(2)}"
                    zh = zh.replace(old_frag, new_frag, 1)
                    flags.append(f"zh_scale_fixed:{old_frag}->{new_frag}")
                    break

    # Case II-b: Bare '60 million still waiting' -> '约60万个账户' (no English unit right after million)
    for m_bmn in re.finditer(r"(?<![\d.$£€])(\d{2,3}(?:\.\d+)?)\s*(?:million|mn)\b(?!\s*(?:barrels?|tons?|tonnes?|ounces?|oz|jobs?|workers?|users?|kids?|children|accounts?|shares?|units?|homes?|houses?|vehicles?|cars?|dollars?|euros?|pounds?|yen|yuan)\b)", en, re.I):
        try:
            f_val = float(m_bmn.group(1))
        except ValueError:
            continue
        if f_val < 10 or f_val >= 1000:
            continue
        right_wan_s = _fmt_num(f_val * 100.0)
        right_yi_s = _fmt_num(f_val / 100.0) if f_val >= 100 else ""
        if re.search(rf"(?<!\d){re.escape(right_wan_s)}\s*万", zh) or (
            right_yi_s and re.search(rf"(?<!\d){re.escape(right_yi_s)}\s*亿", zh)
        ):
            continue
        for w_wan_num in (f_val, f_val * 10.0):
            if round(w_wan_num * 10000.0, 2) in _all_en_abs_vals:
                continue
            w_s = _fmt_num(w_wan_num)
            pat = re.compile(rf"(?<!\d)({re.escape(w_s)}\s*万)(?=(?:个|名|位|人|户|份|笔|套|辆|桶|股|吨|美元|欧元|英镑)?(?:[，。、；\s]|$|等待|仍|账户|儿童|用户))")
            m_hit = pat.search(zh)
            if m_hit:
                old_frag = m_hit.group(1)
                new_frag = f"{right_wan_s}万"
                zh = zh.replace(old_frag, new_frag, 1)
                flags.append(f"zh_scale_fixed:{old_frag}->{new_frag}")
                break

    # Also catch raw 'X billion yen' / 'X trillion yen ($Ybn)' already covered by #3/#3b above.
    return zh, flags


def verify_three_way_alignment(
    title: str,
    summary: str,
    title_zh: str = "",
    paragraphs: Optional[Iterable[Any]] = None,
    pub_iso: str = "",
    url: str = "",
) -> Tuple[bool, str]:
    """Three-way integrity gate across title_en, summary_en, title_zh & body lead."""
    ok_sum, reason_sum = verify_title_summary_alignment(title, summary, pub_iso=pub_iso, url=url)
    if not ok_sum:
        return False, reason_sum
    p_list = [str(p or "").strip() for p in list(paragraphs or []) if str(p or "").strip()]
    lead_p = p_list[0] if p_list else ""
    inj_bad, inj_reason = _detect_injected_leader(title, summary, title_zh=title_zh, lead_para=lead_p)
    if inj_bad:
        return False, inj_reason
    cf_bad, cf_reason = _detect_counterfactual_or_figure_drop(title, summary, paragraphs=p_list)
    if cf_bad:
        return False, cf_reason
    return True, ""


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
    bt_bad, bt_reason = _detect_bond_vs_tax_mismatch(t, lead_block)
    if bt_bad:
        return False, bt_reason
    inj_bad, inj_reason = _detect_injected_leader(t, "", title_zh="", lead_para=p_list[0])
    if inj_bad:
        return False, inj_reason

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
    if re.search(r"\bthis\s+score\s+is\s+generated\s+through\s+ai-driven\s+analysis\b", s, re.I):
        return False, "summary_ai_widget_boilerplate"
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
    bt_bad, bt_reason = _detect_bond_vs_tax_mismatch(t, s)
    if bt_bad:
        return False, bt_reason
    inj_bad, inj_reason = _detect_injected_leader(t, s)
    if inj_bad:
        return False, inj_reason
    cf_bad, cf_reason = _detect_counterfactual_or_figure_drop(t, s)
    if cf_bad:
        return False, cf_reason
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


_COUNTRY_CODE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("CN", re.compile(r"\b(?:china|chinese|beijing|pboc|national\s+bureau\s+of\s+statistics|shanghai|shenzhen)\b", re.I)),
    ("JP", re.compile(r"\b(?:japan|japanese|tokyo|boj|bank\s+of\s+japan|nikkei|mizuho|nissan|honda|toyota|ueda)\b", re.I)),
    ("TR", re.compile(r"\b(?:turkey|turkiye|turkish|ankara|lira|hepsiburada|cbrt)\b", re.I)),
    ("RU", re.compile(r"\b(?:russia|russian|moscow|ruble|rouble|kremlin)\b", re.I)),
    ("IR", re.compile(r"\b(?:iran|iranian|tehran)\b", re.I)),
    ("CA", re.compile(r"\b(?:canada|canadian|ottawa|bank\s+of\s+canada|statistics\s+canada|loonie)\b", re.I)),
    ("MX", re.compile(r"\b(?:mexico|mexican|banxico|peso)\b", re.I)),
    ("UK", re.compile(r"\b(?:u\.?k\.?|britain|british|london|bank\s+of\s+england|\bboe\b|gilt|sterling)\b", re.I)),
    ("EU", re.compile(r"\b(?:eurozone|euro\s+area|ecb|european\s+central\s+bank|european\s+bond|bund|simkus|lagarde)\b", re.I)),
    ("KR", re.compile(r"\b(?:south\s+korea|south\s+korean|seoul|bank\s+of\s+korea|\bwon\b)\b", re.I)),
    ("IN", re.compile(r"\b(?:india|indian|mumbai|new\s+delhi|\brbi\b|rupee)\b", re.I)),
    ("SG", re.compile(r"\b(?:singapore|\bmas\b)\b", re.I)),
    ("PK", re.compile(r"\b(?:pakistan|pakistani|state\s+bank\s+of\s+pakistan|\bsbp\b)\b", re.I)),
    ("SC", re.compile(r"\b(?:seychelles)\b", re.I)),
    ("KE", re.compile(r"\b(?:kenya|kenyan|nairobi|lamu)\b", re.I)),
    ("ZA", re.compile(r"\b(?:south\s+africa|south\s+african|\brand\b|\bsarb\b)\b", re.I)),
    ("NG", re.compile(r"\b(?:nigeria|nigerian|abuja|lagos|\bngx\b)\b", re.I)),
    ("SN", re.compile(r"\b(?:senegal|senegalese|dakar)\b", re.I)),
    ("CD", re.compile(r"\b(?:dr\s+congo|democratic\s+republic\s+of\s+(?:the\s+)?congo)\b", re.I)),
    ("QA", re.compile(r"\b(?:qatar|qatari|doha)\b", re.I)),
    ("SA", re.compile(r"\b(?:saudi\s+arabia|saudi|riyadh)\b", re.I)),
    ("AE", re.compile(r"\b(?:u\.?a\.?e\.?|united\s+arab\s+emirates|abu\s+dhabi|dubai)\b", re.I)),
    ("ME", re.compile(r"\b(?:middle\s+east(?:ern)?|strait\s+of\s+hormuz|persian\s+gulf|red\s+sea|gulf\s+waters)\b", re.I)),
    ("UA", re.compile(r"\b(?:ukraine|ukrainian|kyiv)\b", re.I)),
    ("DE", re.compile(r"\b(?:germany|german|berlin|bundesbank)\b", re.I)),
    ("FR", re.compile(r"\b(?:france|french|paris)\b", re.I)),
    ("AU", re.compile(r"\b(?:australia|australian|\brba\b)\b", re.I)),
    ("BR", re.compile(r"\b(?:brazil|brazilian|brasilia)\b", re.I)),
    ("CH", re.compile(r"\b(?:switzerland|swiss|\bsnb\b)\b", re.I)),
    ("TH", re.compile(r"\b(?:thailand|thai|bank\s+of\s+thailand)\b", re.I)),
    ("ID", re.compile(r"\b(?:indonesia|indonesian|bank\s+indonesia)\b", re.I)),
    ("US", re.compile(r"\b(?:u\.?s\.?|united\s+states|american|federal\s+reserve|\bfomc\b|\bfed\b|treasurys?|treasury|wall\s+street|s&p\s*500|nasdaq|dow\s+jones|commerce\s+department|core\s+pce|pce\s+inflation|new[- ]home\s+sales|sec\b|bostic|bessent|powell|mufg\s+sees\s+us)\b", re.I)),
)


def extract_primary_country(
    title: str,
    summary: str = "",
    paragraphs: Optional[Iterable[Any]] = None,
) -> str:
    """Resolve primary ISO-like economy code for strict country-isolated event clustering."""
    t = str(title or "").strip()
    t_low = t.lower()
    if re.search(r"\b(?:global\s+economy|middle\s+east\s+exports?|bitcoin['’]?s?\s+four-year|eurcv\s+to\s+eur|crypto\s+etf\s+boom)\b", t_low):
        return "GLOBAL"
    # Bilateral US vs China headlines anchor to the acting/affected subject before "from"/"with"
    if re.search(r"\bu\.?s\.?\s+firms?\b.*\bchina\b", t_low) or re.search(r"\bus\s+and\s+china\b", t_low):
        return "US"
    if re.search(r"\biran['’]?s?\s+oil\b|\bcrushed\s+iran\b", t_low):
        return "IR"
    if re.search(r"\bindia\s+scores\s+3\s+trade\s+deals\b", t_low):
        return "IN"
    if re.search(r"\bchina\s+fines?\s+japanese\b", t_low):
        return "CN"

    # First check title for earliest country mention (skipping "GLOBAL" fallback words)
    best_code = ""
    best_pos = 10**9
    for code, pat in _COUNTRY_CODE_PATTERNS:
        m = pat.search(t)
        if m and m.start() < best_pos:
            best_pos = m.start()
            best_code = code
    if best_code:
        return best_code

    # Next check summary first sentence (catches WSJ "Key Inflation Measure Hits 3-Year High" -> China CPI!)
    s_first = _first_sentence(summary)
    if s_first:
        # Target UK-listed firms before foreign bidders (e.g. Imperial Brands £30.2bn bid by Altria & Japan Tobacco)
        if re.search(r"\b(?:uk-listed|london-listed|ftse\s*100|bristol-based)\b", s_first, re.I) or "£" in s_first:
            if not re.search(r"\b(?:u\.?s\.?\s+treasury|federal\s+reserve|sec\b)\b", s_first, re.I):
                return "UK"
        best_pos = 10**9
        for code, pat in _COUNTRY_CODE_PATTERNS:
            m = pat.search(s_first)
            if m and m.start() < best_pos:
                best_pos = m.start()
                best_code = code
        if best_code:
            return best_code

    # Finally check lead paragraph head — strip leading wire/media HQ datelines (e.g. 'TOKYO --', 'NEW YORK --', 'LONDON -')
    p_head_raw = str(list(paragraphs or [""])[0] or "")
    p_head = re.sub(r"^\s*[A-Z][A-Za-z\s,\.]{1,26}\s*(?:--+|—|–)\s*", "", p_head_raw)[:240]
    if p_head:
        best_pos = 10**9
        for code, pat in _COUNTRY_CODE_PATTERNS:
            m = pat.search(p_head)
            if m and m.start() < best_pos:
                best_pos = m.start()
                best_code = code
        if best_code:
            return best_code
    return "GLOBAL"


def _parse_impact_clauses(market_impact_en: str) -> Dict[str, float]:
    """Parse directional asset cues clause-by-clause from market_impact_en under US10Y=bond_price."""
    mi = str(market_impact_en or "").strip()
    scores: Dict[str, float] = {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}
    if not mi:
        return scores

    asset_res: Dict[str, re.Pattern[str]] = {
        "OIL": re.compile(r"\b(?:oil|crude|brent|wti|energy\s+prices?)\b", re.I),
        "GOLD": re.compile(r"\b(?:gold|bullion)\b", re.I),
        "DXY": re.compile(r"\b(?:dxy|usd|u\.?s\.?\s*dollar|dollar|greenback)\b", re.I),
        "US10Y": re.compile(r"\b(?:us10y|10-year|treasury\s+yields?|u\.?s\.?\s*yields?|bond\s+yields?|bonds?|treasuries)\b", re.I),
        "SPX": re.compile(r"\b(?:spx|ndx|equit(?:y|ies)|stocks?|risk\s+assets?|risk\s+appetite|risk\s+sentiment)\b", re.I),
        "BTC": re.compile(r"\b(?:btc|bitcoin|crypto(?:currenc(?:y|ies))?|risk\s+assets?|risk\s+appetite)\b", re.I),
        "ETH": re.compile(r"\b(?:eth|ether(?:eum)?|crypto(?:currenc(?:y|ies))?|risk\s+assets?|risk\s+appetite)\b", re.I),
    }
    pos_re = re.compile(
        r"\b(?:boost(?:s|ed|ing)?|support(?:s|ed|ing)?|favor(?:s|ed|ing)?|tailwind(?:s)?|"
        r"benefit(?:s|ed|ing)?|bullish|lift(?:s|ed|ing)?|rally|rallies|strengthen(?:s|ed|ing)?|"
        r"strong(?:er)?\s+(?:u\.?s\.?\s*)?(?:dollar|usd|greenback)|"
        r"safe[- ]haven\s+(?:assets?|flows?|demand|bid)|upside|easing\s+global\s+inflation|"
        r"rate[- ]cut\s+expectations?)\b",
        re.I,
    )
    neg_re = re.compile(
        r"\b(?:weigh(?:s|ed|ing)?\s+on|pressur(?:e|es|ed|ing)|headwind(?:s)?|drag(?:s|ging)?\s+on|"
        r"dampen(?:s|ed|ing)?|bearish|sell[- ]?offs?|tightening\s+headwinds?|valuation\s+pressure|"
        r"downside|weaken(?:s|ed|ing)?|drop(?:s|ped)?|fall(?:s|ing)?|lower\s+risk)\b",
        re.I,
    )
    yield_up_re = re.compile(
        r"\b(?:(?:support(?:s|ing)?|boost(?:s|ing)?)\s+(?:the\s+)?(?:usd\s+and\s+)?(?:us10y|u\.?s\.?|treasury)\s+yields?|"
        r"yields?\s+(?:higher|up|rise|rising|surge|climb)|higher\s+(?:us10y|treasury|bond)?\s*yields?|"
        r"pushed\s+treasury\s+yields?\s+higher|dampen(?:s|ing)?\s+(?:aggressive\s+)?(?:fed\s+)?rate[- ]cut)\b",
        re.I,
    )
    yield_down_re = re.compile(
        r"\b(?:yields?\s+(?:fall|falling|drop|dropping|lower|decline|ease)|lower\s+(?:treasury\s+)?yields?|"
        r"drive\s+down\s+treasury\s+yields?|bond\s+rally)\b",
        re.I,
    )

    clauses = re.split(
        r"(?:\.\s+|;\s+|,\s+(?:while|whereas|but|which\s+may|creating|potentially\s+dampening|"
        r"exerting|limiting|offset\s+by|putting|pushing|driving|dragging|lifting|boosting)\b|\bwhile\b|\bthough\b)",
        mi,
        flags=re.I,
    )
    for cl in clauses:
        cl = cl.strip()
        if len(cl) < 8:
            continue
        if re.search(r"\b(?:negligible|no\s+direct|minimal\s+immediate|limited\s+direct|intact)\b", cl, re.I):
            continue
        is_hedged = bool(re.search(r"\b(?:may\s+create|may\s+weigh|potentially|indirect(?:ly)?|could\s+cause|short-term\s+tightening|slightly\s+dampen|neutral\s+to\s+slightly)\b", cl, re.I))
        cl_mag = 0.20 if re.search(r"\b(?:slightly\s+dampen|neutral\s+to\s+slightly)\b", cl, re.I) else (0.28 if is_hedged else 0.45)
        # Strip 'non-USD' / 'ex-USD' / 'non-dollar' before checking DXY polarity so "weigh on non-USD currencies" never flips DXY negative!
        cl_dxy_clean = re.sub(r"\b(?:non|ex)[-\s]?(?:u\.?s\.?\s*dollar|usd|dollar)\b", "foreign_fx", cl, flags=re.I)
        # Explicit strong dollar / Fed rate-hike wording inside a clause is strictly bullish for DXY
        if re.search(r"\bstrong(?:er)?\s+(?:u\.?s\.?\s*)?(?:dollar|greenback|usd)\b", cl_dxy_clean, re.I) and re.search(r"\bweigh(?:s|ed|ing)?\s+on\s+foreign_fx|\bforeign_fx\b", cl_dxy_clean, re.I):
            scores["DXY"] += cl_mag
        # Special handling for US10Y yield direction -> inverted bond price direction
        if asset_res["US10Y"].search(cl):
            if yield_up_re.search(cl):
                scores["US10Y"] -= cl_mag
            elif yield_down_re.search(cl):
                scores["US10Y"] += cl_mag
        has_pos = bool(pos_re.search(cl))
        has_neg = bool(neg_re.search(cl))
        if has_pos == has_neg:
            continue
        pol = 1.0 if has_pos else -1.0
        for asset, pat in asset_res.items():
            if asset == "US10Y":
                continue
            target_cl = cl_dxy_clean if asset == "DXY" else cl
            if not pat.search(target_cl):
                continue
            # Do not mark safe-haven gold negative just because a clause says "weigh on risk assets"
            if asset == "GOLD" and pol < 0 and not re.search(r"\b(?:gold|bullion)\b", cl, re.I):
                continue
            # Do not let a pure strong-dollar phrase already credited to DXY get flipped negative by "weigh on non-USD"
            if asset == "DXY" and pol < 0 and re.search(r"\bstrong(?:er)?\s+(?:u\.?s\.?\s*)?(?:dollar|greenback|usd)\b", target_cl, re.I):
                scores["DXY"] += cl_mag
                continue
            scores[asset] += cl_mag * pol
    return scores


def enforce_asset_sentiment_invariants(
    scores: Dict[str, float],
    title: str,
    summary: str = "",
    market_impact_en: str = "",
    primary_country: str = "",
    blocked: bool = False,
) -> Dict[str, float]:
    """Post-condition assertions preventing sign inversions, template bugs & isolated-stock DXY pollution."""
    out = {k: max(-1.0, min(1.0, round(float(scores.get(k) or 0.0), 2))) for k in CANONICAL_ASSET_SENTIMENT_KEYS}
    if blocked:
        return {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}

    t_low = str(title or "").lower()
    s_low = str(summary or "").lower()
    mi_low = str(market_impact_en or "").lower()
    ts_low = f"{t_low} {s_low}"

    # 1. Neutral "steady ahead of U.S. data" waiting headline -> near zero across all assets
    if re.search(r"\b(?:steady|little\s+changed|flat|unchanged|muted)\b.{0,55}\b(?:ahead\s+of|await(?:s|ing)?)\b", t_low):
        for k in CANONICAL_ASSET_SENTIMENT_KEYS:
            if abs(out[k]) > 0.10:
                out[k] = 0.0
        return out

    # 2. Falling oil / returning exports / lower oil prices -> OIL must NOT be positive (exclude oil *revenue* falls!)
    oil_bearish = bool(
        (
            re.search(r"\b(?:oil|crude|brent)\s+(?:prices?|futures?)\b.{0,25}\b(?:to\s+fall|fall|falls|falling|drop|plunge|lower)\b", t_low)
            or re.search(r"\b(?:lower\s+oil\s+prices?|exports?\s+return|supply\s+glut)\b", f"{t_low} {mi_low}")
        )
        and not re.search(r"\b(?:blockade|crushed\s+.*exports?|embargo|sanctions?|supply\s+shock|tight\s+energy\s+supplies|revenue)\b", f"{t_low} {mi_low}")
    )
    if oil_bearish and out["OIL"] >= 0.0:
        out["OIL"] = -0.25

    # 3. Safe-haven gold explicitly boosted in market_impact_en -> GOLD must NOT be negative
    if re.search(r"\b(?:boost(?:s|ing)?|support(?:s|ing)?)\s+safe[- ]haven\s+(?:assets?|flows?|demand)\s+like\s+gold\b|\bsafe[- ]haven\s+assets?\s+like\s+gold\b", mi_low) and not re.search(r"\b(?:weigh|pressure)\s+on\s+gold\b", mi_low):
        if out["GOLD"] < 0.0:
            out["GOLD"] = 0.25

    # 4. Isolated single-company delisting / local M&A / local ADR -> DXY must be 0.0
    is_isolated_corp = bool(
        re.search(r"\b(?:delist(?:ing|ed)?|deregister|leaving\s+nasdaq|buyout\s+fund|leveraged\s+buyout|minority\s+shareholders?|free\s+float\s+compliance)\b", ts_low)
        and not re.search(r"\b(?:central\s+bank|federal\s+reserve|fomc|sovereign|treasury|currency\s+crisis)\b", t_low)
    )
    if is_isolated_corp:
        out["DXY"] = 0.0
        out["US10Y"] = 0.0
        out["BTC"] = 0.0
        out["ETH"] = 0.0

    # 5. Rate-cut expectations (not 'dampen rate cut bets') -> DXY <= 0 and US10Y >= 0 (bond price convention)
    is_rate_cut_story = bool(
        re.search(r"\b(?:on\s+fed\s+rate\s+cuts?|rate[- ]cut(?:s)?|pivot\s+to\s+rate\s+cuts?|cuts?\s+interest\s+rates?|dovish)\b", ts_low)
        and not re.search(r"\b(?:dampen(?:s|ing)?|push(?:es|ing)?\s+back|trim(?:s|ming)?|fade|less\s+likely|rule\s+out|rate[- ]hike|hike\s+expectations?)\b", f"{t_low} {mi_low}")
    )
    if is_rate_cut_story:
        if out["DXY"] > 0.0:
            out["DXY"] = -round(abs(out["DXY"]), 2)
        if out["US10Y"] < 0.0:
            out["US10Y"] = round(abs(out["US10Y"]), 2)

    # 6. Hawkish/hot US inflation with US10Y bond price falling (< -0.25) -> counter-intuitive DXY < -0.25 without dovish reversal is a phrasing conflict
    if (
        primary_country in ("", "US")
        and out["US10Y"] < -0.25
        and out["DXY"] < -0.25
        and re.search(r"\b(?:inflation|pce|cpi|hawkish|rate[- ]hike|tighter\s+liquidity)\b", ts_low)
        and not re.search(r"\b(?:dovish|rate[- ]cut|dollar\s+falls?\s+despite|safe[- ]haven\s+reversal|recession\s+fears?)\b", ts_low)
    ):
        out["DXY"] = 0.0

    # 7. Explicit "strong dollar ... weigh on non-USD" must NEVER yield negative DXY
    if (
        re.search(r"\bstrong(?:er)?\s+(?:u\.?s\.?\s*)?(?:dollar|greenback|usd)\b", mi_low)
        and re.search(r"\b(?:non|ex)[-\s]?(?:u\.?s\.?\s*dollar|usd|dollar)\b", mi_low)
        and out["DXY"] < 0.0
    ):
        out["DXY"] = round(abs(out["DXY"]), 2)

    return out


def compute_asset_sentiment(
    title: str,
    summary: str,
    paragraphs: Optional[Iterable[Any]],
    sentiment: str,
    sentiment_score: float,
    related_assets: Iterable[str],
    ai_asset_sentiment: Optional[Dict[str, Any]] = None,
    blocked: bool = False,
    market_impact_en: str = "",
    impact_level: str = "medium",
    evidence_tier: str = "HARD_FACT",
    primary_country: str = "",
) -> Dict[str, float]:
    """Compute clause-aware, scaled per-asset PRICE directional sentiment map (no template cloning / no scalar broadcast)."""
    out: Dict[str, float] = {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}
    if blocked:
        return out

    t_low = str(title or "").lower()
    s_low = str(summary or "").lower()
    mi_low = str(market_impact_en or "").lower()
    tier_u = str(evidence_tier or "HARD_FACT").upper()
    if tier_u == "NOISE":
        return out

    # Neutral waiting-for-data / pre-event week-ahead preview short-circuit
    if re.search(r"\b(?:steady|little\s+changed|flat|unchanged|muted)\b.{0,55}\b(?:ahead\s+of|await(?:s|ing)?)\b", t_low):
        return out
    if tier_u == "PRICE_RECAP" and _PREVIEW_WRAP_TITLE_RE.search(t_low):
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
        return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country, blocked=False)

    p_head = " ".join(str(p or "") for p in list(paragraphs or [])[:3]).lower()
    blob = f"{t_low} {s_low} {p_head}"
    base = max(-1.0, min(1.0, float(sentiment_score or 0.0)))
    tier_mult = {"HARD_FACT": 1.0, "POLICY_GUIDANCE": 0.85, "DEVELOPING_REPORT": 0.78, "ANALYST_CALL": 0.58, "PRICE_RECAP": 0.45}.get(tier_u, 0.75)
    imp_mult = {"high": 1.0, "medium": 0.74, "low": 0.45}.get(str(impact_level or "medium").lower(), 0.74)
    strength = round(max(0.18, min(0.85, (0.35 + 0.55 * abs(base)) * tier_mult * imp_mult)), 2)

    # 1. Oil supply shock (blockade / sanctions / outage) — strictly excludes returning exports / falling-price forecasts
    if (
        re.search(r"\b(?:oil|crude|brent|wti|opec)\b", t_low)
        and re.search(r"\b(?:blockade|crushed\s+.*exports?|embargo|sanctions?|supply\s+shock|output\s+cut|production\s+cut|refiner(?:y|ies)\s+attack|hormuz)\b", blob)
        and not re.search(r"\b(?:to\s+fall|exports?\s+return|de-escalation|repairs?|glut|surplus)\b", t_low)
    ):
        out["OIL"] = round(min(0.85, max(0.55, 0.90 * strength)), 2)
        out["GOLD"] = round(0.40 * strength, 2)
        out["DXY"] = round(0.20 * strength, 2)
        out["SPX"] = -round(0.35 * strength, 2)
        out["US10Y"] = -round(0.22 * strength, 2)
        return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country)

    # 2. Oil supply return / falling oil forecast -> OIL strictly negative (never trigger on oil *revenue* drops!)
    if (
        re.search(r"\b(?:oil|crude|brent|wti)\s+(?:prices?|futures?)\b", f"{t_low} {s_low}")
        and not re.search(r"\brevenue\b", t_low)
        and re.search(
            r"\b(?:to\s+fall|prices?\s+fall|lower\s+oil|exports?\s+return|supply\s+glut|output\s+rise|de-escalation)\b",
            f"{t_low} {s_low}",
        )
    ):
        out["OIL"] = -round(max(0.18, 0.75 * strength), 2)
        out["US10Y"] = round(0.20 * strength, 2)
        out["DXY"] = -round(0.15 * strength, 2)
        out["BTC"] = round(0.20 * strength, 2)
        out["ETH"] = round(0.20 * strength, 2)
        return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country)

    # 3. Isolated corporate delisting / local M&A / compliance story -> do NOT spill into macro DXY/US10Y/BTC/ETH
    if re.search(r"\b(?:delist(?:ing|ed)?|deregister|leaving\s+nasdaq|buyout\s+fund|leveraged\s+buyout|minority\s+shareholders?|free\s+float\s+compliance)\b", f"{t_low} {s_low}") and not re.search(
        r"\b(?:central\s+bank|federal\s+reserve|fomc|sovereign|treasury)\b", t_low
    ):
        if primary_country in ("", "US") or "nasdaq" in t_low:
            out["SPX"] = round(0.20 * (1.0 if base > 0 else -1.0) * tier_mult, 2) if abs(base) >= 0.1 else 0.0
        return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country)

    # 4. Buy-bonds / safe-haven bond buying
    if re.search(r"\b(?:buy\s+bonds?|bonds?\s+again|portfolio\s+protection|bond[- ]buying|safe\s+haven\s+in\s+bonds?)\b", t_low):
        out["US10Y"] = round(0.60 * strength, 2)
        out["SPX"] = -round(0.15 * strength, 2)
        out["GOLD"] = round(0.22 * strength, 2)
        return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country)

    # 5. US-China trade truce extension (title-anchored, excluding fear/restrictions)
    if re.search(r"\btrade\s+truce\b", t_low) and re.search(r"\b(?:agree|extend|extension|six-month|6-month)\b", t_low) and not re.search(r"\b(?:fear|restrict|ban|threat|tested|fragile|collapse|end)\b", t_low):
        out["SPX"] = round(0.65 * strength, 2)
        out["BTC"] = round(0.50 * strength, 2)
        out["ETH"] = round(0.50 * strength, 2)
        out["GOLD"] = -round(0.22 * strength, 2)
        out["DXY"] = -round(0.15 * strength, 2)
        return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country)

    # 6. Clause-level parsing of market_impact_en (handles GDP, rare earths, PCE, Russia oil revenue, ETF shakeout, MUFG rate cuts!)
    clause_scores = _parse_impact_clauses(market_impact_en)
    if any(abs(v) > 0.01 for v in clause_scores.values()):
        for k, raw_v in clause_scores.items():
            if abs(raw_v) <= 0.01:
                continue
            pol = 1.0 if raw_v > 0 else -1.0
            # Scale uniquely per article using strength + asset-level clause weight
            weight = min(1.35, max(0.55, abs(raw_v) / 0.45))
            out[k] = round(pol * min(0.85, max(0.12, strength * weight * 0.72)), 2)

    # 7. Title-anchored macro polarity supplements (when market_impact_en was empty or omitted a key asset)
    if not any(abs(v) > 0.01 for v in out.values()):
        if re.search(r"\b(?:on\s+fed\s+rate\s+cuts?|rate[- ]cut(?:s)?|cuts?\s+.*rate|dovish|easing\s+cycle)\b", t_low) and not re.search(r"\b(?:dampen|hike|tighten)\b", t_low):
            out["US10Y"] = round(0.65 * strength, 2)
            out["DXY"] = -round(0.55 * strength, 2)
            out["SPX"] = round(0.55 * strength, 2)
            out["BTC"] = round(0.55 * strength, 2)
            out["ETH"] = round(0.55 * strength, 2)
            out["GOLD"] = round(0.45 * strength, 2)
        elif (
            re.search(r"\b(?:fed|fomc|u\.?s\.?\s*inflation|core\s+pce|pce\s+inflation|favored\s+inflation|preferred\s+inflation|sticky\s+us\s+inflation)\b", f"{t_low} {s_low}")
            and re.search(r"\b(?:rate\s+hike|hike\s+expectations?|hawkish|sticky\s+.*inflation|elevated|three-year\s+high|3-year\s+high|keeps\s+fed\s+on\s+track)\b", f"{t_low} {s_low}")
            and primary_country in ("", "US", "GLOBAL")
        ):
            out["DXY"] = round(0.65 * strength, 2)
            out["US10Y"] = -round(0.65 * strength, 2)
            out["SPX"] = -round(0.50 * strength, 2)
            out["BTC"] = -round(0.48 * strength, 2)
            out["ETH"] = -round(0.48 * strength, 2)
            out["GOLD"] = -round(0.24 * strength, 2)
        elif re.search(r"\brare\s+earths?\b", t_low) and re.search(r"\b(?:fear|restrict|ban|curb)\b", t_low):
            out["GOLD"] = round(0.45 * strength, 2)
            out["SPX"] = -round(0.55 * strength, 2)
        elif re.search(r"\b(?:tight\s+energy\s+supplies|oil\s+revenue|refinery\s+attack)\b", f"{t_low} {s_low}") and re.search(r"\b(?:oil|crude|brent)\b", f"{t_low} {s_low}"):
            out["OIL"] = round(0.42 * strength, 2)
        elif re.search(r"\b(?:crypto|bitcoin|btc|ethereum|eth)\b", t_low) and abs(base) >= 0.15:
            out["BTC"] = round(base * tier_mult * 0.75, 2)
            if re.search(r"\b(?:crypto|ethereum|eth|etf)\b", t_low):
                out["ETH"] = round(base * tier_mult * 0.70, 2)
    else:
        # Ensure US-macro hawkish/dovish alignment when market_impact_en mentions safe-haven or US-China trade tensions
        if re.search(r"\b(?:on\s+fed\s+rate\s+cuts?|rate[- ]cuts?)\b", t_low) and not re.search(r"\b(?:dampen|hike)\b", f"{t_low} {mi_low}"):
            if out["US10Y"] == 0.0:
                out["US10Y"] = round(0.48 * strength, 2)
            if out["DXY"] == 0.0:
                out["DXY"] = -round(0.40 * strength, 2)

    return enforce_asset_sentiment_invariants(out, title, summary, market_impact_en, primary_country)


# Strict authorship-anchored issuer patterns (country/agency explicit, NO bare 'finance ministry', NO passing Fed/SEC mentions)
_ISSUER_ENTITY_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Goldman Sachs Asset Management", re.compile(r"\bgoldman\s+sachs\s+asset\s+management|\bgsam\b", re.I)),
    ("Goldman Sachs", re.compile(r"\bgoldman\s+sachs|\bgoldman\s+traders\b", re.I)),
    ("MUFG", re.compile(r"\bmufg\b|\bmitsubishi\s+ufj\b", re.I)),
    ("Bloomberg Economics", re.compile(r"\bbloomberg\s+economics\b", re.I)),
    ("Wall Street Banks", re.compile(r"\bwall\s+street\s+banks?\s+forecast\b", re.I)),
    ("JPMorgan", re.compile(r"\bjpmorgan|jp\s+morgan\b", re.I)),
    ("Morgan Stanley", re.compile(r"\bmorgan\s+stanley\b", re.I)),
    ("Bank of America", re.compile(r"\bbank\s+of\s+america|\bbofa\b", re.I)),
    ("Citigroup", re.compile(r"\bcitigroup|\bcitibank\b", re.I)),
    ("BlackRock", re.compile(r"\bblackrock\b", re.I)),
    ("DTCC / CME Group", re.compile(r"\bdtcc\b.*\bcme\b|\bcme\b.*\bdtcc\b", re.I)),
    ("Ethereum Foundation", re.compile(r"\bethereum\s+foundation\b", re.I)),
    ("World Liberty Financial", re.compile(r"\bworld\s+liberty\s+financial\b", re.I)),
    ("U.S. Commerce Department", re.compile(r"\b(?:u\.?s\.?\s+)?commerce\s+department\b|\bbureau\s+of\s+economic\s+analysis\b|\bbea\b", re.I)),
    ("China National Bureau of Statistics", re.compile(r"\bnational\s+bureau\s+of\s+statistics\b|\bnbs\b", re.I)),
    ("Statistics Canada", re.compile(r"\bstatistics\s+canada\b", re.I)),
    ("State Bank of Pakistan", re.compile(r"\bstate\s+bank\s+of\s+pakistan|\bsbp\b", re.I)),
    ("Central Bank of Seychelles", re.compile(r"\bseychelles\s+central\s+bank\b", re.I)),
    ("Bank of Canada", re.compile(r"\bbank\s+of\s+canada|\bboc\b", re.I)),
    ("Bank of England", re.compile(r"\bbank\s+of\s+england|\bboe\b", re.I)),
    ("Bank of Japan", re.compile(r"\bbank\s+of\s+japan|\bboj\b", re.I)),
    ("European Central Bank", re.compile(r"\beuropean\s+central\s+bank|\becb\b", re.I)),
    ("People's Bank of China", re.compile(r"\bpeople['’]s\s+bank\s+of\s+china|\bpboc\b", re.I)),
    ("U.S. Treasury", re.compile(r"\b(?:u\.?s\.?\s+)?treasury\s+secretary|scott\s+bessent|\bu\.?s\.?\s+treasury\b(?!\s+(?:yields?|bonds?|bills?|notes?|futures?|auctions?|market|sell-?off|rally|liquidations?|sales?|prices?|holdings?|debt|securities?|etfs?|curve|spreads?))|\btreasury\s+(?:department|says|said|announced)\b", re.I)),
    ("China Finance Ministry", re.compile(r"\bchina['’]?s?\s+finance\s+ministry\b|\bministry\s+of\s+finance\s+of\s+china\b", re.I)),
    ("Japan Finance Ministry", re.compile(r"\bjapan(?:['’]s)?\s+finance\s+ministry\b|\bministry\s+of\s+finance\s+(?:of\s+)?japan\b", re.I)),
    ("Russia Finance Ministry", re.compile(r"\brussia(?:['’]s)?\s+finance\s+ministry\b|\bministry\s+of\s+finance\s+(?:of\s+)?russia\b", re.I)),
    ("Thailand Commerce Ministry", re.compile(r"\bthailand['’]?s?\s+commerce\s+ministry\b|\bthai\s+commerce\s+ministry\b", re.I)),
    ("Bank of Thailand", re.compile(r"\bbank\s+of\s+thailand\b|\bbot\b(?=\s+(?:kept|keeps|held|holds|raised|cut|upgraded|rate))", re.I)),
    ("China Commerce Ministry", re.compile(r"\bchina(?:['’]s)?\s+commerce\s+ministry\b|\bcommerce\s+ministry\s+(?:said|vowed|warned|announced)\b", re.I)),
    ("U.S. Congress", re.compile(r"\bu\.?s\.?\s+(?:senate|house|congress)\s+(?:passed|passes|voted|approved|bill)\b|\bcongressional\s+legislation\b", re.I)),
    ("OPEC", re.compile(r"\bopec\+?\b", re.I)),
    # Active-action patterns prevent passing mentions of "Fed" or "SEC" from hijacking authorship
    ("Federal Reserve", re.compile(r"\b(?:federal\s+reserve|fomc)\s+(?:left|held|raised|cut|said|released|signals?|decided|voted|minutes)\b|\b(?:powell|bostic)\s+(?:said|says|warned|stated)\b", re.I)),
    ("SEC", re.compile(r"\b(?:sec|securities\s+and\s+exchange\s+commission)\s+(?:charged|sued|approved|rejected|announced|proposed|ordered|fined|adopted)\b", re.I)),
)


def extract_issuer_entity(item: Dict[str, Any], ai_issuer: str = "") -> str:
    """Return original data/policy/forecast issuer entity, or empty string when undetermined (never guess outlet/Fed/SEC)."""
    if item.get("summary_mismatch_blocked"):
        return ""
    title = str(item.get("title_en") or item.get("title") or "")
    summary = str(item.get("summary_en") or "")
    paras = item.get("paragraphs") or []
    src = str(item.get("source") or "").strip()

    # Check title + summary first so data agencies (Commerce Dept / NBS / MUFG) outrank passing Fed/SEC references
    head_ts = f"{title} {summary}"
    for name, pat in _ISSUER_ENTITY_PATTERNS:
        if pat.search(head_ts):
            return name
    # Also check first 2 paragraphs for attribution lines
    p_head = " ".join(str(p or "") for p in paras[:2])
    if p_head:
        for name, pat in _ISSUER_ENTITY_PATTERNS:
            if pat.search(p_head):
                return name
        if item.get("primary_country") == "TH" and re.search(r"\bcommerce\s+ministry\b", f"{head_ts} {p_head}", re.I):
            return "Thailand Commerce Ministry"
        if item.get("primary_country") == "CN" and re.search(r"\bfinance\s+ministry\b", f"{head_ts} {p_head}", re.I):
            return "China Finance Ministry"
        if item.get("primary_country") == "US" and re.search(r"\b(?:the\s+)?treasury\s+(?:said|says|announced|reported)\b", f"{head_ts} {p_head}", re.I):
            return "U.S. Treasury"
    # Accept Gemini issuer only if non-generic, not equal to news outlet, and not passing Fed/SEC guess
    cand = str(ai_issuer or "").strip()[:80]
    if cand and cand.lower() not in {src.lower(), "wire", "unknown", "federal reserve", "sec", "japan finance ministry"}:
        return cand
    return ""


_BACKDROP_SPLIT_RE = re.compile(
    r"(?<=[.!?])\s+(?=(?:Meanwhile|Separately|In\s+a\s+separate|At\s+the\s+same\s+time|"
    r"Elsewhere|On\s+a\s+separate\s+note|In\s+other\s+news|In\s+unrelated)\b[,:]?\s+)",
    re.I,
)


_UNRELATED_REPORTS_RE = re.compile(
    r"\s*(?:Meanwhile|Separately|Elsewhere|In\s+other\s+news|In\s+unrelated\s+news)[,:]?\s+"
    r"unrelated\s+(?:reports?|headlines?|stories?|articles?)\b.*$",
    re.I | re.S,
)


def _strip_verbatim_title_paras(paras: Iterable[Any], title: str) -> List[str]:
    """Drop scraped subheadings/lines that repeat the headline verbatim."""
    norm_t = re.sub(r"[^a-z0-9]+", " ", str(title or "").lower()).strip()
    out: List[str] = []
    for raw_p in paras or []:
        p = str(raw_p or "").strip()
        if not p:
            continue
        if norm_t and len(norm_t) >= 18:
            norm_p = re.sub(r"[^a-z0-9]+", " ", p.lower()).strip()
            if norm_p == norm_t:
                continue
        out.append(p)
    return out


def split_primary_event_and_backdrop(summary_en: str) -> Tuple[str, str]:
    """Split summary_en into (primary_event_summary, macro_backdrop_note) at contrast/backdrop transitions."""
    s = _UNRELATED_REPORTS_RE.sub("", str(summary_en or "")).strip()
    if not s:
        return "", ""
    parts = _BACKDROP_SPLIT_RE.split(s, maxsplit=1)
    if len(parts) == 2 and len(parts[0].strip()) >= 25:
        backdrop = _UNRELATED_REPORTS_RE.sub("", parts[1]).strip()
        return parts[0].strip(), backdrop
    return s, ""


_BILL_MENTION_RE = re.compile(r"\b(?:bill|bills|legislation|act\b|export[- ]control\s+bill|chip[- ]export\s+bill)\b", re.I)


def extract_bill_status(
    title: str,
    summary: str = "",
    paragraphs: Optional[Iterable[Any]] = None,
) -> Tuple[str, List[str]]:
    """Classify legislative status strictly (proposed/weighing/passed_house/passed_senate/enacted) and flag rewrite conflicts."""
    t = str(title or "")
    s = str(summary or "")
    p_head = " ".join(str(p or "") for p in list(paragraphs or [])[:8])
    src_blob = f"{t} {p_head}"
    full_blob = f"{t} {s} {p_head}"
    if not _BILL_MENTION_RE.search(full_blob):
        return "", []

    flags: List[str] = []
    # Check title + body (ground truth) for legislative stage
    src_low = src_blob.lower()
    t_low = t.lower()
    awaits_sig = bool(re.search(r"\b(?:awaits?\s+(?:a\s+)?signature|awaiting\s+(?:trump|presidential)\s+signature|may\s+veto|could\s+derail|veto\s+threat)\b", src_low))
    if re.search(r"\b(?:signed\s+into\s+law|enacted\s+into\s+law|became\s+law)\b", src_low) and not awaits_sig:
        status = "enacted"
    elif re.search(
        r"\b(?:senate\s+(?:passes|passed|approves|approved)|congress\s+(?:passes|passed|approves|approved)|"
        r"congress\s+acted\b.{0,50}\bclamp\s+down|unanimous\s+(?:chip[- ]export\s+)?bill|awaits?\s+(?:a\s+)?signature)\b",
        src_low,
    ):
        status = "passed_senate"
    elif re.search(r"\bhouse\s+(?:passes|passed|approves|approved)\b", src_low):
        status = "passed_house"
    elif re.search(r"\b(?:weighs?|mulls?|considers?|considering|moves?\s+to\s+restrict|in\s+talks\s+over)\b", src_low) and (
        re.search(r"\b(?:weighs?|mulls?|considers?|considering|moves?\s+to\s+restrict)\b", t_low)
        or not re.search(r"\b(?:passes|passed|approves|approved)\b", src_low)
    ):
        status = "weighing"
    elif re.search(r"\b(?:proposed?|draft(?:ed)?|introduced?|unveiled?|seeks?\s+to\s+shape|proposing)\b", src_low):
        status = "proposed"
    else:
        status = ""

    # Detect false summary rewrite claiming passed/enacted when source is only proposed/weighing
    sum_low = s.lower()
    sum_claims_passed = bool(re.search(r"\b(?:to\s+pass\s+new\s+legislation|passed\s+(?:a\s+|the\s+|new\s+)?(?:bill|legislation|law)|signed\s+into\s+law|enacted)\b", sum_low))
    if status in ("proposed", "weighing") and sum_claims_passed:
        flags.append("bill_status_conflict")
    elif status == "passed_senate" and re.search(r"\b(?:signed\s+into\s+law|enacted\s+into\s+law)\b", sum_low):
        flags.append("bill_status_conflict")
    return status, flags


_NON_TRADABLE_OUTLOOK_RE = re.compile(
    r"(?:\bwhat\s+could\b.{0,65}\bin\s+20\d{2}\?|"
    r"\bfaces?\s+a\s+major\s+test\s+in\s+20\d{2}\b|"
    r"\b(?:scenarios?|risks?)\s+that\s+could\s+(?:upend|knock|derail|reshape)\b|"
    r"\bexplored?\s+(?:\w+|\d+)\s+scenarios?\b)",
    re.I,
)
_DIRECTIONAL_BANK_CALL_RE = re.compile(
    r"\b(?:oil\s+prices?\s+to\s+(?:fall|rise)\s+in\s+20\d{2}|"
    r"(?:mufg|goldman\s+sachs|morgan\s+stanley|jpmorgan|citigroup|bank\s+of\s+america)\s+(?:sees?|forecasts?|expects?|projects?)\b.{0,40}\b\d+(?:\.\d+)?%?)",
    re.I,
)


def is_non_tradable_outlook(
    title: str,
    summary: str = "",
    is_forecast_or_scenario: bool = False,
    flags: Optional[Iterable[str]] = None,
) -> bool:
    """Identify multi-scenario / cycle-test / open-ended 2027+ outlook pieces that must carry 0.0 tradable sentiment."""
    t = str(title or "").strip()
    s = str(summary or "").strip()
    if re.search(r"\b(?:grew\s+at|rose\s+\d+(?:\.\d+)?%|fell\s+\d+(?:\.\d+)?%|holds?\s+.*rate\s+at|left\s+rates?\s+unchanged|minutes\s+show)\b", t, re.I):
        return False
    if _NON_TRADABLE_OUTLOOK_RE.search(f"{t} {s}"):
        return True
    if any(str(f) == "mixed_fact_and_forecast" for f in (flags or ())):
        return True
    if is_forecast_or_scenario and not _DIRECTIONAL_BANK_CALL_RE.search(t):
        return True
    return False


_PREVIEW_WRAP_TITLE_RE = re.compile(
    r"(?:\bwall[- ]st(?:reet)?[- ]week[- ]ahead\b|\bweek\s+ahead\b|\bto\s+watch\s+next\s+week\b|"
    r"\binvestors?\s+(?:eye|await|watch|brace|look\s+ahead)\b|"
    r"\b(?:markets?|traders?)\s+(?:eye|await|watch|brace|look\s+ahead)\b|"
    r"\bahead\s+of\s+(?:fed|fomc|ecb|boj|boe|pboc|cpi|pce|ppi|jobs|payrolls?|minutes|data|decision|next\s+week)\b|"
    r"\bto\s+close\s+out\s+(?:a\s+)?volatile\b)",
    re.I,
)
_NON_MARKET_IMPACT_RE = re.compile(
    r"(?:\bbiographical\s+(?:anecdote|travel\s+review)\b|\bhuman[- ]interest\s+(?:story|anecdote|feature)\b|"
    r"\bpersonal\s+(?:travel|flight|hotel|cabin|product)\s+review\b|"
    r"\bno\s+relevance\s+to\s+macro(?:economics?)?\b|\bno\s+macro-?financial\s+or\s+trading\s+significance\b|"
    r"\bzero\s+(?:financial\s+|macro\s+)?(?:market\s+)?impact\b|"
    r"\bno\s+direct\s+macro,?\s*fx,?\s*(?:or\s+)?crypto\s+market\s+drivers\b|"
    r"\bno\s+direct\s+(?:price|material|actionable|trading|financial)\s+impact\b|"
    r"\bno\s+direct\s+actionable\s+trading\s+impact\b|"
    r"\bnegligible\s+direct\s+impact\s+(?:on\s+(?:short-?term|current|broad(?:er)?|major|overall|market|macro|financial|asset|price)|for\s+(?:major|market|macro|short-?term))\b|"
    r"\bthought\s+experiments?\b|\blisticle\b|\bretrospective\s+review\b|"
    r"\blong[- ]term\s+structural\s+implications\s+for\s+the\s+housing\s+market\b)",
    re.I,
)
_POLICY_AUTHORITY_RE = re.compile(
    r"\b(?:ecb|fed|fomc|boj|boe|pboc|boc|rba|snb|central\s+bank|policymaker|governing\s+council|"
    r"governor|bostic|simkus|moulin|stournaras|powell|lagarde|ueda|kashkari|waller|barkin|daly|"
    r"williams|schmid|nagel|villeroy|schnabel|lane|"
    r"national\s+team|central\s+huijin|stock\s+market\s+group|"
    r"finance\s+ministry|ministry\s+of\s+finance|commerce\s+ministry|treasury\s+department|"
    r"state\s+council|cabinet|fiscal\s+work\s+conference|white\s+house)\b",
    re.I,
)
_EXPLORATORY_NON_FINAL_RE = re.compile(
    r"\b(?:in\s+discussions?|in\s+talks|no\s+final\s+agreements?\b|weighs?|weighing|mulls?|mulling|"
    r"considers?|considering|exploring|could\s+more\s+than|plans?\s+to|eyes?\s+\$?\d|targets?\s+a\s+total)\b",
    re.I,
)
_FINALIZED_FACT_RE = re.compile(
    r"\b(?:signed\s+into\s+law|enacted|passed\s+(?:the\s+|a\s+)?bill|approved\s+the\s+merger|"
    r"left\s+(?:interest\s+)?rates?\s+unchanged|holds?\s+(?:key\s+|benchmark\s+)?(?:interest\s+|policy\s+)?rate\s+at|"
    r"cut(?:s)?\s+(?:key\s+)?rates?\s+by|raised?\s+(?:key\s+)?rates?\s+by|hiked?\s+(?:key\s+)?rates?\s+by|"
    r"decided\s+to\s+(?:cut|raise|hike|hold)|filed\s+(?:its\s+)?(?:drhp|ipo|s-1|prospectus)|"
    r"trade\s+deficit\s+widened|imports?\s+surg(?:ed|ing)|hit\s+records?|"
    r"data\s+(?:showed|released)|reported\s+q[1-4]|official\s+(?:data|reading))\b",
    re.I,
)
_ASSET_EVIDENCE_RES: Dict[str, re.Pattern[str]] = {
    "OIL": re.compile(r"\b(?:oil|crude|brent|wti|opec|refiner(?:y|ies)|petroleum|diesel|gasoline|lng|fuel|barrels?)\b", re.I),
    "GOLD": re.compile(r"\b(?:gold|bullion|xau|precious\s+metals?)\b", re.I),
    "DXY": re.compile(r"\b(?:dxy|usd|u\.?s\.?\s*dollar|dollar|greenback|fed|fomc|treasury|rate\s+(?:cut|hike)|baht|fx|forex|currenc(?:y|ies))\b", re.I),
    "US10Y": re.compile(r"\b(?:us10y|10-year|2-year|treasur(?:y|ies)|bond\s+yields?|yields?|fed|fomc|pce|cpi|gdp|fiscal)\b", re.I),
    "SPX": re.compile(r"\b(?:s&p\s*500|spx|wall\s+street|u\.?s\.?\s*stocks?|stocks?|equit(?:y|ies)|ipo|shares?|market|economy|stimulus|tariff|trade\s+truce)\b", re.I),
    "NDX": re.compile(r"\b(?:nasdaq|ndx|tech\s+stocks?|megacap|ai\b|artificial\s+intelligence|electronics|semiconductor|chip(?:s|maker)?|data\s+center|openai|nvidia|amazon|meta|google|microsoft)\b", re.I),
    "BTC": re.compile(r"\b(?:bitcoin|btc|crypto(?:currenc(?:y|ies))?|etf|strategy['’]?s\s+btc|binance|stablecoin)\b", re.I),
    "ETH": re.compile(r"\b(?:ethereum|eth|ether|crypto(?:currenc(?:y|ies))?|defi|tokeniz(?:ed|ation)|stablecoin|etf)\b", re.I),
    "SOL": re.compile(r"\b(?:solana|sol)\b", re.I),
    "XRP": re.compile(r"\b(?:ripple|xrp)\b", re.I),
    "OKB": re.compile(r"\b(?:okx|okb)\b", re.I),
    "USDT": re.compile(r"\b(?:tether|usdt|stablecoin)\b", re.I),
    "EUR": re.compile(r"\b(?:euro|eur\b|ecb|eurozone)\b", re.I),
    "JPY": re.compile(r"\b(?:yen|jpy|bank\s+of\s+japan|boj|japan)\b", re.I),
    "CNH": re.compile(r"\b(?:yuan|renminbi|rmb|cnh|pboc|china|chinese)\b", re.I),
}


def is_retrospective_or_roundup_article(
    title: str,
    summary: str = "",
    paragraphs: Optional[Iterable[Any]] = None,
    market_impact_en: str = "",
) -> bool:
    """Detect annual retrospectives, year-end roundups & numbered listicles ahead of embedded historical event verbs."""
    t = str(title or "").strip()
    s = str(summary or "").strip()
    p0 = str(list(paragraphs or [""])[0] or "").strip()
    mi = str(market_impact_en or "").strip()
    return bool(
        RETROSPECTIVE_ROUNDUP_TITLE_RE.search(t)
        or RETROSPECTIVE_ROUNDUP_SUMMARY_RE.search(s)
        or (p0 and RETROSPECTIVE_ROUNDUP_SUMMARY_RE.search(p0))
        or (mi and re.search(r"\b(?:retrospective\s+review|listicle)\b", mi, re.I))
    )


def is_non_market_anecdote_or_trend(
    title: str,
    summary: str = "",
    url: str = "",
    market_impact_en: str = "",
) -> bool:
    """Detect biographical anecdotes, personal reviews, section hub pages, ranking trivia & self-declared zero-impact stories."""
    return bool(
        is_section_index_or_hub_page(title, url)
        or NON_MARKET_STORY_RE.search(f"{title} {url} {summary[:220]}")
        or _NON_MARKET_IMPACT_RE.search(f"{market_impact_en} {summary}")
    )


def validate_related_assets(
    assets: Iterable[str],
    title: str,
    primary_summary: str = "",
    market_impact_en: str = "",
) -> List[str]:
    """Filter hallucinated asset tickers lacking lexical evidence in title/primary summary, supplementing tech/FX when omitted."""
    # Ground primarily against title + primary_event_summary (ignore vague boilerplate in market_impact_en!)
    evidence_blob = f"{title} {primary_summary}".strip()
    if not evidence_blob:
        return []
    validated: List[str] = []
    for raw_a in (assets or ()):
        sym = str(raw_a or "").upper().strip()
        if not sym or sym in validated:
            continue
        pat = _ASSET_EVIDENCE_RES.get(sym)
        if pat is None or pat.search(evidence_blob):
            validated.append(sym)
    # If an AI/electronics/data-center macro story had only hallucinated commodities (e.g. OIL dropped), ground to NDX
    if not validated:
        if re.search(r"\b(?:ai\b|artificial\s+intelligence|electronics\s+supply|data\s+center|semiconductor|chip(?:s|maker)?)\b", evidence_blob, re.I):
            validated.append("NDX")
        if re.search(r"\b(?:trade\s+deficit|import\s+growth|baht|fx|forex|u\.?s\.?\s*dollar)\b", evidence_blob, re.I) and "DXY" not in validated:
            if re.search(r"\b(?:u\.?s\.?\s*dollar|dollar|dxy|greenback)\b", evidence_blob, re.I):
                validated.append("DXY")
    return validated[:6]


def converge_sentiment_to_assets(
    sentiment: str,
    score: float,
    asset_sentiment: Dict[str, float],
    evidence_tier: str = "HARD_FACT",
    is_actionable: bool = True,
    related_assets: Optional[Iterable[str]] = None,
) -> Tuple[str, float, List[str]]:
    """
    Enforce scalar sentiment convention (`primary_asset_price_direction`) and magnitude bounds:
    - Aligns scalar sentiment/score to related_assets[0] price direction when present and non-zero.
    - Otherwise falls back to SPX/BTC/ETH macro risk-on direction only when primary asset has no direct score.
    - Zeroes strictly when non-actionable, NOISE, or asset_sentiment is entirely flat.
    """
    flags: List[str] = []
    try:
        sc = max(-1.0, min(1.0, round(float(score or 0.0), 2)))
    except Exception:
        sc = 0.0
    sent_str = str(sentiment or "neutral").lower()
    if not is_actionable or str(evidence_tier or "").upper() == "NOISE":
        return "neutral", 0.0, flags
    as_map = {str(k).upper(): float(v or 0.0) for k, v in (asset_sentiment or {}).items()}
    max_as = max((abs(v) for v in as_map.values()), default=0.0)
    if max_as == 0.0:
        if abs(sc) > 0.10 or str(evidence_tier or "").upper() == "PRICE_RECAP":
            flags.append("sentiment_converged_to_asset_max")
            return "neutral", 0.0, flags
        clamped = round(max(-0.08, min(0.08, sc)), 2)
        return ("neutral", clamped, flags)
    if max_as <= 0.15 and abs(sc) > max_as:
        sign = 1.0 if sc > 0 else (-1.0 if sc < 0 else 0.0)
        new_sc = round(sign * max_as, 2)
        flags.append("sentiment_converged_to_asset_max")
        return "neutral", new_sc, flags

    # Primary-asset directional self-consistency check (fixes e.g. OIL=-0.30 paired with bullish +0.35!)
    rel_list = [str(a).upper().strip() for a in (related_assets or ()) if str(a).strip()]
    ref_val: Optional[float] = None
    if rel_list and rel_list[0] in as_map and abs(as_map[rel_list[0]]) >= 0.05:
        ref_val = as_map[rel_list[0]]
    else:
        for fb_asset in ("SPX", "BTC", "ETH"):
            if abs(as_map.get(fb_asset, 0.0)) >= 0.05:
                ref_val = as_map[fb_asset]
                break
    if ref_val is not None:
        if abs(ref_val) >= 0.15 and ((sc * ref_val < 0) or (sent_str == "bullish" and ref_val < 0) or (sent_str == "bearish" and ref_val > 0) or abs(sc) < 0.05):
            new_sc = round(max(-1.0, min(1.0, ref_val)), 2)
            new_sent = "bullish" if new_sc >= 0.15 else ("bearish" if new_sc <= -0.15 else "neutral")
            flags.append("scalar_sentiment_aligned_to_primary_asset")
            return new_sent, new_sc, flags
        if abs(sc) >= 0.15 and (sc * ref_val < 0):
            new_sc = round(max(-1.0, min(1.0, ref_val)), 2)
            new_sent = "bullish" if new_sc >= 0.15 else ("bearish" if new_sc <= -0.15 else "neutral")
            flags.append("scalar_sentiment_aligned_to_primary_asset")
            return new_sent, new_sc, flags
    return sent_str or "neutral", sc, flags


def is_tradable_signal_export(sig: Dict[str, Any]) -> bool:
    """
    Strict OKX tradable_only=true export filter:
    Excludes non-actionable items, quality_score < 60, deals/IPO filings, NOISE,
    opinions/videos/section hubs, retrospectives, non-market reviews, price/watch stubs & mismatch blocks.
    """
    if not isinstance(sig, dict):
        return False
    if not bool(sig.get("is_market_actionable", False)):
        return False
    if float(sig.get("quality_score") or 0.0) < MIN_TRADABLE_QUALITY_SCORE:
        return False
    if str(sig.get("sector") or "").lower() == "deals":
        return False
    if str(sig.get("evidence_tier") or "").upper() == "NOISE":
        return False
    if (
        sig.get("is_opinion_or_video")
        or sig.get("is_retrospective_or_roundup")
        or sig.get("is_non_market_story")
        or sig.get("is_price_stub")
        or sig.get("is_watch_stub")
        or sig.get("summary_mismatch_blocked")
        or sig.get("url_slug_conflict")
        or is_section_index_or_hub_page(str(sig.get("title_en") or sig.get("title") or ""), str(sig.get("url") or ""))
    ):
        return False
    return True


def infer_evidence_tier(item: Dict[str, Any], ai_tier: str = "") -> str:
    """Classify article into 6 strict evidence tiers (HARD_FACT / POLICY_GUIDANCE / DEVELOPING_REPORT / ANALYST_CALL / PRICE_RECAP / NOISE)."""
    if item.get("summary_mismatch_blocked") or item.get("url_slug_conflict"):
        return "NOISE"
    title = str(item.get("title_en") or item.get("title") or "").strip()
    summary = str(item.get("summary_en") or "").strip()
    url_str = str(item.get("url") or "").strip()
    paras = [str(p or "") for p in (item.get("paragraphs") or [])[:4]]
    lead_blob = f"{title} {summary} {' '.join(paras[:3])}"
    ts_blob = f"{title} {summary}"
    t_low = title.lower()
    bill_status = str(item.get("bill_status") or "")
    if not bill_status:
        bill_status, _ = extract_bill_status(title, summary, paras)

    mi_en_check = str((item.get("ai_analysis") or {}).get("market_impact_en") or item.get("market_impact_en") or "")
    # 1. Retrospective / year-end roundup listicles ALWAYS override embedded historical event verbs (e.g. hack/crash)
    if (
        item.get("is_retrospective_or_roundup")
        or is_retrospective_or_roundup_article(title, summary, paras, market_impact_en=mi_en_check)
    ):
        return "NOISE"
    if item.get("is_price_stub") or PRICE_STUB_TITLE_RE.search(title) or PRICE_STUB_URL_RE.search(url_str) or PRICE_STUB_BODY_RE.search(summary):
        return "PRICE_RECAP"
    if (
        item.get("is_watch_stub")
        or item.get("is_non_market_story")
        or is_section_index_or_hub_page(title, url_str)
        or is_non_market_anecdote_or_trend(title, summary, url_str, mi_en_check)
        or OPINION_TITLE_RE.search(title)
        or OPINION_URL_RE.search(url_str)
        or OPINION_BODY_RE.search(lead_blob)
        or _NON_ACTIONABLE_TITLE_RE.search(title)
        or bool(re.match(r"^\s*watch\b", title, re.I))
        or bool(re.search(r"/news/videos?/", url_str, re.I))
        or bool(re.search(r"\bwould\s+be\s+trading\s+at\b.{0,40}\bif\s+you\s+take\s+out\b", title, re.I))
    ):
        return "NOISE"
    # 2. Pre-event market previews / "week ahead" / "Investors eye Fed minutes..." -> POLICY_GUIDANCE or DEVELOPING_REPORT (never PRICE_RECAP or HARD_FACT)
    if _PREVIEW_WRAP_TITLE_RE.search(f"{title} {url_str}"):
        if re.search(r"\b(?:fed|fomc|ecb|boj|boe|pboc|central\s+bank|minutes|rate\s+decision|policy)\b", title, re.I):
            return "POLICY_GUIDANCE"
        return "DEVELOPING_REPORT"
    if (
        item.get("is_forecast_or_scenario")
        or SCENARIO_FORECAST_TITLE_RE.search(title)
        or SCENARIO_FORECAST_BODY_RE.search(f"{summary} {' '.join(paras[:2])}")
        or re.search(r"\bthought\s+experiments?\b", mi_en_check, re.I)
        or (
            re.search(
                r"\b(?:goldman\s+sachs\s+asset\s+management|\bgsam\b|goldman\s+traders\s+see|"
                r"morgan\s+stanley\s+(?:expects?|says?|sees?)|jpmorgan\s+(?:expects?|says?|sees?)|"
                r"citigroup\s+(?:expects?|says?|sees?)|bank\s+of\s+america\s+(?:expects?|says?|sees?)|"
                r"mufg\s+sees|wall\s+street\s+banks?\s+forecast|bloomberg\s+economics\s+has\s+explored|"
                r"central\s+scenario|strategists?\s+(?:say|expect|see)|analysts?\s+(?:say|expect|warn|see)|"
                r"economists?\s+(?:expect|say|forecast))\b",
                lead_blob,
                re.I,
            )
            and not re.search(r"\b(?:deliberations?\s+show|minutes\s+show|official\s+data|third\s+estimate|grew\s+at)\b", title, re.I)
        )
    ):
        return "ANALYST_CALL"
    # Rhetorical-question headlines must NEVER be labeled HARD_FACT
    if title.endswith("?"):
        return "DEVELOPING_REPORT" if bill_status in ("proposed", "weighing", "passed_house", "passed_senate") else "ANALYST_CALL"
    # Central bank & sovereign fiscal ministry forward guidance overrides Gemini's HARD_FACT guess unless enacted decision
    has_enacted_decision = bool(_FINALIZED_FACT_RE.search(ts_blob))
    cb_or_ministry_cue = bool(_POLICY_AUTHORITY_RE.search(lead_blob))
    guidance_cue = bool(re.search(
        r"\b(?:likely\s+to|very\s+likely|signals?|sees?\s+no\s+need|warns?|hints?|suggests?|favors?|"
        r"probably|to\s+pause|at\s+(?:its\s+)?next\s+meeting|open\s+to|prepared\s+to|in\s+favor\s+of|"
        r"deliberations?\s+show|minutes\s+show|policy\s+guidance|speech|remarks|plans?\s+to|pledges?\s+to|"
        r"vows?\s+to|calls?\s+for|will\s+increase|targets?\s+a\s+total|eyes?\s+\$?\d|"
        r"we\s+have\s+an\s+inflation\s+problem|tells?\s+reuters|told\s+reuters)\b",
        lead_blob,
        re.I,
    ))
    if cb_or_ministry_cue and guidance_cue and not has_enacted_decision:
        return "POLICY_GUIDANCE"
    # Proposed / weighing legislation, unfinalized discussions & exploratory cues in title OR summary forbid HARD_FACT
    if bill_status in ("proposed", "weighing") or (
        _EXPLORATORY_NON_FINAL_RE.search(ts_blob) and not has_enacted_decision
    ) or re.search(
        r"\b(?:weighs?|mulls?|considers?|considering|said\s+to|people\s+familiar|sources?\s+say|in\s+talks|"
        r"in\s+discussions?|no\s+final\s+agreements?|fears?\s+renewed|could\s+ban|braces?\s+for|poised\s+for|"
        r"risks?\s+a|tests?\s+whether|pending\s+regulatory|may\s+need\s+to|expected\s+to)\b",
        ts_blob,
        re.I,
    ) and not has_enacted_decision:
        return "DEVELOPING_REPORT"
    if ai_tier and ai_tier.upper() in EVIDENCE_TIERS:
        return ai_tier.upper()
    if re.search(
        r"\b(?:stocks?\s+market\s+winners\s+and\s+losers|clings\s+to\s+santa\s+rally|"
        r"holds?\s+gain|holds?\s+ground|just\s+shy\s+of|mixed\s+ahead\s+of|steady\s+as\s+traders\s+await|"
        r"treasurys?\s+steady|european\s+bond\s+yields\s+mostly)\b",
        title,
        re.I,
    ):
        return "PRICE_RECAP"
    return "HARD_FACT"


_WEEKDAY_MAP: Dict[str, int] = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def _is_suspicious_month_first_day(evt_iso: str, title: str, paragraphs: Optional[Iterable[Any]] = None) -> bool:
    """Reject fabricated YYYY-MM-01 dates when no explicit 1st-of-month release phrase appears in headline/lead."""
    s = str(evt_iso or "").strip()
    if not re.match(r"^20\d{2}-\d{2}-01(?:T00:00:00(?:\+00:00|Z)?)?$", s):
        return False
    head = f"{title} {' '.join(str(p or '') for p in list(paragraphs or [])[:2])}".lower()
    if re.search(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+1(?:st)?\b|\bon\s+the\s+1st\b", head):
        return False
    return True


def _is_stale_event_time(evt_iso: str, pub_iso: str, max_past_days: int = 7) -> bool:
    """Return True if extracted event_time_utc is older than max_past_days relative to publication timestamp."""
    evt_dt = _extract_iso_date(evt_iso)
    pub_dt = _extract_iso_date(pub_iso)
    if not evt_dt or not pub_dt:
        return False
    return (pub_dt - evt_dt).days > max_past_days


def extract_event_time_utc(title: str, paragraphs: Optional[Iterable[Any]], pub_iso: str) -> str:
    """Extract underlying event UTC date ONLY when an explicit recent (<=7d) release/event day is stated (ignore stale third-party report citations)."""
    pub_dt = _extract_iso_date(pub_iso)
    if not pub_dt:
        return ""
    head = f"{title} {' '.join(str(p or '') for p in list(paragraphs or [])[:3])}"[:700]
    for m in re.finditer(
        rf"\b(?:on\s+|at\s+its\s+)({_MONTH_NAME_ALT})\.?\s+(\d{{1,2}})(?:\s*,\s*(20\d{{2}}))?\b",
        head,
        re.I,
    ):
        ctx_before = head[max(0, m.start() - 48):m.start()].lower()
        ctx_after = head[m.end():m.end() + 14].lower()
        if re.search(r"\b(?:expir(?:ation|es|ing)|due|scheduled|until|through|effective)\b", ctx_before) or "next year" in ctx_after:
            continue
        m_num = _MONTH_NUM_MAP.get(m.group(1).lower())
        d_num = int(m.group(2))
        yr = int(m.group(3)) if m.group(3) else pub_dt.year
        if m_num and 1 <= d_num <= 31:
            try:
                cand = datetime(yr, m_num, d_num, tzinfo=timezone.utc)
                if not m.group(3) and (cand - pub_dt).days > 180:
                    cand = cand.replace(year=yr - 1)
                age_days = (pub_dt - cand).days
                # Reject cited background report dates (>2d old when attributed to report/study/said/CREA) and any event >7d stale
                if age_days > 7:
                    continue
                if age_days > 2 and re.search(r"\b(?:report|reported|study|analysis|said|crea|published|according\s+to)\b", ctx_before):
                    continue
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
                if (pub_dt - cand).days <= 7:
                    return cand.isoformat()
            except ValueError:
                pass
    # Only trust relative weekday phrasing within ±2 days of publication (blocks syndicated 5.7d drift like WSJ Wed citing 'on Friday')
    m_wd = re.search(r"\bon\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b", head, re.I)
    if m_wd:
        target_wd = _WEEKDAY_MAP[m_wd.group(1).lower()]
        delta_days = (pub_dt.weekday() - target_wd) % 7
        if delta_days <= 2:
            cand = (pub_dt - timedelta(days=delta_days)).replace(hour=0, minute=0, second=0, microsecond=0)
            return cand.isoformat()
    return ""


def detect_market_actionable(item: Dict[str, Any]) -> bool:
    """Flag photo roundups, prediction retrospectives, watch/price stubs, opinions, non-market stories & blocked records as non-actionable."""
    if (
        item.get("summary_mismatch_blocked")
        or item.get("url_slug_conflict")
        or item.get("is_watch_stub")
        or item.get("is_price_stub")
        or item.get("is_retrospective_or_roundup")
        or item.get("is_non_market_story")
        or is_section_index_or_hub_page(str(item.get("title_en") or item.get("title") or ""), str(item.get("url") or ""))
    ):
        return False
    q_bd = item.get("quality_breakdown") if isinstance(item.get("quality_breakdown"), dict) else {}
    q_m = q_bd.get("metrics") if isinstance(q_bd.get("metrics"), dict) else {}
    if q_m.get("is_watch_stub") or q_m.get("is_price_stub") or q_m.get("is_retrospective_or_roundup") or q_m.get("is_non_market_story"):
        return False
    title = str(item.get("title_en") or item.get("title") or "").strip()
    summary = str(item.get("summary_en") or "").strip()
    url_str = str(item.get("url") or "").strip()
    mi_en_act = str((item.get("ai_analysis") or {}).get("market_impact_en") or item.get("market_impact_en") or "")
    if item.get("is_forecast_or_scenario") and re.search(r"\bthought\s+experiments?\b", mi_en_act, re.I):
        return False
    if is_retrospective_or_roundup_article(title, summary, item.get("paragraphs") or [], market_impact_en=mi_en_act):
        return False
    if PRICE_STUB_TITLE_RE.search(title) or PRICE_STUB_URL_RE.search(url_str):
        return False
    if OPINION_TITLE_RE.search(title) or OPINION_URL_RE.search(url_str):
        return False
    if is_non_market_anecdote_or_trend(title, summary, url_str, mi_en_act):
        return False
    if _NON_ACTIONABLE_TITLE_RE.search(title):
        return False
    if re.match(r"^\s*watch\b", title, re.I) or re.search(r"/news/videos?/", url_str, re.I):
        return False
    sig = item.get("trading_signals") if isinstance(item.get("trading_signals"), dict) else {}
    impact = str(sig.get("impact_level") or item.get("impact_level") or "low").lower()
    sent_score = abs(float((sig.get("sentiment_score") if sig else item.get("sentiment_score")) or 0.0))
    crypto_rel = float((sig.get("crypto_relevance") if sig else item.get("crypto_relevance")) or 0.0)
    sector = str(item.get("sector") or "").lower()
    if impact == "low" and sent_score < 0.15 and crypto_rel < 0.25 and sector not in {"macro", "crypto", "rates_fx", "commodities"}:
        # Preserve genuine state-backed market stabilization policy signals (e.g. "China's Stock Market Group Calls for Coordinated Support")
        if re.search(r"\b(?:national\s+team|central\s+huijin|coordinated\s+support|stabiliz(?:e|ation)\s+(?:fund|role|support))\b", f"{title} {summary}", re.I):
            return True
        return False
    return True


def _short_source_name(src: str) -> str:
    return TIER1_SHORT_NAMES.get(src, src)


def _cluster_tokens(text: str) -> Set[str]:
    return {_CLUSTER_SYNONYM_MAP.get(t, t) for t in _distinctive_tokens(text)}


def _make_cluster_slug(tokens: Set[str], date_str: str = "") -> str:
    """Build stable topic-level event_cluster_id avoiding ultra-generic trading verbs/asset names alone."""
    ordered = sorted(
        (t for t in tokens if len(t) >= 3 and t not in _CLUSTER_SLUG_STOP_TOKENS),
        key=lambda x: (-len(x), x),
    )[:5]
    if len(ordered) < 2:
        d_tag = re.sub(r"[^0-9]", "", str(date_str or ""))[:8] or "evt"
        return "_".join(ordered + ["macro", d_tag]) if ordered else f"finance_event_{d_tag}"
    return "_".join(ordered)


_FOREIGN_INFLATION_EXCLUDE_RE = re.compile(
    r"\b(?:singapore|south\s+africa|south\s+african|rand|uk|britain|british|boe|eurozone|ecb|"
    r"japan|boj|india|rbi|china|pboc|canada|boc|australia|rba|turkey|brazil|mexico|russia|korea|thailand|indonesia|seychelles|pakistan)\b",
    re.I,
)


def _canonical_event_anchor(
    title: str,
    summary: str,
    pub_dt: Optional[datetime],
    primary_country: str = "",
) -> str:
    """Map multi-outlet phrasing variants of the same major macro/geopolitical release to one country-isolated canonical cluster key."""
    t_low = str(title or "").lower()
    s_lead = str(summary or "")[:280].lower()
    blob = f"{t_low} {s_lead}"
    if (
        PRICE_STUB_TITLE_RE.search(t_low)
        or OPINION_TITLE_RE.search(t_low)
        or SCENARIO_FORECAST_TITLE_RE.search(t_low)
        or NON_MARKET_STORY_RE.search(t_low)
        or RETROSPECTIVE_ROUNDUP_TITLE_RE.search(t_low)
        or RETROSPECTIVE_ROUNDUP_SUMMARY_RE.search(s_lead)
    ):
        return ""
    ym = f"{pub_dt.year}{(pub_dt.month - 1 if pub_dt.month > 1 else 12):02d}" if pub_dt else ""
    if pub_dt and pub_dt.month == 1:
        ym = f"{pub_dt.year - 1}12"
    ym_cur = f"{pub_dt.year}{pub_dt.month:02d}" if pub_dt else ""

    # 1. China CPI / consumer inflation (MUST NEVER merge into US PCE cluster!)
    if (
        (primary_country == "CN" or re.search(r"\bchina['’]?s?\b.{0,45}\b(?:cpi|consumer\s+price|consumer\s+inflation)\b", blob))
        and re.search(r"\b(?:cpi|consumer\s+price|consumer\s+inflation|inflation\s+measure)\b", blob)
    ):
        return f"cn_cpi_{ym_cur}" if ym_cur else "cn_cpi"

    # 2. US PCE inflation release (checks BOTH title AND summary lead, strictly isolated to US!)
    foreign_in_lead = bool(
        (primary_country and primary_country not in ("US", "GLOBAL"))
        or _FOREIGN_INFLATION_EXCLUDE_RE.search(t_low)
        or re.search(
            r"\b(?:china|singapore|japan|uk|britain|canada|mexico|south\s+africa|eurozone|turkey|india)\b"
            r".{0,45}\b(?:cpi|consumer\s+price|services?\s+inflation|inflation\s+soars?|core\s+inflation)\b",
            s_lead,
        )
    )
    if not foreign_in_lead and not re.search(r"\b(?:new[- ]home\s+sales|industrial\s+metals|gdp|treasurys?\s+steady|ahead\s+of\s+u\.?s\.?\s+data|await\s+u\.?s\.?)\b", t_low):
        if (
            re.search(r"\b(?:core\s+pce|pce\s+inflation|pce\s+index|pce\s+price\s+index|personal\s+consumption\s+expenditures)\b", blob)
            or re.search(r"\b(?:fed'?s?\s+)?(?:favored|preferred)\s+inflation\s+(?:gauge|measure)\b", t_low)
            or (re.search(r"\bkey\s+inflation\s+measure\s+hits\s+(?:3|three)-?year\s+high\b", t_low) and primary_country == "US")
            or re.search(r"\b(?:sticky|hot)\s+u\.?s\.?\s+inflation\b", t_low)
        ):
            if not re.search(r"\b(?:cpi|ppi)\b", t_low):
                return f"us_pce_inflation_{ym}" if ym else "us_pce_inflation"

    # 3. US-China trade truce extension
    if re.search(r"\b(?:us|u\.s\.|china).{0,45}\btrade\s+truce\b", t_low) and re.search(r"\b(?:agree|extend|extension|six-month|6-month)\b", t_low):
        return "us_china_trade_truce"

    # 4. US GDP release
    if re.search(r"\b(?:third-quarter|q3)\s+u\.?s\.?\s+gdp\b", t_low):
        return f"us_gdp_{pub_dt.year if pub_dt else 'latest'}q3"
    if re.search(r"\bq([1-4])\s+u\.?s\.?\s+gdp\b", t_low):
        q_m = re.search(r"\bq([1-4])\s+u\.?s\.?\s+gdp\b", t_low)
        return f"us_gdp_{pub_dt.year if pub_dt else 'latest'}q{q_m.group(1)}"  # type: ignore[union-attr]

    # 5. US New Home Sales
    if re.search(r"\bu\.?s\.?\s+new[- ]home\s+sales\b", t_low):
        return f"us_new_home_sales_{ym}" if ym else "us_new_home_sales"

    # 6. Iran oil export blockade
    if re.search(r"\biran\b", t_low) and re.search(r"\bblockade\b", t_low) and re.search(r"\boil\b", t_low):
        return "iran_oil_blockade"

    return ""


def _vault_rating_cluster_key(url: str, title: str) -> str:
    """Isolate DeFi vault/protocol risk ratings by exact product slug so unrelated vaults never merge."""
    u = str(url or "").strip()
    m_url = re.search(r"/ratings/vaults/([a-z0-9][a-z0-9_\-]{2,80})", u, re.I)
    if m_url:
        slug = re.sub(r"[^a-z0-9]+", "_", m_url.group(1).lower()).strip("_")
        return f"vault_rating_{slug}"
    t = str(title or "").strip()
    m_t = re.search(r"^(.{3,60}?)\s+on\s+(?:ethereum|solana|base|arbitrum|optimism|polygon)\s+risk\s+rating\s*:", t, re.I)
    if m_t:
        slug = re.sub(r"[^a-z0-9]+", "_", m_t.group(1).lower()).strip("_")
        return f"vault_rating_{slug}"
    if re.search(r"\brisk\s+rating\s*:\s*grade\b", t, re.I):
        slug = re.sub(r"[^a-z0-9]+", "_", t.lower().split("risk rating")[0]).strip("_")[:48]
        if slug:
            return f"vault_rating_{slug}"
    return ""


def _crypto_event_subtopic(title: str) -> str:
    """Classify distinct crypto event families so unrelated BTC/ETH stories never over-merge in Tier-2 clustering."""
    t = str(title or "").lower()
    if not re.search(r"\b(?:bitcoin|btc|ethereum|eth|solana|sol|zcash|crypto|stablecoin|usdt|usdc|etf|defi|binance|coinbase)\b", t):
        return ""
    if re.search(r"\b(?:mining\s+difficulty|hash\s*rate|hashrate|miner(?:s)?\s+(?:revenue|capitulat))\b", t):
        return "mining"
    if re.search(r"\b(?:etfs?|inflows?|outflows?|grayscale|blackrock\s+ibit)\b", t):
        return "etf_flow"
    if re.search(r"\b(?:hack(?:ed|s)?|exploit(?:s|ed)?|stolen|drain(?:ed)?|breach)\b", t):
        return "security"
    if re.search(r"\b(?:sec\b|cftc|lawsuit|indicted|charged|regulation|regulatory|ban\b|bill\b|approval)\b", t):
        return "regulation"
    if re.search(r"\b(?:risk\s+rating|grade\s+[a-d]|vault)\b", t):
        return "rating"
    if re.search(r"\b(?:climbs?\s+above|falls?\s+below|drops?\s+below|surges?\s+above|hits?\s+\$?\d)\b", t):
        return "price_move"
    return ""


def _is_country_event_conflict(title_a: str, title_b: str) -> bool:
    """Prevent merging enforcement actions against one country (e.g. China fines Japan) or distinct crypto subtopics."""
    ta, tb = title_a.lower(), title_b.lower()
    a_japan_fine = bool(re.search(r"\bjapan(?:ese)?\b", ta) and re.search(r"\bfines?|violations?\b", ta))
    b_japan_fine = bool(re.search(r"\bjapan(?:ese)?\b", tb) and re.search(r"\bfines?|violations?\b", tb))
    if a_japan_fine != b_japan_fine:
        return True
    sub_a = _crypto_event_subtopic(title_a)
    sub_b = _crypto_event_subtopic(title_b)
    if sub_a and sub_b and sub_a != sub_b:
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
        p_country = str(it.get("primary_country") or extract_primary_country(title, summary, it.get("paragraphs") or []))
        it["primary_country"] = p_country
        is_singleton_only = bool(
            it.get("is_price_stub")
            or it.get("is_watch_stub")
            or it.get("is_forecast_or_scenario")
            or it.get("is_retrospective_or_roundup")
            or it.get("is_non_market_story")
            or it.get("url_slug_conflict")
            or it.get("summary_mismatch_blocked")
            or is_retrospective_or_roundup_article(title, summary, it.get("paragraphs") or [])
            or PRICE_STUB_TITLE_RE.search(title)
            or PRICE_STUB_URL_RE.search(url_str)
            or OPINION_TITLE_RE.search(title)
            or OPINION_URL_RE.search(url_str)
            or SCENARIO_FORECAST_TITLE_RE.search(title)
            or NON_MARKET_STORY_RE.search(f"{title} {url_str}")
        )
        if is_singleton_only:
            clusters.append({
                "anchor_key": f"singleton_{it.get('id') or orig_idx}",
                "tokens": _cluster_tokens(title),
                "anchor_dt": pub_dt,
                "anchor_date": pub_raw[:10],
                "lead_title": title,
                "anchor_emb": emb_vec,
                "primary_country": p_country,
                "members": [(orig_idx, it)],
                "singleton": True,
            })
            continue

        vault_key = _vault_rating_cluster_key(url_str, title)
        if vault_key:
            cl = anchor_clusters.get(vault_key)
            if cl is None:
                cl = {
                    "anchor_key": vault_key,
                    "tokens": _cluster_tokens(title),
                    "anchor_dt": pub_dt,
                    "anchor_date": pub_raw[:10],
                    "lead_title": title,
                    "anchor_emb": emb_vec,
                    "primary_country": p_country,
                    "members": [],
                    "singleton": False,
                }
                anchor_clusters[vault_key] = cl
                clusters.append(cl)
            cl["members"].append((orig_idx, it))
            continue

        anchor_key = _canonical_event_anchor(title, summary, pub_dt, primary_country=p_country)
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
                    "primary_country": p_country,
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
            # Strict economy isolation: never merge conflicting non-GLOBAL countries in Tier 2!
            cl_country = str(cl.get("primary_country") or "GLOBAL")
            if p_country != "GLOBAL" and cl_country != "GLOBAL" and p_country != cl_country:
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
                "primary_country": p_country,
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
                1 if str(p[1].get("summary_en") or "").strip() else 0,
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
            s_str = str(m_it.get("summary_en") or "")
            t_nums = {re.sub(r"\s+", "", n.lower()) for n in _CLUSTER_ENTITY_RE.findall(t_str)}
            s_nums = {re.sub(r"\s+", "", n.lower()) for n in _CLUSTER_ENTITY_RE.findall(s_str)}
            verbs = {v.lower() for v in _STAGE_UPDATE_VERB_RE.findall(t_str)}
            m_tier = str(m_it.get("evidence_tier") or "").upper()
            non_milestone = bool(
                cl.get("singleton")
                or m_tier in ("ANALYST_CALL", "PRICE_RECAP", "NOISE")
                or m_it.get("is_forecast_or_scenario")
                or m_it.get("is_non_market_story")
                or m_it.get("is_opinion_or_video")
                or m_it.get("is_price_stub")
                or m_it.get("is_watch_stub")
                or m_it.get("summary_mismatch_blocked")
                or re.search(r"\b(?:compliance|reviews?|outlook|forecast|sees?\s+|keeps?\s+fed\s+on\s+track)\b", t_str, re.I)
            )
            is_stage = False
            if not non_milestone and idx_in_cl > 0:
                new_nums = t_nums - seen_nums
                new_verbs = verbs - seen_verbs
                if new_verbs or (new_nums and m_tier in ("HARD_FACT", "POLICY_GUIDANCE", "")):
                    is_stage = True
            seen_nums |= (t_nums | s_nums)
            seen_verbs |= verbs

            m_it["event_cluster_id"] = cid
            m_it["source_count"] = max(1, len(all_sources))
            m_it["tier1_sources"] = tier1_short
            m_it["is_cluster_lead"] = (m_it.get("id") == lead_id)
            m_it["is_stage_update"] = is_stage
            m_it["is_market_actionable"] = detect_market_actionable(m_it)
            if not m_it["is_market_actionable"]:
                m_it["is_major_breaking"] = False

        # Cluster-level DXY macro sign consistency guard (e.g. catches single outlier 'pressured USD' inside hot US PCE cluster)
        if not cl.get("singleton") and len(members) >= 2:
            reconcile_cluster_dxy_conflicts([m_it for _, m_it in members])

    # Hard final invariant: guarantee AT MOST 1 is_cluster_lead == True per final event_cluster_id (prevents slug collisions)
    lead_winners: Dict[str, Dict[str, Any]] = {}
    for _, it in indexed:
        cid_final = str(it.get("event_cluster_id") or "")
        if not cid_final or not it.get("is_cluster_lead"):
            continue
        prev_w = lead_winners.get(cid_final)
        if prev_w is None:
            lead_winners[cid_final] = it
        else:
            cur_rank = (
                1 if it.get("is_market_actionable") else 0,
                float(it.get("quality_score") or 0.0),
                SOURCE_AUTHORITY.get(str(it.get("source") or ""), 70),
                str(it.get("raw_published_at") or it.get("published_at") or ""),
            )
            prev_rank = (
                1 if prev_w.get("is_market_actionable") else 0,
                float(prev_w.get("quality_score") or 0.0),
                SOURCE_AUTHORITY.get(str(prev_w.get("source") or ""), 70),
                str(prev_w.get("raw_published_at") or prev_w.get("published_at") or ""),
            )
            if cur_rank > prev_rank:
                prev_w["is_cluster_lead"] = False
                lead_winners[cid_final] = it
            else:
                it["is_cluster_lead"] = False

    return items


def reconcile_cluster_dxy_conflicts(members: List[Dict[str, Any]]) -> None:
    """Zero & flag outlier negative DXY when same hawkish cluster peers agree on USD strength & US10Y yields up."""
    for m_it in members:
        a_sent = m_it.get("asset_sentiment")
        if not isinstance(a_sent, dict):
            continue
        t_low = str(m_it.get("title_en") or m_it.get("title") or "").lower()
        s_low = str(m_it.get("summary_en") or "").lower()
        p_head = " ".join(str(p or "") for p in (m_it.get("paragraphs") or [])[:4]).lower()
        if re.search(r"\b(?:dovish|rate[- ]cut|dollar\s+falls?\s+despite|recession\s+fears?)\b", f"{t_low} {s_low}"):
            continue
        us10y_v = float(a_sent.get("US10Y") or 0.0)
        dxy_v = float(a_sent.get("DXY") or 0.0)
        peer_dxy_pos = sum(
            1 for p in members
            if p is not m_it
            and isinstance(p.get("asset_sentiment"), dict)
            and float(p["asset_sentiment"].get("DXY") or 0.0) >= 0.25
        )
        raw_mi = str(m_it.get("market_impact_en") or ((m_it.get("ai_analysis") or {}).get("market_impact_en") or "")).lower()
        has_raw_usd_conflict = bool(
            re.search(r"\bpressur(?:e|ed|es|ing)\s+(?:the\s+)?usd\b", raw_mi)
            and not re.search(r"\b(?:dollar|usd|greenback|dxy)\b", p_head)
        )
        if us10y_v < -0.25 and peer_dxy_pos >= 1 and (dxy_v < -0.25 or (dxy_v == 0.0 and has_raw_usd_conflict)):
            a_sent["DXY"] = 0.0
            cur_flags = list(m_it.get("integrity_flags") or [])
            if "dxy_cluster_sign_conflict" not in cur_flags:
                cur_flags.append("dxy_cluster_sign_conflict")
                m_it["integrity_flags"] = sorted(set(cur_flags))
        elif us10y_v < -0.25 and dxy_v == 0.0 and has_raw_usd_conflict:
            cur_flags = list(m_it.get("integrity_flags") or [])
            if "dxy_macro_sign_conflict" not in cur_flags:
                cur_flags.append("dxy_macro_sign_conflict")
                m_it["integrity_flags"] = sorted(set(cur_flags))


def _select_candidates_with_crypto_quota(
    candidates: List[Dict[str, Any]],
    total_limit: int,
) -> List[Dict[str, Any]]:
    """Reserve fresh crypto-native slots inside total_limit so macro bursts never starve BTC/ETH coverage."""
    if total_limit <= 0 or len(candidates) <= total_limit:
        return candidates
    crypto_quota = min(10, max(6, total_limit // 3))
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
    raw_title_zh = str(it.get("title_zh") or "")
    raw_summary_zh = str(it.get("summary_zh") or "")
    raw_mi_en = str(it.get("market_impact_en") or ai.get("market_impact_en") or "")
    raw_mi_zh = str(it.get("market_impact_zh") or ai.get("market_impact_zh") or "")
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

    # Always run three-way integrity check before emission so cached/replayed mismatches fail closed
    if not blocked and (summary_en or raw_title_zh):
        ok_3w, r_3w = verify_three_way_alignment(
            title_en, summary_en, title_zh=raw_title_zh, paragraphs=paras, pub_iso=pub_iso, url=item_url
        )
        if not ok_3w:
            blocked = True
            flags.append(r_3w)
        else:
            flags.extend(detect_summary_number_warnings(summary_en, paras))

    raw_sent = "neutral" if blocked else (sig.get("sentiment") or it.get("sentiment") or "neutral")
    raw_score = 0.0 if blocked else float((sig.get("sentiment_score") if "sentiment_score" in sig else it.get("sentiment_score")) or 0.0)
    clean_sent, clean_score, s_flags = reconcile_sentiment_label_and_score(raw_sent, raw_score)
    flags.extend(s_flags)

    en_ref = f"{title_en}\n{summary_en}\n{' '.join(str(p or '') for p in paras[:4])}"
    clean_title_zh, zh_flags = sanitize_title_zh_rate_hallucination(raw_title_zh, title_en, summary_en, paras)
    flags.extend(zh_flags)
    clean_title_zh, zh_t_flags = sanitize_zh_translation(clean_title_zh, title_en, is_title=True)
    clean_summary_zh, zh_s_flags = sanitize_zh_translation(raw_summary_zh, en_ref, is_title=False)
    clean_mi_zh, zh_m_flags = sanitize_zh_translation(raw_mi_zh, f"{raw_mi_en}\n{en_ref}", is_title=False)
    flags.extend(zh_t_flags + zh_s_flags + zh_m_flags)

    is_watch_stub = bool(
        (
            it.get("is_watch_stub")
            if "is_watch_stub" in it
            else (q_metrics.get("is_watch_stub", False) or re.match(r"^\s*watch\b", title_en, re.I) or re.search(r"/news/videos?/", item_url, re.I))
        )
        or is_section_index_or_hub_page(title_en, item_url)
    )
    is_price_stub = bool(
        it.get("is_price_stub")
        or q_metrics.get("is_price_stub", False)
        or PRICE_STUB_TITLE_RE.search(title_en)
        or PRICE_STUB_URL_RE.search(item_url)
        or PRICE_STUB_BODY_RE.search(summary_en)
    )
    is_opinion_or_video = bool(
        it.get("is_opinion_or_video")
        or q_metrics.get("is_opinion_or_video", False)
        or is_watch_stub
        or OPINION_TITLE_RE.search(title_en)
        or OPINION_URL_RE.search(item_url)
    )
    is_forecast_or_scenario = bool(
        it.get("is_forecast_or_scenario")
        or q_metrics.get("is_forecast_or_scenario", False)
        or SCENARIO_FORECAST_TITLE_RE.search(title_en)
        or SCENARIO_FORECAST_BODY_RE.search(f"{summary_en} {' '.join(str(p or '') for p in paras[:2])}")
        or re.search(r"\bthought\s+experiments?\b", raw_mi_en, re.I)
    )
    is_retrospective_or_roundup = bool(
        it.get("is_retrospective_or_roundup")
        or q_metrics.get("is_retrospective_or_roundup", False)
        or is_retrospective_or_roundup_article(title_en, summary_en, paras, market_impact_en=raw_mi_en)
    )
    is_non_market_story = bool(
        it.get("is_non_market_story")
        or q_metrics.get("is_non_market_story", False)
        or is_non_market_anecdote_or_trend(title_en, summary_en, item_url, raw_mi_en)
    )

    primary_country = extract_primary_country(title_en, "" if blocked else summary_en, paras)
    raw_imp = str(sig.get("impact_level") or it.get("impact_level") or "low").lower()
    if blocked or url_slug_conflict or is_watch_stub or is_price_stub or is_retrospective_or_roundup or is_non_market_story:
        impact_level = "low"
    elif is_forecast_or_scenario and raw_imp == "high":
        impact_level = "low"
    else:
        impact_level = raw_imp

    # Split headline primary event vs trailing Meanwhile/Separately macro backdrop
    primary_event_summary, macro_backdrop_note = split_primary_event_and_backdrop("" if blocked else summary_en)
    bill_status, bill_flags = extract_bill_status(title_en, "" if blocked else summary_en, paras)
    flags.extend(bill_flags)

    # Tag mixed outlook + realized ETF/capital flow articles so downstream separates facts from forward projections
    if is_forecast_or_scenario and re.search(
        r"\$\s*\d+(?:\.\d+)?\s*(?:billion|bn|million|mn)\s+in\s+(?:net\s+)?(?:inflows?|outflows?)",
        summary_en,
        re.I,
    ):
        flags.append("mixed_fact_and_forecast")

    evidence_tier = infer_evidence_tier(
        {
            **it,
            "bill_status": bill_status,
            "is_watch_stub": is_watch_stub,
            "is_price_stub": is_price_stub,
            "is_opinion_or_video": is_opinion_or_video,
            "is_forecast_or_scenario": is_forecast_or_scenario,
            "is_retrospective_or_roundup": is_retrospective_or_roundup,
            "is_non_market_story": is_non_market_story,
            "summary_mismatch_blocked": blocked,
            "url_slug_conflict": url_slug_conflict,
        },
        ai_tier=str(it.get("evidence_tier") or ""),
    )
    # Recompute issuer cleanly so stale Fed/SEC/Japan-Finance-Ministry guesses never leak through
    issuer_entity = extract_issuer_entity(
        {**it, "summary_mismatch_blocked": blocked},
        ai_issuer="" if str(it.get("issuer_entity") or "") in ("Federal Reserve", "SEC", "Japan Finance Ministry") else str(it.get("issuer_entity") or ""),
    )
    if blocked or evidence_tier in ("ANALYST_CALL", "PRICE_RECAP", "NOISE") or is_retrospective_or_roundup or is_forecast_or_scenario or is_price_stub or is_watch_stub:
        event_time_utc = ""
    else:
        evt_raw = str(it.get("event_time_utc") if it.get("event_time_utc") is not None else extract_event_time_utc(title_en, paras, pub_iso))
        event_time_utc = "" if (
            _is_suspicious_month_first_day(evt_raw, title_en, paras)
            or _is_stale_event_time(evt_raw, pub_iso, max_past_days=7)
        ) else evt_raw

    has_yield_mismatch = any("yield_number_mismatch" in str(f) for f in flags)
    non_tradable_outlook = is_non_tradable_outlook(title_en, primary_event_summary, is_forecast_or_scenario=is_forecast_or_scenario, flags=flags)
    is_preview_wrap = bool(_PREVIEW_WRAP_TITLE_RE.search(f"{title_en} {item_url}"))
    must_zero_sentiment = bool(
        blocked
        or url_slug_conflict
        or has_yield_mismatch
        or evidence_tier == "NOISE"
        or is_watch_stub
        or is_price_stub
        or is_retrospective_or_roundup
        or is_non_market_story
        or non_tradable_outlook
        or is_preview_wrap
    )
    if must_zero_sentiment:
        clean_sent = "neutral"
        clean_score = 0.0

    # Ground related_assets strictly to headline/primary summary lexical evidence (drops hallucinated OIL/CNH!)
    raw_related = sig.get("related_assets") or it.get("related_assets") or []
    validated_assets = validate_related_assets(raw_related, title_en, "" if blocked else primary_event_summary, raw_mi_en)
    if validated_assets != [str(a).upper().strip() for a in raw_related if str(a).strip()]:
        flags.append("related_assets_grounded")

    # Only trust cached asset_sentiment when produced by v2 engine AND not zeroed/backdrop-polluted; otherwise compute from primary_event_summary
    cached_as = it.get("asset_sentiment") if (it.get("asset_sentiment_engine") == ASSET_SENTIMENT_ENGINE_VERSION and isinstance(it.get("asset_sentiment"), dict) and not macro_backdrop_note and not must_zero_sentiment) else None
    asset_sent = compute_asset_sentiment(
        title=title_en,
        summary="" if blocked else primary_event_summary,
        paragraphs=paras,
        sentiment=clean_sent,
        sentiment_score=clean_score,
        related_assets=validated_assets,
        ai_asset_sentiment=cached_as,
        blocked=must_zero_sentiment,
        market_impact_en="" if blocked else raw_mi_en,
        impact_level=impact_level,
        evidence_tier=evidence_tier,
        primary_country=primary_country,
    )

    hard_non_actionable = bool(must_zero_sentiment)
    # Deterministic low-impact + empty assets + all-zero sentiment gate (blocks self-declared zero-impact reviews/fluff)
    if (
        not hard_non_actionable
        and impact_level == "low"
        and not validated_assets
        and all(abs(float(v or 0.0)) == 0.0 for v in asset_sent.values())
    ):
        is_non_market_story = True
        evidence_tier = "NOISE"
        hard_non_actionable = True
        clean_sent = "neutral"
        clean_score = 0.0
    is_actionable = False if hard_non_actionable else bool(it.get("is_market_actionable", detect_market_actionable({
        **it,
        "is_watch_stub": is_watch_stub,
        "is_price_stub": is_price_stub,
        "is_retrospective_or_roundup": is_retrospective_or_roundup,
        "is_non_market_story": is_non_market_story,
        "summary_mismatch_blocked": blocked,
        "url_slug_conflict": url_slug_conflict,
    })))
    clean_sent, clean_score, conv_flags = converge_sentiment_to_assets(
        clean_sent, clean_score, asset_sent, evidence_tier=evidence_tier, is_actionable=is_actionable, related_assets=validated_assets
    )
    flags.extend(conv_flags)
    if not is_actionable:
        clean_sent = "neutral"
        clean_score = 0.0
        asset_sent = {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}
    elif (
        evidence_tier == "HARD_FACT"
        and all(abs(float(v or 0.0)) == 0.0 for v in asset_sent.values())
        and (not validated_assets or (clean_sent == "neutral" and abs(clean_score) < 0.05))
        and not (
            impact_level == "high"
            and any(a not in CANONICAL_ASSET_SENTIMENT_KEYS for a in validated_assets)
        )
    ):
        # Prevent contradictory HARD_FACT + is_market_actionable=True with completely flat zero asset sentiment
        is_actionable = False
        evidence_tier = "DEVELOPING_REPORT"
        if impact_level == "low" and not validated_assets:
            is_non_market_story = True
            evidence_tier = "NOISE"
        flags.append("flat_zero_sentiment_downgraded")
    is_breaking = False if (not is_actionable or is_retrospective_or_roundup or is_forecast_or_scenario or is_opinion_or_video) else bool(it.get("is_major_breaking", False))
    is_stage = False if (not is_actionable or is_retrospective_or_roundup or is_forecast_or_scenario or is_opinion_or_video or evidence_tier in ("ANALYST_CALL", "PRICE_RECAP", "NOISE")) else bool(it.get("is_stage_update", False))

    # Re-evaluate quality_score/breakdown on the fly when caller omits or passes stale score (preserve explicit scores unless capped)
    if not q_bd or "tradability_score" not in q_bd:
        q_re = score_news_article({
            **it,
            "title_en": title_en,
            "summary_en": "" if blocked else summary_en,
            "url": item_url,
            "paragraphs": paras,
            "market_impact_en": "" if blocked else raw_mi_en,
        })
        if it.get("quality_score") is not None and not (is_retrospective_or_roundup or is_non_market_story or is_price_stub):
            out_q_score = float(it["quality_score"])
            out_q_grade = str(it.get("quality_grade") or q_re["quality_grade"])
        else:
            out_q_score = float(q_re["quality_score"])
            out_q_grade = str(q_re["quality_grade"])
        out_q_bd = q_re["quality_breakdown"]
    else:
        out_q_score = float(it.get("quality_score") or 0.0)
        out_q_grade = str(it.get("quality_grade") or "")
        out_q_bd = q_bd

    # Isolate retrospective/roundup cluster ID cleanly so it never keeps broad legacy slugs like bitcoin_sell_buy
    out_cluster_id = str(it.get("event_cluster_id") or "")
    if (is_retrospective_or_roundup or is_non_market_story) and out_cluster_id and not out_cluster_id.startswith("singleton_"):
        out_cluster_id = f"singleton_{it.get('id') or 'retro'}"

    # Flag macro DXY sign slip if raw market_impact_en mentions 'pressured USD' on hot US inflation while paragraphs never mention USD
    p_head_low = " ".join(str(p or "") for p in paras[:5]).lower()
    raw_mi_low = raw_mi_en.lower()
    if (
        not blocked
        and primary_country in ("", "US")
        and re.search(r"\b(?:inflation|pce|cpi|hawkish)\b", f"{title_en} {summary_en}".lower())
        and re.search(r"\bpressur(?:e|ed|es|ing)\s+(?:the\s+)?usd\b", raw_mi_low)
        and not re.search(r"\b(?:dollar|usd|greenback|dxy)\b", p_head_low)
    ):
        flags.append("dxy_macro_sign_conflict")

    return {
        "id": it.get("id"),
        "published_at": pub_iso,
        "event_time_utc": event_time_utc,
        "source": it.get("source"),
        "primary_country": primary_country,
        "issuer_entity": issuer_entity,
        "sector": it.get("sector"),
        "evidence_tier": evidence_tier,
        "bill_status": bill_status,
        "quality_score": out_q_score,
        "quality_grade": out_q_grade,
        "quality_breakdown": out_q_bd,
        "tradability_score": float(out_q_bd.get("tradability_score") or 0.0),
        "event_materiality": float(out_q_bd.get("event_materiality") or 0.0),
        "ai_enriched": False if blocked else bool(it.get("ai_enriched", False)),
        "signal_source": "gemini" if (not blocked and bool(it.get("ai_enriched", False))) else "rule_fallback",
        "summary_mismatch_blocked": blocked,
        "url_slug_conflict": url_slug_conflict,
        "integrity_flags": sorted(set(f for f in flags if f)),
        "is_major_breaking": is_breaking,
        "is_watch_stub": is_watch_stub,
        "is_price_stub": is_price_stub,
        "is_opinion_or_video": is_opinion_or_video,
        "is_forecast_or_scenario": is_forecast_or_scenario,
        "is_retrospective_or_roundup": is_retrospective_or_roundup,
        "is_non_market_story": is_non_market_story,
        "title_en": title_en,
        "title_zh": clean_title_zh,
        "summary_en": "" if blocked else summary_en,
        "primary_event_summary": "" if blocked else primary_event_summary,
        "macro_backdrop_note": "" if blocked else macro_backdrop_note,
        "summary_zh": "" if blocked else clean_summary_zh,
        "market_impact_en": "" if blocked else raw_mi_en,
        "market_impact_zh": "" if blocked else clean_mi_zh,
        "url": item_url,
        "sentiment": clean_sent,
        "sentiment_score": clean_score,
        "asset_sentiment": asset_sent,
        "asset_sentiment_engine": ASSET_SENTIMENT_ENGINE_VERSION,
        "impact_level": impact_level,
        "crypto_relevance": float(sig.get("crypto_relevance") if "crypto_relevance" in sig else (it.get("crypto_relevance") or 0.0)),
        "related_assets": validated_assets,
        "macro_events": sig.get("macro_events") or it.get("macro_events") or [],
        "event_cluster_id": out_cluster_id,
        "source_count": int(it.get("source_count") or 1),
        "tier1_sources": list(it.get("tier1_sources") or []),
        "is_stage_update": is_stage,
        "is_cluster_lead": bool(it.get("is_cluster_lead", True)),
        "is_market_actionable": is_actionable,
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
    schema_needs_upgrade = (
        (not isinstance(existing_feed, dict))
        or (str(existing_feed.get("schema_version") or "") != SCHEMA_VERSION)
        or (existing_feed.get("asset_sentiment_convention") != ASSET_SENTIMENT_CONVENTION)
    )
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
        ok_sum, sum_reason = verify_three_way_alignment(
            it_title,
            str(it.get("summary_en") or ""),
            title_zh=str(it.get("title_zh") or ""),
            paragraphs=it.get("paragraphs") or [],
            pub_iso=it_pub,
            url=str(it.get("url") or ""),
        )
        if not ok_sum:
            it["summary_en"] = ""
            it["summary_zh"] = ""
            if isinstance(it.get("ai_analysis"), dict):
                it["ai_analysis"]["market_impact_en"] = ""
                it["ai_analysis"]["market_impact_zh"] = ""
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
        else:
            cleaned_sum_en = _UNRELATED_REPORTS_RE.sub("", str(it.get("summary_en") or "")).strip()
            if cleaned_sum_en != str(it.get("summary_en") or "").strip():
                it["summary_en"] = cleaned_sum_en
            w_flags = detect_summary_number_warnings(str(it.get("summary_en") or ""), it.get("paragraphs") or [], title_en=it_title)
            if w_flags:
                it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + w_flags))
        if isinstance(it.get("trading_signals"), dict):
            cs, csc, s_flags = reconcile_sentiment_label_and_score(
                it["trading_signals"].get("sentiment", "neutral"),
                float(it["trading_signals"].get("sentiment_score") or 0.0),
            )
            it["trading_signals"]["sentiment"] = cs
            it["trading_signals"]["sentiment_score"] = csc
            if s_flags:
                it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + s_flags))
        _sanitize_en_cjk_leak(it)
        en_ref_it = f"{it_title}\n{it.get('summary_en') or ''}\n{' '.join(str(p or '') for p in (it.get('paragraphs') or [])[:4])}"
        czh, zh_flags = sanitize_title_zh_rate_hallucination(
            str(it.get("title_zh") or ""), it_title, str(it.get("summary_en") or ""), it.get("paragraphs") or []
        )
        czh, zh_tf = sanitize_zh_translation(czh, en_ref_it, is_title=True)
        csum_zh, zh_sf = sanitize_zh_translation(str(it.get("summary_zh") or ""), en_ref_it, is_title=False)
        it["title_zh"] = czh
        it["summary_zh"] = csum_zh
        mi_en_it = str((it.get("ai_analysis") or {}).get("market_impact_en") or "")
        if isinstance(it.get("ai_analysis"), dict):
            cmi_zh, zh_mf = sanitize_zh_translation(str(it["ai_analysis"].get("market_impact_zh") or ""), f"{mi_en_it}\n{en_ref_it}", is_title=False)
            it["ai_analysis"]["market_impact_zh"] = cmi_zh
        else:
            zh_mf = []
        all_zh_flags = zh_flags + zh_tf + zh_sf + zh_mf
        if all_zh_flags:
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + all_zh_flags))
        q_meta = score_news_article(it)
        it["quality_score"] = q_meta["quality_score"]
        it["quality_grade"] = q_meta["quality_grade"]
        it["quality_breakdown"] = q_meta["quality_breakdown"]
        q_metrics = q_meta["quality_breakdown"].get("metrics") or {}
        it["is_watch_stub"] = bool(q_metrics.get("is_watch_stub", False))
        it["is_price_stub"] = bool(q_metrics.get("is_price_stub", False))
        it["is_opinion_or_video"] = bool(q_metrics.get("is_opinion_or_video", False))
        it["is_forecast_or_scenario"] = bool(q_metrics.get("is_forecast_or_scenario", False))
        it["is_retrospective_or_roundup"] = bool(q_metrics.get("is_retrospective_or_roundup", False)) or is_retrospective_or_roundup_article(it_title, str(it.get("summary_en") or ""), it.get("paragraphs") or [])
        it["is_non_market_story"] = bool(q_metrics.get("is_non_market_story", False)) or is_non_market_anecdote_or_trend(it_title, str(it.get("summary_en") or ""), str(it.get("url") or ""), mi_en_it)
        it["primary_country"] = extract_primary_country(it_title, str(it.get("summary_en") or ""), it.get("paragraphs") or [])
        pes_r, mbn_r = split_primary_event_and_backdrop("" if it.get("summary_mismatch_blocked") else str(it.get("summary_en") or ""))
        it["primary_event_summary"] = pes_r
        it["macro_backdrop_note"] = mbn_r
        b_stat_r, b_fl_r = extract_bill_status(it_title, "" if it.get("summary_mismatch_blocked") else str(it.get("summary_en") or ""), it.get("paragraphs") or [])
        it["bill_status"] = b_stat_r
        if b_fl_r:
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + b_fl_r))
        ts_obj = it.get("trading_signals") if isinstance(it.get("trading_signals"), dict) else {}
        if it["is_forecast_or_scenario"] and ts_obj.get("impact_level") == "high":
            ts_obj["impact_level"] = "low"
        if it["is_retrospective_or_roundup"] or it["is_non_market_story"] or it["is_price_stub"] or it["is_watch_stub"] or it.get("url_slug_conflict") or it.get("summary_mismatch_blocked"):
            ts_obj["impact_level"] = "low"
        ts_obj["related_assets"] = validate_related_assets(ts_obj.get("related_assets") or [], it_title, pes_r, mi_en_it)
        it["evidence_tier"] = infer_evidence_tier(it)
        it["issuer_entity"] = extract_issuer_entity(it)
        if it["evidence_tier"] in ("ANALYST_CALL", "PRICE_RECAP", "NOISE") or it["is_retrospective_or_roundup"] or it["is_forecast_or_scenario"] or it["is_price_stub"] or it["is_watch_stub"]:
            it["event_time_utc"] = ""
        else:
            evt_val = extract_event_time_utc(it_title, it.get("paragraphs") or [], it_pub)
            it["event_time_utc"] = "" if (
                _is_suspicious_month_first_day(evt_val, it_title, it.get("paragraphs") or [])
                or _is_stale_event_time(evt_val, it_pub, max_past_days=7)
            ) else evt_val
        has_ym_r = any("yield_number_mismatch" in str(f) for f in (it.get("integrity_flags") or []))
        nt_out_r = is_non_tradable_outlook(it_title, pes_r, is_forecast_or_scenario=it["is_forecast_or_scenario"], flags=it.get("integrity_flags") or [])
        is_prev_r = bool(_PREVIEW_WRAP_TITLE_RE.search(f"{it_title} {it.get('url') or ''}"))
        must_zero_r = bool(
            it.get("summary_mismatch_blocked") or it.get("url_slug_conflict") or has_ym_r
            or it["evidence_tier"] == "NOISE" or it["is_price_stub"] or it["is_watch_stub"]
            or it["is_retrospective_or_roundup"] or it["is_non_market_story"] or nt_out_r or is_prev_r
        )
        if must_zero_r:
            ts_obj["sentiment"] = "neutral"
            ts_obj["sentiment_score"] = 0.0
        cached_as_it = it.get("asset_sentiment") if (it.get("asset_sentiment_engine") == ASSET_SENTIMENT_ENGINE_VERSION and isinstance(it.get("asset_sentiment"), dict) and not mbn_r and not must_zero_r) else None
        it["asset_sentiment"] = compute_asset_sentiment(
            title=it_title,
            summary=pes_r,
            paragraphs=it.get("paragraphs") or [],
            sentiment=str(ts_obj.get("sentiment") or "neutral"),
            sentiment_score=float(ts_obj.get("sentiment_score") or 0.0),
            related_assets=ts_obj.get("related_assets") or [],
            ai_asset_sentiment=cached_as_it,
            blocked=must_zero_r,
            market_impact_en=mi_en_it,
            impact_level=str(ts_obj.get("impact_level") or "low"),
            evidence_tier=it["evidence_tier"],
            primary_country=it["primary_country"],
        )
        it["asset_sentiment_engine"] = ASSET_SENTIMENT_ENGINE_VERSION
        it["is_market_actionable"] = False if must_zero_r else detect_market_actionable(it)
        cs_r, csc_r, cv_fl_r = converge_sentiment_to_assets(
            str(ts_obj.get("sentiment") or "neutral"),
            float(ts_obj.get("sentiment_score") or 0.0),
            it["asset_sentiment"],
            evidence_tier=it["evidence_tier"],
            is_actionable=it["is_market_actionable"],
            related_assets=ts_obj.get("related_assets") or [],
        )
        ts_obj["sentiment"] = cs_r
        ts_obj["sentiment_score"] = csc_r
        if cv_fl_r:
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + cv_fl_r))
        if not it["is_market_actionable"]:
            ts_obj["sentiment"] = "neutral"
            ts_obj["sentiment_score"] = 0.0
            it["asset_sentiment"] = {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}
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
        if (
            it.get("is_watch_stub")
            or it.get("is_price_stub")
            or it.get("is_opinion_or_video")
            or it.get("is_forecast_or_scenario")
            or it.get("is_non_market_story")
            or it.get("url_slug_conflict")
            or it.get("summary_mismatch_blocked")
        ):
            continue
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
        for cand_b in merged_items:
            if not (
                cand_b.get("is_watch_stub")
                or cand_b.get("is_price_stub")
                or cand_b.get("is_non_market_story")
                or cand_b.get("url_slug_conflict")
                or cand_b.get("summary_mismatch_blocked")
            ):
                cand_b["is_major_breaking"] = True
                break

    # Drop any fail-closed gate-rejected items before clustering & publishing
    merged_items = [it for it in merged_items if not it.get("is_filtered_out")]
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
    all_window_signals = [build_okx_signal_record(it) for it in clustered_reps]
    signal_records = [s for s in all_window_signals if is_tradable_signal_export(s)]
    signals_payload = {
        "schema_version": SCHEMA_VERSION,
        "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
        "tradable_only": True,
        "filtered_out_count": len(all_window_signals) - len(signal_records),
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


def reprocess_existing_finance_store(push_window_hours: float = 24.0) -> Dict[str, Any]:
    """Deterministically re-score, re-cluster, apply v2 guards & atomically rewrite dual finance JSON stores without network/API calls."""
    os.makedirs(DATA_FINANCE_DIR, exist_ok=True)
    os.makedirs(PUBLIC_FINANCE_DATA_DIR, exist_ok=True)
    existing_latest = load_json_safe(LATEST_FINANCE_PATH, {})
    raw_items = list(existing_latest.get("items") or []) if isinstance(existing_latest, dict) else []
    if not raw_items:
        raise RuntimeError(f"No items found in {LATEST_FINANCE_PATH}")

    # Anchor push window to max(now_utc, latest_item_ts) so reprocessing historical snapshots keeps valid 24h slice
    now_utc = datetime.now(timezone.utc)
    max_pub_dt = max(
        (d for d in (_extract_iso_date(str(x.get("raw_published_at") or x.get("published_at") or "")) for x in raw_items) if d is not None),
        default=now_utc,
    )
    ref_cutoff = (
        now_utc - timedelta(hours=push_window_hours)
        if (now_utc - max_pub_dt).total_seconds() < 12.0 * 3600.0
        else min(now_utc, max_pub_dt) - timedelta(hours=push_window_hours)
    )

    processed: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    for orig in raw_items:
        if not isinstance(orig, dict) or not orig.get("id"):
            continue
        iid = str(orig["id"])
        if iid in seen_ids:
            continue
        seen_ids.add(iid)
        it = dict(orig)
        for stale_k in (
            "asset_sentiment", "asset_sentiment_engine", "issuer_entity", "event_time_utc",
            "evidence_tier", "primary_country", "is_watch_stub", "is_price_stub",
            "is_opinion_or_video", "is_forecast_or_scenario", "is_non_market_story",
            "is_major_breaking", "is_market_actionable", "is_stage_update", "is_cluster_lead",
            "event_cluster_id",
        ):
            it.pop(stale_k, None)
        it["integrity_flags"] = []
        it["summary_mismatch_blocked"] = False
        it["url_slug_conflict"] = False

        it_title = str(it.get("title_en") or it.get("title") or "")
        it_pub = str(it.get("raw_published_at") or it.get("published_at") or "")
        it_url = str(it.get("url") or "")
        if is_low_value_roundup_or_promo(title=it_title, url=it_url):
            continue
        raw_paras = it.get("paragraphs") or []
        ok_body_pre, _ = verify_title_body_alignment(it_title, raw_paras, pub_iso=it_pub)
        if not ok_body_pre:
            continue
        paras = _strip_verbatim_title_paras(clean_article_paragraphs(list(raw_paras)), it_title)
        paras = [
            p for p in paras
            if p
            and not is_paywall_or_login_noise(p)
            and not is_newsletter_or_promo_noise(p)
            and not is_editorial_noise_or_watermark(p)
            and not is_photo_caption_or_credit(p)
        ]
        if len(paras) < 2 or (len(paras) < 3 and len("\n\n".join(paras)) < 260):
            continue
        ok_rel, _ = is_strictly_economic_finance_article(
            title=it_title,
            summary=str(it.get("rss_summary") or it.get("summary_en") or ""),
            url=it_url,
            paragraphs=paras,
        )
        if not ok_rel:
            continue
        it["paragraphs"] = paras
        if isinstance(it.get("article_content"), str):
            it["article_content"] = "\n\n".join(paras)

        ok_3w, r_3w = verify_three_way_alignment(
            it_title,
            str(it.get("summary_en") or ""),
            title_zh=str(it.get("title_zh") or ""),
            paragraphs=paras,
            pub_iso=it_pub,
            url=it_url,
        )
        if not ok_3w:
            it["summary_en"] = ""
            it["summary_zh"] = ""
            if isinstance(it.get("ai_analysis"), dict):
                it["ai_analysis"] = dict(it["ai_analysis"])
                it["ai_analysis"]["market_impact_en"] = ""
                it["ai_analysis"]["market_impact_zh"] = ""
            it["ai_enriched"] = False
            it["summary_mismatch_blocked"] = True
            if "url_slug_action_conflict" in r_3w:
                it["url_slug_conflict"] = True
            it["integrity_flags"] = [r_3w]
            if isinstance(it.get("trading_signals"), dict):
                it["trading_signals"] = dict(it["trading_signals"])
                it["trading_signals"]["sentiment"] = "neutral"
                it["trading_signals"]["sentiment_score"] = 0.0
                it["trading_signals"]["impact_level"] = "low"
        else:
            cleaned_sum_en = _UNRELATED_REPORTS_RE.sub("", str(it.get("summary_en") or "")).strip()
            if cleaned_sum_en != str(it.get("summary_en") or "").strip():
                it["summary_en"] = cleaned_sum_en
            w_flags = detect_summary_number_warnings(str(it.get("summary_en") or ""), paras, title_en=it_title)
            if w_flags:
                it["integrity_flags"] = sorted(set(w_flags))

        if isinstance(it.get("trading_signals"), dict):
            it["trading_signals"] = dict(it["trading_signals"])
            cs, csc, s_flags = reconcile_sentiment_label_and_score(
                it["trading_signals"].get("sentiment", "neutral"),
                float(it["trading_signals"].get("sentiment_score") or 0.0),
            )
            it["trading_signals"]["sentiment"] = cs
            it["trading_signals"]["sentiment_score"] = csc
            if s_flags:
                it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + s_flags))

        _sanitize_en_cjk_leak(it)
        en_ref_it = f"{it_title}\n{it.get('summary_en') or ''}\n{' '.join(str(p or '') for p in paras[:4])}"
        czh, zh_flags = sanitize_title_zh_rate_hallucination(str(it.get("title_zh") or ""), it_title, str(it.get("summary_en") or ""), paras)
        czh, zh_tf = sanitize_zh_translation(czh, en_ref_it, is_title=True)
        csum_zh, zh_sf = sanitize_zh_translation(str(it.get("summary_zh") or ""), en_ref_it, is_title=False)
        it["title_zh"] = czh
        it["summary_zh"] = csum_zh
        mi_en_it = str((it.get("ai_analysis") or {}).get("market_impact_en") or "")
        if isinstance(it.get("ai_analysis"), dict):
            it["ai_analysis"] = dict(it["ai_analysis"])
            cmi_zh, zh_mf = sanitize_zh_translation(str(it["ai_analysis"].get("market_impact_zh") or ""), f"{mi_en_it}\n{en_ref_it}", is_title=False)
            it["ai_analysis"]["market_impact_zh"] = cmi_zh
        else:
            zh_mf = []
        if zh_flags or zh_tf or zh_sf or zh_mf:
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + zh_flags + zh_tf + zh_sf + zh_mf))

        q_meta = score_news_article(it)
        it["quality_score"] = q_meta["quality_score"]
        it["quality_grade"] = q_meta["quality_grade"]
        it["quality_breakdown"] = q_meta["quality_breakdown"]
        qm = q_meta["quality_breakdown"].get("metrics") or {}
        it["is_watch_stub"] = bool(qm.get("is_watch_stub", False))
        it["is_price_stub"] = bool(qm.get("is_price_stub", False))
        it["is_opinion_or_video"] = bool(qm.get("is_opinion_or_video", False))
        it["is_forecast_or_scenario"] = bool(qm.get("is_forecast_or_scenario", False))
        it["is_retrospective_or_roundup"] = bool(qm.get("is_retrospective_or_roundup", False)) or is_retrospective_or_roundup_article(it_title, str(it.get("summary_en") or ""), paras)
        it["is_non_market_story"] = bool(qm.get("is_non_market_story", False)) or is_non_market_anecdote_or_trend(it_title, str(it.get("summary_en") or ""), it_url, mi_en_it)
        it["primary_country"] = extract_primary_country(it_title, str(it.get("summary_en") or ""), paras)
        pes, mbn = split_primary_event_and_backdrop("" if it.get("summary_mismatch_blocked") else str(it.get("summary_en") or ""))
        it["primary_event_summary"] = pes
        it["macro_backdrop_note"] = mbn
        b_stat, b_fl = extract_bill_status(it_title, "" if it.get("summary_mismatch_blocked") else str(it.get("summary_en") or ""), paras)
        it["bill_status"] = b_stat
        if b_fl:
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + b_fl))
        ts_obj = it.get("trading_signals") if isinstance(it.get("trading_signals"), dict) else {}
        if it["is_forecast_or_scenario"] and ts_obj.get("impact_level") == "high":
            ts_obj["impact_level"] = "low"
        if it["is_retrospective_or_roundup"] or it["is_non_market_story"] or it["is_price_stub"] or it["is_watch_stub"] or it.get("url_slug_conflict") or it.get("summary_mismatch_blocked"):
            ts_obj["impact_level"] = "low"
        ts_obj["related_assets"] = validate_related_assets(ts_obj.get("related_assets") or [], it_title, pes, mi_en_it)
        it["evidence_tier"] = infer_evidence_tier(it)
        it["issuer_entity"] = extract_issuer_entity(it)
        if it["evidence_tier"] in ("ANALYST_CALL", "PRICE_RECAP", "NOISE") or it["is_retrospective_or_roundup"] or it["is_forecast_or_scenario"] or it["is_price_stub"] or it["is_watch_stub"]:
            it["event_time_utc"] = ""
        else:
            evt_val = extract_event_time_utc(it_title, paras, it_pub)
            it["event_time_utc"] = "" if (
                _is_suspicious_month_first_day(evt_val, it_title, paras)
                or _is_stale_event_time(evt_val, it_pub, max_past_days=7)
            ) else evt_val
        has_ym = any("yield_number_mismatch" in str(f) for f in (it.get("integrity_flags") or []))
        nt_out = is_non_tradable_outlook(it_title, pes, is_forecast_or_scenario=it["is_forecast_or_scenario"], flags=it.get("integrity_flags") or [])
        is_prev = bool(_PREVIEW_WRAP_TITLE_RE.search(f"{it_title} {it_url}"))
        must_zero = bool(
            it.get("summary_mismatch_blocked") or it.get("url_slug_conflict") or has_ym
            or it["evidence_tier"] == "NOISE" or it["is_price_stub"] or it["is_watch_stub"]
            or it["is_retrospective_or_roundup"] or it["is_non_market_story"] or nt_out or is_prev
        )
        if must_zero:
            ts_obj["sentiment"] = "neutral"
            ts_obj["sentiment_score"] = 0.0
        it["asset_sentiment"] = compute_asset_sentiment(
            title=it_title,
            summary=pes,
            paragraphs=paras,
            sentiment=str(ts_obj.get("sentiment") or "neutral"),
            sentiment_score=float(ts_obj.get("sentiment_score") or 0.0),
            related_assets=ts_obj.get("related_assets") or [],
            ai_asset_sentiment=None,
            blocked=must_zero,
            market_impact_en=mi_en_it,
            impact_level=str(ts_obj.get("impact_level") or "low"),
            evidence_tier=it["evidence_tier"],
            primary_country=it["primary_country"],
        )
        it["asset_sentiment_engine"] = ASSET_SENTIMENT_ENGINE_VERSION
        if (
            not must_zero
            and str(ts_obj.get("impact_level") or "low").lower() == "low"
            and not (ts_obj.get("related_assets") or [])
            and all(abs(float(v or 0.0)) == 0.0 for v in it["asset_sentiment"].values())
        ):
            it["is_non_market_story"] = True
            it["evidence_tier"] = "NOISE"
            must_zero = True
            ts_obj["sentiment"] = "neutral"
            ts_obj["sentiment_score"] = 0.0
        it["is_market_actionable"] = False if must_zero else detect_market_actionable(it)
        cs_v, csc_v, cv_fl_v = converge_sentiment_to_assets(
            str(ts_obj.get("sentiment") or "neutral"),
            float(ts_obj.get("sentiment_score") or 0.0),
            it["asset_sentiment"],
            evidence_tier=it["evidence_tier"],
            is_actionable=it["is_market_actionable"],
            related_assets=ts_obj.get("related_assets") or [],
        )
        ts_obj["sentiment"] = cs_v
        ts_obj["sentiment_score"] = csc_v
        if cv_fl_v:
            it["integrity_flags"] = sorted(set(list(it.get("integrity_flags") or []) + cv_fl_v))
        if not it["is_market_actionable"]:
            ts_obj["sentiment"] = "neutral"
            ts_obj["sentiment_score"] = 0.0
            it["asset_sentiment"] = {k: 0.0 for k in CANONICAL_ASSET_SENTIMENT_KEYS}
        processed.append(it)

    merged_items = sorted(processed, key=lambda x: str(x.get("raw_published_at") or ""), reverse=True)[:160]
    marked_breaking = False
    for it in merged_items:
        it["is_major_breaking"] = False
        if (
            it.get("is_watch_stub") or it.get("is_price_stub") or it.get("is_opinion_or_video")
            or it.get("is_forecast_or_scenario") or it.get("is_non_market_story")
            or it.get("url_slug_conflict") or it.get("summary_mismatch_blocked")
        ):
            continue
        if not marked_breaking:
            dt = _extract_iso_date(str(it.get("raw_published_at") or ""))
            if dt and dt >= ref_cutoff and ((it.get("trading_signals") or {}).get("impact_level") == "high" or it.get("hot_score", 0) >= 4):
                it["is_major_breaking"] = True
                marked_breaking = True

    # Drop any fail-closed gate-rejected items before clustering & publishing
    merged_items = [it for it in merged_items if not it.get("is_filtered_out")]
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
    clustered_reps = [
        it for it in merged_items
        if (it.get("is_cluster_lead", True) or it.get("is_stage_update", False))
        and not it.get("summary_mismatch_blocked")
        and (_extract_iso_date(str(it.get("raw_published_at") or it.get("published_at") or "")) or datetime.min.replace(tzinfo=timezone.utc)) >= ref_cutoff
    ]
    all_window_signals = [build_okx_signal_record(it) for it in clustered_reps]
    signal_records = [s for s in all_window_signals if is_tradable_signal_export(s)]
    signals_payload = {
        "schema_version": SCHEMA_VERSION,
        "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
        "tradable_only": True,
        "filtered_out_count": len(all_window_signals) - len(signal_records),
        "updated_at": updated_at,
        "push_window_hours": int(push_window_hours),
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
    print(f"[FinancePipeline:REPROCESS] Rewrote {len(merged_items)} items / {len(signal_records)} signals (updated_at={updated_at})")
    return signals_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl paid financial news for local OKX trading & unlisted web desk.")
    parser.add_argument("--max-per-source", type=int, default=5, help="Max candidates per paid source (default: 5)")
    parser.add_argument("--total-limit", type=int, default=45, help="Max total candidates to crawl per run (default: 45)")
    parser.add_argument("--skip-gemini", action="store_true", help="Skip FINANCE_API_KEY Gemini call and use rule-based signals")
    parser.add_argument("--local-lite", action="store_true", help="Run zero-image low-CPU local failover crawl isolated from public/")
    parser.add_argument("--fast-cloud", action="store_true", help="Fast cloud wire mode: ETag RSS + mandatory Gemini signals_only + skip 29MB archive/ledger churn")
    parser.add_argument("--reprocess-local", action="store_true", help="Deterministically rebuild v2 signals & web payloads from latest_finance_news.json")
    parser.add_argument("--signals-only", action="store_true", help="Use compact signal-only prompt (default in --local-lite / --fast-cloud)")
    parser.add_argument("--sources", type=str, default="", help="Comma-separated source names filter")
    parser.add_argument("--watch", action="store_true", help="Run continuously on an interval")
    parser.add_argument("--interval-minutes", type=float, default=30.0, help="Watch interval in minutes (default: 30)")
    args = parser.parse_args()

    src_filter = {s.strip() for s in args.sources.split(",") if s.strip()} if args.sources else None

    def _run_once() -> None:
        if args.reprocess_local:
            reprocess_existing_finance_store()
        elif args.local_lite:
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
