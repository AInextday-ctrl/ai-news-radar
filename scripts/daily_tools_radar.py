#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/daily_tools_radar.py
Daily Multi-Source 24-Hour Surging AI Tools Radar.

Aggregates fresh, real-time 24h surging AI tools across 4 independent global sources:
1. GitHub Trending Daily (`since=daily`) — authentic 24h star velocity
2. Hugging Face Trending Spaces API — real-time surging interactive AI browser apps
3. Product Hunt Official Feed — newly launched AI consumer & SaaS tools
4. Hacker News `Show HN` (Algolia API) — last 24h-48h trending indie/dev AI launches

Outputs a balanced, deduplicated TOP 10+ daily ranking with rich surge metrics
and category tags, ensuring genuine daily refreshes and multi-source diversity.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import feedparser
import requests

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

AI_RELEVANCE_RE = re.compile(
    r"\b(ai|llm|llms|gpt|claude|gemini|deepseek|qwen|openai|anthropic|agent|agents|agentic|"
    r"mcp|rag|prompt|diffusion|vlm|tts|asr|whisper|voice|copilot|codex|cursor|comfyui|"
    r"ollama|vllm|gguf|neural|model|models|video\s+gen|image\s+gen|music\s+gen|audio\s+gen|"
    r"3d\s+gen|bgm|speech|transcription|workflow|automation|autonomous|coding\s+assistant|"
    r"benchmark|inference|fine-tun|ocr|multimodal|synthetic|chatbot|gamedev|game\s+dev|"
    r"game\s+studio|unity|godot|unreal|blender|modder|agent[- ]skills?|claude[- ]code)\b",
    re.I,
)

ACTIONABLE_SKILL_ALLOW_RE = re.compile(
    r"\b(skill|skills|plugin|plugins|mcp|agent|agents|claude[- ]code|codex|cursor|"
    r"gamedev|game[- ]?dev|game[- ]?studio|unity|godot|unreal|blender|modder)\b",
    re.I,
)

BANNED_REPO_PATTERNS = (
    "roadmap",
    "interview",
    "tutorial",
    "course",
    "cheatsheet",
    "free-for-dev",
    "free-programming-books",
    "papers-we-love",
    "public-apis",
    "system-design-primer",
    "build-your-own-x",
    "f-ck_data_brokers",
)

SPAM_OR_RELAY_DESC_RE = re.compile(
    r"(?:\bapi\s+relay\b|\brelay\s+price\b|\bsubscription\s*&\s*api\s+relay\b|\blowb\s*\.\s*cc\b|"
    r"\bchatgpt\s+plus/pro\s+claude\s+gemini\s+grok\b|\bfree\s+api\s+key\b|\bshared\s+account\b)",
    re.I,
)

GITHUB_REPO_URL_RE = re.compile(
    r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(?![A-Za-z0-9_.-])(?:/([A-Za-z0-9_.-]+))?",
    re.I,
)
_GH_NON_REPO_SUBPATHS = {"issues", "pull", "pulls", "blob", "tree", "releases", "actions", "discussions", "wiki", "commits", "compare", "topics", "search", "explore", "settings"}
_GH_RESERVED_OWNERS = {"features", "topics", "explore", "marketplace", "sponsors", "login", "signup", "orgs", "settings", "notifications", "trending"}


def is_banned_tool_repo(full_name: str, desc: str = "", stars: int = 0) -> bool:
    """Block roadmaps/link-lists, API-relay reseller spam & empty Discord-only stubs while allowing high-star Agent Skills/MCP/GameDev packs."""
    low_name = str(full_name or "").lower().strip()
    if any(b in low_name for b in BANNED_REPO_PATTERNS):
        return True
    desc_s = str(desc or "").strip()
    if desc_s and SPAM_OR_RELAY_DESC_RE.search(desc_s):
        return True
    # Reject bare Discord/invite-only slogans with < 22 non-URL descriptive chars (e.g. "Start nano. Stay nano. https://discord.com/invite/...")
    if desc_s and re.search(r"https?://(?:discord\.(?:gg|com/invite)|t\.me)/", desc_s, re.I):
        desc_no_url = re.sub(r"https?://\S+", "", desc_s).strip(" .,-|")
        if len(desc_no_url) < 28:
            return True
    if "awesome-" in low_name:
        if ACTIONABLE_SKILL_ALLOW_RE.search(f"{full_name} {desc_s}") and stars >= 500:
            return False
        return True
    return False


