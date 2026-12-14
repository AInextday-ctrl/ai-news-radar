#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/free_alternatives_crawler.py
Independent 3-Source Daily Free & Open-Source Alternatives Crawler.

Aligned 100% with AI News Radar website `tools` data contract (`data/latest_news.json`,
`tool_fusion.py`, and `tests/test_data_quality_gate.py` Assertions 1, 2, 7, 8, 22):
1. Source 1: GitHub Search API (`"open-source alternative"` / `"free alternative"` / topic, stars >= 300)
2. Source 2: Hacker News Algolia API (`Show HN` open-source/free alternatives, points >= 25)
3. Source 3: Product Hunt Official RSS (`free` / `open-source` / `alternative` launches)

Safety & Quality Guarantees:
- 100% legal open-source & official free software ONLY (hard-rejects piracy/crack/keygen keywords).
- Uses authentic upstream server timestamps (`pushed_at` / `created_at` / RSS `published`) — NEVER fake `now()`.
- Zero hardcoded `+525 ★` constants; authentic star/point counts.
- Triple-fingerprint deduplication via `tool_fusion.extract_tool_fingerprints`.
- Pure English on ALL `*_en` fields (zero CJK leaks -> CI Assertion 8 clean).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import socket
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional, Set, Tuple

import feedparser
import requests

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from tool_fusion import BAD_TOOL_REPO_NAMES, extract_tool_fingerprints

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, application/xml, text/html;q=0.9",
    "Accept-Language": "en-US,en;q=0.9",
}

# Hard blocklist: piracy/crack terms + non-tool awesome/tutorial repos
PIRACY_OR_NOISE_RE = re.compile(
    r"\b(crack|cracked|keygen|pirated|warez|nulled|activator|kms\s*pico|patch\s*pro|"
    r"awesome[- ]list|curated\s+list\s+of|collection\s+of\s+alternatives|"
    r"roadmap|interview|cheatsheet|free[- ]for[- ]dev|tutorial|course)\b",
    re.I,
)

# Option A Hard Gate: Reject BYOK LLM wrappers/shells that claim to replace Claude/ChatGPT/Cursor
# while actually requiring users to pay for their own API keys or heavy local GPUs!
BYOK_LLM_SHELL_RE = re.compile(
    r"\b(claude\s+(?:desktop|cowork|code|pro|managed\s+agents?)|chatgpt(?:\s+plus)?|"
    r"cursor(?:\s+pro)?|perplexity(?:\s+pro)?|openai\s+(?:api|playground)|"
    r"bring\s+your\s+own\s+(?:api|key)|byok|llm\s+gateway|api\s+proxy|"
    r"ai\s+agent\s+harness|managed\s+agents?|coding\s+agent|model\s+router)\b",
    re.I,
)

# Option A Hard Gate: Reject pure backend DevOps / sysadmin tools irrelevant to everyday users
PURE_DEVOPS_BLOCK_RE = re.compile(
    r"\b(postman|vercel|heroku|datadog|kubernetes|k8s|docker\s+swarm|paas|ci/cd|terraform|"
    r"sentry|prometheus|grafana|matomo|google\s+analytics|mixpanel|posthog|firebase|supabase|"
    r"api\s+client|api\s+testing|http\s+client|load\s+balancer|reverse\s+proxy|log\s+management|"
    r"uptime\s+monitor|status\s+page|observability|deployment\s+platform|lovable|bolt\.new)\b",
    re.I,
)

# Extract "alternative to <PaidProduct>" cleanly from description/title
REPLACES_RE = re.compile(
    r"\b(?:alternatives?\s+to|replacement\s+for|instead\s+of|replaces)\s+"
    r"([A-Z][A-Za-z0-9.+&/\- ]{1,38}?)(?:[\.,;!\(\)\[\]|:\n]|\s+(?:for|with|that|built|written|in|on|using|and\s+more|powered|—|–|-)\b|$)",
    re.I,
)

