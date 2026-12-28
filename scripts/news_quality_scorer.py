#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/news_quality_scorer.py
Pure journalistic quality scoring (0-100) and strict economic/financial relevance gating.

Design principles:
- Strictly decoupled from cryptocurrency or automated trading signals (pure news quality only).
- Deterministic, zero-API-cost, transparent 6-dimension breakdown:
    1. Factual & Quantitative Density   (0-30)
    2. Primary Quotes & Attribution     (0-20)
    3. Body Depth & Extraction Fidelity (0-25, plus explicit stub/Watch/boilerplate penalties)
    4. Topic Specificity & Event Focus  (0-10)
    5. Source Editorial Credibility     (0-10, capped so brand alone never overrides weak text)
    6. Rich Media Completeness          (0-5, verified cover/inline images & playable video)
- Strict word-boundary economic/financial relevance gate to eliminate off-topic
  lifestyle, TV-drama, domestic-politics, crime, and non-financial medical articles.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from crawlers.content_filters import (
    has_paywall_or_truncation_noise,
    is_low_value_roundup_or_promo,
    is_newsletter_or_promo_noise,
    is_paywall_or_login_noise,
)

# Default push threshold for Telegram high-score-only publishing (0-100 scale)
DEFAULT_MIN_PUSH_SCORE: float = 68.0

SOURCE_CREDIBILITY_BASE: Dict[str, int] = {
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
    "MIT Technology Review": 91,
    "The Information": 95,
    "WIRED": 88,
    "Wired AI": 88,
    "TechCrunch": 84,
    "The Verge": 83,
    "Ars Technica": 84,
}

# Strict word-boundary patterns for genuine economic, macroeconomic, financial, market,
# trade, monetary-policy, fiscal, and corporate-finance reporting.
# (Zero loose substring matching like "eth" in "whether" or "sol" in "soldier"!)
ECONOMIC_CORE_RE = re.compile(
    r"\b(?:"
    r"fed|federal\s+reserve|fomc|ecb|european\s+central\s+bank|boj|bank\s+of\s+japan|"
    r"boe|bank\s+of\s+england|pboc|rba|bank\s+of\s+canada|central\s+bank(?:s)?|"
    r"interest\s+rate(?:s)?|policy\s+rate(?:s)?|rate\s+cut(?:s)?|rate\s+hike(?:s)?|policy\s+tightening|monetary\s+policy|"
    r"fiscal\s+policy|basis\s+points|bps|inflation|deflation|stagflation|disinflation|"
    r"cpi|pce|ppi|gdp|pmi|nonfarm|payroll(?:s)?|unemployment|jobless\s+claims|labor\s+market|wage\s+growth|consumer\s+confidence|conference\s+board|"
    r"treasury|treasuries|bond\s+yield(?:s)?|sovereign\s+bond(?:s)?|tax-?free\s+bond(?:s)?|corporate\s+bond(?:s)?|municipal\s+bond(?:s)?|bonds?\s+rally|fixed\s+income|yield\s+curve|extra\s+yield|"
    r"10-year|2-year|30-year|gilt(?:s)?|bund(?:s)?|"
    r"s&p\s*500|nasdaq|dow\s+jones|ftse|nikkei|hang\s+seng|stoxx|wall\s+street|stock\s+market|"
    r"equities|equity\s+market|stocks\s+rally|stocks\s+fall|selloff|sell-off|bull\s+market|bear\s+market|"
    r"recession|economic\s+growth|economic\s+output|macroeconomic|economy|"
    r"tariff(?:s)?|trade\s+war|trade\s+deal(?:s)?|trade\s+pact|trade\s+rivalry|trade\s+deficit|export(?:s)?|import(?:s)?|sanction(?:s)?|"
    r"currency|currencies|forex|fx\s+market|u\.?s\.?\s*dollar|greenback|dxy|yuan|renminbi|yen|euro|pound|sterling|"
    r"crude\s+oil|crude\s+shipments?|brent\s+crude|wti\s+crude|barrels\s+of\s+oil|opec\+?|oil\s+prices?|refiner(?:y|ies)|gold\s+reserves?|gold\s+mining|mine\s+more\s+gold|bullion|commodit(?:y|ies)|rare\s+earths?|critical\s+minerals?|copper\s+prices?|natural\s+gas|lng|"
    r"ipo|initial\s+public\s+offering|series\s+[a-f]|funding\s+round|raises\s+\$|merger(?:s)?|acquisition(?:s)?|buyout(?:s)?|takeover|spinoff|"
    r"earnings|quarterly\s+results?|revenue|net\s+income|operating\s+profit|profit\s+margin|ebitda|eps|guidance|valuation|"
    r"hedge\s+fund(?:s)?|private\s+equity|private\s+credit|venture\s+capital|asset\s+manager(?:s)?|"
    r"sovereign\s+wealth\s+fund|pension\s+fund|investment\s+bank(?:s|ing)?|commercial\s+bank(?:s|ing)?|"
    r"goldman\s+sachs|jpmorgan|morgan\s+stanley|blackrock|citigroup|bank\s+of\s+america|ubs|hsbc|barclays|"
    r"credit\s+deal|credit\s+line|credit\s+market|corporate\s+debt|national\s+debt|budget\s+deficit|revised\s+budget|"
    r"mortgage\s+rate(?:s)?|housing\s+market|commercial\s+real\s+estate|capex|capital\s+spending|"
    r"liquidity|quantitative\s+tightening|quantitative\s+easing|balance\s+sheet|imf|world\s+bank|g20|"
    r"antitrust|sec\s+filing|securities\s+regulator|etf|spot\s+etf|stock\s+futures|perpetual\s+futures|"
    r"bitcoin|ethereum|stablecoin(?:s)?|cryptocurrency|digital\s+assets?|crypto\s+exchange|tokenization|"
    r"job\s+cuts|layoffs|restructuring|bankruptcy|chapter\s+11|default|refinancing|supply\s+chain(?:s)?|"
    r"semiconductor\s+exports?|chip\s+sales|tanker\s+rates?|supertanker\s+rates?|baltic\s+exchange|freight\s+rates?"
    r")\b",
    re.I,
)