def _clean_english_desc(raw_desc: str, full_name: str) -> str:
    """Guarantee strictly CJK-free English description for _en fields (Assertion 8 compliance)."""
    desc = str(raw_desc or "").strip()
    if not desc:
        return f"Open-source AI developer tool ({full_name}) on GitHub."
    # Prefer English portion after Chinese intro if bilingual (e.g. "中文说明。Agent skill for Claude...")
    cjk_free = re.sub(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef《》「」【】]+", " ", desc)
    cjk_free = re.sub(r"\s*[:：；;、,，。.!！]+\s*", ". ", cjk_free)
    cjk_free = re.sub(r"\.{2,}", ".", cjk_free)
    cjk_free = re.sub(r"\s+", " ", cjk_free).strip(" .,-:;/'\"")
    if len(cjk_free) >= 16 and re.search(r"[A-Za-z]{3,}", cjk_free):
        return cjk_free[:240]
    return f"Open-source AI developer tool ({full_name}) on GitHub."


def extract_github_repos_from_tweets(tweets: List[Dict[str, Any]], max_repos: int = 20) -> List[str]:
    """Extract unique `owner/repo` GitHub tool slugs referenced across high-signal X posts."""
    seen: set[str] = set()
    ordered: List[str] = []
    for tw in tweets or []:
        if not isinstance(tw, dict):
            continue
        blob = " ".join(
            str(tw.get(k) or "")
            for k in ("full_text_en", "full_text", "content_snippet", "title_en", "title", "url")
        )
        for m in GITHUB_REPO_URL_RE.finditer(blob):
            owner, repo, sub = m.group(1), m.group(2), (m.group(3) or "").lower()
            if owner.lower() in _GH_RESERVED_OWNERS:
                continue
            if sub and sub in _GH_NON_REPO_SUBPATHS:
                continue
            clean_repo = re.sub(r"\.git$", "", repo, flags=re.I)
            if not clean_repo or len(clean_repo) < 2:
                continue
            full_name = f"{owner}/{clean_repo}"
            key = full_name.lower()
            if key in seen or is_banned_tool_repo(full_name, "", stars=0):
                continue
            seen.add(key)
            ordered.append(full_name)
            if len(ordered) >= max_repos:
                return ordered
    return ordered


def _github_api_headers() -> Dict[str, str]:
    hdr = dict(HEADERS)
    hdr["Accept"] = "application/vnd.github+json"
    tok = (os.getenv("GITHUB_TOKEN") or "").strip()
    if tok:
        hdr["Authorization"] = f"Bearer {tok}"
    return hdr