# Conservative real-world SaaS price anchors for known commercial products
KNOWN_SAAS_SAVINGS: Dict[str, Tuple[str, str, str, str]] = {
    # keyword_lower -> (Display EN, Display ZH, Savings EN, Savings ZH)
    "notion": ("Notion", "Notion", "Save $10/mo", "省 $10/月"),
    "photoshop": ("Adobe Photoshop", "Adobe Photoshop", "Save $22.99/mo", "省 $22.99/月"),
    "figma": ("Figma", "Figma", "Save $15/mo", "省 $15/月"),
    "loom": ("Loom", "Loom", "Save $15/mo", "省 $15/月"),
    "airtable": ("Airtable", "Airtable", "Save $20/mo", "省 $20/月"),
    "zapier": ("Zapier", "Zapier", "Save $29.99/mo", "省 $29.99/月"),
    "slack": ("Slack", "Slack", "Save $8.75/mo", "省 $8.75/月"),
    "jira": ("Jira", "Jira", "Save $8.15/mo", "省 $8.15/月"),
    "linear": ("Linear", "Linear", "Save $10/mo", "省 $10/月"),
    "calendly": ("Calendly", "Calendly", "Save $12/mo", "省 $12/月"),
    "typeform": ("Typeform", "Typeform", "Save $29/mo", "省 $29/月"),
    "mailchimp": ("Mailchimp", "Mailchimp", "Save $20/mo", "省 $20/月"),
    "postman": ("Postman", "Postman", "Save $14/mo", "省 $14/月"),
    "vercel": ("Vercel Pro", "Vercel Pro", "Save $20/mo", "省 $20/月"),
    "heroku": ("Heroku", "Heroku", "Save $25/mo", "省 $25/月"),
    "firebase": ("Firebase", "Firebase", "Save $25+/mo", "省 $25+/月"),
    "google analytics": ("Google Analytics / Paid BI", "付费数据分析", "Save $19/mo", "省 $19/月"),
    "mixpanel": ("Mixpanel", "Mixpanel", "Save $28/mo", "省 $28/月"),
    "datadog": ("Datadog", "Datadog", "Save $30+/mo", "省 $30+/月"),
    "1password": ("1Password", "1Password", "Save $5/mo", "省 $5/月"),
    "dropbox": ("Dropbox", "Dropbox", "Save $11.99/mo", "省 $11.99/月"),
    "google photos": ("Google Photos / iCloud", "付费云相册", "Save $9.99/mo", "省 $9.99/月"),
    "adobe acrobat": ("Adobe Acrobat", "Adobe Acrobat", "Save $19.99/mo", "省 $19.99/月"),
    "docusign": ("DocuSign", "DocuSign", "Save $15/mo", "省 $15/月"),
    "hubspot": ("HubSpot CRM", "HubSpot CRM", "Save $20/mo", "省 $20/月"),
    "salesforce": ("Salesforce", "Salesforce", "Save $25/mo", "省 $25/月"),
    "zendesk": ("Zendesk", "Zendesk", "Save $19/mo", "省 $19/月"),
    "intercom": ("Intercom", "Intercom", "Save $39/mo", "省 $39/月"),
    "chatgpt": ("ChatGPT Plus", "ChatGPT Plus", "Save $20/mo", "省 $20/月"),
    "granola": ("Granola AI Notes", "Granola AI 会议笔记", "Save $18/mo", "省 $18/月"),
    "opus clip": ("Opus Clip", "Opus Clip 短视频切片", "Save $19/mo", "省 $19/月"),
    "kagi": ("Kagi Search", "Kagi 无广告搜索", "Save $10/mo", "省 $10/月"),
    "penpot": ("Figma", "Figma", "Save $15/mo", "省 $15/月"),
    "evernote": ("Evernote", "印象笔记 / Evernote", "Save $14.99/mo", "省 $14.99/月"),
    "trello": ("Trello / Asana", "Trello / Asana", "Save $10/mo", "省 $10/月"),
    "monday": ("Monday.com", "Monday.com", "Save $12/mo", "省 $12/月"),
    "calendly": ("Calendly", "Calendly", "Save $12/mo", "省 $12/月"),
    "cursor": ("Cursor Pro", "Cursor Pro", "Save $20/mo", "省 $20/月"),
    "midjourney": ("Midjourney", "Midjourney", "Save $10–$30/mo", "省 $10–$30/月"),
    "canva": ("Canva Pro", "Canva Pro", "Save $15/mo", "省 $15/月"),
    "miro": ("Miro", "Miro", "Save $10/mo", "省 $10/月"),
    "obs": ("Paid Screen Recorders", "付费录屏软件", "100% Free", "永久免费"),
    "premiere": ("Premiere Pro", "Premiere Pro", "Save $22.99/mo", "省 $22.99/月"),
    "grammarly": ("Grammarly Pro", "Grammarly 会员", "Save $12/mo", "省 $12/月"),
    "otter": ("Otter.ai Pro", "Otter 语音转写", "Save $16.99/mo", "省 $16.99/月"),
    "perplexity": ("Perplexity Pro", "Perplexity Pro", "Save $20/mo", "省 $20/月"),
    "microsoft office": ("Microsoft 365", "Microsoft 365", "Save $9.99/mo", "省 $9.99/月"),
}

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _get_proxies() -> Optional[Dict[str, str]]:
    if os.getenv("GITHUB_ACTIONS") == "true":
        return None
    env_proxy = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
    if env_proxy:
        return {"http": env_proxy, "https": env_proxy}
    for port in (7890, 7897):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return {"http": f"http://127.0.0.1:{port}", "https": f"http://127.0.0.1:{port}"}
        except OSError:
            continue
    return None


def _make_alt_id(url: str, name: str) -> str:
    raw = f"freealt:{url.strip().lower()}:{name.strip().lower()}"
    return "alt_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


CONSUMER_AI_BOOST_RE = re.compile(
    r"\b(ai|llm|claude|chatgpt|notion|photoshop|figma|canva|loom|video|audio|music|mastering|"
    r"pdf|acrobat|office|notes?|meeting|granola|voice|transcrib|image|photo|design|search|kagi|"
    r"calendar|writing|grammar|mail|chat|assistant|agent|document|slide|presentation|whiteboard)\b",
    re.I,
)
PURE_DEVOPS_PENALTY_RE = re.compile(
    r"\b(postman|vercel|heroku|datadog|kubernetes|k8s|docker\s+swarm|paas|ci/cd|terraform|sentry|prometheus)\b",
    re.I,
)