# Explicit off-topic / non-economic noise patterns (entertainment, lifestyle, travel diary,
# pure domestic partisan politics, crime/fugitive, medical/clinical trials without financial deal,
# personal advice columns, human-interest gossip).
OFF_TOPIC_NON_FINANCE_RE = re.compile(
    r"(?:"
    r"\b(?:nfl|nba|mlb|nhl|fifa|world\s+cup|premier\s+league|youth\s+sports|gen\s+alpha\s+athletes|"
    r"oscars|grammys|emmys|red\s+carpet|box\s+office|rotten\s+tomatoes|movie\s+review|tv\s+recap|"
    r"60\s+minutes|fashion\s+week|horoscope|crossword|wordle|recipe|restaurant\s+review|"
    r"celebrity\s+wedding|dating\s+app|organ\s+donation|dear\s+moneyist|the\s+moneyist|"
    r"my\s+wife\s+wants\s+to\s+buy|here['’]s\s+what\s+to\s+ask\s+for|what\s+holiday\s+travelers\s+should\s+know|"
    r"booked\s+every\s+aspect\s+of\s+my\s+trip|here['’]s\s+how\s+it\s+went|vibeschooling|"
    r"fly\s+back\s+for\s+finals|in\s+his\s+will|bridge\s+partner|"
    r"hair-?loss\s+drug\s+trial|birth\s+control\s+misinformation|blood\s+test\s+for\s+detecting\s+cancer|"
    r"accrediting\s+law\s+schools|republican\s+women\s+are\s+dropping|"
    r"to\s+be\s+deposed\s+in\s+bbc\s+case|bbc\s+case|"
    r"arrests\s+\w+\s+in\s+bid\s+to\s+free|russia-?linked\s+fugitive|"
    r"diplomatic\s+mission\s+in\s+israel|full\s+embassy\s+status|"
    r"wall\s+taller\s+than\s+the\s+great\s+wall|gofundme\s+campaigns?|"
    r"sports\s+trends\s+to\s+watch|women['’]s\s+sports\s+infrastructure|fan\s+monetization|"
    r"apologizes?\s+for\s+(?:holiday\s+|christmas\s+|office\s+)?party|you['’]re\s+fired\s+as\s+a\s+service|"
    r"creator\s+economy\s+digital\s+platform|rebuke\s+trump['’]s\s+russia\s+overtures|"
    r"can\s+trump\s+sustain\s+his\s+embrace\s+of\s+xi)\b"
    r")",
    re.I,
)

# Hard-block non-trading lifestyle/PR/gossip/stock-tip clickbait even if a dollar figure appears
HARD_OFF_TOPIC_NO_OVERRIDE_RE = re.compile(
    r"(?:"
    r"\b(?:sports\s+trends\s+to\s+watch|apologizes?\s+for\s+(?:holiday\s+|christmas\s+|office\s+)?party|"
    r"you['’]re\s+fired\s+as\s+a\s+service|creator\s+economy\s+digital\s+platform|"
    r"should\s+you\s+buy\s+stock\s+in\b.{0,80}\bright\s+now\?|the\s+motley\s+fool\s+stock\s+advisor|"
    r"missed\s+nvidia\s+in\s+2009\?|rebuke\s+trump['’]s\s+russia\s+overtures|"
    r"can\s+trump\s+sustain\s+his\s+embrace\s+of\s+xi|"
    r"insecticide-treated\s+nets|malaria\s+elimination\s+programme)\b|"
    r"2009\s*年错过了英伟达[？?]|错过了\s*2009\s*年的英伟达[？?]"
    r")",
    re.I,
)

# Secondary personal-finance / consumer advice clickbait pattern (non-macro / non-market)
PERSONAL_ADVICE_CLICKBAIT_RE = re.compile(
    r"(?:"
    r"\b(?:tells\s+americans\s+earning\s+\$|expect\s+a\s+two-bedroom\s+home|"
    r"home\s+sellers\s+are\s+offering\s+buyers\s+something\s+extra|"
    r"not\s+doing\s+much\s+to\s+solve\s+ongoing\s+wars|"
    r"how\s+to\s+save\s+money\s+on\s+groceries|best\s+credit\s+cards\s+of\s+20\d\d)\b"
    r")",
    re.I,
)

# High-value verifiable quantitative data patterns (pure journalism factual density)
QUANT_METRIC_RE = re.compile(
    r"(?:"
    r"(?:\$|€|£|¥|US\$)\s?\d[\d.,]*(?:\s*(?:trillion|billion|million|thousand|bn|mn|[TBMK]\b))?|"
    r"\b\d+(?:\.\d+)?%(?!\w)|"
    r"\b\d+(?:\.\d+)?\s*(?:percent|percentage\s+points?|bps|basis\s+points?)\b|"
    r"\b\d[\d.,]*\s*(?:trillion|billion|million)\s+(?:dollars|euros|pounds|yen|yuan|tons|metric\s+tons|barrels|shares|jobs|workers|homes|vehicles|units)\b|"
    r"\b\d[\d.,]*\s*(?:metric\s+tons|tonnes|barrels\s+a\s+day|bpd|gigawatts|megawatts|jobs)\b|"
    r"\bQ[1-4]\s*20\d{2}\b|\bFY\s*20\d{2}\b"
    r")",
    re.I,
)