def fetch_github_repos_from_tweets(
    tweets: Optional[List[Dict[str, Any]]] = None,
    proxies: Optional[Dict[str, str]] = None,
    min_stars: int = 250,
    max_repos: int = 12,
) -> List[Dict[str, Any]]:
    """Mine & verify GitHub AI/Skill/GameDev repositories linked inside viral X posts."""
    if tweets is None:
        latest_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "latest_news.json")
        tweets = []
        if os.path.exists(latest_path):
            try:
                with open(latest_path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                tweets = list((d.get("grouped") or {}).get("celebrity") or []) + list((d.get("grouped") or {}).get("viral_posts") or [])
            except Exception:
                tweets = []

    slugs = extract_github_repos_from_tweets(tweets, max_repos=max_repos)
    if not slugs:
        return []
    hdr = _github_api_headers()
    results: List[Dict[str, Any]] = []
    now_iso = datetime.now(timezone.utc).isoformat()
    for slug in slugs:
        try:
            r = requests.get(f"https://api.github.com/repos/{slug}", headers=hdr, proxies=proxies, timeout=10)
            if r.status_code == 403:
                break
            if r.status_code != 200:
                continue
            d = r.json()
            fn = str(d.get("full_name") or slug).strip()
            stars = int(d.get("stargazers_count") or 0)
            raw_desc = str(d.get("description") or "").strip()
            topics_txt = " ".join(str(t) for t in (d.get("topics") or []))
            if stars < min_stars or is_banned_tool_repo(fn, f"{raw_desc} {topics_txt}", stars=stars):
                continue
            if not AI_RELEVANCE_RE.search(f"{fn} {raw_desc} {topics_txt}") and not ACTIONABLE_SKILL_ALLOW_RE.search(f"{fn} {raw_desc} {topics_txt}"):
                continue
            name = str(d.get("name") or fn.split("/")[-1]).strip()
            desc_en = _clean_english_desc(raw_desc, fn)
            sector_en, sector_zh = classify_tool_sector(name, f"{desc_en} {topics_txt}")
            surge_score = min(95.0, 58.0 + min(30.0, stars / 800.0))
            results.append(
                {
                    "id": _make_tool_id("github", fn),
                    "platform": "GitHub",
                    "name": name,
                    "full_name": fn,
                    "desc_en": desc_en,
                    "url": str(d.get("html_url") or f"https://github.com/{fn}"),
                    "cover_image": f"https://opengraph.githubassets.com/1/{fn}",
                    "sector_en": sector_en,
                    "sector_zh": sector_zh,
                    "metric_en": f"⭐ {stars:,}",
                    "metric_zh": f"⭐ {stars:,}",
                    "surge_score": surge_score,
                    "published_at": str(d.get("pushed_at") or now_iso),
                }
            )
        except Exception:
            continue
    return results


def _get_proxies() -> Optional[Dict[str, str]]:
    if os.getenv("GITHUB_ACTIONS") == "true":
        return None
    env_proxy = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
    if env_proxy:
        return {"http": env_proxy, "https": env_proxy}
    # Auto-detect local proxy 127.0.0.1:7890 if reachable
    import socket

    try:
        for port in (7897, 7890):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                    return {"http": f"http://127.0.0.1:{port}", "https": f"http://127.0.0.1:{port}"}
            except OSError:
                continue
    except Exception:
        return None
    return None


def _make_tool_id(platform: str, key: str) -> str:
    raw = f"tool24:{platform.lower()}:{key.lower().strip()}"
    return "t24_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:14]


def classify_tool_sector(name: str, desc: str) -> Tuple[str, str]:
    """Returns (sector_en, sector_zh) cleanly for teaser previews (never leaks the tool name!)."""
    text = f"{name} {desc}".lower()
    if any(k in text for k in ("security", "pentest", "red team", "secret", "guard", "audit")):
        return "AI Security", "AI 安全"
    if any(k in text for k in ("gamedev", "game dev", "game studio", "game engine", "unity", "godot", "unreal", "blender", "modder", "3d model")):
        return "AI GameDev / 3D", "AI 游戏与 3D"
    if any(k in text for k in ("video", "i2v", "t2v", "film", "animation", "explainer video")):
        return "AI Video", "AI 视频生成"
    if any(k in text for k in ("voice", "audio", "tts", "speech", "music", "podcast", "whisper", "asr", "transcrib")):
        return "AI Audio", "AI 语音音频"
    if any(k in text for k in ("image", "diffusion", "flux", "photo", "svg", "design", "ui", "3d", "vision", "ocr", "draw")):
        return "AI Vision", "AI 图像视觉"
    if any(k in text for k in ("agent", "mcp", "autonomous", "crew", "workflow", "orchestrat", "harness")):
        return "AI Agent", "AI 智能体"
    if any(k in text for k in ("code", "coding", "ide", "copilot", "debug", "git", "terminal", "cli", "sql", "review")):
        return "AI Coding", "AI 编程开发"
    if any(k in text for k in ("local", "ollama", "vllm", "gguf", "inference", "quant", "gpu", "cuda", "kernel")):
        return "Local LLM / Infra", "本地推理 / 算力"
    if any(k in text for k in ("rag", "memory", "vector", "search", "knowledge", "pdf", "research", "monitor")):
        return "Knowledge & Intel", "情报 / 知识库"
    return "AI Productivity", "AI 效率工具"


def fetch_github_daily_trending(proxies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Scrapes GitHub daily trending (main + Python + TypeScript) for true 24-hour surging AI/Skill/GameDev repos."""
    results: List[Dict[str, Any]] = []
    seen_fn: set[str] = set()
    trending_urls = (
        "https://github.com/trending?since=daily",
        "https://github.com/trending/python?since=daily",
        "https://github.com/trending/typescript?since=daily",
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    for t_url in trending_urls:
        try:
            resp = requests.get(t_url, headers=HEADERS, proxies=proxies, timeout=15)
            if resp.status_code != 200:
                continue
            articles = re.findall(r"<article[^>]*class=\"Box-row\"[^>]*>(.*?)</article>", resp.text, re.S)

            for block in articles:
                repo_m = re.search(r'<h2[^>]*>.*?href="/([^/"]+/[^/"]+)"', block, re.S)
                if not repo_m:
                    continue
                full_name = repo_m.group(1).strip()
                if full_name.lower() in seen_fn:
                    continue
                name = full_name.split("/")[-1]

                desc_m = re.search(r'<p[^>]*class="[^"]*col-9[^"]*"[^>]*>(.*?)</p>', block, re.S)
                if not desc_m:
                    desc_m = re.search(r"<p[^>]*>(.*?)</p>", block, re.S)
                desc = re.sub(r"<[^>]+>", "", html.unescape(desc_m.group(1))).strip() if desc_m else ""
                desc = re.sub(r"\s+", " ", desc)
                # Strip accidental GitHub header button text if fallback <p> matched
                desc = re.sub(r"^(?:Sponsor\s+)?Star\s+[\w.-]+\s*/\s*[\w.-]+\s*", "", desc, flags=re.I).strip()

                today_m = re.search(r"([\d,]+)\s+stars\s+today", block, re.I)
                stars_today = int(today_m.group(1).replace(",", "")) if today_m else 0

                total_m = re.search(r'href="/' + re.escape(full_name) + r'/stargazers"[^>]*>(.*?)</a>', block, re.S)
                total_stars = 0
                if total_m:
                    raw_tot = re.sub(r"<[^>]+>", "", total_m.group(1)).replace(",", "").strip()
                    if raw_tot.isdigit():
                        total_stars = int(raw_tot)

                if is_banned_tool_repo(full_name, desc, stars=total_stars):
                    continue
                if not AI_RELEVANCE_RE.search(f"{full_name} {desc}"):
                    continue
                if stars_today < 40 and total_stars < 300:
                    continue

                seen_fn.add(full_name.lower())
                clean_desc = _clean_english_desc(desc, full_name)
                sector_en, sector_zh = classify_tool_sector(name, clean_desc)
                surge_score = 50.0 + stars_today / 10.0 + min(20.0, total_stars / 2500.0)
                metric_label = f"+{stars_today:,} ★/24h" if stars_today > 0 else f"⭐ {total_stars:,}"

                results.append(
                    {
                        "id": _make_tool_id("github", full_name),
                        "platform": "GitHub",
                        "name": name,
                        "full_name": full_name,
                        "desc_en": clean_desc,
                        "url": f"https://github.com/{full_name}",
                        "cover_image": f"https://opengraph.githubassets.com/1/{full_name}",
                        "sector_en": sector_en,
                        "sector_zh": sector_zh,
                        "metric_en": metric_label,
                        "metric_zh": metric_label,
                        "surge_score": surge_score,
                        "published_at": now_iso,
                    }
                )
        except Exception as exc:
            print(f"  ⚠️ [Daily Tools · GitHub Daily] Fetch error ({t_url}): {exc}")
    return results


def fetch_hf_trending_spaces(proxies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Fetches live trending interactive AI apps from Hugging Face Spaces official API."""
    results: List[Dict[str, Any]] = []
    try:
        resp = requests.get(
            "https://huggingface.co/api/spaces?sort=trendingScore&direction=-1&limit=25",
            headers=HEADERS,
            proxies=proxies,
            timeout=15,
        )
        if resp.status_code != 200:
            return results
        data = resp.json()
        now_iso = datetime.now(timezone.utc).isoformat()

        for idx, sp in enumerate(data if isinstance(data, list) else []):
            sp_id = str(sp.get("id") or "").strip()
            if not sp_id or any(skip in sp_id.lower() for skip in ("leaderboard", "playbook", "tutorial", "ebook", "course", "guide")):
                continue
            card = sp.get("cardData") if isinstance(sp.get("cardData"), dict) else {}
            title = str(card.get("title") or sp_id.split("/")[-1]).strip()
            short_desc = str(card.get("short_description") or "").strip()
            likes = int(sp.get("likes") or 0)
            trending_score = float(sp.get("trendingScore") or 0)

            # Skip empty-description Spaces rather than filling with generic boilerplate
            if len(short_desc) < 12:
                continue
            desc_en = short_desc
            sector_en, sector_zh = classify_tool_sector(title, desc_en)
            norm_score = min(98.0, 52.0 + trending_score * 0.9 + max(0.0, 18.0 - idx * 1.4))

            results.append(
                {
                    "id": _make_tool_id("hf", sp_id),
                    "platform": "Hugging Face",
                    "name": title,
                    "full_name": sp_id,
                    "desc_en": desc_en,
                    "url": f"https://huggingface.co/spaces/{sp_id}",
                    "cover_image": f"https://cdn-thumbnails.huggingface.co/social-thumbnails/spaces/{sp_id}.png",
                    "sector_en": sector_en,
                    "sector_zh": sector_zh,
                    "metric_en": f"▲ {likes:,} likes",
                    "metric_zh": f"▲ {likes:,} 热度",
                    "surge_score": norm_score,
                    "published_at": now_iso,
                }
            )
            if len(results) >= 8:
                break
    except Exception as exc:
        print(f"  ⚠️ [Daily Tools · Hugging Face] Fetch error: {exc}")
    return results


def fetch_hn_show_ai_tools(proxies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Fetches freshest surging `Show HN` AI tool launches via official Algolia HN API (server-clock safe)."""
    results: List[Dict[str, Any]] = []
    try:
        url = (
            "https://hn.algolia.com/api/v1/search_by_date"
            "?tags=show_hn&numericFilters=points>20&hitsPerPage=50"
        )
        resp = requests.get(url, headers=HEADERS, proxies=proxies, timeout=15)
        if resp.status_code != 200:
            return results
        hits = resp.json().get("hits") or []
        hits.sort(key=lambda x: int(x.get("points") or 0), reverse=True)

        for h in hits:
            raw_title = str(h.get("title") or "").strip()
            clean_title = re.sub(r"^Show HN:\s*", "", raw_title, flags=re.I).strip()
            story_url = str(h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}").strip()
            points = int(h.get("points") or 0)
            if not clean_title or not AI_RELEVANCE_RE.search(clean_title):
                continue
            # Filter personal novelty/vanity Show HN posts rather than reusable AI tools
            if re.search(r"\b(?:i['’]?m\s+\d{2}\s+and\s+(?:built|made)|wisdom\s+playground|built\s+(?:this\s+)?for\s+my\s+(?:mom|dad|wife|husband|kid|son|daughter|grandma|grandpa))\b", clean_title, re.I):
                continue

            # Split "ToolName – Tagline" or "ToolName: Tagline" without mid-word clipping
            parts = re.split(r"\s*[–—\-:]\s+", clean_title, maxsplit=1)
            raw_name = parts[0].strip()
            if len(raw_name) > 40:
                if len(parts) == 1:
                    continue
                raw_name = raw_name[:40].rsplit(" ", 1)[0].strip() or raw_name[:40]
            name = raw_name
            desc_en = parts[1].strip() if len(parts) > 1 else clean_title
            sector_en, sector_zh = classify_tool_sector(name, desc_en)
            surge_score = min(96.0, 48.0 + points / 6.0)

            results.append(
                {
                    "id": _make_tool_id("hn", str(h.get("objectID") or story_url)),
                    "platform": "Show HN",
                    "name": name,
                    "full_name": name,
                    "desc_en": desc_en,
                    "url": story_url,
                    "cover_image": "",
                    "sector_en": sector_en,
                    "sector_zh": sector_zh,
                    "metric_en": f"▲ {points:,} pts",
                    "metric_zh": f"▲ {points:,} 赞",
                    "surge_score": surge_score,
                    "published_at": str(h.get("created_at") or datetime.now(timezone.utc).isoformat()),
                }
            )
            if len(results) >= 8:
                break
    except Exception as exc:
        print(f"  ⚠️ [Daily Tools · Show HN] Fetch error: {exc}")
    return results


def fetch_product_hunt_daily_ai(proxies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Fetches recent AI product launches from Product Hunt RSS feed."""
    results: List[Dict[str, Any]] = []
    try:
        resp = requests.get(
            "https://www.producthunt.com/feed?category=artificial-intelligence",
            headers=HEADERS,
            proxies=proxies,
            timeout=15,
        )
        if resp.status_code != 200:
            resp = requests.get("https://www.producthunt.com/feed", headers=HEADERS, proxies=proxies, timeout=15)
        if resp.status_code != 200:
            return results

        parsed = feedparser.parse(resp.text)
        now_iso = datetime.now(timezone.utc).isoformat()
        for idx, entry in enumerate(getattr(parsed, "entries", [])[:25]):
            title = str(entry.get("title") or "").strip()
            raw_sum = re.sub(r"<[^>]+>", " ", html.unescape(str(entry.get("summary") or "")))
            raw_sum = re.sub(r"Discussion\s*\|\s*Link", "", raw_sum, flags=re.I)
            raw_sum = re.sub(r"\s+", " ", raw_sum).strip()
            link = str(entry.get("link") or "").strip()

            if not title or not AI_RELEVANCE_RE.search(f"{title} {raw_sum}"):
                continue
            # Exclude raw frontier-model release announcements (belong in news, not surging tools)
            if re.search(r"\b(?:new\s+frontier\s+model\s+for|opus\s+\d+(?:\.\d+)?\s+and\s+sonnet\s+\d+(?:\.\d+)?)\b|^\[?(?:gpt|claude|gemini|deepseek|llama)[-\s]", f"{title} {raw_sum}", re.I):
                continue

            parts = re.split(r"\s*[:–—\-]\s+", title, maxsplit=1)
            name = parts[0].strip()[:40]
            desc_en = (parts[1].strip() if len(parts) > 1 else raw_sum) or title
            sector_en, sector_zh = classify_tool_sector(name, desc_en)
            surge_score = min(94.0, 74.0 - idx * 2.0)

            results.append(
                {
                    "id": _make_tool_id("ph", link or name),
                    "platform": "Product Hunt",
                    "name": name,
                    "full_name": name,
                    "desc_en": desc_en[:240],
                    "url": link,
                    "cover_image": "",
                    "sector_en": sector_en,
                    "sector_zh": sector_zh,
                    "metric_en": "Launch Top",
                    "metric_zh": "今日新品榜",
                    "surge_score": surge_score,
                    "published_at": now_iso,
                }
            )
            if len(results) >= 6:
                break
    except Exception as exc:
        print(f"  ⚠️ [Daily Tools · Product Hunt] Fetch error: {exc}")
    return results


def _translate_batch_zh(texts: List[str], proxies: Optional[Dict[str, str]] = None) -> List[str]:
    """Single-request batch translation (<= 4s timeout) to translate all TOP 10 descriptions in ~0.5s."""
    if not texts:
        return []
    delimiter = "\n|||SEP|||\n"
    joined = delimiter.join(t.replace("\n", " ").strip()[:160] for t in texts)
    try:
        resp = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "en", "tl": "zh-CN", "dt": "t", "q": joined},
            headers=HEADERS,
            proxies=proxies,
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            translated_full = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0])
            parts = [p.strip() for p in re.split(r"\s*\|\|\|\s*SEP\s*\|\|\|\s*", translated_full)]
            if len(parts) == len(texts):
                return [parts[i] or texts[i] for i in range(len(texts))]
    except Exception:
        pass
    return list(texts)