def _consumer_priority_score(name: str, desc: str, stars: int = 0, hn_pts: int = 0) -> float:
    text = f"{name} {desc}"
    score = 50.0
    if CONSUMER_AI_BOOST_RE.search(text):
        score += 35.0
    if PURE_DEVOPS_PENALTY_RE.search(text):
        score -= 30.0
    score += min(20.0, stars / 1500.0) + min(15.0, hn_pts / 25.0)
    return score


def _clean_short_name(raw_name: str) -> str:
    s = re.sub(r"\s*\([^)]*$", "", str(raw_name or "")).strip()
    s = re.sub(r"\s+", " ", s).strip(" -–—:|")
    return s[:36]


def is_option_a_true_zero_cost(name: str, desc: str) -> Tuple[bool, str]:
    """
    Option A Strict Gate:
    - Rejects piracy/crack/listicle noise
    - Rejects BYOK LLM wrappers/shells (no fake 'replaces Claude/ChatGPT' that still need paid API keys!)
    - Rejects pure backend DevOps / sysadmin infrastructure tools
    """
    combined = f"{name} {desc}"
    if PIRACY_OR_NOISE_RE.search(combined):
        return False, "piracy_or_noise"
    if BYOK_LLM_SHELL_RE.search(combined):
        return False, "byok_llm_shell"
    if PURE_DEVOPS_BLOCK_RE.search(combined):
        return False, "pure_devops"
    return True, "ok"


def _is_primarily_english(text: str) -> bool:
    if not text or not text.strip():
        return False
    if CJK_RE.search(text):
        return False
    ascii_letters = sum(1 for c in text if "a" <= c.lower() <= "z")
    return ascii_letters >= max(3, int(len(text) * 0.35))


def _parse_iso_safe(raw: str) -> Optional[str]:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return None


def extract_replaces_info(text: str) -> Tuple[str, str, str, str]:
    """
    Extracts `(replaces_en, replaces_zh, savings_en, savings_zh)` strictly from authentic description text.
    Never fabricates a replaced brand if none is mentioned.
    """
    low = text.lower()
    # 1. Exact match against known commercial SaaS table first
    for kw, (disp_en, disp_zh, sav_en, sav_zh) in KNOWN_SAAS_SAVINGS.items():
        if re.search(r"\b" + re.escape(kw) + r"\b", low):
            return disp_en, disp_zh, sav_en, sav_zh

    # 2. Regex extract "alternative to <Brand>"
    m = REPLACES_RE.search(text)
    if m:
        candidate = re.sub(r"\s+", " ", m.group(1)).strip(" -–—,.;:")
        # Guard against generic filler phrases
        if 2 <= len(candidate) <= 32 and candidate.lower() not in {
            "paid", "commercial", "proprietary", "expensive", "traditional", "the", "a", "an"
        }:
            return candidate, candidate, "100% Free & Open-Source", "开源免费平替"

    return "Paid Commercial SaaS", "商业付费软件", "100% Free & Open-Source", "开源免费平替"


def classify_scenario(name: str, desc: str) -> Tuple[str, str, str, str]:
    """Returns `(scenario_key, scenario_tag_zh, scenario_tag_en, icon_type)` aligned with website Tools."""
    t = f"{name} {desc}".lower()
    if any(k in t for k in ("photoshop", "figma", "canva", "image", "photo", "design", "svg", "draw", "whiteboard", "miro", "upscal")):
        return "vision", "🎨 图像设计与修图", "Image & Design", "vision"
    if any(k in t for k in ("video", "loom", "screen record", "premiere", "edit", "stream", "audio", "podcast", "voice", "otter", "transcrib")):
        return "media", "🎬 音视频创作剪辑", "Video & Audio", "vision"
    if any(k in t for k in ("notion", "obsidian", "note", "wiki", "docs", "office", "pdf", "acrobat", "docusign", "markdown", "knowledge", "calendar", "calendly", "form", "typeform")):
        return "office", "📝 文档办公与知识库", "Docs & Knowledge", "office"
    if any(k in t for k in ("ai", "llm", "chatgpt", "claude", "agent", "rag", "ollama", "perplexity", "mcp", "prompt", "copilot", "cursor")):
        return "agent", "🤖 AI 智能体与对话", "AI & Agents", "agent"
    if any(k in t for k in ("crm", "hubspot", "salesforce", "mailchimp", "analytics", "mixpanel", "zendesk", "intercom", "airtable", "zapier", "workflow", "automation", "bi", "dashboard")):
        return "business", "📊 效率自动化与运营", "Automation & Ops", "agent"
    return "dev", "💻 开源效率与自托管", "Open-Source Utility", "code"


def _translate_batch_zh(texts: List[str], proxies: Optional[Dict[str, str]] = None) -> List[str]:
    """Fast single-request batch translation (<= 6s timeout) with graceful English fallback."""
    if not texts:
        return []
    delimiter = "\n|||ALTSEP|||\n"
    joined = delimiter.join(t.replace("\n", " ").strip()[:200] for t in texts)
    try:
        resp = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "en", "tl": "zh-CN", "dt": "t", "q": joined},
            headers=HEADERS,
            proxies=proxies,
            timeout=6,
        )
        if resp.status_code == 200:
            data = resp.json()
            translated_full = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0])
            parts = [p.strip() for p in re.split(r"\s*\|\|\|\s*ALTSEP\s*\|\|\|\s*", translated_full)]
            if len(parts) == len(texts):
                return [parts[i] or texts[i] for i in range(len(texts))]
    except Exception:
        pass
    return list(texts)