# Direct substantive quotations ("..." or “...” of >= 18 chars)
DIRECT_QUOTE_RE = re.compile(r'["\u201c][^"\u201d\n]{18,320}["\u201d]')

# Daily automated crypto/equity quote template stubs & live FX converter pages (not news reporting)
PRICE_STUB_TITLE_RE = re.compile(
    r"(?:^\s*current\s+price\s+of\s+(?:bitcoin|btc|ethereum|eth|solana|sol|xrp|gold|silver|oil|dogecoin)\b|"
    r"^\s*(?:bitcoin|ethereum|solana|gold)\s+price\s+today\b|"
    r"\bprice\s+of\s+(?:bitcoin|ethereum|solana)\s+for\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|"
    r"\b(?:to\s+(?:eur|usd|gbp|jpy|usdt|usdc)\s*\||currency\s+converter|euro\s+converter|exchange\s+rate\s+converter)\b|"
    r"\blive\s+exchange\s+rate\b|\bconverter\s*$)",
    re.I,
)
PRICE_STUB_URL_RE = re.compile(
    r"(?:/(?:article/)?price-of-(?:bitcoin|ethereum|solana|crypto|gold|silver|oil)(?:-|/|$)|"
    r"/convert/[a-z0-9-]+(?:/|$))",
    re.I,
)
PRICE_STUB_BODY_RE = re.compile(
    r"(?:^\s*at\s+\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)\s+(?:eastern|et|utc|gmt)(?:\s+time)?\s+today,\s+one\s+(?:bitcoin|ethereum|ether|solana)\b|"
    r"\bprovides?\s+the\s+live\s+exchange\s+rate\s+data\b)",
    re.I,
)

# Multi-scenario outlooks, counterfactual statistical columns & tail-risk question pieces
SCENARIO_FORECAST_TITLE_RE = re.compile(
    r"(?:\bwhat\s+could\s+knock\b.{0,50}\boff\s+course\b|"
    r"\bwould\s+be\s+trading\s+at\b.{0,40}\bif\s+you\s+take\s+out\b|"
    r"\b(?:scenarios?|risks?)\s+that\s+could\s+(?:upend|knock|derail|reshape)\b|"
    r"\bfaces?\s+a\s+major\s+test\s+in\s+20\d{2}\b|"
    r"\bsees?\s+.*\bin\s+20\d{2}\b|\bforecast(?:s)?\s+for\s+20\d{2}\b|"
    r"\b\d+\s+(?:wild|crazy|bold|surprising|outrageous)\s+predictions?\s+for\s+20\d{2}\b|"
    r"\bto\s+fall\s+in\s+20\d{2}\b|\bto\s+rise\s+in\s+20\d{2}\b|"
    r"\bwall\s+street\s+banks?\s+forecast\b|\bcould\s+upend\b|"
    r"\bdoes\s+the\s+stock\s+market\s+close\s+early\b)",
    re.I,
)
SCENARIO_FORECAST_BODY_RE = re.compile(
    r"(?:\bexplored?\s+(?:\w+|\d+)\s+scenarios?\s+that\s+could\s+upend\b|"
    r"\bwall\s+street\s+banks?\s+forecast\b|"
    r"\btongue-in-cheek\s+list\b|\bthought\s+experiments?\b|"
    r"\bif\s+you\s+take\s+out\s+all\s+fed\s+decision\s+days\b)",
    re.I,
)

# Non-market creator-economy profiles, human-interest anecdotes, ranking trivia, personal reviews & multi-year demographic trends
NON_MARKET_STORY_RE = re.compile(
    r"(?:\byoutuber\b.{0,80}\bsold\b.{0,40}\bearnings\b|"
    r"\bchristmas\s+tree\b.{0,30}\b(?:inflation|prices?)\b|"
    r"\bholiday-gift-christmas-tree\b|"
    r"\bcreator-earnings-deal\b|"
    r"\bdon['’]t\s+give\s+my\b|"
    r"\bdoes\s+the\s+stock\s+market\s+close\s+early\s+tomorrow\b|"
    r"\bhunted\s+\d+\s+years?\s+for\b|"
    r"\b(?:worker|assistant)\s+who\s+helped\s+(?:him|her)\b|"
    r"\bstill\s+(?:looking|searching)\s+for\s+(?:the|a)\s+(?:worker|assistant|stranger)\b|"
    r"\bbiographical\s+(?:anecdote|travel\s+review)\b|"
    r"\bi\s+flew\b|\bpremium\s+economy\s+cabin\b|,\s*review\s*$|"
    r"\b(?:personal|flight|cabin|hotel|airline|travel|restaurant|cruise|resort|lounge|consumer|product)\s+review\b|"
    r"^\s*top\s+\d+\s+(?:african|european|asian|american|global|richest|poorest|safest|cheapest)\s+(?:countries|nations|cities|billionaires)\b|"
    r"\bcountries\s+with\s+the\s+(?:lowest|highest|most|least)\s+debt\s+to\s+the\s+imf\b|"
    r"\b(?:millennials?|gen\s*[xz]|boomers?|baby\s+boomers?)\s+(?:are|is|may\s+be)\s+(?:leapfrogging|overtaking|outpacing|surpassing)\s+(?:millennials?|gen\s*[xz]|boomers?|baby\s+boomers?)\b|"
    r"\b(?:generational|demographic)\s+shift\s+in\s+(?:the\s+)?housing\s+market\b)",
    re.I,
)