def _dedup_and_balance_top_tools(
    candidates: List[Dict[str, Any]],
    limit: int = 12,
    translate: bool = True,
    proxies: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """
    Deduplicates by normalized tool name and ensures multi-source diversity in TOP 10
    (round-robin interleave across GitHub, Hugging Face, Product Hunt, Show HN ranked by surge score).
    """
    seen_names: set[str] = set()
    by_platform: Dict[str, List[Dict[str, Any]]] = {}

    for item in sorted(candidates, key=lambda x: float(x.get("surge_score") or 0), reverse=True):
        norm = re.sub(r"[^a-z0-9]", "", str(item.get("name") or "").lower())
        if not norm or norm in seen_names:
            continue
        seen_names.add(norm)
        plat = str(item.get("platform") or "Other")
        by_platform.setdefault(plat, []).append(item)

    # Interleave across platforms so TOP 10 always reflects multi-source global momentum
    platform_order = ["GitHub", "Hugging Face", "Product Hunt", "Show HN"]
    for plat in list(by_platform.keys()):
        if plat not in platform_order:
            platform_order.append(plat)

    ranked: List[Dict[str, Any]] = []
    # Keep max 4 from any single platform inside TOP 10 if other platforms have items
    while len(ranked) < limit:
        added_any = False
        for plat in platform_order:
            bucket = by_platform.get(plat)
            if bucket:
                ranked.append(bucket.pop(0))
                added_any = True
                if len(ranked) >= limit:
                    break
        if not added_any:
            break

    # Final polish: single-shot batch translate top descriptions into Chinese (<1s total)
    desc_en_list = [str(it.get("desc_en") or "")[:180] for it in ranked]
    desc_zh_list = _translate_batch_zh(desc_en_list, proxies=proxies) if translate else desc_en_list

    out: List[Dict[str, Any]] = []
    base_now = datetime.now(timezone.utc)
    now_iso = base_now.isoformat()
    for rank, item in enumerate(ranked, start=1):
        meta = {
            "rank": rank,
            "platform": item["platform"],
            "metric_en": item["metric_en"],
            "metric_zh": item["metric_zh"],
            "sector_en": item["sector_en"],
            "sector_zh": item["sector_zh"],
        }
        name = item["name"]
        desc_en = item["desc_en"]
        desc_zh = desc_zh_list[rank - 1] if (rank - 1) < len(desc_zh_list) else desc_en
        # Fixed base_now guarantees rank 1 is strictly newest and rank 10 is strictly #10
        rank_ts = (base_now - timedelta(seconds=rank)).isoformat()
        out.append(
            {
                "id": item["id"],
                "category": "tools",
                "source": f"24h Surging · {item['platform']}",
                "is_paywalled": False,
                "title_en": f"[{name}] {desc_en[:150]}",
                "title_zh": f"【{name}】{desc_zh[:140]}",
                "summary_en": f"{item['platform']} · {item['sector_en']} · {item['metric_en']} — {desc_en}",
                "summary_zh": f"{item['platform']} · {item['sector_zh']} · {item['metric_zh']} — {desc_zh}",
                "bullets_en": [
                    f"24h Rank: TOP {rank:02d} ({item['platform']} · {item['metric_en']})",
                    f"Category: {item['sector_en']}",
                    desc_en[:240],
                ],
                "bullets_zh": [
                    f"【24h 飙升排名】TOP {rank:02d}（{item['platform']} · {item['metric_zh']}）",
                    f"【所属赛道】{item['sector_zh']}",
                    f"【核心能力】{desc_zh[:240]}",
                ],
                "body_en": (
                    f"{name} is ranked TOP {rank:02d} on today's 24-Hour Global Surging AI Tools Radar "
                    f"({item['platform']} · {item['metric_en']}).\n\n"
                    f"Category: {item['sector_en']}\n\n"
                    f"{desc_en}\n\n"
                    f"Tap Original Source below to open the project page or live demo."
                ),
                "body_zh": (
                    f"{name} 登上今日「24 小时全球飙升 AI 工具榜」第 {rank:02d} 名"
                    f"（来源：{item['platform']} · 热度：{item['metric_zh']}）。\n\n"
                    f"所属赛道：{item['sector_zh']}\n\n"
                    f"项目简介：{desc_zh}\n\n"
                    f"点击下方「查看信源原文」按钮可直达项目主页或在线试玩。"
                ),
                "cover_image": item.get("cover_image") or "",
                "inline_images": [],
                "source_url": item["url"],
                "web_url": "",
                "author": json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                "published_at": rank_ts,
                "_synced_day": now_iso[:10],
            }
        )
    return out


def fetch_daily_surging_ai_tools(limit: int = 12) -> List[Dict[str, Any]]:
    """Fetches & ranks fresh daily 24h surging AI tools across 5 live signals (incl. X-tweet mined GitHub repos)."""
    proxies = _get_proxies()
    gh = fetch_github_daily_trending(proxies)
    tw_gh = fetch_github_repos_from_tweets(proxies=proxies, min_stars=250, max_repos=10)
    hf = fetch_hf_trending_spaces(proxies)
    ph = fetch_product_hunt_daily_ai(proxies)
    hn = fetch_hn_show_ai_tools(proxies)
    print(
        f"🔥 [Daily 24h Tools Radar] Live fetch: "
        f"GitHubDaily={len(gh)}, TweetMinedGH={len(tw_gh)}, HFSpaces={len(hf)}, ProductHunt={len(ph)}, ShowHN={len(hn)}"
    )
    return _dedup_and_balance_top_tools(gh + tw_gh + hf + ph + hn, limit=limit, translate=True, proxies=proxies)


if __name__ == "__main__":
    items = fetch_daily_surging_ai_tools(limit=10)
    for it in items:
        meta = json.loads(it["author"])
        print(
            f"  TOP {meta['rank']:02d} | {meta['platform']:12s} | {meta['sector_zh']:10s} | "
            f"{meta['metric_zh']:14s} | {it['title_en'][:60]}"
        )