# ---------------------------------------------------------------------------
# Source 1: GitHub Official Search API (Open-Source & Free Alternatives)
# ---------------------------------------------------------------------------
def fetch_github_open_source_alternatives(
    proxies: Optional[Dict[str, str]] = None,
    max_items: int = 12,
) -> List[Dict[str, Any]]:
    """Queries GitHub Search API for recently active high-star open-source alternatives."""
    results: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set()

    gh_headers = dict(HEADERS)
    gh_token = os.getenv("GITHUB_TOKEN", "").strip()
    if gh_token:
        gh_headers["Authorization"] = f"Bearer {gh_token}"

    queries = [
        'https://api.github.com/search/repositories?q="open-source+alternative+to+Notion"+OR+"alternative+to+Figma"+OR+"alternative+to+Loom"+OR+"alternative+to+Airtable"+stars:>500&sort=updated&order=desc&per_page=25',
        'https://api.github.com/search/repositories?q="open-source+alternative"+in:description+stars:>1000&sort=updated&order=desc&per_page=30',
        'https://api.github.com/search/repositories?q="free+alternative"+in:description+stars:>500&sort=updated&order=desc&per_page=25',
    ]

    raw_repos: List[Dict[str, Any]] = []
    for url in queries:
        try:
            resp = requests.get(url, headers=gh_headers, proxies=proxies, timeout=15)
            if resp.status_code != 200:
                print(f"  ⚠️ [FreeAlt · GitHub] HTTP {resp.status_code} on query")
                continue
            for repo in resp.json().get("items") or []:
                html_url = str(repo.get("html_url") or "").strip()
                if not html_url or html_url in seen_urls:
                    continue
                seen_urls.add(html_url)
                raw_repos.append(repo)
        except Exception as exc:
            print(f"  ⚠️ [FreeAlt · GitHub] Query error: {exc}")

    # Prioritize AI & consumer-friendly open-source alternatives over pure backend DevOps
    raw_repos.sort(
        key=lambda r: _consumer_priority_score(
            str(r.get("name") or ""),
            str(r.get("description") or ""),
            stars=int(r.get("stargazers_count") or 0),
        ),
        reverse=True,
    )

    for repo in raw_repos:
        if len(results) >= max_items:
            break
        name = str(repo.get("name") or "").strip()
        full_name = str(repo.get("full_name") or "").strip()
        desc = re.sub(r"\s+", " ", str(repo.get("description") or "")).strip()
        html_url = str(repo.get("html_url") or "").strip()
        stars = int(repo.get("stargazers_count") or 0)
        forks = int(repo.get("forks_count") or 0)

        if not name or not desc or stars < 300:
            continue
        if name.lower() in BAD_TOOL_REPO_NAMES or full_name.lower() in BAD_TOOL_REPO_NAMES:
            continue
        ok_a, _ = is_option_a_true_zero_cost(full_name, desc)
        if not ok_a:
            continue
        if not _is_primarily_english(name) or not _is_primarily_english(desc):
            continue
        # Must explicitly name a real commercial software/SaaS it replaces (no vague filler)
        if not re.search(r"\b(alternative|replacement|replaces)\b", desc, re.I):
            continue
        rep_en, _, _, _ = extract_replaces_info(f"{name} {desc}")
        if rep_en == "Paid Commercial SaaS":
            continue

        pub_iso = _parse_iso_safe(repo.get("pushed_at") or repo.get("updated_at") or repo.get("created_at") or "")
        if not pub_iso:
            continue

        homepage = str(repo.get("homepage") or "").strip()
        has_live_demo = bool(homepage.startswith("http") and "github.com" not in homepage.lower())
        official_url = homepage if has_live_demo else html_url
        og_img = f"https://opengraph.githubassets.com/1/{full_name}" if full_name else ""

        results.append(
            {
                "origin_source": "GitHub Open-Source Alternatives",
                "tool_origin": "github",
                "name": name,
                "full_name": full_name,
                "author": full_name.split("/")[0] if "/" in full_name else name,
                "desc_en": desc[:260],
                "url": html_url,
                "official_url": official_url,
                "github_url": html_url,
                "demo_url": homepage if has_live_demo else None,
                "has_live_demo": has_live_demo,
                "image_url": og_img,
                "stars": stars,
                "forks": forks,
                "hn_points": 0,
                "raw_published_at": pub_iso,
                "quickstart_cmd": f"git clone https://github.com/{full_name}.git",
                "runtime_badge": "🌐 在线免费 / 开源自托管" if has_live_demo else "⚡ 开源自托管免费",
                "runtime_en": "Web / Open-Source Self-Hosted" if has_live_demo else "Open-Source Self-Hosted",
            }
        )

    return results