# Section / vertical index / hub landing pages (not single news articles)
SECTION_INDEX_TITLE_RE = re.compile(
    r"^\s*(?:all|latest|browse|explore|view\s+all)\s+[a-z0-9 &/\-]{2,40}\s+"
    r"(?:insights?|news|articles?|research|reports?|analysis|stories|updates?|coverage|commentary|markets?|videos?|podcasts?)\s*$",
    re.I,
)
SECTION_INDEX_URL_RE = re.compile(
    r"^https?://(?:www\.)?(?:"
    r"bloomberg\.com/(?:fixed-income|markets|economics|crypto|technology|industries|wealth|politics|opinion|insights|news)|"
    r"reuters\.com/(?:markets|business|world|finance|legal|technology)|"
    r"ft\.com/(?:markets|companies|world|global-economy|currencies|economics|opinion)|"
    r"wsj\.com/(?:markets|economy|business|finance|world|opinion)|"
    r"cnbc\.com/(?:markets|economy|finance|crypto|investing|world)|"
    r"barrons\.com/(?:market-data|topics|markets|economy)|"
    r"theblock\.co/(?:category|latest|markets|policy)|"
    r"coindesk\.com/(?:markets|policy|tech|business)"
    r")/?(?:\?.*)?$",
    re.I,
)


def is_section_index_or_hub_page(title: str = "", url: str = "") -> bool:
    """Return True when title or URL points to a vertical section/hub index page instead of a single news event."""
    t = str(title or "").strip()
    u = str(url or "").strip()
    return bool((t and SECTION_INDEX_TITLE_RE.search(t)) or (u and SECTION_INDEX_URL_RE.search(u)))


# Annual retrospectives, year-end roundups & numbered listicles (MUST outrank embedded historical event verbs)
RETROSPECTIVE_ROUNDUP_TITLE_RE = re.compile(
    r"(?:^\s*(?:[a-z0-9&'’\-]+\s+){0,2}\d+\s+(?:biggest|top|best|worst|key|major)\s+.*\s+(?:of|for)\s+202\d\b|"
    r"^\s*top\s+\d+\s+.+\s+in\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+202\d\b|"
    r"^\s*top\s+\d+\s+.+\s+(?:of|for)\s+202\d\b|"
    r"^\s*\d+\s+(?:african|european|asian|american|global)\s+(?:countries|nations|cities)\s+with\s+the\s+(?:weakest|strongest|lowest|highest|worst|best)\b|"
    r"\bat\s+the\s+end\s+of\s+202\d\b|"
    r"^\s*the\s+year\s+in\b|"
    r"\b(?:beat|beats|beating|outperform(?:s|ed|ing)?|trail(?:s|ed|ing)?)\b.{0,40}\bby\s+(?:the\s+)?widest\s+margin\b|"
    r"\bamong\s+(?:three|four|five|six|seven|eight|nine|ten|\d+)\s+.{0,40}\bshifts?\s+for\s+202\d\b|"
    r"\b\d+\s+(?:biggest|top|best|worst)\s+(?:crypto|market|finance|economic|business)?\s*stories\s+of\s+202\d\b|"
    r"\byear[- ]in[- ]review\b|\b202\d\s+in\s+review\b|\b(?:annual|year[- ]end)\s+(?:roundup|recap|review)\b)",
    re.I,
)
RETROSPECTIVE_ROUNDUP_SUMMARY_RE = re.compile(
    r"(?:^\s*(?:reviewing|looking\s+back(?:\s+at|\s+on)?|a?\s*recap\s+of|revisiting|wrapping\s+up\s+202\d)\b|"
    r"\bon\s+track\s+to\s+record\s+(?:their|its)\s+(?:strongest|weakest|best|worst)\s+annual\s+performance\b|"
    r"\bmarks?\s+the\s+largest\s+annual\s+(?:divergence|gap|gain|drop)\b)",
    re.I,
)

# Personal essays, annual recommendation pieces, stock-pick listicles & opinion commentary
OPINION_TITLE_RE = re.compile(
    r"(?:\bdon['’]t\s+give\s+my\b|\bmy\s+(?:village|week\s+in|take\s+on|portfolio)\b|"
    r"\bwhy\s+20\d{2}\s+is\s+the\s+year\s+to\s+(?:buy|sell|invest|own|avoid)\b|"
    r"\bour\s+best\s+[a-z]+\s+ideas\s+for\s+20\d{2}\b|"
    r"\b\d+\s+(?:[a-z]+\s+){0,2}(?:stocks?|bonds?|etfs?|ideas?|wishes?)\s+(?:to\s+buy|for)\b|"
    r"\blooks?\s+like\s+a\s+bargain\b|"
    r"\buniversal\s+epic\s+income\b|"
    r"^\s*(?:opinion|column|commentary|editorial|lex|letter)\s*[:|])",
    re.I,
)
OPINION_URL_RE = re.compile(
    r"/(?:opinion|commentary|columns?|editorial|letters?|buy-bonds-20\d{2}|personal-essay)/",
    re.I,
)
OPINION_BODY_RE = re.compile(
    r"(?:\bi\s+think\s+it['’]s\s+the\s+most\s+interesting\s+opportunity\b|\bin\s+my\s+view,\s+investors\b)",
    re.I,
)

# High-significance official sovereign/policy/institutional actions that may carry fewer numeric repeats
OFFICIAL_POLICY_SIGNIFICANCE_RE = re.compile(
    r"\b(?:"
    r"trade\s+truce|extension\s+to\s+trade|export\s+controls?|tariffs?|naval\s+blockade|"
    r"sanctions?|exits?\s+.{0,35}\bstake|divests?\s+.{0,35}\bstake|"
    r"holds?\s+(?:key\s+)?(?:interest\s+)?rate|cuts?\s+(?:key\s+)?(?:interest\s+)?rate|"
    r"raises?\s+(?:key\s+)?(?:interest\s+)?rate|hikes?\s+(?:key\s+)?(?:interest\s+)?rate|"
    r"joint\s+statement|treasury\s+secretary|trade\s+representative|"
    r"passes?\s+.{0,40}\bbill|signed\s+into\s+law|debt[- ]servicing|sovereign\s+debt|"
    r"ceasefire|nuclear\s+deal|embargo|central\s+bank\s+consensus|deliberations\s+show|"
    r"boost\s+spending|increase\s+spending|fiscal\s+(?:policy|expansion|stimulus|work\s+conference|package)|"
    r"proactive\s+fiscal|prop\s+up\s+(?:the\s+)?economy|economic\s+support|stimulus\s+package|"
    r"national\s+team|central\s+huijin|coordinated\s+support|market\s+stabiliz(?:ation|ing)|"
    r"trade\s+deficit\s+widened|import\s+growth\s+hit\s+records?"
    r")\b",
    re.I,
)

# Named institutional / primary attribution cues
PRIMARY_ATTRIBUTION_RE = re.compile(
    r"\b(?:"
    r"said\s+in\s+a\s+statement|told\s+reporters|in\s+an\s+interview|according\s+to\s+(?:a\s+)?(?:filing|statement|report|data|people|officials|documents?)|"
    r"regulatory\s+filing|sec\s+filing|earnings\s+(?:call|release|report)|press\s+release|joint\s+statement|"
    r"chief\s+executive|chief\s+financial\s+officer|governor|chair(?:man|woman)?|president\s+of|"
    r"treasury\s+secretary|trade\s+representative|finance\s+minister|commerce\s+secretary|prime\s+minister|"
    r"foreign\s+ministry|commerce\s+ministry|finance\s+ministry|treasury\s+department|commerce\s+department|bureau\s+of\s+labor|white\s+house|"
    r"central\s+bank|economist\s+at|strategist\s+at|analyst\s+at|"
    r"(?:government\s+)?spokes(?:person|man|woman)\s+(?:said|declined)|officials?\s+said|ministry\s+said|"
    r"data\s+(?:showed|released)|minutes\s+showed|survey\s+showed|deliberations\s+showed"
    r")\b",
    re.I,
)

# Hard market/financial override when an article mentions a medical/political entity
# strictly in the context of M&A, IPO, valuation, earnings, stock move, or multibillion deal
FINANCIAL_OVERRIDE_RE = re.compile(
    r"\b(?:\$\d[\d.,]*\s*(?:billion|million|B|M)\b|ipo|earnings|revenue|quarterly\s+profit|"
    r"merger|acquisition|buyout|stock\s+(?:surge|plunge|rally|tumble)|shares\s+(?:rose|fell|jumped|slumped)|"
    r"bond\s+yield|central\s+bank|rate\s+(?:hike|cut)|tariff(?:s)?)\b",
    re.I,
)


def is_strictly_economic_finance_article(
    title: str,
    summary: str = "",
    url: str = "",
    paragraphs: Optional[Iterable[str]] = None,
) -> Tuple[bool, str]:
    """
    Two-stage strict economic/financial relevance validator.
    Returns (is_valid, reason).
    - Stage 1 (Discovery): checks title + RSS summary + URL.
    - Stage 2 (Post-Crawl): when `paragraphs` are supplied, also validates body lead
      and rejects zero-data generic aggregator rewrites (`Key Highlights...`).
    """
    t = str(title or "").strip()
    s = str(summary or "").strip()
    u = str(url or "").strip()
    if not t:
        return False, "empty_title"

    if re.search(r"/(?:convert/[a-z0-9-]+|news-release)(?:/|$)", u, re.I):
        return False, "converter_or_press_release_url"
    if is_low_value_roundup_or_promo(title=t, url=u, summary=s):
        return False, "roundup_or_promo"

    head_blob = f"{t} {s}"
    if HARD_OFF_TOPIC_NO_OVERRIDE_RE.search(head_blob):
        return False, "hard_off_topic_noise"
    if OFF_TOPIC_NON_FINANCE_RE.search(head_blob):
        # Allow only if headline itself is clearly a hard financial/M&A/market event
        if not FINANCIAL_OVERRIDE_RE.search(t):
            return False, "off_topic_non_finance"

    if PERSONAL_ADVICE_CLICKBAIT_RE.search(head_blob):
        return False, "personal_advice_clickbait"

    title_matches = ECONOMIC_CORE_RE.findall(t)
    lead_paras = [str(p or "").strip() for p in (paragraphs or ()) if str(p or "").strip()][:4]
    # Stage 2 (post-crawl): validate against actual title + body paragraphs, never letting an
    # off-topic RSS teaser word (e.g. "export the concept") smuggle a non-finance body through.
    lead_blob = " ".join([t] + lead_paras) if lead_paras else f"{t} {s}"
    lead_matches = {m.lower() for m in ECONOMIC_CORE_RE.findall(lead_blob)}

    # Reject empty/generic aggregator rewrites like "Key Highlights..." with 0 numbers & 0 quotes
    if paragraphs:
        all_paras = [str(p or "").strip() for p in paragraphs if str(p or "").strip()]
        body_full = " ".join(all_paras)
        if re.match(r"^key\s+highlights", body_full, re.I):
            q_cnt = len(QUANT_METRIC_RE.findall(body_full))
            qt_cnt = len(DIRECT_QUOTE_RE.findall(body_full))
            if q_cnt == 0 and qt_cnt == 0:
                return False, "generic_syndication_boilerplate"
        if OFF_TOPIC_NON_FINANCE_RE.search(t + " " + " ".join(all_paras[:2])):
            if not FINANCIAL_OVERRIDE_RE.search(t):
                return False, "off_topic_body"

    # Positive relevance gating:
    # - Headline matches at least 1 strong economic term -> PASS
    # - Or headline + summary/lead matches >= 2 distinct strong economic terms -> PASS
    if len(title_matches) >= 1:
        return True, "title_economic_match"
    if len(lead_matches) >= 2:
        return True, "lead_economic_match"

    # Dedicated pure-finance URL paths (e.g. ft.com, wsj, barrons, marketwatch, bloomberg/markets)
    # STILL require at least 1 strong economic term in summary/lead when no title match!
    low_u = u.lower()
    if len(lead_matches) >= 1 and any(
        seg in low_u
        for seg in (
            "/markets/",
            "/economy/",
            "/finance/",
            "/finance-and-economics/",
            "/currencies/",
            "barrons.com/articles",
            "marketwatch.com/story",
            "ft.com/content/",
            "wsj.com/economy",
            "wsj.com/finance",
            "wsj.com/markets",
        )
    ):
        return True, "finance_section_with_signal"

    return False, "insufficient_economic_signal"