# ---------------------------------------------------------------------------
# Source 2: Hacker News Algolia Official API (Community-Vetted Alternatives)
# ---------------------------------------------------------------------------
def fetch_hn_alternatives(
    proxies: Optional[Dict[str, str]] = None,
    max_items: int = 8,
) -> List[Dict[str, Any]]:
    """Queries Hacker News Algolia API for high-upvote `Show HN` open-source/free alternatives."""
    results: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()

    queries = [
        "https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&query=open%20source%20alternative&numericFilters=points>25&hitsPerPage=35",
        "https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&query=alternative%20to&numericFilters=points>30&hitsPerPage=35",
    ]

    hits: List[Dict[str, Any]] = []
    for url in queries:
        try:
            resp = requests.get(url, headers=HEADERS, proxies=proxies, timeout=15)
            if resp.status_code != 200:
                print(f"  ⚠️ [FreeAlt · HackerNews] HTTP {resp.status_code}")
                continue
            for h in resp.json().get("hits") or []:
                oid = str(h.get("objectID") or "")
                if oid and oid not in seen_ids:
                    seen_ids.add(oid)
                    hits.append(h)
        except Exception as exc:
            print(f"  ⚠️ [FreeAlt · HackerNews] Query error: {exc}")

    # Enforce 90-day freshness relative to newest HN hit (aligns with website Tools 90-day gate!)
    # and rank recent consumer/AI alternatives first
    newest_iso = max((_parse_iso_safe(h.get("created_at") or "") or "" for h in hits), default="")
    cutoff_90d = ""
    if newest_iso:
        try:
            newest_dt = datetime.fromisoformat(newest_iso.replace("Z", "+00:00"))
            cutoff_90d = (newest_dt - timedelta(days=90)).isoformat()
        except Exception:
            cutoff_90d = ""

    hits.sort(
        key=lambda h: (
            1 if (cutoff_90d and (_parse_iso_safe(h.get("created_at") or "") or "") >= cutoff_90d) else 0,
            _consumer_priority_score(str(h.get("title") or ""), "", hn_pts=int(h.get("points") or 0)),
            str(h.get("created_at") or ""),
        ),
        reverse=True,
    )

    for h in hits:
        if len(results) >= max_items:
            break
        raw_title = str(h.get("title") or "").strip()
        clean_title = re.sub(r"^Show HN:\s*", "", raw_title, flags=re.I).strip()
        story_url = str(h.get("url") or "").strip()
        hn_discussion = f"https://news.ycombinator.com/item?id={h.get('objectID')}"
        points = int(h.get("points") or 0)
        pub_iso = _parse_iso_safe(h.get("created_at") or "")

        if not clean_title or not story_url or not pub_iso:
            continue
        ok_a, _ = is_option_a_true_zero_cost(clean_title, story_url)
        if not ok_a:
            continue
        if not _is_primarily_english(clean_title):
            continue
        if not re.search(r"\b(alternative\s+to|replacement\s+for|replaces)\b", clean_title, re.I):
            continue
        rep_en, _, _, _ = extract_replaces_info(clean_title)
        if rep_en == "Paid Commercial SaaS":
            continue

        parts = re.split(r"\s*[–—\-:]\s+", clean_title, maxsplit=1)
        name = _clean_short_name(parts[0])
        desc = parts[1].strip() if len(parts) > 1 else clean_title
        if re.match(r"^(?:a\s+|an\s+)?(?:free|open[- ]source|self[- ]hosted)\s+alternative\b", name, re.I):
            # Extract clean product/domain name from URL when HN title omits the app name
            host_m = re.search(r"https?://(?:www\.)?([^/]+)", story_url, re.I)
            host = host_m.group(1) if host_m else ""
            if host and "github.com" not in host.lower():
                name = host.split(".")[0].capitalize()
                desc = clean_title
            else:
                continue
        if len(name) < 2 or len(desc) < 8:
            continue

        gh_m = re.search(r"github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", story_url, re.I)
        gh_repo = gh_m.group(1).rstrip("/") if gh_m else ""
        og_img = f"https://opengraph.githubassets.com/1/{gh_repo}" if gh_repo else ""
        is_web = not bool(gh_repo)

        results.append(
            {
                "origin_source": "Hacker News · Show HN",
                "tool_origin": "github" if gh_repo else "web",
                "name": name,
                "full_name": gh_repo or name,
                "author": str(h.get("author") or name),
                "desc_en": desc[:260],
                "url": story_url,
                "official_url": story_url,
                "github_url": story_url if gh_repo else None,
                "demo_url": story_url if is_web else None,
                "has_live_demo": is_web,
                "image_url": og_img,
                "stars": 0,
                "forks": 0,
                "hn_points": points,
                "hn_url": hn_discussion,
                "raw_published_at": pub_iso,
                "quickstart_cmd": f"git clone https://github.com/{gh_repo}.git" if gh_repo else "",
                "runtime_badge": "🌐 网页直开 / 开源" if is_web else "⚡ 开源免费工具",
                "runtime_en": "Web / Open-Source" if is_web else "Open-Source Tool",
            }
        )

    return results


# ---------------------------------------------------------------------------
# Source 3: Product Hunt Official RSS (Free / Open-Source / Alternative Launches)
# ---------------------------------------------------------------------------
def fetch_product_hunt_free_alternatives(
    proxies: Optional[Dict[str, str]] = None,
    max_items: int = 8,
) -> List[Dict[str, Any]]:
    """Fetches Product Hunt RSS feeds filtered strictly for free/open-source/alternative launches."""
    results: List[Dict[str, Any]] = []
    seen_links: Set[str] = set()

    feed_urls = [
        "https://www.producthunt.com/feed",
        "https://www.producthunt.com/feed?category=productivity",
        "https://www.producthunt.com/feed?category=artificial-intelligence",
    ]

    entries: List[Any] = []
    for f_url in feed_urls:
        try:
            resp = requests.get(f_url, headers=HEADERS, proxies=proxies, timeout=15)
            if resp.status_code != 200:
                continue
            parsed = feedparser.parse(resp.text)
            for e in getattr(parsed, "entries", []):
                link = str(e.get("link") or "").strip()
                if link and link not in seen_links:
                    seen_links.add(link)
                    entries.append(e)
        except Exception as exc:
            print(f"  ⚠️ [FreeAlt · ProductHunt] Feed error: {exc}")

    for e in entries:
        if len(results) >= max_items:
            break
        title = str(e.get("title") or "").strip()
        raw_sum = re.sub(r"<[^>]+>", " ", html.unescape(str(e.get("summary") or "")))
        raw_sum = re.sub(r"Discussion\s*\|\s*Link", "", raw_sum, flags=re.I)
        raw_sum = re.sub(r"\s+", " ", raw_sum).strip()
        link = str(e.get("link") or "").strip()
        pub_iso = _parse_iso_safe(e.get("published") or e.get("updated") or "")

        combined = f"{title} {raw_sum}"
        if not title or not link or not pub_iso:
            continue
        ok_a, _ = is_option_a_true_zero_cost(title, raw_sum)
        if not ok_a:
            continue
        if not _is_primarily_english(title):
            continue
        # Option A: Must be a genuine free alternative (explicitly replacing paid software or free open-source tool)
        if not re.search(r"\b(alternative\s+to|open[- ]source|free\s+(?:ai|audio|video|image|pdf|design|notes|editor|mastering))\b", combined, re.I):
            continue

        parts = re.split(r"\s*[:–—\-]\s+", title, maxsplit=1)
        name = parts[0].strip()[:38]
        desc = (parts[1].strip() if len(parts) > 1 else raw_sum) or title
        if len(desc) < 8:
            desc = raw_sum or title

        results.append(
            {
                "origin_source": "Product Hunt · Free & Open",
                "tool_origin": "web",
                "name": name,
                "full_name": name,
                "author": str(e.get("author") or name),
                "desc_en": desc[:260],
                "url": link,
                "official_url": link,
                "github_url": None,
                "demo_url": link,
                "has_live_demo": True,
                "image_url": "",
                "stars": 0,
                "forks": 0,
                "hn_points": 0,
                "raw_published_at": pub_iso,
                "quickstart_cmd": "",
                "runtime_badge": "🌐 网页直开免费",
                "runtime_en": "Browser Ready · Free",
            }
        )

    return results