def score_news_article(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute pure journalistic quality score (0-100) and grade (S/A/B/C) for a news article.
    Completely decoupled from crypto or automated trading metrics.
    """
    title = str(item.get("title_en") or item.get("title") or "").strip()
    source = str(item.get("source") or "").strip()
    paras_raw = item.get("paragraphs")
    if isinstance(paras_raw, list) and paras_raw:
        paras = [str(p or "").strip() for p in paras_raw if str(p or "").strip()]
    else:
        body_str = str(item.get("article_content") or item.get("full_text") or item.get("body_en") or "").strip()
        paras = [p.strip() for p in re.split(r"\n{2,}", body_str) if p.strip()]

    full_text = "\n\n".join(paras)
    char_count = len(full_text)
    paras_count = len(paras)

    # 1. Factual & Quantitative Density (0 - 30)
    quant_hits = QUANT_METRIC_RE.findall(f"{title}\n{full_text}")
    unique_quants = {re.sub(r"\s+", " ", q.strip().lower()) for q in quant_hits if q.strip()}
    quant_count = len(unique_quants)
    if quant_count == 0:
        factual_score = 0.0
    elif quant_count == 1:
        factual_score = 7.0
    elif quant_count == 2:
        factual_score = 12.0
    elif quant_count <= 4:
        factual_score = 17.5
    elif quant_count <= 7:
        factual_score = 22.5
    elif quant_count <= 11:
        factual_score = 26.5
    else:
        factual_score = 30.0

    # 2. Primary Quotes & Institutional Attribution (0 - 20)
    quotes = DIRECT_QUOTE_RE.findall(full_text)
    quote_count = len(quotes)
    if quote_count == 0:
        quote_pts = 0.0
    elif quote_count == 1:
        quote_pts = 5.0
    elif quote_count == 2:
        quote_pts = 8.0
    elif quote_count <= 4:
        quote_pts = 11.0
    else:
        quote_pts = 13.0

    attr_hits = {m.lower() for m in PRIMARY_ATTRIBUTION_RE.findall(full_text)}
    attr_pts = min(7.0, len(attr_hits) * 2.0)
    attribution_score = round(min(20.0, quote_pts + attr_pts), 1)

    # 3. Body Depth & Extraction Fidelity (0 - 25, plus penalties)
    if paras_count < 3:
        para_pts = 1.0
    elif paras_count <= 4:
        para_pts = 3.5
    elif paras_count <= 7:
        para_pts = 6.0
    else:
        para_pts = 8.0

    if char_count < 600:
        len_pts = 1.0
    elif char_count < 1400:
        len_pts = 3.5
    elif char_count < 2500:
        len_pts = 5.5
    else:
        len_pts = 7.0

    fidelity_base = 10.0
    penalties: Dict[str, float] = {}
    url_str = str(item.get("url") or "").strip()

    is_section_hub = is_section_index_or_hub_page(title, url_str)
    is_watch_stub = bool(
        re.match(r"^\s*watch\b", title, re.I)
        or re.search(r"/news/videos?/", url_str, re.I)
        or is_section_hub
    )
    if is_section_hub:
        penalties["section_index_hub"] = -38.0
    elif is_watch_stub:
        penalties["watch_video_clip"] = -14.0

    is_price_stub = bool(
        PRICE_STUB_TITLE_RE.search(title)
        or PRICE_STUB_URL_RE.search(url_str)
        or PRICE_STUB_BODY_RE.search(str(item.get("summary_en") or ""))
        or (paras and PRICE_STUB_BODY_RE.search(paras[0]))
    )
    if is_price_stub:
        penalties["price_quote_stub"] = -38.0

    is_opinion_essay = bool(
        OPINION_TITLE_RE.search(title)
        or OPINION_URL_RE.search(url_str)
        or OPINION_BODY_RE.search(" ".join(paras[:4]))
    )
    if is_opinion_essay and not is_price_stub:
        penalties["opinion_or_essay"] = -24.0

    mi_en_raw = str((item.get("ai_analysis") or {}).get("market_impact_en") or item.get("market_impact_en") or "")
    is_forecast_or_scenario = bool(
        SCENARIO_FORECAST_TITLE_RE.search(title)
        or SCENARIO_FORECAST_BODY_RE.search(" ".join([str(item.get("summary_en") or "")] + paras[:3]))
        or re.search(r"\bthought\s+experiments?\b", mi_en_raw, re.I)
    )
    if is_forecast_or_scenario and not is_price_stub:
        penalties["forecast_or_scenario"] = -24.0

    summary_lead = str(item.get("summary_en") or "").strip()
    is_retrospective_or_roundup = bool(
        RETROSPECTIVE_ROUNDUP_TITLE_RE.search(title)
        or RETROSPECTIVE_ROUNDUP_SUMMARY_RE.search(summary_lead)
        or (paras and RETROSPECTIVE_ROUNDUP_SUMMARY_RE.search(paras[0]))
        or re.search(r"\b(?:retrospective\s+review|listicle)\b", mi_en_raw, re.I)
    )
    if is_retrospective_or_roundup and not is_price_stub:
        penalties["retrospective_or_roundup"] = -38.0

    is_non_market_story = bool(
        NON_MARKET_STORY_RE.search(f"{title} {url_str}")
        or re.search(
            r"\b(?:biographical\s+(?:anecdote|travel\s+review)|personal\s+(?:travel|flight|hotel|cabin|product)\s+review|"
            r"no\s+relevance\s+to\s+macro(?:economics?)?|no\s+macro-?financial\s+or\s+trading\s+significance|"
            r"zero\s+(?:financial\s+|macro\s+)?(?:market\s+)?impact|"
            r"no\s+direct\s+macro,?\s*fx,?\s*(?:or\s+)?crypto\s+market\s+drivers|"
            r"no\s+direct\s+(?:price|material|actionable|trading|financial)\s+impact|"
            r"no\s+direct\s+actionable\s+trading\s+impact|"
            r"negligible\s+direct\s+impact\s+(?:on\s+(?:short-?term|current|broad(?:er)?|major|overall|market|macro|financial|asset|price)|for\s+(?:major|market|macro|short-?term)))\b",
            f"{mi_en_raw} {summary_lead}",
            re.I,
        )
    )
    if is_non_market_story and not is_price_stub:
        penalties["non_market_lifestyle"] = -30.0

    is_opinion_or_video = bool(is_opinion_essay or is_watch_stub)

    is_generic_boilerplate = bool(
        re.match(r"^\s*key\s+highlights", full_text, re.I)
        or re.search(r"^(?:ai-translated\s+article\s+with\s+transliterated\s+names|reporting\s+the\s+ai\s+industry\s+as\s+it\s+is\s+built)", full_text, re.I)
        or (char_count >= 2000 and quant_count == 0 and quote_count == 0)
    )
    if is_generic_boilerplate:
        penalties["zero_evidence_boilerplate"] = -18.0

    if paras_count < 4 or char_count < 800:
        penalties["thin_body"] = -8.0

    if paras and (
        has_paywall_or_truncation_noise(paras)
        or any(is_paywall_or_login_noise(p) or is_newsletter_or_promo_noise(p) for p in paras[:8])
    ):
        penalties["paywall_or_noise"] = -25.0

    depth_and_fidelity = round(max(0.0, para_pts + len_pts + fidelity_base), 1)

    # 4. Topic Specificity & Event Focus (0 - 10)
    title_core_hits = {m.lower() for m in ECONOMIC_CORE_RE.findall(title)}
    lead_core_hits = {m.lower() for m in ECONOMIC_CORE_RE.findall(f"{title} {' '.join(paras[:3])}")}
    title_has_num = bool(QUANT_METRIC_RE.search(title))
    focus_pts = 3.0
    if len(title_core_hits) >= 2:
        focus_pts += 4.0
    elif len(title_core_hits) == 1:
        focus_pts += 2.5
    if len(lead_core_hits) >= 4:
        focus_pts += 2.0
    elif len(lead_core_hits) >= 2:
        focus_pts += 1.0
    if title_has_num:
        focus_pts += 1.0
    if OFF_TOPIC_NON_FINANCE_RE.search(title) or PERSONAL_ADVICE_CLICKBAIT_RE.search(title):
        focus_pts = 0.0
        penalties["off_topic"] = -25.0
    topic_specificity = round(min(10.0, focus_pts), 1)

    # 5. Source Editorial Credibility Baseline (0 - 10, strictly capped)
    auth_raw = SOURCE_CREDIBILITY_BASE.get(source, 78)
    source_credibility = round(max(4.0, min(10.0, 4.0 + ((auth_raw - 70.0) / 30.0) * 6.0)), 1)

    # 6. Rich Media Completeness (0 - 5)
    cover = str(item.get("cover_image") or item.get("image_url") or "").strip()
    has_real_cover = bool(cover and not cover.lower().endswith("og-default.jpg"))
    inline_imgs = item.get("inline_images") if isinstance(item.get("inline_images"), list) else []
    inline_vids = item.get("inline_videos") if isinstance(item.get("inline_videos"), list) else []
    has_video = bool(item.get("video_url") or inline_vids)
    media_pts = (3.0 if has_real_cover else 0.0) + (2.0 if (len(inline_imgs) >= 1 or has_video) else 0.0)
    media_completeness = round(min(5.0, media_pts), 1)

    # Official sovereign/policy significance bonus for top-tier original news with fewer raw numeric repeats
    policy_bonus = 0.0
    if (
        not is_price_stub
        and not is_opinion_or_video
        and not is_forecast_or_scenario
        and not is_retrospective_or_roundup
        and not is_non_market_story
        and not is_generic_boilerplate
        and not penalties.get("paywall_or_noise")
        and not penalties.get("off_topic")
        and source_credibility >= 8.5
        and OFFICIAL_POLICY_SIGNIFICANCE_RE.search(f"{title} {' '.join(paras[:2])}")
        and (quant_count <= 3 or media_pts == 0.0)
    ):
        policy_bonus = 14.0

    editorial_total = round(
        max(
            0.0,
            min(
                100.0,
                factual_score
                + attribution_score
                + depth_and_fidelity
                + topic_specificity
                + source_credibility
                + media_completeness,
            ),
        ),
        1,
    )

    # Event materiality (0-100): measures real asset-pricing / sovereign macro significance vs long essays
    _core_econ_re = re.compile(
        r"\b(?:u\.?s\.?|united\s+states|american|china|chinese|eurozone|ecb|europe|eu|japan|japanese|boj|u\.?k\.?|britain|boe|canada|boc|fed|fomc|middle\s+east|iran|opec|global)\b",
        re.I,
    )
    _regional_trade_deficit_re = re.compile(r"\b(?:trade\s+deficit|import\s+growth|exports?\s+climbed)\b", re.I)
    _energy_chokepoint_re = re.compile(
        r"\b(?:middle\s+east|strait\s+of\s+hormuz|persian\s+gulf|red\s+sea|shipping\s+risks?|naval\s+blockade|blockade|embargo|pipeline\s+attack|refinery\s+attack|opec\+?)\b",
        re.I,
    )
    _energy_asset_re = re.compile(r"\b(?:oil|crude|brent|wti|lng|gas|energy|tanker|shipping)\b", re.I)
    lead_mat_blob = f"{title} {summary_lead} {' '.join(paras[:2])}"
    is_non_core_regional_trade = bool(
        _regional_trade_deficit_re.search(lead_mat_blob)
        and not _core_econ_re.search(title)
        and not re.search(r"\b(?:rate\s+(?:cut|hike|decision)|default|imf|central\s+bank)\b", title, re.I)
    )

    mat_base = 25.0 + (source_credibility * 2.5)
    if OFFICIAL_POLICY_SIGNIFICANCE_RE.search(lead_mat_blob):
        mat_base += 8.0 if is_non_core_regional_trade else 28.0
    elif len(title_core_hits) >= 2:
        mat_base += 14.0
    elif len(title_core_hits) == 1:
        mat_base += 6.0
    if _energy_chokepoint_re.search(lead_mat_blob) and _energy_asset_re.search(lead_mat_blob):
        mat_base += 22.0
    if re.search(r"\b(?:fed|fomc|ecb|boj|boe|pboc|cpi|pce|ppi|gdp|payroll|tariff|trade\s+deficit|fiscal|rate\s+(?:cut|hike|decision)|etf\s+(?:inflow|outflow)|exploit|hack)\b", title, re.I):
        mat_base += 4.0 if is_non_core_regional_trade else 12.0
    if re.search(r"\b(?:four-year|by\s+fiscal\s+203\d|in\s+203\d|decade|50\s+years)\b", f"{title} {summary_lead}", re.I):
        mat_base -= 18.0
    if re.search(r"\b(?:wall-st-week-ahead|investors?\s+eye|to\s+close\s+out\s+.*year|week\s+ahead)\b", f"{title} {url_str}", re.I):
        mat_base -= 22.0
    if is_non_core_regional_trade:
        mat_base = min(mat_base, 60.0)
    if is_retrospective_or_roundup or is_non_market_story or is_price_stub or is_watch_stub or is_opinion_essay:
        mat_base = min(mat_base, 12.0)
    elif is_forecast_or_scenario:
        mat_base = min(mat_base, 35.0)
    event_materiality = round(max(0.0, min(100.0, mat_base)), 1)

    trad_score = event_materiality
    if str(item.get("sector") or "").lower() == "deals":
        trad_score = min(trad_score, 25.0)
    if is_retrospective_or_roundup or is_non_market_story or is_price_stub or is_watch_stub or is_opinion_essay:
        trad_score = 0.0
    tradability_score = round(max(0.0, min(100.0, trad_score)), 1)

    penalty_total = sum(penalties.values())
    raw_total = (
        factual_score
        + attribution_score
        + depth_and_fidelity
        + topic_specificity
        + source_credibility
        + media_completeness
        + policy_bonus
        + penalty_total
    )
    final_score = round(max(0.0, min(100.0, raw_total)), 1)
    # Prevent high-word-count retrospectives or lifestyle/anecdote essays from taking A/S grades
    if is_retrospective_or_roundup or is_non_market_story or is_price_stub:
        final_score = min(final_score, 45.0)

    if final_score >= 80.0:
        grade = "S"
    elif final_score >= 68.0:
        grade = "A"
    elif final_score >= 50.0:
        grade = "B"
    else:
        grade = "C"

    return {
        "quality_score": final_score,
        "quality_grade": grade,
        "quality_breakdown": {
            "editorial_score": editorial_total,
            "event_materiality": event_materiality,
            "tradability_score": tradability_score,
            "factual_density": factual_score,
            "primary_attribution": attribution_score,
            "depth_and_fidelity": depth_and_fidelity,
            "topic_specificity": topic_specificity,
            "source_credibility": source_credibility,
            "media_completeness": media_completeness,
            "official_policy_bonus": policy_bonus,
            "penalties": penalties,
            "metrics": {
                "quant_count": quant_count,
                "quote_count": quote_count,
                "attribution_hits": len(attr_hits),
                "paras_count": paras_count,
                "char_count": char_count,
                "image_count": (1 if has_real_cover else 0) + len(inline_imgs),
                "video_count": len(inline_vids) or (1 if has_video else 0),
                "is_watch_stub": is_watch_stub,
                "is_price_stub": is_price_stub,
                "is_opinion_or_video": is_opinion_or_video,
                "is_forecast_or_scenario": is_forecast_or_scenario,
                "is_retrospective_or_roundup": is_retrospective_or_roundup,
                "is_non_market_story": is_non_market_story,
            },
        },
    }