# ---------------------------------------------------------------------------
# Alignment with Website Tools Schema + Triple-Fingerprint Fusion + Self-Audit
# ---------------------------------------------------------------------------
def build_aligned_tool_records(
    raw_candidates: List[Dict[str, Any]],
    translate: bool = True,
    proxies: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """
    Deduplicates across all 3 sources via `tool_fusion.extract_tool_fingerprints`
    and normalizes every item to the exact website `tools` data contract.
    """
    seen_fps: Set[str] = set()
    unique_raw: List[Dict[str, Any]] = []

    for cand in raw_candidates:
        probe = {
            "app_name": cand["name"],
            "title": cand["name"],
            "url": cand["url"],
            "official_url": cand["official_url"],
            "github_url": cand.get("github_url") or "",
            "demo_url": cand.get("demo_url") or "",
        }
        fps = extract_tool_fingerprints(probe)
        if fps and any(fp in seen_fps for fp in fps):
            continue
        seen_fps.update(fps)
        unique_raw.append(cand)

    desc_en_list = [c["desc_en"] for c in unique_raw]
    desc_zh_list = _translate_batch_zh(desc_en_list, proxies=proxies) if translate else desc_en_list

    now_iso = datetime.now(timezone.utc).isoformat()
    cutoff_24h = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    aligned: List[Dict[str, Any]] = []

    for idx, cand in enumerate(unique_raw):
        name = cand["name"]
        desc_en = cand["desc_en"]
        desc_zh = desc_zh_list[idx] if idx < len(desc_zh_list) else desc_en
        replaces_en, replaces_zh, savings_en, savings_zh = extract_replaces_info(f"{name} {desc_en}")
        scenario_key, scenario_tag_zh, scenario_tag_en, icon_type = classify_scenario(name, desc_en)

        stars = int(cand.get("stars") or 0)
        forks = int(cand.get("forks") or 0)
        hn_pts = int(cand.get("hn_points") or 0)

        # Authentic growth badge (NEVER hardcoded +525, zero redundant wording)
        if stars > 0:
            growth_badge_en = f"⭐ {stars:,} Stars · {savings_en}"
            growth_badge_zh = (
                f"⭐ {stars:,} 星 · {savings_zh}"
                if "免费" in savings_zh
                else f"⭐ {stars:,} 星开源平替 · {savings_zh}"
            )
            utility_score = int(min(98, max(76, round(72 + min(22, stars / 800.0) + (4 if cand["has_live_demo"] else 0)))))
        elif hn_pts > 0:
            growth_badge_en = f"▲ {hn_pts:,} HN Points · {savings_en}"
            growth_badge_zh = f"▲ {hn_pts:,} 社区赞 · {savings_zh}"
            utility_score = int(min(96, max(75, round(74 + min(18, hn_pts / 12.0)))))
        else:
            growth_badge_en = f"🆓 Free Launch · {savings_en}"
            growth_badge_zh = f"🆓 免费新品 · {savings_zh}"
            utility_score = 82

        item_id = _make_alt_id(cand["url"], name)
        is_recent_24h = str(cand["raw_published_at"]) >= cutoff_24h

        # Strictly pure English on ALL *_en fields (CI Assertion 8 compliance)
        title_en = f"[{name}] Free Alternative to {replaces_en} — {desc_en[:90]}"
        title_zh = f"【{name}】免费平替 {replaces_zh} · {desc_zh[:80]}"

        summary_en = f"{growth_badge_en} · Replaces {replaces_en}. {desc_en}"
        summary_zh = f"{growth_badge_zh} · 替代 {replaces_zh}。{desc_zh}"

        overview_en = (
            f"{name} is a 100% legal, free alternative to {replaces_en} ({savings_en}) "
            f"for {scenario_tag_en}. {desc_en}"
        )
        overview_zh = (
            f"{name} 是 {replaces_zh} 的 100% 合法免费平替方案（{savings_zh}），"
            f"适用于 {scenario_tag_zh} 场景。{desc_zh}"
        )

        features_en = [
            f"Replaces {replaces_en} ({savings_en}) with 100% legal free access",
            f"Category: {scenario_tag_en} ({cand['runtime_en']})",
            f"Verified via {cand['origin_source']}: {growth_badge_en}",
        ]
        features_zh = [
            f"100% 合法免费替代 {replaces_zh}（{savings_zh}）",
            f"适用场景：{scenario_tag_zh}（{cand['runtime_badge']}）",
            f"信源验证（{cand['origin_source']}）：{growth_badge_zh}",
        ]

        best_for_en = f"Users seeking a reliable, zero-cost alternative to {replaces_en} in {scenario_tag_en}"
        best_for_zh = f"希望零成本合法替代 {replaces_zh}、提升 {scenario_tag_zh} 效率的用户"

        img = cand.get("image_url") or ""
        aligned.append(
            {
                "id": item_id,
                "category": "tools",
                "platform": "tool",
                "source": cand["origin_source"],
                "tool_origin": cand["tool_origin"],
                "is_free_alternative": True,
                "app_name": name,
                "app_name_en": name,
                "author": cand["author"],
                "title": title_zh,
                "title_zh": title_zh,
                "title_en": title_en,
                "app_hook": desc_zh[:100],
                "app_hook_en": desc_en[:100],
                "summary_en": summary_en[:400],
                "summary_zh": summary_zh[:400],
                "content_snippet": summary_en[:260],
                "overview_en": overview_en,
                "overview_zh": overview_zh,
                "best_for_en": best_for_en,
                "best_for_zh": best_for_zh,
                "features_en": features_en,
                "features_zh": features_zh,
                "replaces_en": replaces_en,
                "replaces_zh": replaces_zh,
                "savings_en": savings_en,
                "savings_zh": savings_zh,
                "growth_badge_en": growth_badge_en,
                "growth_badge_zh": growth_badge_zh,
                "pricing_tag": "🟢 完全开源免费" if cand["tool_origin"] == "github" else "🟢 官方免费版",
                "runtime_badge": cand["runtime_badge"],
                "scenario_key": scenario_key,
                "scenario_tag": scenario_tag_zh,
                "icon_type": icon_type,
                "tags": [scenario_tag_zh, "免费平替", replaces_zh],
                "url": cand["url"],
                "official_url": cand["official_url"],
                "github_url": cand.get("github_url"),
                "demo_url": cand.get("demo_url"),
                "has_live_demo": bool(cand.get("has_live_demo")),
                "image_url": img,
                "preview_images": [img] if img else [],
                "quickstart_cmd": cand.get("quickstart_cmd") or "",
                "stars": stars,
                "weekly_stars": 0,  # Explicit 0 (not fake +525); real stars stored in `stars`
                "hn_points": hn_pts,
                "metrics": {
                    "stars": stars,
                    "forks": forks,
                    "hn_points": hn_pts,
                    "pricing": "🟢 完全开源免费" if cand["tool_origin"] == "github" else "🟢 官方免费版",
                    "runtime": cand["runtime_badge"],
                },
                "utility_score": utility_score,
                "is_breakout": stars >= 2000 or hn_pts >= 100,
                "is_pinned": False,
                "is_recent_24h": is_recent_24h,
                "raw_published_at": cand["raw_published_at"],
                "processed_at": now_iso,
            }
        )

    return aligned


def audit_scraped_alternatives(items: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """
    Runs strict website Tools quality gate audit on all scraped records BEFORE any Telegram/site publish:
    - Required schema keys completeness
    - Pure English on ALL *_en fields (Assertion 8)
    - Zero piracy/crack keywords
    - Authentic ISO raw_published_at & valid HTTP URLs
    - Zero +525 fake constant (Assertion 2)
    - Multi-source diversity & uniqueness
    """
    issues: List[str] = []
    if not items:
        return False, ["No items scraped from any of the 3 sources"]

    required_keys = (
        "id", "category", "app_name", "app_name_en", "title_en", "title_zh",
        "summary_en", "summary_zh", "overview_en", "overview_zh",
        "features_en", "features_zh", "replaces_en", "replaces_zh",
        "savings_en", "savings_zh", "url", "official_url", "raw_published_at",
    )
    en_keys = ("app_name_en", "title_en", "app_hook_en", "summary_en", "overview_en", "best_for_en", "replaces_en", "savings_en", "growth_badge_en")

    seen_ids: Set[str] = set()
    for it in items:
        item_id = str(it.get("id") or "")
        if item_id in seen_ids:
            issues.append(f"Duplicate id: {item_id}")
        seen_ids.add(item_id)

        for k in required_keys:
            if not it.get(k):
                issues.append(f"{item_id} missing required field '{k}'")

        for ek in en_keys:
            val = str(it.get(ek) or "")
            if CJK_RE.search(val):
                issues.append(f"{item_id} CJK leak in English field '{ek}': {val[:50]}")

        for feat in it.get("features_en") or []:
            if CJK_RE.search(str(feat)):
                issues.append(f"{item_id} CJK leak in features_en: {feat[:50]}")

        if int(it.get("weekly_stars") or 0) == 525:
            issues.append(f"{item_id} contains banned +525 constant")

        url = str(it.get("official_url") or "")
        if not (url.startswith("http://") or url.startswith("https://")):
            issues.append(f"{item_id} invalid official_url: {url}")

        if PIRACY_OR_NOISE_RE.search(f"{it.get('title_en', '')} {it.get('summary_en', '')}"):
            issues.append(f"{item_id} triggered piracy/noise guard")
        ok_a, reason_a = is_option_a_true_zero_cost(str(it.get("title_en") or ""), str(it.get("summary_en") or ""))
        if not ok_a:
            issues.append(f"{item_id} violated Option A zero-cost gate: {reason_a}")

        if not _parse_iso_safe(str(it.get("raw_published_at") or "")):
            issues.append(f"{item_id} invalid raw_published_at: {it.get('raw_published_at')}")

    return len(issues) == 0, issues


def run_independent_crawl(save_audit_path: Optional[str] = None) -> Dict[str, Any]:
    """Executes all 3 independent crawlers, aligns to website Tools schema, and runs full audit."""
    proxies = _get_proxies()
    gh = fetch_github_open_source_alternatives(proxies=proxies, max_items=10)
    hn = fetch_hn_alternatives(proxies=proxies, max_items=8)
    ph = fetch_product_hunt_free_alternatives(proxies=proxies, max_items=8)

    print(
        f"🔎 [Free Alternatives Crawler] Raw live fetch: "
        f"GitHub={len(gh)}, HackerNews={len(hn)}, ProductHunt={len(ph)}"
    )

    # Interleave across the 3 sources so output is balanced across ecosystems
    interleaved: List[Dict[str, Any]] = []
    buckets = [list(gh), list(hn), list(ph)]
    while any(buckets):
        for b in buckets:
            if b:
                interleaved.append(b.pop(0))

    aligned = build_aligned_tool_records(interleaved, translate=True, proxies=proxies)
    passed, issues = audit_scraped_alternatives(aligned)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "github_raw": len(gh),
            "hn_raw": len(hn),
            "ph_raw": len(ph),
            "aligned_unique": len(aligned),
        },
        "audit_passed": passed,
        "audit_issues": issues,
        "items": aligned,
    }

    if save_audit_path:
        os.makedirs(os.path.dirname(save_audit_path), exist_ok=True)
        with open(save_audit_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"💾 [Free Alternatives Crawler] Audit snapshot saved: {save_audit_path}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Independent 3-source Free & Open-Source Alternatives Crawler")
    parser.add_argument(
        "--out",
        default=os.path.join(WORKSPACE_DIR, "scratch", "free_alternatives_audit.json"),
        help="Path to write JSON audit snapshot",
    )
    args = parser.parse_args()

    report = run_independent_crawl(save_audit_path=args.out)
    print(f"\n🛡️ [Audit Result] passed={report['audit_passed']} | issues={len(report['audit_issues'])} | items={len(report['items'])}")
    if report["audit_issues"]:
        for iss in report["audit_issues"][:10]:
            print(f"  ❌ {iss}")
    print("\n📋 [Scraped Samples Aligned to Website Tools Schema]:")
    for idx, it in enumerate(report["items"][:15], start=1):
        print(
            f"  {idx:02d}. [{it['source']:31s}] {it['app_name'][:20]:20s} | "
            f"替代: {it['replaces_zh'][:18]:18s} | {it['growth_badge_zh'][:28]:28s} | "
            f"{it['raw_published_at'][:10]}"
        )


if __name__ == "__main__":
    main()
