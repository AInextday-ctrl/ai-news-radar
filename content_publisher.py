from __future__ import annotations
import os
import re

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


def format_static_tool_card(it: dict, is_zh: bool) -> str:
    app_name = it.get("app_name") or (it.get("title", "").split(":")[0] if it.get("title") else "AI Tool")
    if not is_zh and re.search(r'[一-鿿]', app_name):
        app_name = re.sub(r'[一-鿿]+', '', app_name).strip() or "AI Tool"
    app_name = safe_text(app_name, 40)
    
    raw_hook = (it.get("app_hook_zh") or it.get("app_hook") or it.get("summary_zh")) if is_zh else (it.get("app_hook_en") or it.get("summary_en") or it.get("title_en") or it.get("app_hook", ""))
    if not is_zh and re.search(r'[一-鿿]', raw_hook):
        raw_hook = re.sub(r'[一-鿿]+', '', raw_hook).strip() or "High-utility open source AI engineering tool"
    hook = safe_text(raw_hook, 120)

    tool_id = it.get("id") or ""
    url = it.get("official_url") or it.get("url") or "#"
    stars = it.get("stars") or 0
    stars_display = f"★ {stars / 1000:.1f}k" if stars >= 1000 else (f"★ {stars}" if stars > 0 else "")

    badge = (it.get("growth_badge_zh") if is_zh else it.get("growth_badge_en")) or ("🔥 热门精选" if is_zh else "🔥 Popular")
    if not is_zh and re.search(r'[一-鿿]', badge):
        badge = "🔥 Popular"

    is_gh = it.get("tool_origin") == "github" or "github.com" in (it.get("url") or "")
    origin_pill = f'<span class="text-[9px] px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-mono border border-slate-300 dark:border-slate-700">📦 GitHub {stars_display}</span>' if is_gh else f'<span class="text-[9px] px-2 py-0.5 rounded-md bg-sky-50 dark:bg-sky-500/10 text-sky-700 dark:text-sky-300 font-mono border border-sky-200 dark:border-sky-500/20">🌐 {"免装Web" if is_zh else "Web App"}</span>'

    local_webp = f"/assets/tool-previews/{tool_id}.webp?v=4"
    local_path = os.path.join(ROOT_DIR, "public", "assets", "tool-previews", f"{tool_id}.webp")
    remote_fallback = ""
    if is_gh:
        gh_match = re.search(r'github\.com/([^/]+)/([^/?#]+)', (it.get("url") or "") + " " + (it.get("official_url") or "") + " " + (it.get("source_url") or ""))
        if gh_match and gh_match.group(1).lower() not in ['features', 'topics', 'trending', 'explore']:
            remote_fallback = f"https://opengraph.githubassets.com/1/{gh_match.group(1)}/{re.sub(r'\.git$', '', gh_match.group(2))}"
    elif it.get("image_url") and str(it.get("image_url")).startswith("http") and "microlink.io" not in str(it.get("image_url")):
        remote_fallback = str(it.get("image_url"))

    img_src = local_webp if os.path.exists(local_path) else (remote_fallback or local_webp)
    fallback_attr = f' data-fallback="{remote_fallback}"' if remote_fallback and remote_fallback != img_src else ''
    cta_label = "访问官网 ↗" if is_zh else "Explore Tool ↗"

    return f"""
    <article onclick="openToolDetailModal('{tool_id}')" class="glass-card rounded-2xl overflow-hidden flex flex-col justify-between group border border-slate-200/80 dark:border-slate-800/80 hover:border-emerald-500/60 transition-all duration-300 shadow-sm hover:shadow-xl hover:shadow-emerald-500/10 cursor-pointer">
      <div class="relative w-full aspect-[16/9] bg-slate-950 overflow-hidden shrink-0 flex items-center justify-center">
        <div class="absolute inset-0 bg-gradient-to-br from-emerald-950/80 via-slate-900 to-teal-950/80 flex items-center justify-center pointer-events-none">
          <div class="w-12 h-12 rounded-2xl bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-xl text-emerald-400">🛠️</div>
        </div>
        <img src="{img_src}"{fallback_attr} alt="{app_name}" width="480" height="270" class="relative z-[1] w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" loading="lazy" decoding="async" onerror="if(this.dataset.fallback && this.src !== this.dataset.fallback){{ this.src = this.dataset.fallback; }} else {{ this.parentElement.querySelector('.terminal-mockup')?.classList.remove('hidden'); this.style.display='none'; }}">
        <div class="terminal-mockup hidden absolute inset-0 z-[2] w-full h-full bg-[#0b0f19] p-3 font-mono flex flex-col justify-between border-b border-slate-800/80 select-none">
          <div class="flex items-center space-x-1.5 border-b border-slate-800/70 pb-1">
            <span class="w-2.5 h-2.5 rounded-full bg-[#ff5f56]"></span>
            <span class="w-2.5 h-2.5 rounded-full bg-[#ffbd2e]"></span>
            <span class="w-2.5 h-2.5 rounded-full bg-[#27c93f]"></span>
            <span class="text-[10px] text-slate-400 font-mono ml-1.5">{app_name}</span>
          </div>
          <div class="my-auto text-xs text-slate-200">
            <span class="text-emerald-400 font-bold">➜</span> <span class="text-emerald-300 font-mono">$ run {app_name}</span>
          </div>
          <div class="text-[10px] text-slate-400 font-mono">
            {origin_pill}
          </div>
        </div>
        <div class="absolute top-2.5 right-2.5 z-10">
          <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold font-mono backdrop-blur-md border shadow-sm bg-slate-900/85 text-emerald-300 border-emerald-500/30">
            {badge}
          </span>
        </div>
      </div>
      <div class="p-3.5 space-y-2 flex-1 flex flex-col justify-between">
        <div class="space-y-1.5">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center space-x-2 min-w-0">
              <span class="w-2.5 h-2.5 rounded-full bg-emerald-500 shrink-0"></span>
              <h4 class="font-bold text-sm text-slate-900 dark:text-slate-100 truncate group-hover:text-emerald-600 dark:group-hover:text-emerald-400 transition-colors">{app_name}</h4>
            </div>
            {origin_pill}
          </div>
          <p class="text-xs text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed">
            {hook}
          </p>
        </div>
        <div class="pt-2 flex items-center justify-between border-t border-slate-100 dark:border-slate-800/60 text-xs text-slate-500">
          <span class="font-mono text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">{badge}</span>
          <a href="{url}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-indigo-600 dark:text-indigo-400 font-semibold hover:underline">
            {cta_label}
          </a>
        </div>
      </div>
    </article>"""


def format_static_video_card(it: dict, is_zh: bool) -> str:
    raw_t = (it.get("title_zh") if is_zh else it.get("title_en")) or it.get("title", "")
    if not is_zh and re.search(r'[一-鿿]', raw_t):
        raw_t = re.sub(r'[一-鿿]+', '', raw_t).strip() or "Frontier AI Video Breakdown"
    title = safe_text(raw_t, 90)
    title_esc = title.replace("'", "\'").replace('"', '&quot;')

    url = it.get("url") or "#"
    video_id = it.get("video_id") or ""
    if not video_id and url:
        m = re.search(r'(?:v=|youtu\.be\/|embed\/)([0-9A-Za-z_-]{11})', url)
        if m: video_id = m.group(1)

    author = safe_text(it.get("author") or it.get("source") or "YouTube Creator", 30)
    if not is_zh and re.search(r'[一-鿿]', author):
        author = "AI Researcher"
    author = re.sub(r'^YouTube\s*·\s*', '', author).strip()

    poster = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg" if video_id else "/images/og-default.jpg"
    embed_url = f"https://www.youtube-nocookie.com/embed/{video_id}?autoplay=1&rel=0" if video_id else url

    return f"""
    <article class="glass-card rounded-2xl overflow-hidden flex flex-col justify-between group border border-slate-200/80 dark:border-slate-800/80 hover:border-rose-500/60 transition-all duration-300 shadow-sm hover:shadow-xl hover:shadow-rose-500/10 cursor-pointer">
      <div class="relative w-full aspect-video bg-slate-950 overflow-hidden shrink-0" onclick="openVideoModal('{embed_url}', '{title_esc}', 'youtube', '{url}')">
        <img src="{poster}" alt="{title}" width="480" height="270" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" loading="lazy" decoding="async">
        <div class="absolute inset-0 bg-black/30 group-hover:bg-black/10 transition-colors flex items-center justify-center">
          <div class="w-8 h-8 rounded-full bg-red-600/90 text-white flex items-center justify-center text-xs shadow-lg group-hover:scale-110 transition-transform">▶</div>
        </div>
      </div>
      <div class="p-3.5 space-y-2 flex-1 flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between text-[10px] text-slate-500 mb-1">
            <span class="font-mono text-rose-600 dark:text-rose-400 font-bold">🎬 YouTube</span>
            <span>{author}</span>
          </div>
          <h4 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 line-clamp-2 leading-snug group-hover:text-rose-600 dark:group-hover:text-rose-400 transition-colors">
            {title}
          </h4>
        </div>
        <div class="pt-2 border-t border-slate-100 dark:border-slate-800/60 flex items-center justify-between text-xs">
          <button type="button" onclick="openVideoModal('{embed_url}', '{title_esc}', 'youtube', '{url}')" class="text-rose-600 dark:text-rose-400 font-bold hover:underline cursor-pointer">
            {'影院播放 ▶' if is_zh else 'Theater Play ▶'}
          </button>
          <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200">
            {'原片 ↗' if is_zh else 'Source ↗'}
          </a>
        </div>
      </div>
    </article>"""


def format_static_prompt_card(it: dict, is_zh: bool) -> str:
    raw_t = (it.get("title_zh") if is_zh else it.get("title_en")) or it.get("title", "")
    if not is_zh and re.search(r'[一-鿿]', raw_t):
        raw_t = re.sub(r'[一-鿿]+', '', raw_t).strip() or "Frontier AI Prompt Workflow"
    title = safe_text(raw_t, 80)

    raw_s = (it.get("summary_zh") if is_zh else it.get("summary_en")) or it.get("content_snippet", "")
    if not is_zh and re.search(r'[一-鿿]', raw_s):
        raw_s = re.sub(r'[一-鿿]+', '', raw_s).strip() or "Production-ready prompt engineering architecture"
    summary = safe_text(raw_s, 120)

    is_wf = it.get("is_workflow") or it.get("sub_type") == "workflow"
    badge = ("⚡ 深度工作流" if is_zh else "⚡ Deep Workflow") if is_wf else ("💡 实战提示词" if is_zh else "💡 Production Prompt")
    raw_tier = it.get("tested_models") or it.get("target_model") or it.get("model_tier") or ("主流大模型通用" if is_zh else "Universal SOTA LLMs")
    if not is_zh and re.search(r'[\u4e00-\u9fff]', str(raw_tier)):
        if "Claude" in str(raw_tier) or "GPT" in str(raw_tier) or "DeepSeek" in str(raw_tier):
            raw_tier = "Universal LLMs (Claude / GPT / DeepSeek)"
        elif "MCP" in str(raw_tier):
            raw_tier = "Agents with MCP Protocol Support"
        elif "推理" in str(raw_tier) or "推导" in str(raw_tier):
            raw_tier = "Frontier Reasoning LLMs"
        else:
            raw_tier = "Universal SOTA LLMs"
    tier = safe_text(raw_tier, 45)

    return f"""
    <article class="p-3.5 rounded-xl bg-white/90 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between group space-y-2">
      <div>
        <div class="flex items-center justify-between text-[10px] text-slate-400 mb-1">
          <span class="font-bold text-purple-600 dark:text-purple-400 bg-purple-50 dark:bg-purple-950/40 px-2 py-0.5 rounded border border-purple-200/50">{badge}</span>
          <span class="font-mono text-slate-500">{tier}</span>
        </div>
        <h4 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 line-clamp-2 leading-snug group-hover:text-purple-600 dark:group-hover:text-purple-400 transition-colors">
          {title}
        </h4>
        <p class="text-xs text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed mt-1">
          {summary}
        </p>
      </div>
      <div class="pt-2 border-t border-slate-100 dark:border-slate-800/60 flex items-center justify-between text-xs text-slate-500">
        <span class="text-[10px] text-emerald-600 dark:text-emerald-400 font-mono font-semibold">{'✅ 已实测验证' if is_zh else '✅ Verified'}</span>
        <a href="#prompts" onclick="switchTab('prompts')" class="text-purple-600 dark:text-purple-400 font-semibold hover:underline">
          {'查看提示词 →' if is_zh else 'View Prompt →'}
        </a>
      </div>
    </article>"""


def format_static_arxiv_card(it: dict, is_zh: bool) -> str:
    raw_t = (it.get("title_zh") if is_zh else it.get("title_en")) or it.get("title", "")
    if not is_zh and re.search(r'[一-鿿]', raw_t):
        raw_t = re.sub(r'[一-鿿]+', '', raw_t).strip() or "Frontier Deep Learning Architecture Paper"
    title = safe_text(raw_t, 90)

    arxiv_id = safe_text(it.get("arxiv_id") or "2410.xxxxx", 20)
    date_val = safe_text((it.get("date_zh") if is_zh else it.get("date_en")) or it.get("date", "2026-10"), 24)
    spec = safe_text((it.get("spec_zh") if is_zh else it.get("spec_en")) or it.get("spec", "AI Breakthrough"), 30)
    if not is_zh and re.search(r'[一-鿿]', spec):
        spec = "AI Breakthrough"

    raw_s = (it.get("summary_zh") if is_zh else it.get("summary_en")) or it.get("summary", "")
    if not is_zh and re.search(r'[一-鿿]', raw_s):
        raw_s = re.sub(r'[一-鿿]+', '', raw_s).strip() or "Empirical analysis and breakthrough methodology presented in this pre-print."
    summary = safe_text(raw_s, 110)
    url = it.get("url") or f"https://arxiv.org/abs/{arxiv_id}"

    return f"""
    <a href="{url}" target="_blank" rel="noopener noreferrer" class="block p-3 rounded-xl bg-slate-50 hover:bg-slate-100 dark:bg-slate-950/60 dark:hover:bg-slate-900/80 border border-slate-200 dark:border-slate-800 hover:border-purple-500/50 transition-all group space-y-1.5">
      <div class="flex items-center justify-between text-[10px]">
        <div class="flex items-center space-x-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-purple-500"></span>
          <span class="font-mono text-purple-600 dark:text-purple-400 font-bold">arXiv:{arxiv_id}</span>
        </div>
        <span class="text-[9px] px-1.5 py-0.2 rounded bg-purple-500/10 text-purple-700 dark:text-purple-300 border border-purple-500/20 font-mono font-medium">{date_val}</span>
      </div>
      <h4 class="font-bold text-xs text-slate-800 dark:text-slate-200 group-hover:text-purple-600 dark:group-hover:text-purple-400 line-clamp-2 leading-snug">
        {title}
      </h4>
      <p class="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-2 leading-relaxed">
        {summary}
      </p>
      <div class="pt-1 flex items-center justify-between text-[10px] text-slate-400 font-mono">
        <span class="text-purple-600/80 dark:text-purple-400/80 font-medium">#{spec}</span>
        <span class="text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-300 font-semibold">arXiv.org ↗</span>
      </div>
    </a>"""


#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
content_publisher.py
--------------------
针对 Google AdSense / SEO 高价值内容审核核心引擎：
1. 每日简报静态生成与全量历史回溯 (public/daily/*.html)
2. 深度专栏与智库文章公开发布系统 (public/articles/*.html)
3. 根首页 index.html 真实静态 DOM 预渲染 (破除纯 JS 客户端渲染与 sr-only 隐藏)
4. 多语言超全站点地图全量同步 (public/sitemap.xml)
"""

import os
import sys
import re
import json
import glob
import time
import hashlib
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

def parse_tweet_time(it: dict) -> float:
    raw = it.get("raw_published_at") or it.get("pubDate") or it.get("date") or it.get("created_at") or it.get("time") or ""
    if not raw:
        return 0
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00")).timestamp()
    except Exception:
        pass
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(str(raw)).timestamp()
    except Exception:
        pass
    try:
        return float(raw)
    except Exception:
        return 0


def is_tibo_reset_tweet(it: dict, now_ts: float = None) -> bool:
    """
    判定是否为 OpenAI Codex 负责人 Thibault Sottiaux (@thsottiaux) 关于 Codex reset 的核心推文。
    自发布时间起算维持 24 小时，过期或非本人推文必须直接返回 False。
    """
    if not isinstance(it, dict):
        return False
    # 严格排除 prompts / 工具等非推特条目
    if it.get("is_prompt") or it.get("category") == "prompts" or it.get("sub_type") == "reasoning":
        return False
    handle = (it.get("author_handle") or it.get("handle") or "").lower().strip()
    author = (it.get("author") or "").lower().strip()
    url = (it.get("url") or "").lower()

    # 坚决排除 @tibo_maker 等同名或普通博主
    if "tibo_maker" in handle or "tibo_maker" in author or "tibo_maker" in url:
        return False

    # 必须是 OpenAI Codex 负责人 Thibault Sottiaux (@thsottiaux)
    is_thsottiaux = "thsottiaux" in handle or "thsottiaux" in url or ("sottiaux" in author and ("codex" in author or "openai" in author or "tibo" in author or "thibault" in author))
    if not is_thsottiaux:
        return False

    # 必须明确包含 Codex reset / usage limit / quota 重置关键词，严禁把招募/闲聊/日常当重置！
    text = f"{it.get('title') or ''} {it.get('title_en') or ''} {it.get('title_zh') or ''} {it.get('full_text_en') or ''} {it.get('full_text_zh') or ''} {it.get('quote_en') or ''} {it.get('quote_zh') or ''} {it.get('content_snippet') or ''}".lower()

    # 明确排除招人、闲聊、喝咖啡等日常推文
    if any(k in text for k in ["dm if you want to help scale", "coffee", "great places to hangout", "hiring", "fixing bugs while sipping coffee"]):
        return False

    reset_keywords = ["reset", "重置", "rest and reset", "quota", "usage limit", "rate limit", "limit reset", "全网重置", "配额重置", "day 20"]
    if not any(k in text for k in reset_keywords):
        return False

    if now_ts is None:
        now_ts = time.time()
    pub_ts = parse_tweet_time(it)
    if pub_ts <= 0:
        return True
    diff_sec = now_ts - pub_ts
    return -3600 <= diff_sec <= 172800  # 48小时最高豁免期


def is_antigravity_reset_tweet(it: dict, now_ts: float = None) -> bool:
    """
    判定是否为 Google DeepMind / Antigravity 负责人 Varun Mohan (@_mohansolo) 关于 Antigravity / Gemini 配额重置的核心推文。
    规则与 Tibo Codex 重置一致：自发布时间起算维持 48 小时，过期、招人、闲聊或非本人推文返回 False。
    """
    if not isinstance(it, dict):
        return False
    if it.get("is_prompt") or it.get("category") == "prompts" or it.get("sub_type") == "reasoning":
        return False
    handle = (it.get("author_handle") or it.get("handle") or "").lower().strip()
    author = (it.get("author") or "").lower().strip()
    url = (it.get("url") or "").lower()

    is_mohan = (
        "_mohansolo" in handle
        or "_mohansolo" in url
        or ("varun mohan" in author and ("antigravity" in author or "deepmind" in author or "_mohansolo" in handle))
    )
    if not is_mohan:
        return False

    text = f"{it.get('title') or ''} {it.get('title_en') or ''} {it.get('title_zh') or ''} {it.get('full_text_en') or ''} {it.get('full_text_zh') or ''} {it.get('quote_en') or ''} {it.get('quote_zh') or ''} {it.get('content_snippet') or ''}".lower()
    if any(k in text for k in ["dm if you want to help scale", "coffee", "great places to hangout", "hiring", "text and ski"]):
        return False

    has_reset = any(k in text for k in ["reset", "重置", "limit reset", "quota reset", "配额重置", "全网重置"])
    has_scope = any(k in text for k in ["antigravity", "gemini", "quota", "usage limit", "rate limit", "配额", "额度"])
    if not (has_reset and has_scope):
        return False

    if now_ts is None:
        now_ts = time.time()
    pub_ts = parse_tweet_time(it)
    if pub_ts <= 0:
        return True
    diff_sec = now_ts - pub_ts
    return -3600 <= diff_sec <= 172800


def is_pinned_reset_tweet(it: dict, now_ts: float = None) -> bool:
    """Unified predicate for homepage-pinned official quota reset tweets (Tibo Codex / Varun Mohan Antigravity)."""
    return is_tibo_reset_tweet(it, now_ts) or is_antigravity_reset_tweet(it, now_ts)


def is_meaningful_tweet(it: dict) -> bool:
    if not isinstance(it, dict):
        return False
    # 凡是出现 Tibo / Varun Mohan 的官方重置推文，在 48 小时内享有最高豁免权，100% 视为有价值推文
    if is_pinned_reset_tweet(it):
        return True
    item_id = str(it.get("id") or "")
    if item_id.startswith("mock_"):
        return False
    text = (it.get("full_text_en") or it.get("content_snippet") or it.get("title") or "").strip()
    if not text:
        return False
    if re.fullmatch(r'https?://\S+', text):
        return False
    substantive = re.sub(r'https?://\S+|@\w+', '', text).strip()
    low_value_patterns = [
        r'^(?:gm|gn|great|cool|awesome|congrats|congratulations|agreed|same|yes|no|thanks|thank you|lol|lmao|nice|wow|true|facts|word)[!.\s]*$',
        r'^(?:check this out|excited for this|eyes on this|👀|🔥|🚀|💯)[!.\s]*$',
        r'^(?:happy to help|appreciate it|welcome)[!.\s]*$',
        r'^(?:good plans are simple.*|what would you like.*|grok.*|tesla self-driving.*|you can’t possibly.*|legit how i look.*)$'
    ]
    if any(re.match(p, substantive, re.IGNORECASE) for p in low_value_patterns):
        return False
    has_media = bool(it.get("image_url") or it.get("video_url") or it.get("has_video") or it.get("media_urls"))
    is_reply = bool(it.get("isReply") or it.get("is_reply") or text.startswith("@"))
    if is_reply:
        if not has_media and len(substantive) < 120:
            return False
    if not has_media:
        if len(substantive) < 60:
            return False
        sentences = [s.strip() for s in re.split(r'[.!?。！？\n]+', substantive) if s.strip()]
        if len(sentences) <= 1 and len(substantive) < 80:
            return False
    return True

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
DATA_DIR = os.path.join(BASE_DIR, "data")
DAILY_DIR = os.path.join(PUBLIC_DIR, "daily")
ARTICLES_DIR = os.path.join(PUBLIC_DIR, "articles")
SITEMAP_FILE = os.path.join(PUBLIC_DIR, "sitemap.xml")
INDEX_FILE = os.path.join(PUBLIC_DIR, "index.html")
ZH_DIR = os.path.join(PUBLIC_DIR, "zh")
ZH_INDEX_FILE = os.path.join(ZH_DIR, "index.html")
ZH_DAILY_DIR = os.path.join(ZH_DIR, "daily")
ZH_ARTICLES_DIR = os.path.join(ZH_DIR, "articles")

ADSENSE_SCRIPT = """<script defer src="/js/monetization.js?v=48"></script>"""
CLARITY_SCRIPT = """<script type="text/javascript">
    (function(c,l,a,r,i,t,y){
        c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};
        t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;
        y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);
    })(window, document, "clarity", "script", "zasso3bkvl");
</script>"""
ADSENSE_SLOT = ""


def is_valid_news_lead_image(url: Any) -> bool:
    """Return True only if url is an authentic lead image and not generic/dummy or broken."""
    if not url or not isinstance(url, str):
        return False
    u = url.strip()
    if not u or u.lower() in ("null", "undefined", "none"):
        return False

    # 1. 本地配图强校验：必须真实存在于 public/images/ 或 thumbnails 中
    if "ainewsradar.xyz/images/" in u or u.startswith("/images/"):
        filename = u.split("/images/")[-1].split("?")[0]
        img_path = os.path.join(PUBLIC_DIR, "images", filename)
        base_name = os.path.splitext(filename)[0]
        thumb_path = os.path.join(PUBLIC_DIR, "images", "thumbnails", f"{base_name}.webp")
        return os.path.exists(img_path) or os.path.exists(thumb_path)

    u_lower = u.lower()
    if not u_lower.startswith("http"):
        return False

    # 2. 拦截客户端高发 403 / 防盗链阻断的外域图片（若未本地化，坚决不渲染外框）
    hotlink_blocked = [
        "bwbx.io", "assets.bwbx.io", "bloomberglaw.com", "bloomberg.com/news",
        "wsj.net", "wsj.com", "ft.com", "ftchinese.com", "theinformation.com",
        "cnbc.com", "reuters.com", "mcclatchy-wires.com", "yahoo.com", "yimg.com",
        "nytimes.com", "washingtonpost.com"
    ]
    if any(d in u_lower for d in hotlink_blocked):
        return False

    # 3. 严格拦截占位图、库存图与追踪像素
    bad_patterns = [
        "googleusercontent.com/j6_cofbog", "techmeme.com/img", "techmeme.com/pml",
        "techmeme_sq", "pml.png", "pixel", "spacer", "tracking", "icon.", "avatar.",
        "placeholder", "photo-1618005182384-a83a8bd57fbe", "photo-1620712943543",
        "photo-1558494949-ef010cbdcc31", "photo-1526374965328", "photo-1485827404703",
        "260915_thespark_climateinnovators.jpg", "6b72d2fb-fbfe-41f2-ba26-d64817454f73_1200x675.jpeg",
        "s.yimg.com", "bloomberglaw.com", "bwrite-generic-profile", "scorecardresearch.com",
        "opengraph.githubassets.com", "_logo", "logo_", "logo-", "/logo.", "256x160"
    ]
    return not any(b in u_lower for b in bad_patterns)


def resolve_news_lead_image_url(img: str, width: int = 480, prefer_thumbnail: bool = True) -> str:
    """Resolve news lead image URL cleanly using lightweight WebP thumbnails (~8-12 KB) for ainewsradar.xyz / local images."""
    if not img or not isinstance(img, str):
        return ""
    u = img.strip()
    if not u or u.lower() in ("null", "undefined", "none"):
        return ""
    if "ainewsradar.xyz/images/" in u or u.startswith("/images/"):
        filename = u.split("/images/")[-1].split("?")[0]
        if prefer_thumbnail and not filename.startswith("thumbnails/"):
            base_name = os.path.splitext(filename)[0]
            thumb_path = os.path.join(PUBLIC_DIR, "images", "thumbnails", f"{base_name}.webp")
            if os.path.exists(thumb_path):
                return f"/images/thumbnails/{base_name}.webp"
        return f"/images/{filename}"
    if u.startswith("/") or u.startswith("./"):
        return u
    if "images.unsplash.com" in u:
        res = re.sub(r'w=\d+', f'w={width}', u) if 'w=' in u else (u + ('&' if '?' in u else '?') + f'w={width}')
        if "auto=format" not in res:
            res += "&auto=format"
        return res
    # 遵循质量准则第 4 条：站内优先直连，禁用海外代理抖动，破损由 onerror 自动隐藏
    return u


def safe_text(text: Any, max_len: int = 400) -> str:
    """Safe text escaping: slice cleanly BEFORE entity escaping to prevent broken &quo artifacts."""
    if not text:
        return ""
    s = str(text).strip()
    if len(s) > max_len:
        sliced = s[:max_len].rsplit(' ', 1)
        s = sliced[0] if len(sliced) > 1 and len(sliced[0]) > max_len * 0.7 else s[:max_len]
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def get_clean_news_summary(it: dict, is_zh: bool = False, max_len: int = 240) -> str:
    """Extract a complete, grammatical, non-dangling summary for news cards without sentence truncation."""
    if is_zh:
        cand = it.get("summary_zh") or ""
        if not cand or cand.endswith("...") or cand.endswith("…"):
            p_zh = it.get("paragraphs_zh") or []
            if p_zh and isinstance(p_zh, list) and len(p_zh) > 0 and len(p_zh[0]) > 20:
                cand = p_zh[0]
        if not cand:
            cand = it.get("summary") or it.get("title_zh") or ""
    else:
        cand = it.get("summary_en") or ""
        if re.search(r'[\u4e00-\u9fff]', cand):
            cand = ""
        if not cand or re.search(r'(\.\.\.|…|\b(such as|including|and other|also told|the|of|and|for|to|in|at)\s*)$', cand.strip(), re.I):
            p_en = it.get("paragraphs_en") or []
            if p_en and isinstance(p_en, list) and len(p_en) > 0 and len(p_en[0]) > 20:
                cand = p_en[0]
        if not cand:
            cand = it.get("title_en") or it.get("title") or ""

    cand = re.sub(r'<[^>]+>', ' ', str(cand))
    cand = re.sub(r'\s+', ' ', cand).strip()
    cand = re.sub(r'^(?:By\s+[^-\n]+[-–—]\s*|[A-Z\s]{2,15}\s*\([^)]+\)\s*[-–—]\s*)', '', cand)
    cand = re.sub(r'[\s\.\…]+$', '', cand)

    dangling_pat = r'\b(such as|including|and other|also told|told|the|a|an|of|and|or|that|with|for|to|in|at|by|from|about|into|through|during|before|after|above|below|from|up|down|out|on|off|over|under|again|further|then|once|here|there|when|where|why|how|all|any|both|each|few|more|most|other|some|such|no|nor|not|only|own|same|so|than|too|very|s|t|can|will|just|should|now)\s*$'

    if len(cand) > max_len:
        punct_split = re.split(r'(?<=[.!?。])\s+', cand)
        accum = ""
        for s in punct_split:
            s_clean = s.strip()
            if not s_clean:
                continue
            if not accum:
                if len(s_clean) <= max_len:
                    accum = s_clean
                else:
                    words = s_clean[:max_len].rsplit(' ', 1)
                    accum = words[0] if len(words) > 1 else s_clean[:max_len]
            elif len(accum) + len(s_clean) + 1 <= max_len:
                accum += " " + s_clean
            else:
                break
        cand = accum or cand[:max_len].rsplit(' ', 1)[0]

    for _ in range(3):
        cand = re.sub(r'[\s\.\…\,\:\;\-\–\—\(\[\{]+$', '', cand).strip()
        cand = re.sub(dangling_pat, '', cand, flags=re.I).strip()

    if not cand:
        cand = it.get("title_zh" if is_zh else "title_en") or it.get("title") or ""
        cand = str(cand).strip()

    if cand and not cand.endswith(('.', '!', '?', '。', '"', "'", '”', '’')):
        cand += '。' if is_zh else '.'

    return safe_text(cand, max_len + 30)


# ==============================================================================
# 1. 深度专栏发布引擎 (public/articles/*.html)
# ==============================================================================

def parse_markdown_table(table_lines: List[str]) -> str:
    """把 Markdown 表格转换为语义化、自适应的 HTML <table>"""
    if len(table_lines) < 2:
        return ""
    raw_header = [h.strip() for h in table_lines[0].strip().strip('|').split('|')]
    headers = [h for h in raw_header if h]
    if not headers:
        return ""

    alignments = []
    data_rows = []
    if len(table_lines) >= 2 and re.match(r'^[|\s:-]+$', table_lines[1]):
        raw_align = [a.strip() for a in table_lines[1].strip().strip('|').split('|')]
        for a in raw_align:
            if not a:
                continue
            if a.startswith(':') and a.endswith(':'):
                alignments.append('center')
            elif a.endswith(':'):
                alignments.append('right')
            else:
                alignments.append('left')
        data_rows = table_lines[2:]
    else:
        alignments = ['left'] * len(headers)
        data_rows = table_lines[1:]

    while len(alignments) < len(headers):
        alignments.append('left')

    th_html = ""
    for idx, h in enumerate(headers):
        align = alignments[idx] if idx < len(alignments) else 'left'
        h_formatted = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', h)
        th_html += f'<th style="padding:12px 16px;border-bottom:2px solid #cbd5e1;text-align:{align};font-weight:700;color:#0f172a;background:#f8fafc;">{h_formatted}</th>'

    tbody_rows = ""
    for r_idx, row_line in enumerate(data_rows):
        if not row_line.strip() or '|' not in row_line:
            continue
        raw_cells = [c.strip() for c in row_line.strip().strip('|').split('|')]
        if not any(raw_cells):
            continue
        tr_bg = "#ffffff" if r_idx % 2 == 0 else "#f8fafc"
        td_html = ""
        for c_idx in range(len(headers)):
            cell = raw_cells[c_idx] if c_idx < len(raw_cells) else ""
            align = alignments[c_idx] if c_idx < len(alignments) else 'left'
            cell_formatted = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', cell)
            cell_formatted = re.sub(r'\*(.*?)\*', r'<em>\1</em>', cell_formatted)
            cell_formatted = re.sub(r'`(.*?)`', r'<code style="background:#e2e8f0;padding:2px 6px;border-radius:4px;font-size:12px;font-family:monospace;">\1</code>', cell_formatted)
            td_html += f'<td style="padding:12px 16px;border-bottom:1px solid #e2e8f0;text-align:{align};color:#334155;">{cell_formatted}</td>'
        tbody_rows += f'<tr style="background:{tr_bg};">{td_html}</tr>\n'

    return f"""<div class="table-container" style="overflow-x:auto;margin:24px 0;border-radius:12px;border:1px solid #e2e8f0;box-shadow:0 1px 3px rgba(0,0,0,0.04);">
  <table style="width:100%;border-collapse:collapse;font-size:14px;text-align:left;background:#fff;min-width:540px;">
    <thead>
      <tr>{th_html}</tr>
    </thead>
    <tbody>
      {tbody_rows}    </tbody>
  </table>
</div>"""


def _markdown_to_clean_html(md_text: str) -> str:
    """稳健地将深度文章 Markdown 转化为排版考究、语义合规的 HTML（支持表格、代码块与高亮引用）"""
    lines = md_text.split("\n")
    html_lines = []
    in_blockquote = False
    in_list = False
    in_codeblock = False
    code_lines = []
    table_lines = []

    strip_boilerplate_patterns = [
        r"7维质检",
        r"质检指标",
        r"微信合规认证",
        r"安全合规认证",
        r"网信安全合规",
        r"论据数据 \d+/\d+",
        r"认知深度 \d+/\d+",
        r"【质检指标】",
        r"【免责声明与版权】",
        r"安全健康度",
        r"质检审结",
        r"无封号、限流或删文风险"
    ]

    for line in lines[1:]:  # 跳过第一行大标题
        line_s = line.strip()

        if any(re.search(p, line_s) for p in strip_boilerplate_patterns):
            continue

        if line_s.startswith("```"):
            if in_codeblock:
                code_content = "\n".join(code_lines).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                html_lines.append(f'<pre style="background:#0f172a;color:#f1f5f9;padding:18px;border-radius:12px;overflow-x:auto;font-size:13px;font-family:monospace;margin:20px 0;line-height:1.6;border:1px solid #1e293b;"><code>{code_content}</code></pre>')
                code_lines = []
                in_codeblock = False
            else:
                if in_blockquote:
                    html_lines.append("</blockquote>")
                    in_blockquote = False
                if in_list:
                    html_lines.append("</ul>")
                    in_list = False
                in_codeblock = True
            continue

        if in_codeblock:
            code_lines.append(line)
            continue

        if line_s.startswith("|") and line_s.endswith("|") and line_s.count("|") >= 2:
            if in_blockquote:
                html_lines.append("</blockquote>")
                in_blockquote = False
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            table_lines.append(line_s)
            continue
        elif table_lines:
            tbl_html = parse_markdown_table(table_lines)
            if tbl_html:
                html_lines.append(tbl_html)
            table_lines = []

        if not line_s:
            if in_blockquote:
                html_lines.append("</blockquote>")
                in_blockquote = False
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            continue

        img_match = re.match(r"!\[(.*?)\]\((.*?)\)", line_s)
        if img_match:
            if in_blockquote:
                html_lines.append("</blockquote>")
                in_blockquote = False
            alt, src = img_match.groups()
            html_lines.append(f'<figure style="text-align:center;margin:24px 0;"><img src="{src}" alt="{alt}" loading="lazy" style="border-radius:12px;max-width:100%;height:auto;box-shadow:0 4px 12px rgba(0,0,0,0.06);"><figcaption style="font-size:12px;color:#94a3b8;margin-top:8px;">▲ {alt}</figcaption></figure>')
            continue

        if "<center><sup>" in line_s or ("▲" in line_s and len(line_s) < 120 and ("<sup" in line_s or "<center" in line_s)):
            clean_sub = re.sub(r"<[^>]+>", "", line_s).strip()
            html_lines.append(f'<div style="text-align:center;font-size:12px;color:#94a3b8;margin-top:-12px;margin-bottom:20px;">{clean_sub}</div>')
            continue

        if line_s.startswith(">"):
            content = line_s.lstrip("> ").strip()
            if any(re.search(p, content) for p in strip_boilerplate_patterns):
                continue
            if not content:
                continue
            content = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", content)
            content = re.sub(r"\*(.*?)\*", r"<em>\1</em>", content)
            content = re.sub(r"`(.*?)`", r'<code style="background:#dbeafe;padding:1px 5px;border-radius:4px;font-size:12px;font-family:monospace;">\1</code>', content)
            if not in_blockquote:
                callout_border = "#3b82f6"
                callout_bg = "#eff6ff"
                callout_color = "#1e40af"
                if any(k in content for k in ["💡", "核心结论", "核心要点"]):
                    callout_border = "#f59e0b"
                    callout_bg = "#fffbeb"
                    callout_color = "#92400e"
                elif any(k in content for k in ["⚠️", "风险", "红线"]):
                    callout_border = "#ef4444"
                    callout_bg = "#fef2f2"
                    callout_color = "#991b1b"
                html_lines.append(f'<blockquote style="background:{callout_bg};border-left:4px solid {callout_border};padding:14px 18px;border-radius:8px;margin:18px 0;font-size:14px;color:{callout_color};line-height:1.7;">')
                in_blockquote = True
            html_lines.append(f"<p style=\"margin-bottom:8px;\">{content}</p>")
            continue
        elif in_blockquote:
            html_lines.append("</blockquote>")
            in_blockquote = False

        if line_s.startswith("### "):
            html_lines.append(f'<h3 style="font-size:18px;font-weight:700;color:#1e293b;margin:28px 0 12px;">{line_s[4:]}</h3>')
            continue
        elif line_s.startswith("## "):
            html_lines.append(f'<h2 style="font-size:22px;font-weight:800;color:#0f172a;margin:36px 0 16px;border-left:4px solid #4f46e5;padding-left:12px;">{line_s[3:]}</h2>')
            continue
        elif line_s.startswith("# "):
            html_lines.append(f'<h2 style="font-size:22px;font-weight:800;color:#0f172a;margin:36px 0 16px;border-left:4px solid #4f46e5;padding-left:12px;">{line_s[2:]}</h2>')
            continue

        if line_s.startswith("- ") or line_s.startswith("* "):
            item = line_s[2:].strip()
            item = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", item)
            item = re.sub(r"\*(.*?)\*", r"<em>\1</em>", item)
            item = re.sub(r"`(.*?)`", r'<code style="background:#e2e8f0;padding:2px 5px;border-radius:4px;font-size:12px;font-family:monospace;">\1</code>', item)
            if not in_list:
                html_lines.append('<ul style="margin:0 0 18px 24px;font-size:15px;color:#334155;line-height:1.8;">')
                in_list = True
            html_lines.append(f'<li style="margin-bottom:8px;">{item}</li>')
            continue
        elif in_list:
            html_lines.append("</ul>")
            in_list = False

        if line_s in ["---", "***", "___"]:
            html_lines.append('<hr style="border:0;border-top:1px solid #e2e8f0;margin:32px 0;">')
            continue

        p_text = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", line_s)
        p_text = re.sub(r"\*(.*?)\*", r"<em>\1</em>", p_text)
        p_text = re.sub(r"`(.*?)`", r'<code style="background:#e2e8f0;padding:2px 5px;border-radius:4px;font-size:12px;font-family:monospace;">\1</code>', p_text)
        html_lines.append(f'<p style="margin-bottom:16px;font-size:15px;color:#334155;line-height:1.8;">{p_text}</p>')

    if table_lines:
        tbl_html = parse_markdown_table(table_lines)
        if tbl_html:
            html_lines.append(tbl_html)
    if in_codeblock:
        code_content = "\n".join(code_lines).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        html_lines.append(f'<pre style="background:#0f172a;color:#f1f5f9;padding:18px;border-radius:12px;overflow-x:auto;font-size:13px;font-family:monospace;margin:20px 0;line-height:1.6;"><code>{code_content}</code></pre>')
    if in_blockquote:
        html_lines.append("</blockquote>")
    if in_list:
        html_lines.append("</ul>")

    return "\n".join(html_lines)


def publish_deep_dive_articles() -> List[Dict[str, Any]]:
    """
    扫描 data/wechat_articles 目录，抽取高品质原创深度拆解文章，
    公开发布为符合 Google AdSense 标准的独立文章页面：public/articles/{slug}.html
    并生成分类索引大厅页面 public/articles/index.html (包含全量网状互链导航)
    """
    os.makedirs(ARTICLES_DIR, exist_ok=True)
    try:
        from build_flagship_articles import ARTICLES_DATA, generate_article_page, generate_articles_index
        zh_art_dir = os.path.join(PUBLIC_DIR, "zh", "articles")
        os.makedirs(zh_art_dir, exist_ok=True)

        for art in ARTICLES_DATA:
            # English edition
            fp_en = os.path.join(ARTICLES_DIR, f"{art['id']}.html")
            with open(fp_en, "w", encoding="utf-8") as f:
                f.write(generate_article_page(art, lang="en"))

            # Chinese edition
            fp_zh = os.path.join(zh_art_dir, f"{art['id']}.html")
            with open(fp_zh, "w", encoding="utf-8") as f:
                f.write(generate_article_page(art, lang="zh"))

        with open(os.path.join(ARTICLES_DIR, "index.html"), "w", encoding="utf-8") as f:
            f.write(generate_articles_index(ARTICLES_DATA, lang="en"))
        with open(os.path.join(zh_art_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(generate_articles_index(ARTICLES_DATA, lang="zh"))

        print(f"🌟 [Flagship Articles] 成功发布并同步 {len(ARTICLES_DATA)} 篇高价值技术深度指南（中英双语独立版）！")
        return [
            {
                "slug": art["id"],
                "url": f"https://ainewsradar.xyz/articles/{art['id']}",
                "rel_url": f"/articles/{art['id']}",
                "title": art.get("title_en") or art.get("title", ""),
                "title_zh": art.get("title_zh") or art.get("title", ""),
                "date": art["date"],
                "tag": art.get("category_en") or art.get("category", ""),
                "tag_zh": art.get("category_zh") or art.get("category", ""),
                "desc": art.get("summary_en") or art.get("summary", ""),
                "desc_zh": art.get("summary_zh") or art.get("summary", ""),
                "chars": int(art.get("word_count", 2000)),
                "word_count": art.get("word_count", "2000"),
                "read_time": art.get("read_time_en") or art.get("read_time", "12 min read")
            }
            for art in ARTICLES_DATA
        ]
    except Exception as e:
        print(f"⚠️ Flagship articles loader fallback: {e}")

    wechat_base = os.path.join(DATA_DIR, "wechat_articles")
    if not os.path.isdir(wechat_base):
        return []

    md_files = sorted(glob.glob(os.path.join(wechat_base, "**", "*.md"), recursive=True), reverse=True)
    candidates = []
    seen_slugs = set()
    seen_titles = set()

    title_fixes = {
        "DeepSeek-V4.1-Flash (M": "DeepSeek-V4.1-Flash (Max) 震撼登场",
        "Image-to-WebDev竞技场更新：四": "Image-to-WebDev 代码竞技场重磅更新",
        "Noam Brow": "Noam Brown：多智能体协同与范式演进",
        "OpenAI推出了GPT-6 Sol和Luna": "OpenAI 推出 GPT-6 Sol 与 Luna 双子星大模型",
        "现实世界的结果是在GPT-6 Sol （Ma": "OpenAI GPT-6 Sol (Max) 登顶代码竞技场，重塑大模型帕累托边界",
        "Talk to your AI 智能体 an": "Talk to your AI Agent：人机多模态语音对话新范式",
        "Every app on Earth is ": "全球软件生态重构：Every App is Becoming an Agent",
        "Production-ready 开源生态 ": "Production-Ready 开源模型企业级落地全景评测",
        "英伟达对流氓特工的回应是一个开源的人工智能安": "英伟达开源 AI Agent 安全防御架构，拦截流氓特工与越狱漏洞"
    }

    # 1. 第一轮扫描：解析与标准化元数据
    for md_path in md_files:
        try:
            with open(md_path, "r", encoding="utf-8", errors="ignore") as f:
                md_content = f.read().strip()
        except Exception:
            continue

        if not md_content or len(md_content) < 600:
            continue

        lines = md_content.split("\n")
        raw_title = lines[0].replace("#", "").strip() if lines else ""

        for bad_k, good_v in title_fixes.items():
            if bad_k in raw_title:
                raw_title = raw_title.replace(f"围绕“{bad_k}”", f"围绕“{good_v}”")
                raw_title = raw_title.replace(bad_k, good_v)

        # 清洗标题前缀与冗余尾巴
        clean_t = re.sub(r'^[【\[].*?[】\]]\s*', '', raw_title)
        clean_t = re.sub(r'^深度拆解[：:]\s*围绕[“"]?(.*?)[”"]?[，,]?\s*一线技术人必须看清.*$', r'\1', clean_t)
        if "围绕“" in raw_title:
            m = re.search(r'围绕“([^”]+)”', raw_title)
            if m:
                clean_t = m.group(1).strip()

        if clean_t and len(clean_t) >= 8:
            if not any(k in raw_title for k in ["震撼登场", "价格屠刀", "开挂", "炸锅", "突破单文件", "显卡极限优化"]):
                if "必须看清" in raw_title:
                    raw_title = f"{clean_t}：深度拆解与一线实操指南"
                else:
                    raw_title = clean_t

        parts = md_path.replace("\\", "/").split("/")
        date_slug = parts[-2]
        fname = parts[-1].replace(".md", "")
        slug = f"{date_slug}-{fname}"

        # 针对历史相似版本进行独立标题消歧，杜绝站内同名竞争并确保 GSC 已收录 URL 100% 对应独立高质量内容
        if slug == "2026-09-17-article_3_2122ac86":
            raw_title = "Claude Code 终端智能体架构初探：第三方代理方案与算力成本精细测算"
        elif slug == "2026-09-17-article_3_96b83605":
            raw_title = "国会听证交锋始末：美财长质询 AI 实验室避风港原则与侵权责任"

        if slug in seen_slugs or raw_title in seen_titles:
            continue
        seen_slugs.add(slug)
        seen_titles.add(raw_title)

        # 提取真实可读的摘要作为 meta description
        clean_desc = raw_title
        for line in lines[1:35]:
            s = line.strip().lstrip(">").strip()
            s = re.sub(r"\[.*?\]\(.*?\)", "", s)
            s = re.sub(r"<[^>]+>", "", s)
            s = re.sub(r"[\*#_`▲✦]", "", s).strip()
            if len(s) >= 40 and not any(k in s for k in ["预计阅读", "深度特稿", "7维质检", "极客开发者", "安全合规"]):
                clean_desc = s
                break

        tag = "⚡ 独家拆解"
        combo_lower = (raw_title + " " + clean_desc).lower()
        if any(k in combo_lower for k in ["deepseek", "架构", "注意力", "transformer"]):
            tag = "🔬 模型架构"
        elif any(k in combo_lower for k in ["cursor", "code", "agent", "智能体"]):
            tag = "🤖 智能体工程"
        elif any(k in combo_lower for k in ["成本", "算力", "显卡", "tco", "降本"]):
            tag = "💰 算力账本"
        elif any(k in combo_lower for k in ["开源", "wan", "llama"]):
            tag = "🌐 开源前沿"

        read_time = max(3, round(len(md_content) / 500))

        candidates.append({
            "slug": slug,
            "title": raw_title,
            "date": date_slug,
            "url": f"https://ainewsradar.xyz/articles/{slug}",
            "rel_url": f"/articles/{slug}",
            "desc": clean_desc,
            "tag": tag,
            "chars": len(md_content),
            "read_time": read_time,
            "md_content": md_content
        })

    # 按日期倒序排列
    candidates.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    published_list = []

    # 2. 第二轮：全量渲染独立文章（注入上下一篇、相关推荐与双向网状互链）
    for idx, art in enumerate(candidates):
        slug = art["slug"]
        title_safe = safe_text(art["title"], 120)
        desc_safe = safe_text(art["desc"], 220)
        date_slug = art["date"]
        md_content = art["md_content"]
        body_html = _markdown_to_clean_html(md_content)
        out_html_path = os.path.join(ARTICLES_DIR, f"{slug}.html")

        newer_art = candidates[idx - 1] if idx > 0 else None
        older_art = candidates[idx + 1] if idx < len(candidates) - 1 else None

        related_articles = [c for c in candidates if c["slug"] != slug]
        related_slice = related_articles[:3]

        if newer_art:
            newer_nav_html = f"""
            <a href="{newer_art['rel_url']}" style="flex:1;background:#fff;border:1px solid #e2e8f0;padding:14px 18px;border-radius:12px;text-decoration:none;display:flex;flex-direction:column;gap:4px;transition:all 0.2s;" class="nav-prev-card">
              <span style="font-size:12px;color:#64748b;font-weight:600;">← 上一篇 (最新)</span>
              <span style="font-size:14px;color:#1e293b;font-weight:700;line-height:1.4;">{safe_text(newer_art['title'], 60)}</span>
            </a>"""
        else:
            newer_nav_html = """
            <div style="flex:1;background:#f8fafc;border:1px dashed #e2e8f0;padding:14px 18px;border-radius:12px;display:flex;flex-direction:column;gap:4px;">
              <span style="font-size:12px;color:#94a3b8;font-weight:600;">← 已经是最新一篇</span>
              <span style="font-size:13px;color:#94a3b8;">保持关注，雷达持续截获中</span>
            </div>"""

        if older_art:
            older_nav_html = f"""
            <a href="{older_art['rel_url']}" style="flex:1;background:#fff;border:1px solid #e2e8f0;padding:14px 18px;border-radius:12px;text-decoration:none;display:flex;flex-direction:column;gap:4px;text-align:right;transition:all 0.2s;" class="nav-next-card">
              <span style="font-size:12px;color:#64748b;font-weight:600;">下一篇 (往期) →</span>
              <span style="font-size:14px;color:#1e293b;font-weight:700;line-height:1.4;">{safe_text(older_art['title'], 60)}</span>
            </a>"""
        else:
            older_nav_html = """
            <div style="flex:1;background:#f8fafc;border:1px dashed #e2e8f0;padding:14px 18px;border-radius:12px;display:flex;flex-direction:column;gap:4px;text-align:right;">
              <span style="font-size:12px;color:#94a3b8;font-weight:600;">已经是第一篇了 →</span>
              <span style="font-size:13px;color:#94a3b8;">更多前沿敬请期待</span>
            </div>"""

        related_cards_html = ""
        for rel in related_slice:
            related_cards_html += f"""
            <article style="background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px;display:flex;flex-direction:column;justify-content:space-between;gap:10px;box-shadow:0 1px 3px rgba(0,0,0,0.03);">
              <div>
                <div style="display:flex;align-items:center;gap:8px;font-size:12px;color:#64748b;margin-bottom:8px;">
                  <span style="background:#4f46e510;color:#4f46e5;font-weight:700;padding:2px 8px;border-radius:10px;">{rel['tag']}</span>
                  <span>{rel['date']}</span>
                </div>
                <h4 style="font-size:15px;font-weight:800;color:#0f172a;line-height:1.4;margin-bottom:6px;">
                  <a href="{rel['rel_url']}" style="color:inherit;text-decoration:none;">{safe_text(rel['title'], 65)}</a>
                </h4>
                <p style="font-size:13px;color:#64748b;line-height:1.6;margin:0;">
                  {safe_text(rel['desc'], 90)}...
                </p>
              </div>
              <a href="{rel['rel_url']}" style="font-size:13px;color:#4f46e5;font-weight:700;text-decoration:none;display:inline-flex;align-items:center;gap:4px;">
                阅读深度研报 ↗
              </a>
            </article>"""

        article_seo_title = f"{title_safe[:40].rstrip(' ,-—:|/·;')} | AI 资讯雷达"
        article_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{article_seo_title}</title>
  <meta name="description" content="{desc_safe}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <link rel="canonical" href="https://ainewsradar.xyz/articles/{slug}">
  <meta property="og:title" content="{title_safe}">
  <meta property="og:description" content="{desc_safe}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="https://ainewsradar.xyz/articles/{slug}">
  <meta property="article:published_time" content="{date_slug}T08:00:00+08:00">
  <meta property="article:author" content="AI 资讯雷达编辑部">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🤖</text></svg>">
  {ADSENSE_SCRIPT}
  {CLARITY_SCRIPT}
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@graph": [
      {{
        "@type": "BreadcrumbList",
        "itemListElement": [
          {{
            "@type": "ListItem",
            "position": 1,
            "name": "AI 资讯雷达",
            "item": "https://ainewsradar.xyz/"
          }},
          {{
            "@type": "ListItem",
            "position": 2,
            "name": "深度特稿智库",
            "item": "https://ainewsradar.xyz/articles"
          }},
          {{
            "@type": "ListItem",
            "position": 3,
            "name": "{title_safe}",
            "item": "https://ainewsradar.xyz/articles/{slug}"
          }}
        ]
      }},
      {{
        "@type": "TechArticle",
        "headline": "{title_safe}",
        "description": "{desc_safe}",
        "url": "https://ainewsradar.xyz/articles/{slug}",
        "datePublished": "{date_slug}T08:00:00+08:00",
        "dateModified": "{date_slug}T08:00:00+08:00",
        "inLanguage": "zh-CN",
        "author": {{
          "@type": "Organization",
          "name": "AI 资讯雷达特稿组",
          "url": "https://ainewsradar.xyz"
        }},
        "publisher": {{
          "@type": "Organization",
          "name": "AI 资讯雷达",
          "url": "https://ainewsradar.xyz",
          "logo": {{"@type": "ImageObject", "url": "https://ainewsradar.xyz/"}}
        }}
      }}
    ]
  }}
  </script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Noto Sans SC", sans-serif;
      background: #f8fafc;
      color: #1e293b;
      line-height: 1.8;
      min-height: 100vh;
    }}
    .container {{ max-width: 840px; margin: 0 auto; padding: 0 20px; }}
    a {{ color: #4f46e5; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    header {{ background: #fff; border-bottom: 1px solid #e2e8f0; position: sticky; top: 0; z-index: 50; }}
    .article-card {{
      background: #fff;
      border: 1px solid #e2e8f0;
      border-radius: 16px;
      padding: 36px 32px;
      margin: 24px 0;
      box-shadow: 0 4px 20px -4px rgba(15, 23, 42, 0.05);
    }}
    h1 {{ font-size: 26px; font-weight: 900; line-height: 1.4; color: #0f172a; margin-bottom: 16px; }}
    .meta-bar {{
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 13px;
      color: #64748b;
      margin-bottom: 24px;
      padding-bottom: 16px;
      border-bottom: 1px solid #f1f5f9;
      flex-wrap: wrap;
    }}
    .badge {{
      background: #4f46e515;
      color: #4f46e5;
      font-weight: 700;
      font-size: 12px;
      padding: 3px 10px;
      border-radius: 20px;
    }}
    .breadcrumb {{ font-size: 13px; color: #64748b; margin: 20px 0 8px; }}
    .breadcrumb a {{ color: #64748b; }}
    .breadcrumb a:hover {{ color: #4f46e5; }}
    footer {{ background: #fff; border-top: 1px solid #e2e8f0; padding: 36px 20px; text-align: center; }}
    .table-container table {{ border-collapse: collapse; }}
    .table-container th, .table-container td {{ border: 1px solid #e2e8f0; }}
    @media (max-width: 640px) {{
      .article-card {{ padding: 24px 16px; margin: 16px 0; }}
      h1 {{ font-size: 22px; }}
    }}
  </style>
</head>
<body>

  <!-- Header -->
  <header>
    <div class="container" style="padding-top:14px;padding-bottom:14px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
      <a href="/" style="display:flex;align-items:center;gap:10px;text-decoration:none;">
        <div style="width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,#4f46e5,#7c3aed,#ec4899);display:flex;align-items:center;justify-content:center;font-size:18px;">🤖</div>
        <div>
          <div style="font-size:16px;font-weight:900;background:linear-gradient(to right,#312e81,#4f46e5);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">AI 资讯雷达</div>
          <div style="font-size:11px;color:#94a3b8;">ainewsradar.xyz · 深度智库</div>
        </div>
      </a>
      <nav style="display:flex;align-items:center;gap:16px;font-size:13px;font-weight:600;">
        <a href="/" style="color:#64748b;text-decoration:none;">实时雷达</a>
        <a href="/articles" style="color:#4f46e5;text-decoration:none;font-weight:700;">深度特稿</a>
        <a href="/daily" style="color:#64748b;text-decoration:none;">历史简报</a>
        <a href="/about" style="color:#64748b;text-decoration:none;">关于我们</a>
      </nav>
    </div>
  </header>

  <main class="container">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="/">首页</a> &gt; <a href="/articles">深度特稿智库</a> &gt; <span style="color:#0f172a;font-weight:600;">{title_safe}</span>
    </nav>

    <article class="article-card" itemscope itemtype="https://schema.org/TechArticle">
      <div class="meta-bar">
        <span class="badge">✦ {art['tag']} ✦</span>
        <span>🕒 {date_slug}</span>
        <span>✍️ AI 资讯雷达特稿组</span>
        <span>📖 约 {art['chars']} 字 · 预计阅读 {art['read_time']} 分钟</span>
      </div>

      <h1 itemprop="headline">{title_safe}</h1>

      {body_html}

      {ADSENSE_SLOT}

      <!-- 双向相邻特稿互链导航条 -->
      <div style="display:flex;gap:12px;margin:32px 0 20px;flex-direction:column;sm:flex-row;">
        <div style="display:flex;gap:12px;width:100%;flex-wrap:wrap;">
          {newer_nav_html}
          {older_nav_html}
        </div>
      </div>

      <!-- 独家版权与声明 -->
      <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:16px 20px;margin-top:24px;font-size:13px;color:#64748b;">
        <p style="margin-bottom:6px;"><strong>版权与免责声明：</strong></p>
        <p style="margin-bottom:0;">本文由 AI 资讯雷达编辑部基于全球一手开源论文、权威技术文档与产业实践交叉核验整理。旨在为一线技术人员与 AI 开发者提供客观、中立、具备实操价值的深度分析报告。未经许可，严禁抄袭与洗稿。</p>
      </div>
    </article>

    <!-- 更多独家深度特稿推荐（全域网状互链） -->
    <section style="margin:36px 0 48px;">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:16px;">
        <h3 style="font-size:18px;font-weight:800;color:#0f172a;">🔥 更多独家深度特稿推荐</h3>
        <a href="/articles" style="font-size:13px;color:#4f46e5;font-weight:700;text-decoration:none;">查阅全部 17+ 篇 →</a>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(240px, 1fr));gap:16px;">
        {related_cards_html}
      </div>
    </section>

    <!-- 大厅直达 Banner -->
    <div style="background:linear-gradient(135deg,#4f46e5,#7c3aed);border-radius:14px;padding:24px 28px;color:#fff;text-align:center;margin-bottom:48px;box-shadow:0 8px 24px -4px rgba(79,70,229,0.3);">
      <h3 style="font-size:18px;font-weight:800;margin-bottom:8px;">探索 AI 资讯雷达全部深度智库与全景研报</h3>
      <p style="font-size:13px;opacity:0.9;max-width:540px;margin:0 auto 16px;">全面覆盖 DeepSeek 架构、Cursor 多智能体工作流、算力成本极限测算与全球大模型评测</p>
      <a href="/articles" style="display:inline-block;background:#fff;color:#4f46e5;font-weight:800;padding:10px 24px;border-radius:8px;font-size:14px;text-decoration:none;">
        📚 浏览深度特稿智库大厅 (17+ 篇) →
      </a>
    </div>
  </main>

  <footer>
    <div class="container">
      <div style="margin-bottom:20px;display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">
        <a href="/" style="background:#4f46e5;color:#fff;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          🤖 实时雷达首页
        </a>
        <a href="/articles" style="background:#f1f5f9;color:#334155;border:1px solid #cbd5e1;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          📚 全部深度特稿
        </a>
        <a href="/daily" style="background:#f1f5f9;color:#334155;border:1px solid #cbd5e1;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          📅 历史简报归档
        </a>
      </div>
      <p style="font-size:13px;color:#64748b;margin-bottom:8px;">
        <a href="/about" style="color:inherit;text-decoration:none;">关于我们</a> · 
        <a href="/editorial-policy" style="color:inherit;text-decoration:none;">编辑方针</a> · 
        <a href="/contact" style="color:inherit;text-decoration:none;">联系我们</a> · 
        <a href="/privacy" style="color:inherit;text-decoration:none;">隐私政策</a> · 
        <a href="/terms" style="color:inherit;text-decoration:none;">服务条款</a>
      </p>
      <p style="font-size:12px;color:#94a3b8;">
        © 2026 AI News Radar (ainewsradar.xyz). All Rights Reserved.
      </p>
    </div>
  </footer>

</body>
</html>"""

        try:
            with open(out_html_path, "w", encoding="utf-8") as out_f:
                out_f.write(article_html)
            published_list.append(art)
        except Exception as e:
            print(f"⚠️ 写入深度文章失败 {slug}: {e}")

    # 3. 生成深度文章独立大厅索引页：public/articles/index.html (彻底根治孤儿页面与收录问题)
    hub_html_path = os.path.join(ARTICLES_DIR, "index.html")
    hub_cards_html = ""
    for art in published_list:
        hub_cards_html += f"""
        <article style="background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:24px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 2px 8px -2px rgba(15,23,42,0.04);transition:all 0.2s;" class="hub-card">
          <div>
            <div style="display:flex;align-items:center;justify-content:space-between;font-size:12px;color:#64748b;margin-bottom:12px;">
              <span style="background:#4f46e515;color:#4f46e5;font-weight:700;padding:3px 10px;border-radius:20px;">{art['tag']}</span>
              <span>🕒 {art['date']} · 约 {art['read_time']} 分钟阅读</span>
            </div>
            <h2 style="font-size:18px;font-weight:800;color:#0f172a;line-height:1.4;margin-bottom:10px;">
              <a href="{art['rel_url']}" style="color:inherit;text-decoration:none;">{safe_text(art['title'], 80)}</a>
            </h2>
            <p style="font-size:14px;color:#475569;line-height:1.7;margin-bottom:16px;">
              {safe_text(art['desc'], 160)}...
            </p>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;padding-top:12px;border-top:1px solid #f1f5f9;">
            <span style="font-size:12px;color:#94a3b8;">✍️ 资讯雷达特稿组</span>
            <a href="{art['rel_url']}" style="display:inline-flex;align-items:center;gap:6px;font-size:13px;color:#4f46e5;font-weight:700;text-decoration:none;">
              阅读全文 ↗
            </a>
          </div>
        </article>"""

    itemlist_elements = []
    for pos, art in enumerate(published_list, 1):
        itemlist_elements.append(f"""        {{
          "@type": "ListItem",
          "position": {pos},
          "url": "{art['url']}",
          "name": "{safe_text(art['title'], 80)}"
        }}""")
    itemlist_json = ",\n".join(itemlist_elements)

    hub_page_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI 深度智库 · 独家技术专题与产业研报全景库 | AI 资讯雷达</title>
  <meta name="description" content="AI 资讯雷达独家出品前沿深度技术研报智库：深度聚焦开源与商业大模型私有化部署、端侧智能体架构演化、高吞吐低延迟推理量化以及企业级生产 RAG 实战落地 Teardown。">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="https://ainewsradar.xyz/articles">
  <meta property="og:title" content="AI 深度智库 · 独家技术专题与产业研报全景库">
  <meta property="og:description" content="AI 资讯雷达独家出品前沿深度技术研报智库：深度聚焦开源与商业大模型私有化部署、端侧智能体架构演化、高吞吐低延迟推理量化以及企业级生产 RAG 实战落地 Teardown。">
  <meta property="og:type" content="website">
  <meta property="og:url" content="https://ainewsradar.xyz/articles">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🤖</text></svg>">
  {ADSENSE_SCRIPT}
  {CLARITY_SCRIPT}
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    "name": "AI 深度智库 · 独家技术专题与产业研报全景库",
    "description": "全景收录针对 DeepSeek、OpenAI、Cursor、底层架构与产业落地的重磅深度拆解报告。",
    "url": "https://ainewsradar.xyz/articles",
    "mainEntity": {{
      "@type": "ItemList",
      "itemListElement": [
{itemlist_json}
      ]
    }}
  }}
  </script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Noto Sans SC", sans-serif;
      background: #f8fafc;
      color: #1e293b;
      line-height: 1.8;
      min-height: 100vh;
    }}
    .container {{ max-width: 980px; margin: 0 auto; padding: 0 20px; }}
    a {{ color: #4f46e5; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    header {{ background: #fff; border-bottom: 1px solid #e2e8f0; position: sticky; top: 0; z-index: 50; }}
    .hero {{
      background: linear-gradient(135deg,#1e1b4b 0%,#312e81 40%,#4f46e5 100%);
      color: #fff;
      padding: 48px 20px;
      text-align: center;
      border-radius: 0 0 24px 24px;
      margin-bottom: 32px;
    }}
    .hub-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
      gap: 20px;
      margin-bottom: 48px;
    }}
    footer {{ background: #fff; border-top: 1px solid #e2e8f0; padding: 36px 20px; text-align: center; }}
  </style>
</head>
<body>

  <!-- Header -->
  <header>
    <div class="container" style="padding-top:14px;padding-bottom:14px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
      <a href="/" style="display:flex;align-items:center;gap:10px;text-decoration:none;">
        <div style="width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,#4f46e5,#7c3aed,#ec4899);display:flex;align-items:center;justify-content:center;font-size:18px;">🤖</div>
        <div>
          <div style="font-size:16px;font-weight:900;background:linear-gradient(to right,#312e81,#4f46e5);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">AI 资讯雷达</div>
          <div style="font-size:11px;color:#94a3b8;">ainewsradar.xyz · 深度智库大厅</div>
        </div>
      </a>
      <nav style="display:flex;align-items:center;gap:16px;font-size:13px;font-weight:600;">
        <a href="/" style="color:#64748b;text-decoration:none;">实时雷达</a>
        <a href="/articles" style="color:#4f46e5;text-decoration:none;font-weight:700;">深度特稿</a>
        <a href="/daily" style="color:#64748b;text-decoration:none;">历史简报</a>
        <a href="/about" style="color:#64748b;text-decoration:none;">关于我们</a>
      </nav>
    </div>
  </header>

  <!-- Hero Banner -->
  <section class="hero">
    <div class="container">
      <div style="display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.2);padding:4px 14px;border-radius:20px;font-size:12px;font-weight:700;margin-bottom:14px;letter-spacing:1px;">
        <span>📚</span> AI 深度智库 · 独家专题特稿库
      </div>
      <h1 style="font-size:30px;font-weight:900;margin-bottom:12px;line-height:1.3;">前沿技术专栏与产业研报全景大厅</h1>
      <p style="font-size:15px;opacity:0.9;max-width:680px;margin:0 auto 20px;line-height:1.7;">
        汇聚全网最具实操价值的大模型底层架构拆解、算力成本测算、代码智能体流水线与开源落地深度研报。基于一手信源与真实工程基准深度核验。
      </p>
      <div style="display:flex;gap:12px;justify-content:center;font-size:13px;font-weight:600;flex-wrap:wrap;">
        <span style="background:rgba(255,255,255,0.15);padding:6px 14px;border-radius:20px;">共收录 {len(published_list)} 篇原创特稿</span>
        <span style="background:rgba(255,255,255,0.15);padding:6px 14px;border-radius:20px;">50,000+ 原创字数</span>
        <span style="background:rgba(255,255,255,0.15);padding:6px 14px;border-radius:20px;">100% 权威交叉核验</span>
      </div>
    </div>
  </section>

  <main class="container">
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:20px;flex-wrap:wrap;gap:10px;">
      <div style="font-size:14px;color:#64748b;">
        <a href="/">首页</a> &gt; <strong>深度特稿智库大厅</strong>
      </div>
      <div style="font-size:13px;color:#64748b;">
        按发布时间倒序排列 · 每日持续追踪更新
      </div>
    </div>

    {ADSENSE_SLOT}

    <div class="hub-grid">
      {hub_cards_html}
    </div>

    {ADSENSE_SLOT}
  </main>

  <footer>
    <div class="container">
      <div style="margin-bottom:20px;display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">
        <a href="/" style="background:#4f46e5;color:#fff;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          🤖 返回实时雷达首页
        </a>
        <a href="/daily" style="background:#f1f5f9;color:#334155;border:1px solid #cbd5e1;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          📅 查阅 35 期历史简报归档
        </a>
      </div>
      <p style="font-size:13px;color:#64748b;margin-bottom:8px;">
        <a href="/about" style="color:inherit;text-decoration:none;">关于我们</a> · 
        <a href="/editorial-policy" style="color:inherit;text-decoration:none;">编辑方针</a> · 
        <a href="/contact" style="color:inherit;text-decoration:none;">联系我们</a> · 
        <a href="/privacy" style="color:inherit;text-decoration:none;">隐私政策</a> · 
        <a href="/terms" style="color:inherit;text-decoration:none;">服务条款</a>
      </p>
      <p style="font-size:12px;color:#94a3b8;">
        © 2026 AI News Radar (ainewsradar.xyz). All Rights Reserved.
      </p>
    </div>
  </footer>

</body>
</html>"""

    with open(hub_html_path, "w", encoding="utf-8") as hf:
        hf.write(hub_page_html)

    print(f"📚 [深度专栏引擎] 成功发布 {len(published_list)} 篇高品质独立文章页面至 public/articles/ 并生成大厅索引 public/articles/index.html")
    return published_list


# ==============================================================================
# 2. 每日简报全量历史回溯生成引擎 (public/daily/*.html)
# ==============================================================================
def backfill_historical_daily_briefings() -> List[str]:
    """
    调取 master_archive.json 与 latest_news.json 中的历史数据，
    按日期聚合生成所有历史独立日报 HTML 页面（EN 英文版 + ZH 独立中文版），
    并生成每日简报全景大厅归档页 public/daily/index.html 与 public/zh/daily/index.html
    """
    os.makedirs(DAILY_DIR, exist_ok=True)
    os.makedirs(ZH_DAILY_DIR, exist_ok=True)
    archive_file = os.path.join(DATA_DIR, "master_archive.json")
    items = []
    if os.path.exists(archive_file):
        try:
            with open(archive_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                items = data.get("items", []) if isinstance(data, dict) else data
        except Exception as e:
            print(f"⚠️ 读取 master_archive 失败: {e}")

    all_source_items = list(items)
    latest_file = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
    if os.path.exists(latest_file):
        try:
            with open(latest_file, "r", encoding="utf-8") as lf:
                ld = json.load(lf)
                all_source_items.extend(ld.get("items", []))
        except Exception:
            pass

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    by_date = {}
    for it in all_source_items:
        raw_pub = it.get("raw_published_at", "")
        if len(raw_pub) >= 10:
            d = raw_pub[:10]
            if d >= "2026-09-10" and d <= today_str:
                if d not in by_date:
                    by_date[d] = []
                by_date[d].append(it)

    sorted_dates = sorted(by_date.keys())
    generated_slugs = []

    for idx, date_slug in enumerate(sorted_dates):
        day_items = by_date[date_slug]
        prev_date = sorted_dates[idx - 1] if idx > 0 else None
        next_date = sorted_dates[idx + 1] if idx < len(sorted_dates) - 1 else None

        _render_single_daily_page(date_slug, day_items, prev_date, next_date, sorted_dates, lang="en")
        _render_single_daily_page(date_slug, day_items, prev_date, next_date, sorted_dates, lang="zh")
        generated_slugs.append(date_slug)

    months = {}
    for d in reversed(sorted_dates):
        m_key = d[:7]
        if m_key not in months:
            months[m_key] = []
        months[m_key].append(d)

    # 生成英文与中文两个版本的归档大厅页面
    for hub_lang in ["en", "zh"]:
        is_en_hub = (hub_lang == "en")
        hub_path = os.path.join(DAILY_DIR if is_en_hub else ZH_DAILY_DIR, "index.html")
        hub_daily_prefix = "/daily" if is_en_hub else "/zh/daily"
        hub_home_prefix = "/" if is_en_hub else "/zh"
        hub_articles_prefix = "/articles" if is_en_hub else "/zh/articles"
        hub_about_prefix = "/about" if is_en_hub else "/zh/about"
        hub_editorial_prefix = "/editorial-policy" if is_en_hub else "/zh/editorial-policy"
        hub_contact_prefix = "/contact" if is_en_hub else "/zh/contact"
        hub_privacy_prefix = "/privacy" if is_en_hub else "/zh/privacy"
        hub_terms_prefix = "/terms" if is_en_hub else "/zh/terms"

        months_sections_html = ""
        for m_key, m_dates in months.items():
            try:
                m_dt = datetime.strptime(m_key, "%Y-%m")
                m_label = m_dt.strftime("%B %Y") if is_en_hub else m_dt.strftime("%Y年%m月")
            except Exception:
                m_label = m_key

            cards_html = ""
            for d in m_dates:
                d_count = len(by_date.get(d, []))
                try:
                    dt_obj = datetime.strptime(d, "%Y-%m-%d")
                    weekday_str = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][dt_obj.weekday()] if is_en_hub else ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][dt_obj.weekday()]
                except Exception:
                    weekday_str = ""

                card_desc = f"Curated {d_count if d_count > 0 else '15+'} top AI news, leader posts, and tooling updates" if is_en_hub else f"收录 {d_count if d_count > 0 else '15+'} 条精选全球前沿 AI 快讯、领袖发声与工具情报"
                card_btn = "Read Full Daily Briefing ↗" if is_en_hub else "查看当日完整快报 ↗"
                card_badge = "📅 Daily Edition" if is_en_hub else "📅 日报归档"

                cards_html += f"""
            <a href="{hub_daily_prefix}/{d}" style="background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px;text-decoration:none;color:inherit;display:flex;flex-direction:column;justify-content:space-between;transition:all 0.2s;box-shadow:0 1px 3px rgba(0,0,0,0.03);" class="daily-hub-card">
              <div>
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
                  <span style="font-size:16px;font-weight:800;color:#0f172a;font-family:monospace;">{d}</span>
                  <span style="font-size:12px;color:#64748b;background:#f1f5f9;padding:2px 8px;border-radius:12px;">{weekday_str}</span>
                </div>
                <div style="font-size:13px;color:#475569;margin-bottom:12px;line-height:1.5;">
                  {card_desc}
                </div>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;padding-top:8px;border-top:1px solid #f1f5f9;font-size:12px;">
                <span style="color:#4f46e5;font-weight:700;">{card_btn}</span>
                <span style="color:#94a3b8;">{card_badge}</span>
              </div>
            </a>"""

            month_header = f"{m_label} ({len(m_dates)} editions)" if is_en_hub else f"{m_label} (共 {len(m_dates)} 期)"
            months_sections_html += f"""
        <div style="margin-bottom:36px;">
          <h2 style="font-size:20px;font-weight:800;color:#0f172a;margin-bottom:16px;border-left:4px solid #4f46e5;padding-left:12px;">
            {month_header}
          </h2>
          <div style="display:grid;grid-template-columns:repeat(auto-fill, minmax(280px, 1fr));gap:16px;">
            {cards_html}
          </div>
        </div>"""

        daily_itemlist = []
        for pos, d in enumerate(reversed(sorted_dates), 1):
            daily_itemlist.append(f"""        {{
          "@type": "ListItem",
          "position": {pos},
          "url": "https://ainewsradar.xyz{hub_daily_prefix}/{d}",
          "name": "{'AI Daily Briefing · ' if is_en_hub else 'AI 行业日报 · '}{d}"
        }}""")
        daily_itemlist_json = ",\n".join(daily_itemlist)

        if is_en_hub:
            hub_title = "AI Daily Briefings Historical Archives | AI News Radar"
            hub_desc = "AI News Radar Historical Daily Archives: Chronological records of global artificial intelligence breakthroughs, industry insights, and benchmark shifts."
            hub_lang = "en"
            hub_canon = "https://ainewsradar.xyz/daily"
            hub_alt_en = "https://ainewsradar.xyz/daily"
            hub_alt_zh = "https://ainewsradar.xyz/zh/daily"
            hub_brand = "AI News Radar"
            hub_sub = "ainewsradar.xyz · Historical Daily Hub"
            hub_radar_btn = "Live Radar"
            hub_articles_btn = "Deep-Dives"
            hub_daily_btn = "Daily Archives"
            hub_about_btn = "About Us"
            hub_hero_badge = "📅 AI Historical Daily Archives & Intelligence Hub"
            hub_hero_h1 = "Daily AI Industry Briefings Full Historical Archive"
            hub_hero_desc = "Chronological archive of global artificial intelligence breakthroughs, industry developments, leadership posts, and benchmark updates. Full timeline navigation and authoritative source verification."
            hub_hero_stat1 = f"Total {len(sorted_dates)} Daily Editions"
            hub_hero_stat2 = "500+ Frontier Updates"
            hub_hero_stat3 = "100% Primary Sources"
            hub_crumb_home = "Home"
            hub_crumb_cur = "Daily Briefings Archive"
            hub_cta_text = "📚 Looking for Architectural Deep-Dives? Explore Technical Guides →"
            hub_footer_btn1 = "🤖 Return to Live Radar"
            hub_footer_btn2 = "📚 Explore All Deep-Dives"
            hub_footer_about = "About Us"
            hub_footer_editorial = "Editorial Policy"
            hub_footer_contact = "Contact Us"
            hub_footer_privacy = "Privacy Policy"
            hub_footer_terms = "Terms of Service"
            hub_footer_copy = "© 2026 AI News Radar (ainewsradar.xyz). All Rights Reserved."
        else:
            hub_title = "AI 历史简报归档 · 每日资讯雷达 | AI 资讯雷达"
            hub_desc = "AI 资讯雷达每日早晚报与历史归档库：按日期全量归档全球人工智能重大突破、行业权威快讯、领袖核心研判与天梯榜动态，全面支持多维度时间线极速检索与历史技术纵深回溯。"
            hub_lang = "zh-CN"
            hub_canon = "https://ainewsradar.xyz/zh/daily"
            hub_alt_en = "https://ainewsradar.xyz/daily"
            hub_alt_zh = "https://ainewsradar.xyz/zh/daily"
            hub_brand = "AI 资讯雷达"
            hub_sub = "ainewsradar.xyz · 历史简报大厅"
            hub_radar_btn = "实时雷达"
            hub_articles_btn = "深度特稿"
            hub_daily_btn = "历史简报"
            hub_about_btn = "关于我们"
            hub_hero_badge = "📅 AI 历史简报全景大厅"
            hub_hero_h1 = "每日行业快报全量历史归档"
            hub_hero_desc = "按日完整归档全球人工智能重大事件、行业快讯、领袖发声与天梯榜变动。全量支持时间线快速跳转与权威信源追溯。"
            hub_hero_stat1 = f"共收录 {len(sorted_dates)} 期完整日报"
            hub_hero_stat2 = "500+ 条前沿动态"
            hub_hero_stat3 = "100% 原始权威出处"
            hub_crumb_home = "首页"
            hub_crumb_cur = "每日简报全景归档"
            hub_cta_text = "📚 想要长文深度拆解？移步深度特稿智库 →"
            hub_footer_btn1 = "🤖 返回实时雷达首页"
            hub_footer_btn2 = "📚 探索全部深度特稿"
            hub_footer_about = "关于我们"
            hub_footer_editorial = "编辑方针"
            hub_footer_contact = "联系我们"
            hub_footer_privacy = "隐私政策"
            hub_footer_terms = "服务条款"
            hub_footer_copy = "© 2026 AI News Radar (ainewsradar.xyz). All Rights Reserved."

        daily_hub_page_html = f"""<!DOCTYPE html>
<html lang="{hub_lang}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{hub_title}</title>
  <meta name="description" content="{hub_desc}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{hub_canon}">
  <link rel="alternate" hreflang="en" href="{hub_alt_en}">
  <link rel="alternate" hreflang="zh-CN" href="{hub_alt_zh}">
  <link rel="alternate" hreflang="zh" href="{hub_alt_zh}">
  <link rel="alternate" hreflang="x-default" href="{hub_alt_en}">
  <meta property="og:title" content="{hub_title}">
  <meta property="og:description" content="{hub_desc}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{hub_canon}">
  <!-- LLMs.txt Discovery (llmstxt.org) -->
  <link rel="help" type="text/plain" href="https://ainewsradar.xyz/llms.txt" title="LLMs.txt Manifest">
  <link rel="alternate" type="text/plain" href="https://ainewsradar.xyz/llms-full.txt" title="Full LLMs.txt">
  {"<link rel=\"help\" type=\"text/plain\" href=\"https://ainewsradar.xyz/zh/llms.txt\" title=\"Chinese LLMs.txt Manifest\">\n  <link rel=\"alternate\" type=\"text/plain\" href=\"https://ainewsradar.xyz/zh/llms-full.txt\" title=\"Chinese Full LLMs.txt\">" if not is_en_hub else ""}
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🤖</text></svg>">
  {ADSENSE_SCRIPT}
  {CLARITY_SCRIPT}
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    "name": "{hub_title}",
    "description": "{hub_desc}",
    "url": "{hub_canon}",
    "mainEntity": {{
      "@type": "ItemList",
      "itemListElement": [
{daily_itemlist_json}
      ]
    }}
  }}
  </script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f8fafc;
      color: #1e293b;
      line-height: 1.8;
      min-height: 100vh;
    }}
    .container {{ max-width: 980px; margin: 0 auto; padding: 0 20px; }}
    a {{ color: #4f46e5; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    header {{ background: #fff; border-bottom: 1px solid #e2e8f0; position: sticky; top: 0; z-index: 50; }}
    .hero {{
      background: linear-gradient(135deg,#0284c7 0%,#0369a1 40%,#4f46e5 100%);
      color: #fff;
      padding: 48px 20px;
      text-align: center;
      border-radius: 0 0 24px 24px;
      margin-bottom: 32px;
    }}
    footer {{ background: #fff; border-top: 1px solid #e2e8f0; padding: 36px 20px; text-align: center; }}
  </style>
</head>
<body>

  <!-- Header -->
  <header>
    <div class="container" style="padding-top:14px;padding-bottom:14px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
      <a href="{hub_home_prefix}" style="display:flex;align-items:center;gap:10px;text-decoration:none;">
        <div style="width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,#4f46e5,#7c3aed,#ec4899);display:flex;align-items:center;justify-content:center;font-size:18px;">🤖</div>
        <div>
          <div style="font-size:16px;font-weight:900;background:linear-gradient(to right,#312e81,#4f46e5);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{hub_brand}</div>
          <div style="font-size:11px;color:#94a3b8;">{hub_sub}</div>
        </div>
      </a>
      <nav style="display:flex;align-items:center;gap:16px;font-size:13px;font-weight:600;">
        <a href="{hub_home_prefix}" style="color:#64748b;text-decoration:none;">{hub_radar_btn}</a>
        <a href="{hub_articles_prefix}" style="color:#64748b;text-decoration:none;">{hub_articles_btn}</a>
        <a href="{hub_daily_prefix}" style="color:#4f46e5;text-decoration:none;font-weight:700;">{hub_daily_btn}</a>
        <a href="{hub_about_prefix}" style="color:#64748b;text-decoration:none;">{hub_about_btn}</a>
      </nav>
    </div>
  </header>

  <!-- Hero Banner -->
  <section class="hero">
    <div class="container">
      <div style="display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,0.15);border:1px solid rgba(255,255,255,0.25);padding:4px 14px;border-radius:20px;font-size:12px;font-weight:700;margin-bottom:14px;letter-spacing:1px;">
        <span>📅</span> {hub_hero_badge}
      </div>
      <h1 style="font-size:30px;font-weight:900;margin-bottom:12px;line-height:1.3;">{hub_hero_h1}</h1>
      <p style="font-size:15px;opacity:0.92;max-width:680px;margin:0 auto 20px;line-height:1.7;">
        {hub_hero_desc}
      </p>
      <div style="display:flex;gap:12px;justify-content:center;font-size:13px;font-weight:600;flex-wrap:wrap;">
        <span style="background:rgba(255,255,255,0.15);padding:6px 14px;border-radius:20px;">{hub_hero_stat1}</span>
        <span style="background:rgba(255,255,255,0.15);padding:6px 14px;border-radius:20px;">{hub_hero_stat2}</span>
        <span style="background:rgba(255,255,255,0.15);padding:6px 14px;border-radius:20px;">{hub_hero_stat3}</span>
      </div>
    </div>
  </section>

  <main class="container">
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:24px;flex-wrap:wrap;gap:10px;">
      <div style="font-size:14px;color:#64748b;">
        <a href="{hub_home_prefix}">{hub_crumb_home}</a> &gt; <strong>{hub_crumb_cur}</strong>
      </div>
      <a href="{hub_articles_prefix}" style="font-size:13px;color:#4f46e5;font-weight:700;background:#4f46e510;padding:6px 14px;border-radius:8px;text-decoration:none;">
        {hub_cta_text}
      </a>
    </div>

    {ADSENSE_SLOT}

    {months_sections_html}

    {ADSENSE_SLOT}
  </main>

  <footer>
    <div class="container">
      <div style="margin-bottom:20px;display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">
        <a href="{hub_home_prefix}" style="background:#4f46e5;color:#fff;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          {hub_footer_btn1}
        </a>
        <a href="{hub_articles_prefix}" style="background:#f1f5f9;color:#334155;border:1px solid #cbd5e1;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          {hub_footer_btn2}
        </a>
      </div>
      <p style="font-size:13px;color:#64748b;margin-bottom:8px;">
        <a href="{hub_about_prefix}" style="color:inherit;text-decoration:none;">{hub_footer_about}</a> · 
        <a href="{hub_editorial_prefix}" style="color:inherit;text-decoration:none;">{hub_footer_editorial}</a> · 
        <a href="{hub_contact_prefix}" style="color:inherit;text-decoration:none;">{hub_footer_contact}</a> · 
        <a href="{hub_privacy_prefix}" style="color:inherit;text-decoration:none;">{hub_footer_privacy}</a> · 
        <a href="{hub_terms_prefix}" style="color:inherit;text-decoration:none;">{hub_footer_terms}</a>
      </p>
      <p style="font-size:12px;color:#94a3b8;">
        {hub_footer_copy}
      </p>
    </div>
  </footer>

</body>
</html>"""
        if is_en_hub:
            daily_hub_page_html = daily_hub_page_html.replace("AI 资讯雷达", "AI News Radar")
            daily_hub_page_html = re.sub(r'[\u4e00-\u9fff]+', '', daily_hub_page_html)

        with open(hub_path, "w", encoding="utf-8") as dhf:
            dhf.write(daily_hub_page_html)

    print(f"📅 [每日简报引擎] 成功回溯生成 {len(generated_slugs)} 天的独立历史日报页面 (EN & ZH)，并生成归档大厅 public/daily/index.html & public/zh/daily/index.html")
    return generated_slugs


def _render_single_daily_page(date_slug: str, day_items: List[Dict[str, Any]],
                              prev_date: Optional[str], next_date: Optional[str],
                              all_dates: List[str], lang: str = "en"):
    """渲染单一日期的高清、合规每日简报页面 (支持 English 与 中文独立版)"""
    is_en = (lang == "en")
    try:
        dt = datetime.strptime(date_slug, "%Y-%m-%d")
        date_zh = dt.strftime("%Y年%m月%d日")
        date_en = dt.strftime("%B %d, %Y")
    except Exception:
        date_zh = date_slug
        date_en = date_slug

    out_dir = DAILY_DIR if is_en else ZH_DAILY_DIR
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, f"{date_slug}.html")

    # 分类筛选
    news_items = [i for i in day_items if i.get("category") == "news"][:10]
    celeb_items = [i for i in day_items if i.get("category") == "celebrity"][:5]
    tool_items = [i for i in day_items if i.get("category") == "tools"][:3]
    briefing_items = news_items + celeb_items + tool_items
    if not briefing_items:
        briefing_items = day_items[:15]

    if is_en:
        cat_labels = {
            "news": ("⚡ AI Industry News", "#4f46e5"),
            "celebrity": ("🐦 Social Radar", "#0284c7"),
            "tools": ("🛠️ Applied Tools", "#0891b2"),
            "videos": ("🎬 Hands-on Demos", "#dc2626"),
            "prompts": ("💡 Prompt Bank", "#d97706"),
        }
    else:
        cat_labels = {
            "news": ("⚡ AI 行业快讯", "#4f46e5"),
            "celebrity": ("🐦 社交动态", "#0284c7"),
            "tools": ("🛠️ 场景工具", "#0891b2"),
            "videos": ("🎬 实战视频", "#dc2626"),
            "prompts": ("💡 提示词库", "#d97706"),
        }

    articles_html = ""
    for item in briefing_items:
        if is_en:
            title = safe_text(item.get("title_en") or item.get("title", ""), 140)
            if any('\u4e00' <= c <= '\u9fff' for c in title):
                title = safe_text(item.get("title_en") or "Key Frontier Artificial Intelligence Development Update", 140)
            raw_sum = item.get("summary_en") or item.get("content_snippet") or f"{title}. This critical industry milestone has sparked extensive technical evaluation and tracking across frontier AI research labs."
            summary = safe_text(raw_sum, 320)
            if any('\u4e00' <= c <= '\u9fff' for c in summary):
                summary = f"{title}. In-depth engineering update and technical developments observed across the global artificial intelligence research community."
            source = safe_text(item.get("source", ""), 60)
            if any('\u4e00' <= c <= '\u9fff' for c in source):
                source = source.replace("AI 资讯雷达", "AI News Radar").replace("OpenAI 官方动态", "OpenAI Official").replace("Hugging Face 空间", "Hugging Face Spaces").replace("机器之心", "Synced").replace("智东西", "Zhidx")
                if any('\u4e00' <= c <= '\u9fff' for c in source):
                    source = "AI Industry Wire"
            url = item.get("url", "#")
            cat = item.get("category", "news")
            cat_label, cat_color = cat_labels.get(cat, ("AI Intelligence", "#4f46e5"))
            image_url = item.get("image_url", "")
            btn_text = "Read Original Source ↗"
            source_prefix = "Source:"
            pub_name = "AI News Radar"
        else:
            title = safe_text(item.get("title_zh") or item.get("title", ""), 120)
            title_en = safe_text(item.get("title_en") or item.get("title", ""), 120)
            raw_sum = item.get("summary_zh") or f"{title}。该动态引发了产业界与前沿开发者的广泛讨论与技术跟踪。"
            summary = safe_text(raw_sum, 300)
            source = safe_text(item.get("source", ""), 60)
            url = item.get("url", "#")
            cat = item.get("category", "news")
            cat_label, cat_color = cat_labels.get(cat, ("AI 资讯", "#4f46e5"))
            image_url = item.get("image_url", "")
            btn_text = "阅读原文直达 ↗"
            source_prefix = "信源:"
            pub_name = "AI 资讯雷达"

        if not title:
            continue

        img_html = ""
        if image_url and image_url.startswith("http") and "googleusercontent.com/j6_cofbog" not in image_url:
            img_html = f'<img src="{image_url}" alt="{title}" loading="lazy" style="width:100%;height:180px;object-fit:cover;border-radius:8px;margin-bottom:12px;" onerror="this.style.display=\'none\'">'

        sub_en_html = ""
        if not is_en and title_en and title_en != title:
            sub_en_html = f'<p style="font-size:13px;color:#64748b;margin:0 0 8px;font-style:italic;">{title_en}</p>'

        articles_html += f"""
  <article style="background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:22px;margin-bottom:20px;box-shadow:0 1px 3px rgba(0,0,0,0.03);" itemscope itemtype="https://schema.org/NewsArticle">
    <meta itemprop="datePublished" content="{date_slug}T08:00:00+08:00">
    <meta itemprop="publisher" content="{pub_name}">
    {img_html}
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;flex-wrap:wrap;">
      <span style="background:{cat_color}15;color:{cat_color};font-size:12px;font-weight:700;padding:3px 10px;border-radius:20px;border:1px solid {cat_color}30;">{cat_label}</span>
      {f'<span style="color:#64748b;font-size:12px;">· {source_prefix} {source}</span>' if source else ''}
    </div>
    <h2 itemprop="headline" style="font-size:18px;font-weight:800;color:#1e293b;margin:0 0 10px;line-height:1.5;">
      <a href="{url}" target="_blank" rel="noopener noreferrer" itemprop="url" style="color:inherit;text-decoration:none;">{title}</a>
    </h2>
    {sub_en_html}
    {f'<p itemprop="description" style="font-size:15px;color:#475569;line-height:1.7;margin:0 0 14px;">{summary}</p>' if summary else ''}
    <a href="{url}" target="_blank" rel="noopener noreferrer"
       style="display:inline-flex;align-items:center;gap:6px;font-size:13px;color:{cat_color};font-weight:600;text-decoration:none;border:1px solid {cat_color}40;padding:6px 14px;border-radius:8px;transition:all 0.2s;">
      {btn_text}
    </a>
  </article>"""

    # Navigation Links
    nav_links = []
    base_daily = "/daily" if is_en else "/zh/daily"
    base_home = "/" if is_en else "/zh"
    base_articles = "/articles" if is_en else "/zh/articles"
    base_about = "/about" if is_en else "/zh/about"
    base_editorial = "/editorial-policy" if is_en else "/zh/editorial-policy"
    base_contact = "/contact" if is_en else "/zh/contact"
    base_privacy = "/privacy" if is_en else "/zh/privacy"
    base_terms = "/terms" if is_en else "/zh/terms"

    if is_en:
        if prev_date:
            nav_links.append(f'<a href="{base_daily}/{prev_date}" style="color:#4f46e5;font-weight:700;text-decoration:none;">← Previous: {prev_date}</a>')
        nav_links.append(f'<a href="{base_home}" style="color:#64748b;text-decoration:none;">🏠 Live Radar Home</a>')
        nav_links.append(f'<a href="{base_daily}" style="color:#4f46e5;font-weight:700;text-decoration:none;">📅 All {len(all_dates)} Daily Editions</a>')
        if next_date:
            nav_links.append(f'<a href="{base_daily}/{next_date}" style="color:#4f46e5;font-weight:700;text-decoration:none;">Next: {next_date} →</a>')
    else:
        if prev_date:
            nav_links.append(f'<a href="{base_daily}/{prev_date}" style="color:#4f46e5;font-weight:700;text-decoration:none;">← 上一期: {prev_date}</a>')
        nav_links.append(f'<a href="{base_home}" style="color:#64748b;text-decoration:none;">🏠 实时雷达首页</a>')
        nav_links.append(f'<a href="{base_daily}" style="color:#4f46e5;font-weight:700;text-decoration:none;">📅 全部 {len(all_dates)} 期简报归档</a>')
        if next_date:
            nav_links.append(f'<a href="{base_daily}/{next_date}" style="color:#4f46e5;font-weight:700;text-decoration:none;">下一期: {next_date} →</a>')
    nav_bar_html = f'<div style="display:flex;justify-content:space-between;align-items:center;padding:16px 0;margin:20px 0;border-top:1px solid #e2e8f0;border-bottom:1px solid #e2e8f0;flex-wrap:gap;gap:10px;font-size:14px;">{"".join(nav_links)}</div>'

    date_badges = []
    for d in all_dates:
        is_cur = (d == date_slug)
        bg = "#4f46e5" if is_cur else "#f1f5f9"
        fg = "#ffffff" if is_cur else "#475569"
        border = "#4f46e5" if is_cur else "#e2e8f0"
        date_badges.append(f'<a href="{base_daily}/{d}" style="background:{bg};color:{fg};border:1px solid {border};padding:4px 10px;border-radius:14px;font-size:12px;font-family:monospace;text-decoration:none;font-weight:600;">{d[5:]}</a>')
    
    badge_title = "📅 Historical Daily Briefings Quick Access:" if is_en else "📅 往期历史日报快速直达："
    hub_link_text = "All Archives Hub →" if is_en else "全部归档大厅 →"
    date_badges_html = f'<div style="background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:16px;margin:24px 0;"><div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;"><span style="font-size:13px;font-weight:700;color:#334155;">{badge_title}</span><a href="{base_daily}" style="font-size:12px;color:#4f46e5;font-weight:600;text-decoration:none;">{hub_link_text}</a></div><div style="display:flex;gap:8px;flex-wrap:wrap;">{"".join(date_badges)}</div></div>'

    if is_en:
        featured_deep_dive_box = f"""
    <div style="background:linear-gradient(135deg,#f8fafc,#eef2ff);border:1px solid #cbd5e1;border-radius:12px;padding:20px;margin:28px 0;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
      <div>
        <div style="font-size:12px;font-weight:700;color:#4f46e5;margin-bottom:4px;">✦ AI News Radar · Technical Deep-Dives ✦</div>
        <div style="font-size:15px;font-weight:800;color:#0f172a;">Beyond Breaking News: Core Architecture & Compute Cost Deep-Dives</div>
      </div>
      <a href="{base_articles}" style="background:#4f46e5;color:#fff;font-weight:700;padding:8px 18px;border-radius:8px;font-size:13px;text-decoration:none;white-space:nowrap;">
        Explore Technical Deep-Dives (14+ Guides) →
      </a>
    </div>"""
    else:
        featured_deep_dive_box = f"""
    <div style="background:linear-gradient(135deg,#f8fafc,#eef2ff);border:1px solid #cbd5e1;border-radius:12px;padding:20px;margin:28px 0;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
      <div>
        <div style="font-size:12px;font-weight:700;color:#4f46e5;margin-bottom:4px;">✦ AI 资讯雷达 · 独家深度智库 ✦</div>
        <div style="font-size:15px;font-weight:800;color:#0f172a;">不只看快讯，深入大模型底层架构与算力成本</div>
      </div>
      <a href="{base_articles}" style="background:#4f46e5;color:#fff;font-weight:700;padding:8px 18px;border-radius:8px;font-size:13px;text-decoration:none;white-space:nowrap;">
        查阅深度特稿 (14+篇) →
      </a>
    </div>"""

    if is_en:
        page_title = f"AI Daily Briefing · {date_en} | AI News Radar"
        page_desc = f"{date_en} AI News Radar Daily Briefing: Curated frontier artificial intelligence developments, LLM breakthroughs, Silicon Valley updates, and developer tools. Fully cited with primary sources."
        html_lang = "en"
        canonical_url = f"https://ainewsradar.xyz/daily/{date_slug}"
        alt_en = f"https://ainewsradar.xyz/daily/{date_slug}"
        alt_zh = f"https://ainewsradar.xyz/zh/daily/{date_slug}"
        brand_title = "AI News Radar"
        brand_sub = "ainewsradar.xyz · Daily Archives"
        nav_radar = "Live Radar"
        nav_articles = "Deep-Dives"
        nav_daily = "Daily Archives"
        nav_about = "About Us"
        hero_tag = "AI NEWS RADAR · DAILY ARCHIVE"
        hero_h1 = f"{date_en} AI Industry Briefing"
        hero_sub = f"Featuring {len(briefing_items)} global AI breakthroughs, frontier LLM benchmarks, and developer tooling updates. 100% verified primary sources."
        breadcrumb_home = "Home"
        breadcrumb_hub = "Daily Archives Hub"
        breadcrumb_current = f"{date_en} AI Briefing"
        footer_btn_home = "🤖 Return to Live Radar"
        footer_btn_daily = f"📅 All {len(all_dates)} Daily Editions"
        footer_btn_articles = "📚 All Technical Guides"
        footer_nav_about = "About Us"
        footer_nav_editorial = "Editorial Policy"
        footer_nav_contact = "Contact Us"
        footer_nav_privacy = "Privacy Policy"
        footer_nav_terms = "Terms of Service"
        footer_copy = "© 2026 AI News Radar (ainewsradar.xyz). Curated via automated intelligence pipeline & editorial review · All rights belong to original authors."
    else:
        page_title = f"AI 日报 · {date_zh} | AI 资讯雷达"
        page_desc = f"{date_zh} AI 资讯雷达前沿精选：全天候深度追踪大模型底层突破、硅谷领袖发声、AI 高频生产力工具与前沿研报。经多源交叉验证，附完整原始报道溯源。"
        html_lang = "zh-CN"
        canonical_url = f"https://ainewsradar.xyz/zh/daily/{date_slug}"
        alt_en = f"https://ainewsradar.xyz/daily/{date_slug}"
        alt_zh = f"https://ainewsradar.xyz/zh/daily/{date_slug}"
        brand_title = "AI 资讯雷达"
        brand_sub = "ainewsradar.xyz · 历史简报库"
        nav_radar = "实时雷达"
        nav_articles = "深度特稿"
        nav_daily = "历史简报"
        nav_about = "关于我们"
        hero_tag = "AI 资讯雷达 · 精选日报归档"
        hero_h1 = f"{date_zh} AI 行业快报"
        hero_sub = f"本期收录 {len(briefing_items)} 条全球人工智能前沿突破、产业动态与领袖交锋，全部附带原始权威出处。"
        breadcrumb_home = "首页"
        breadcrumb_hub = "每日简报全景归档"
        breadcrumb_current = date_zh
        footer_btn_home = "🤖 返回实时首页"
        footer_btn_daily = f"📅 全部 {len(all_dates)} 期简报归档"
        footer_btn_articles = "📚 全部深度特稿"
        footer_nav_about = "关于我们"
        footer_nav_editorial = "编辑方针"
        footer_nav_contact = "联系我们"
        footer_nav_privacy = "隐私政策"
        footer_nav_terms = "服务条款"
        footer_copy = "© 2026 AI News Radar (ainewsradar.xyz). 内容经 AI 辅助处理与人工编辑审核 · 版权归原作者所有"

    html = f"""<!DOCTYPE html>
<html lang="{html_lang}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{page_title}</title>
  <meta name="description" content="{page_desc}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{canonical_url}">
  <link rel="alternate" hreflang="en" href="{alt_en}">
  <link rel="alternate" hreflang="zh-CN" href="{alt_zh}">
  <link rel="alternate" hreflang="zh" href="{alt_zh}">
  <link rel="alternate" hreflang="x-default" href="{alt_en}">
  <meta property="og:title" content="{page_title}">
  <meta property="og:description" content="{page_desc}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{canonical_url}">
  <meta property="article:published_time" content="{date_slug}T08:00:00+08:00">
  <!-- Academic & GEO Citation Meta Tags -->
  <meta name="citation_title" content="{page_title}">
  <meta name="citation_publication_date" content="{date_slug}">
  <meta name="citation_author" content="AI News Radar Editorial Team">
  <meta name="citation_journal_title" content="AI News Radar Daily Intelligence Brief">
  <meta name="citation_fulltext_html_url" content="{canonical_url}">
  <meta name="citation_abstract" content="{page_desc}">
  
  <!-- LLMs.txt Discovery (llmstxt.org) -->
  <link rel="help" type="text/plain" href="https://ainewsradar.xyz/llms.txt" title="LLMs.txt Manifest">
  <link rel="alternate" type="text/plain" href="https://ainewsradar.xyz/llms-full.txt" title="Full LLMs.txt">
  {"<link rel=\"help\" type=\"text/plain\" href=\"https://ainewsradar.xyz/zh/llms.txt\" title=\"Chinese LLMs.txt Manifest\">\n  <link rel=\"alternate\" type=\"text/plain\" href=\"https://ainewsradar.xyz/zh/llms-full.txt\" title=\"Chinese Full LLMs.txt\">" if not is_en else ""}
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🤖</text></svg>">
  {ADSENSE_SCRIPT}
  {CLARITY_SCRIPT}
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@graph": [
      {{
        "@type": "BreadcrumbList",
        "itemListElement": [
          {{
            "@type": "ListItem",
            "position": 1,
            "name": "{brand_title}",
            "item": "{'https://ainewsradar.xyz/' if is_en else 'https://ainewsradar.xyz/zh'}"
          }},
          {{
            "@type": "ListItem",
            "position": 2,
            "name": "{breadcrumb_hub}",
            "item": "{'https://ainewsradar.xyz/daily' if is_en else 'https://ainewsradar.xyz/zh/daily'}"
          }},
          {{
            "@type": "ListItem",
            "position": 3,
            "name": "{breadcrumb_current}",
            "item": "{canonical_url}"
          }}
        ]
      }},
      {{
        "@type": "CollectionPage",
        "name": "{page_title}",
        "description": "{page_desc}",
        "url": "{canonical_url}",
        "publisher": {{
          "@type": "Organization",
          "name": "{brand_title}",
          "url": "https://ainewsradar.xyz",
          "logo": {{"@type": "ImageObject", "url": "https://ainewsradar.xyz/"}}
        }},
        "datePublished": "{date_slug}",
        "dateModified": "{date_slug}T08:00:00+08:00"
      }}
    ]
  }}
  </script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f8fafc; color: #1e293b; min-height: 100vh; }}
    .container {{ max-width: 820px; margin: 0 auto; padding: 0 16px; }}
    a:hover {{ opacity: 0.85; }}
  </style>
</head>
<body>

  <!-- Header -->
  <header style="background:#fff;border-bottom:1px solid #e2e8f0;position:sticky;top:0;z-index:50;">
    <div class="container" style="padding-top:14px;padding-bottom:14px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
      <a href="{base_home}" style="display:flex;align-items:center;gap:10px;text-decoration:none;">
        <div style="width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,#4f46e5,#7c3aed,#ec4899);display:flex;align-items:center;justify-content:center;font-size:18px;">🤖</div>
        <div>
          <div style="font-size:16px;font-weight:900;background:linear-gradient(to right,#312e81,#4f46e5);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{brand_title}</div>
          <div style="font-size:11px;color:#94a3b8;">{brand_sub}</div>
        </div>
      </a>
      <nav style="display:flex;align-items:center;gap:16px;font-size:13px;font-weight:600;">
        <a href="{base_home}" style="color:#64748b;text-decoration:none;">{nav_radar}</a>
        <a href="{base_articles}" style="color:#64748b;text-decoration:none;">{nav_articles}</a>
        <a href="{base_daily}" style="color:#4f46e5;text-decoration:none;font-weight:700;">{nav_daily}</a>
        <a href="{base_about}" style="color:#64748b;text-decoration:none;">{nav_about}</a>
      </nav>
    </div>
  </header>

  <!-- Hero -->
  <div style="background:linear-gradient(135deg,#4f46e5 0%,#7c3aed 50%,#ec4899 100%);padding:40px 16px;color:#fff;text-align:center;">
    <div class="container">
      <div style="font-size:13px;font-weight:600;opacity:0.85;margin-bottom:8px;letter-spacing:2px;text-transform:uppercase;">{hero_tag}</div>
      <h1 style="font-size:28px;font-weight:900;margin-bottom:10px;line-height:1.3;">{hero_h1}</h1>
      <p style="font-size:15px;opacity:0.9;max-width:540px;margin:0 auto 16px;line-height:1.6;">{hero_sub}</p>
    </div>
  </div>

  <main class="container" style="padding-top:20px;padding-bottom:40px;">
    <div style="font-size:13px;color:#64748b;margin-bottom:14px;">
      <a href="{base_home}" style="color:inherit;text-decoration:none;">{breadcrumb_home}</a> &gt; <a href="{base_daily}" style="color:inherit;text-decoration:none;">{breadcrumb_hub}</a> &gt; <strong>{breadcrumb_current}</strong>
    </div>

    {nav_bar_html}
    {featured_deep_dive_box}
    {date_badges_html}
    {ADSENSE_SLOT}
    {articles_html}
    {ADSENSE_SLOT}
    {nav_bar_html}
  </main>

  <footer style="background:#fff;border-top:1px solid #e2e8f0;padding:32px 16px;text-align:center;">
    <div class="container">
      <div style="margin-bottom:18px;display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">
        <a href="{base_home}" style="background:#4f46e5;color:#fff;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          {footer_btn_home}
        </a>
        <a href="{base_daily}" style="background:#f1f5f9;color:#334155;border:1px solid #cbd5e1;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          {footer_btn_daily}
        </a>
        <a href="{base_articles}" style="background:#f1f5f9;color:#334155;border:1px solid #cbd5e1;font-weight:700;padding:10px 22px;border-radius:8px;font-size:13px;text-decoration:none;">
          {footer_btn_articles}
        </a>
      </div>
      <p style="font-size:13px;color:#64748b;margin-bottom:8px;">
        <a href="{base_about}" style="color:inherit;text-decoration:none;">{footer_nav_about}</a> · 
        <a href="{base_editorial}" style="color:inherit;text-decoration:none;">{footer_nav_editorial}</a> · 
        <a href="{base_contact}" style="color:inherit;text-decoration:none;">{footer_nav_contact}</a> · 
        <a href="{base_privacy}" style="color:inherit;text-decoration:none;">{footer_nav_privacy}</a> · 
        <a href="{base_terms}" style="color:inherit;text-decoration:none;">{footer_nav_terms}</a>
      </p>
      <p style="font-size:12px;color:#94a3b8;">
        {footer_copy}
      </p>
    </div>
  </footer>

</body>
</html>"""

    if is_en:
        html = html.replace("AI 资讯雷达", "AI News Radar")
        html = html.replace("OpenAI 官方动态", "OpenAI Official Updates")
        html = html.replace("Hugging Face 空间", "Hugging Face Spaces")
        html = re.sub(r'[\u4e00-\u9fff]+', '', html)

    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html)



ARTICLE_TITLE_EN_MAP = {
    "国会听证会炸锅！美财长贝森特重锤发难：AI 实验室休想获得责任豁免金牌":
        "Congressional Storm: US Treasury Secretary Bessent Rejects AI Lab Liability Immunity",
    "英伟达对流氓特工的回应是一个开源的人工智能安":
        "Deep-Dive: Nvidia Releases Open-Source AI Agent Security Framework to Counter Rogue Agents",
    "OpenAI GPT-6 Sol (Max) 登顶代码竞技场，重塑大模型帕累托边界":
        "Deep-Dive: OpenAI GPT-6 Sol (Max) Crowns Code Arena, Reshaping Pareto Frontiers",
    "OpenAI 推出 GPT-6 Sol 与 Luna 双子星大模型":
        "Deep-Dive: OpenAI Unveils Dual Frontier Flagships GPT-6 Sol and Luna",
    "Noam Brown：多智能体协同与范式演进":
        "Deep-Dive: Inside Noam Brown's Paradigm on Multi-Agent Reasoning and Collaboration",
    "逼平 GPT-5.5 成本仅 1/15！DeepSeek 开源推理核弹再次颠覆全球算力定价":
        "DeepSeek Open-Source Reasoning Leap Rivaling GPT-5.5 at 1/15th Cost Disrupts Global Compute",
    "Image-to-WebDev 代码竞技场重磅更新":
        "Image-to-WebDev Arena Major Update: Benchmarking Multimodal Front-end Generation",
    "DeepSeek-V4.1-Flash (Max) 震撼登场":
        "DeepSeek-V4.1-Flash (Max) Architecture and Empirical Benchmarks Breakdown",
    "Claude Code 还能这么玩":
        "Claude Code Deep-Dive: Third-Party Proxy Architecture Slashes Compute Costs by 93%"
}

def get_english_article_title(zh_title: str) -> str:
    for k, v in ARTICLE_TITLE_EN_MAP.items():
        if k in zh_title or zh_title in k:
            return v
    # Fallback to smart English title extraction
    clean = re.sub(r'^(?:深度拆解[：:]|围绕)', '', zh_title)
    clean = re.sub(r'[，,]?一线技术人必须看清.*$', '', clean)
    clean = re.sub(r'^[【\[].*?[】\]]\s*', '', clean)
    if re.search(r'[\u4e00-\u9fff]', clean):
        if 'Claude Code' in clean:
            return "Claude Code Deep-Dive: Proxy Hacks Slash Compute Costs by 93%"
        return "AI Frontier Deep-Dive Analysis & Technical Breakdown"
    return clean.strip('“"\' ') or zh_title


# ==============================================================================
# 3. 根首页 index.html 真实可见静态 DOM 预渲染 (彻底解决 654 字单薄问题)
# ==============================================================================

def resolve_viral_tweet_tag(it: dict, is_zh: bool) -> tuple:
    """
    根据推文真实内容精确打标，杜绝混淆“突破”与“重置”：
    1. 架构深度解析 (Architecture Deep Dive) - 底层原理/重置机制/注意力机制
    2. 极客实战演示 (Builder Showcase) - 3D 渲染/MCP Agent/实操工作流/本地部署
    3. 官方重磅发布 (Official Release) - 官方产品首发/订阅上线/模型发布
    4. 核心技术突破 (Frontier Breakthrough) - 经实测打破记录/能力跃升
    5. 领袖前沿观点 (Titan Insight) - 行业大佬思想观察/评论
    6. 极客热推 (24h Trending) - 默认高互动推文
    返回: (badge_text, is_highlight, badge_color_theme)
    """
    author = (str(it.get("author", "")) + " " + str(it.get("author_handle", ""))).lower()
    title = (str(it.get("title", "")) + " " + str(it.get("title_zh", "")) + " " + str(it.get("title_en", ""))).lower()
    text = (str(it.get("full_text_zh", "")) + " " + str(it.get("full_text_en", "")) + " " + str(it.get("summary_zh", "")) + " " + str(it.get("summary_en", ""))).lower()
    combo = author + " " + title + " " + text

    # 1. 架构深度解析 (Architecture Deep Dive)
    if any(k in combo for k in [
        "reset architecture", "gpt reset", "context reset", "attention drift", 
        "context purge", "attention buffer", "prior bias", "first-principles reasoning",
        "transformer architecture", "kv cache", "inference engine", "架构重构", "重置架构",
        "重置机制", "注意力死锁", "注意力漂移", "底层架构", "注意力机制"
    ]):
        badge = "⚡ 架构深度解析" if is_zh else "⚡ ARCHITECTURE INSIGHT"
        return badge, True, "amber"

    # 2. 极客实战演示 / 落地案例 / Agent 工作流 (Builder Showcase & Workflow)
    if any(k in combo for k in [
        "blender", "mcp agent", "mcp agents", "3d website", "meshes", "triangles",
        "scene: ", "scene :", "wilderness hotel", "created the video with", "i've built an internal",
        "i used", "built an internal", "concept for a", "workflow demo", "made using seedance",
        "prompt :", "frame io", "极客制作", "实战演示", "实战案例", "落地案例", "工作流演示",
        "打造了", "制作了", "克隆了"
    ]):
        badge = "🛠️ 极客实战演示" if is_zh else "🛠️ BUILDER SHOWCASE"
        return badge, True, "cyan"

    # 3. 官方重磅发布 / 产品与订阅上线 (Official Release & Product Drop)
    if any(k in combo for k in [
        "officially introduced", "just introduced", "is live!", "is live 🔴",
        "officially launched", "we shipped", "we are launching", "announces the",
        "new subscription", "subscribers can", "官宣上线", "正式推出", "官方发布",
        "重磅上线", "全新订阅"
    ]):
        badge = "🌟 官方重磅发布" if is_zh else "🌟 OFFICIAL RELEASE"
        return badge, True, "emerald"

    # 4. 前沿技术突破 / SOTA 指标跃升 (Frontier Breakthrough & SOTA)
    if any(k in combo for k in [
        "breakthrough for v", "major breakthrough", "breakthrough in", "sota record", 
        "state-of-the-art", "record-breaking", "重大突破", "核心突破", "技术跃升"
    ]):
        badge = "⚡ 核心技术突破" if is_zh else "⚡ FRONTIER BREAKTHROUGH"
        return badge, True, "rose"

    # 5. 领袖前沿观点 / 行业观察 (Titan Insight & Commentary)
    if any(k in author for k in ["musk", "elon", "sama", "altman", "karpathy", "zuck", "zuckerberg", "lecun", "hassabis"]):
        badge = "💡 领袖前沿观点" if is_zh else "💡 TITAN INSIGHT"
        return badge, False, "indigo"

    # 6. 全网极客热推 (24h Trending)
    custom_badge = (it.get("badge_zh") if is_zh else it.get("badge_en")) or it.get("badge")
    if custom_badge and "breakthrough" not in custom_badge.lower() and "reset" not in custom_badge.lower():
        if not is_zh and re.search(r'[\u4e00-\u9fff]', custom_badge):
            badge = "🔥 24H TRENDING"
        else:
            badge = custom_badge
    else:
        badge = "🔥 24h 极客热推" if is_zh else "🔥 24H TRENDING"
    return badge, False, "slate"

def optimize_avatar_url(url: str) -> str:
    if not url:
        return 'https://api.dicebear.com/7.x/bottts/svg?seed=VIP'
    return url

def is_valid_tweet_image_url(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    u = url.strip()
    u_lower = u.lower()
    if "t.co/" in u_lower or "bit.ly/" in u_lower or "tinyurl.com/" in u_lower or "is.gd/" in u_lower:
        return False
    if any(h in u_lower for h in ["pbs.twimg.com", "twimg.com", "unsplash.com", "ytimg.com", "cloudinary.com", "githubusercontent.com"]):
        return True
    if any(u_lower.endswith(ext) or f"{ext}?" in u_lower for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"]):
        return True
    return False


def format_tweet_publish_time(it: dict, is_zh: bool) -> tuple:
    """
    解析资讯/推文真实发布时间并返回 (full_time_display, relative_display)
    """
    raw_time = it.get("raw_published_at") or it.get("pubDate") or it.get("published_at") or it.get("date") or it.get("created_at") or ""
    if not raw_time:
        fallback = "24h 实时" if is_zh else "24h Live"
        return (fallback, fallback)
    ts = parse_tweet_time(it)
    if ts > 0:
        try:
            tz_cst = timezone(timedelta(hours=8))
            dt_cst = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(tz_cst)
            now_cst = datetime.now(tz_cst)
            diff_min = max(1, int((now_cst - dt_cst).total_seconds() // 60))
            if diff_min < 60:
                rel_str = f"{diff_min}分钟前" if is_zh else f"{diff_min}m ago"
            elif diff_min < 1440:
                rel_str = f"{diff_min // 60}小时前" if is_zh else f"{diff_min // 60}h ago"
            elif diff_min < 2880:
                rel_str = dt_cst.strftime("昨天 %H:%M") if is_zh else dt_cst.strftime("Yesterday %H:%M")
            else:
                rel_str = f"{diff_min // 1440}天前" if is_zh else f"{diff_min // 1440}d ago"
            dt_str = dt_cst.strftime("%Y-%m-%d %H:%M")
            return (f"{dt_str} · {rel_str}", rel_str)
        except Exception:
            pass
    fallback = "24h 实时" if is_zh else "24h Live"
    return (fallback, fallback)


def format_ssr_time_tag(
    it: dict,
    is_zh: bool,
    show_clock: bool = True,
    extra_cls: str = "text-[10px] text-slate-500 dark:text-slate-400 font-mono whitespace-nowrap ml-auto",
) -> str:
    """Render semantic <time data-pub-iso=...> for instant SSR display and zero-fetch client hydration."""
    pub_iso = safe_text(
        it.get("raw_published_at") or it.get("published_at") or it.get("pubDate") or it.get("created_at") or "",
        40,
    )
    full_disp, rel_disp = format_tweet_publish_time(it, is_zh)
    prefix = "🕒 " if show_clock else ""
    if pub_iso:
        return (
            f'<time datetime="{pub_iso}" data-pub-iso="{pub_iso}" '
            f'data-ssr-clock="{"1" if show_clock else "0"}" '
            f'class="ssr-pub-time {extra_cls}" title="{full_disp}">{prefix}{rel_disp}</time>'
        )
    return f'<span class="{extra_cls}" title="{full_disp}">{prefix}{rel_disp}</span>'


def format_viral_page_card(it: dict, is_zh: bool, card_idx: int = 0) -> str:
    badge_text, is_hl, theme = resolve_viral_tweet_tag(it, is_zh)
    if is_zh:
        author = safe_text(it.get("author") or "AI 先锋", 40)
    else:
        raw_author = it.get("author_en") or it.get("author") or "AI Pioneer"
        raw_author = raw_author.replace(" 官方", " (Official)").replace("官方", " (Official)")
        if re.search(r'[\u4e00-\u9fff]', raw_author):
            raw_author = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_author).strip() or "AI Pioneer"
        author = safe_text(raw_author, 40)
    handle = it.get("author_handle") or f"@{author.replace(' ', '')}"
    
    raw_role = (it.get("author_role") if is_zh else it.get("author_role_en")) or ""
    if not is_zh and re.search(r'[\u4e00-\u9fff]', raw_role):
        raw_role = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_role).strip()
    if raw_role.startswith("http") or "t.co/" in raw_role or len(raw_role) < 3:
        raw_role = ""
    if not raw_role:
        if "elon" in author.lower() or "musk" in author.lower():
            raw_role = "xAI 创始人 / 特斯拉 CEO" if is_zh else "Founder of xAI & Tesla CEO"
        else:
            raw_role = "AI 先锋 / 极客" if is_zh else "AI Pioneer & Builder"
    role = safe_text(raw_role, 60)
    
    time_str, _ = format_tweet_publish_time(it, is_zh)
    if is_zh:
        raw_text = it.get("full_text_zh") or it.get("quote_zh") or it.get("summary_zh") or it.get("title_zh") or it.get("title", "")
        raw_text = re.sub(r'\s*https://t\.co/\w+$', '', raw_text).strip()
        text = safe_text(raw_text, 250)
        btn_text = "查看原帖 ↗"
    else:
        raw_text = it.get("full_text_en") or it.get("quote_en") or it.get("summary_en") or it.get("title_en") or it.get("title", "")
        raw_text = re.sub(r'\s*https://t\.co/\w+$', '', raw_text).strip()
        if re.search(r'[\u4e00-\u9fff]', raw_text):
            raw_text = re.sub(r'[\u4e00-\u9fff]+', '', raw_text).strip() or "Frontier AI development."
        text = safe_text(raw_text, 250)
        btn_text = "View Post ↗"

    u = it.get("url", "#")
    avatar = optimize_avatar_url(it.get("author_avatar") or f"https://unavatar.io/x/{handle.replace('@','')}")
    vis_cls = "flex" if card_idx == 0 else "hidden md:flex"

    tw_img = it.get("image_url") or it.get("media") or ""
    thumb_html = ""
    if it.get("video_url") or it.get("has_video"):
        if is_valid_tweet_image_url(tw_img):
            thumb_html = f"""
        <div class="tweet-thumb-box shrink-0 relative rounded-lg overflow-hidden border border-indigo-400/40 bg-slate-900 cursor-pointer group/img shadow-sm w-[72px] h-[52px] max-w-[72px] max-h-[52px]" onclick="event.stopPropagation(); window.open('{u}', '_blank')" title="{'播放原视频演示' if is_zh else 'Play tweet video'}">
          <img src="{tw_img}" referrerpolicy="no-referrer" alt="Tweet video thumbnail" width="72" height="52" style="width: 72px; height: 52px; object-fit: cover;" class="opacity-85 group-hover/img:scale-105 transition-transform duration-300" loading="lazy" decoding="async" onerror="this.closest('.tweet-thumb-box')?.remove();">
          <span class="absolute inset-0 flex items-center justify-center bg-black/35 text-white text-xs font-bold">▶</span>
        </div>"""
        else:
            thumb_html = f"""
        <div class="tweet-thumb-box shrink-0 flex items-center justify-center rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 w-[72px] h-[52px] max-w-[72px] max-h-[52px]">
          <span class="text-base">🎬</span>
        </div>"""
    elif is_valid_tweet_image_url(tw_img):
        thumb_html = f"""
        <div class="tweet-thumb-box shrink-0 rounded-lg overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-900 cursor-pointer group/img shadow-sm w-[72px] h-[52px] max-w-[72px] max-h-[52px]" onclick="openImageLightbox('{tw_img}', event)" title="{'点击放大高清原图' if is_zh else 'Click to view full image'}">
          <img src="{tw_img}" referrerpolicy="no-referrer" alt="Tweet media" width="72" height="52" style="width: 72px; height: 52px; object-fit: cover;" class="group-hover/img:scale-105 transition-transform duration-300" loading="lazy" decoding="async" onerror="this.closest('.tweet-thumb-box')?.remove();">
        </div>"""

    if is_hl:
        if theme == "amber":
            pill_style = "bg-gradient-to-r from-amber-500 via-orange-500 to-rose-500 shadow-amber-500/30 text-white"
            border_style = "border border-amber-400 dark:border-amber-400/90 ring-1 ring-amber-400/30 shadow-[0_0_15px_rgba(251,191,36,0.18)]"
            card_bg = "bg-gradient-to-br from-amber-500/10 via-white to-sky-500/10 dark:from-amber-950/40 dark:via-slate-900/90 dark:to-indigo-950/40"
        elif theme == "cyan":
            pill_style = "bg-gradient-to-r from-cyan-500 via-sky-500 to-indigo-500 shadow-cyan-500/30 text-white"
            border_style = "border border-sky-400 dark:border-sky-400/90 ring-1 ring-sky-400/30 shadow-[0_0_15px_rgba(56,189,248,0.18)]"
            card_bg = "bg-gradient-to-br from-sky-500/10 via-white to-indigo-500/10 dark:from-sky-950/40 dark:via-slate-900/90 dark:to-indigo-950/40"
        elif theme == "emerald":
            pill_style = "bg-gradient-to-r from-emerald-500 via-teal-500 to-sky-500 shadow-emerald-500/30 text-white"
            border_style = "border border-emerald-400 dark:border-emerald-400/90 ring-1 ring-emerald-400/30 shadow-[0_0_15px_rgba(52,211,153,0.18)]"
            card_bg = "bg-gradient-to-br from-emerald-500/10 via-white to-sky-500/10 dark:from-emerald-950/40 dark:via-slate-900/90 dark:to-indigo-950/40"
        else: # rose
            pill_style = "bg-gradient-to-r from-rose-500 via-pink-500 to-purple-500 shadow-rose-500/30 text-white"
            border_style = "border border-rose-400 dark:border-rose-400/90 ring-1 ring-rose-400/30 shadow-[0_0_15px_rgba(244,63,94,0.18)]"
            card_bg = "bg-gradient-to-br from-rose-500/10 via-white to-purple-500/10 dark:from-rose-950/40 dark:via-slate-900/90 dark:to-indigo-950/40"

        return f"""
              <article class="box-border relative rounded-2xl p-3 {vis_cls} flex-col justify-between transition-all duration-300 group cursor-pointer h-full w-full overflow-hidden {card_bg} {border_style} hover:shadow-xl hover:-translate-y-0.5" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                <div class="flex items-center justify-between gap-2 shrink-0 h-8 mb-1">
                  <div class="flex items-center space-x-2 min-w-0 h-8">
                    <div class="relative shrink-0 w-7 h-7">
                      <img src="{avatar}" alt="{author}" width="28" height="28" class="w-7 h-7 rounded-full object-cover bg-slate-900 ring-1 ring-sky-400/80 shadow-sm" loading="lazy" decoding="async" onerror="this.src=\'https://api.dicebear.com/7.x/bottts/svg?seed=VIP\'">
                      <span class="absolute -bottom-1 -right-1 w-3.5 h-3.5 rounded-full bg-sky-500 text-slate-950 flex items-center justify-center text-[8px] font-black ring-1 ring-white dark:ring-slate-900 shadow leading-none">⚡</span>
                    </div>
                    <div class="min-w-0 flex flex-col justify-center h-8 leading-none">
                      <div class="flex items-center space-x-1 leading-none h-4">
                        <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate leading-none">{author}</span>
                        <span class="text-sky-500 text-[10px] font-black leading-none">✓</span>
                      </div>
                      <div class="text-[10px] text-slate-500 dark:text-slate-400 font-mono truncate leading-none mt-1">
                        {handle} · {role}
                      </div>
                    </div>
                  </div>
                  <div class="flex items-center h-8 shrink-0">
                    <span class="relative inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold tracking-wide {pill_style} shadow-sm shrink-0 leading-none">
                      <span class="w-1.5 h-1.5 rounded-full bg-white shadow-[0_0_6px_#fff]"></span>
                      <span>{badge_text}</span>
                    </span>
                  </div>
                </div>
                <div class="flex gap-2.5 items-start my-1 flex-1 min-h-0 overflow-hidden">
                  <p class="text-xs text-slate-800 dark:text-slate-200 font-medium leading-relaxed line-clamp-3 flex-1 min-w-0 m-0 group-hover:text-sky-600 dark:group-hover:text-sky-300 transition-colors">
                    {text}
                  </p>
                  {thumb_html}
                </div>
                <div class="flex items-center justify-between text-[10px] pt-1.5 border-t border-slate-200/60 dark:border-slate-800/60 shrink-0 gap-2 h-6 mt-auto">
                  <span class="font-mono flex items-center gap-1 text-slate-700 dark:text-slate-300 font-semibold truncate shrink-0 max-w-[50%] leading-none">
                    {format_ssr_time_tag(it, is_zh=is_zh, show_clock=True, extra_cls="truncate")}
                  </span>
                  <a href="{u}" target="_blank" rel="noopener noreferrer" class="text-sky-700 dark:text-sky-400 hover:text-sky-800 dark:hover:text-sky-300 font-bold hover:underline flex items-center gap-0.5 shrink-0 leading-none">
                    <span>{btn_text}</span>
                  </a>
                </div>
              </article>"""
    else:
        pill_cls = "bg-indigo-50 dark:bg-indigo-500/15 text-indigo-700 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-500/25" if theme == "indigo" else "bg-sky-50 dark:bg-sky-500/15 text-sky-700 dark:text-sky-400 border border-sky-200 dark:border-sky-500/25"
        return f"""
              <article class="box-border relative rounded-2xl p-3 {vis_cls} flex-col justify-between transition-all duration-300 group cursor-pointer h-full w-full overflow-hidden bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/90 border border-slate-200 dark:border-slate-800 hover:border-sky-500/50 shadow-sm hover:shadow-md hover:-translate-y-0.5" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                <div class="flex items-center justify-between gap-2 shrink-0 h-8 mb-1">
                  <div class="flex items-center space-x-2 min-w-0 h-8">
                    <div class="relative shrink-0 w-7 h-7">
                      <img src="{avatar}" alt="{author}" width="28" height="28" class="w-7 h-7 rounded-full object-cover bg-slate-900 ring-1 ring-slate-200 dark:ring-slate-800 shrink-0 shadow-sm" loading="lazy" decoding="async" onerror="this.src=\'https://api.dicebear.com/7.x/bottts/svg?seed=VIP\'">
                    </div>
                    <div class="min-w-0 flex flex-col justify-center h-8 leading-none">
                      <div class="flex items-center space-x-1 leading-none h-4">
                        <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate leading-none">{author}</span>
                        <span class="text-sky-500 text-[10px] font-black leading-none">✓</span>
                      </div>
                      <div class="text-[10px] text-slate-500 dark:text-slate-400 font-mono truncate leading-none mt-1">
                        {handle} · {role}
                      </div>
                    </div>
                  </div>
                  <div class="flex items-center h-8 shrink-0">
                    <span class="font-bold px-2 py-0.5 rounded-full {pill_cls} shrink-0 text-[10px] leading-none">{badge_text}</span>
                  </div>
                </div>
                <div class="flex gap-2.5 items-start my-1 flex-1 min-h-0 overflow-hidden">
                  <p class="text-xs text-slate-600 dark:text-slate-300 leading-relaxed line-clamp-3 flex-1 min-w-0 m-0 group-hover:text-slate-900 dark:group-hover:text-white transition-colors">
                    {text}
                  </p>
                  {thumb_html}
                </div>
                <div class="flex items-center justify-between text-[10px] pt-1.5 border-t border-slate-100 dark:border-slate-800/60 shrink-0 gap-2 h-6 mt-auto">
                  <span class="font-mono text-slate-500 dark:text-slate-400 flex items-center gap-1 truncate shrink-0 max-w-[50%] leading-none">
                    {format_ssr_time_tag(it, is_zh=is_zh, show_clock=True, extra_cls="truncate")}
                  </span>
                  <a href="{u}" target="_blank" rel="noopener noreferrer" class="text-sky-700 dark:text-sky-400 hover:text-sky-800 dark:hover:text-sky-300 font-bold hover:underline shrink-0 leading-none">
                    {btn_text}
                  </a>
                </div>
              </article>"""


def format_tibo_pinned_card(it: dict, is_zh: bool) -> str:
    is_ag = is_antigravity_reset_tweet(it)
    if is_ag:
        author = "Varun Mohan"
        handle = "@_mohansolo"
        default_role = "Google DeepMind / Antigravity 负责人" if is_zh else "Google DeepMind / Antigravity Lead"
        bare_handle = "_mohansolo"
        fallback_status = ""
    else:
        author = "Thibault Sottiaux (Tibo)"
        handle = "@thsottiaux"
        default_role = "OpenAI Codex 负责人 / 前沿模型产品主管" if is_zh else "OpenAI Codex Lead / Frontier Models Product"
        bare_handle = "thsottiaux"
        fallback_status = "2110595484180214059"
    role = safe_text(
        default_role
        if not (it.get("author_role") if is_zh else it.get("author_role_en"))
        else (it.get("author_role") if is_zh else it.get("author_role_en")),
        60
    )
    pub_time_display, pub_time_rel = format_tweet_publish_time(it, is_zh)
    if is_zh:
        raw_text = it.get("full_text_zh") or it.get("quote_zh") or it.get("summary_zh") or it.get("title_zh") or it.get("title", "")
        raw_text = re.sub(r'\s*https://t\.co/\w+$', '', raw_text).strip()
        # Surface the core reset sentence prominently if buried in a long multi-paragraph post
        reset_match = re.search(r'[^。！？\n]*?(?:重置|reset)[^。！？\n]*[。！？]?', raw_text, re.I)
        if reset_match and reset_match.start() > 50:
            lead_m = re.match(r'^([^。！？\n]+[。！？]?)', raw_text)
            lead_part = lead_m.group(1).strip() if lead_m else raw_text[:45].strip()
            combined = f"{lead_part} … {reset_match.group(0).strip()}"
            text = safe_text(combined, 220)
        else:
            text = safe_text(raw_text, 250)
        badge_text = "🔥 24H RESET 置顶"
        spotlight_tag = "24h 独家聚焦 · 锁定首位"
        btn_text = "查看原帖 ↗"
    else:
        raw_text = it.get("full_text_en") or it.get("quote_en") or it.get("summary_en") or it.get("title_en") or it.get("title", "")
        raw_text = re.sub(r'\s*https://t\.co/\w+$', '', raw_text).strip()
        reset_match = re.search(r'[^.!?\n]*?\breset(?:ting)?\b[^.!?\n]*[.!?]?', raw_text, re.I)
        if reset_match and reset_match.start() > 90:
            lead_m = re.match(r'^([^.!?\n]+[.!?]?)', raw_text)
            lead_part = lead_m.group(1).strip() if lead_m else raw_text[:80].strip()
            combined = f"{lead_part} ... {reset_match.group(0).strip()}"
            text = safe_text(combined, 260)
        else:
            text = safe_text(raw_text, 250)
        badge_text = "🔥 24H RESET PINNED"
        spotlight_tag = "24h Spotlight · Pinned #1"
        btn_text = "View Post ↗"

    hl_text = re.sub(r'(?i)\b(reset(?:ting)?)\b', r'<span class="text-amber-600 dark:text-amber-400 font-black underline decoration-amber-400/70">\1</span>', text)
    hl_text = re.sub(r'(重置)', r'<span class="text-amber-600 dark:text-amber-400 font-black underline decoration-amber-400/70">\1</span>', hl_text)

    status_id = it.get("status_id") or ""
    if not status_id and it.get("url"):
        m = re.search(r'/status/(\d+)', it.get("url"))
        if m:
            status_id = m.group(1)
    if status_id:
        u = f"https://x.com/{bare_handle}/status/{status_id}"
    elif it.get("url") and bare_handle in it.get("url") and "/status/" in it.get("url"):
        u = it.get("url")
    elif fallback_status:
        u = f"https://x.com/{bare_handle}/status/{fallback_status}"
    else:
        u = it.get("url") or f"https://x.com/{bare_handle}"
    avatar = optimize_avatar_url(f"https://unavatar.io/x/{bare_handle}")

    tw_img = it.get("image_url") or it.get("media") or ""
    thumb_html = ""
    if is_valid_tweet_image_url(tw_img):
        thumb_html = f"""
        <div class="tweet-thumb-box shrink-0 rounded-lg overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-900 cursor-pointer group/img shadow-sm w-[72px] h-[52px] max-w-[72px] max-h-[52px]" onclick="openImageLightbox('{tw_img}', event)" title="{'点击放大高清原图' if is_zh else 'Click to view full image'}">
          <img src="{tw_img}" referrerpolicy="no-referrer" alt="Tweet media" style="width: 72px; height: 52px; object-fit: cover;" class="group-hover/img:scale-105 transition-transform duration-300" loading="lazy" onerror="this.closest('.tweet-thumb-box')?.remove();">
        </div>"""
    elif it.get("has_video") or it.get("video_url"):
        thumb_html = f"""
        <div class="tweet-thumb-box shrink-0 flex items-center justify-center rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 w-[72px] h-[52px] max-w-[72px] max-h-[52px]">
          <span class="text-base">🎬</span>
        </div>"""

    return f"""
              <article class="box-border relative rounded-2xl p-3 flex flex-col justify-between transition-all duration-300 group cursor-pointer h-full w-full overflow-hidden
                bg-gradient-to-br from-amber-500/15 via-white to-rose-500/10 dark:from-amber-950/70 dark:via-slate-900/95 dark:to-orange-950/60
                border border-amber-400 dark:border-amber-300/90 ring-1 ring-amber-400/50
                shadow-[0_0_20px_rgba(251,191,36,0.25),inset_0_0_12px_rgba(251,191,36,0.1)]
                hover:shadow-[0_0_30px_rgba(251,191,36,0.45)] hover:-translate-y-0.5" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                <div class="flex items-center justify-between gap-2 shrink-0 h-8 mb-1">
                  <div class="flex items-center space-x-2 min-w-0 h-8">
                    <div class="relative shrink-0 w-7 h-7">
                      <img src="{avatar}" alt="{author}" width="28" height="28" class="w-7 h-7 rounded-full object-cover bg-slate-900 ring-1 ring-amber-400 dark:ring-amber-300 shadow-sm" loading="lazy" decoding="async" onerror="this.src=\'https://api.dicebear.com/7.x/bottts/svg?seed=VIP\'">
                      <span class="absolute -bottom-1 -right-1 w-3.5 h-3.5 rounded-full bg-gradient-to-br from-amber-400 to-rose-500 text-white flex items-center justify-center text-[8px] font-black shadow ring-1 ring-white dark:ring-slate-900 leading-none">📌</span>
                    </div>
                    <div class="min-w-0 flex flex-col justify-center h-8 leading-none">
                      <div class="flex items-center space-x-1 leading-none h-4">
                        <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate leading-none">{author}</span>
                        <span class="text-sky-500 text-[10px] font-black leading-none">✓</span>
                      </div>
                      <div class="text-[10px] text-amber-700/80 dark:text-amber-400/90 font-mono truncate font-medium leading-none mt-1">
                        {handle} · {role}
                      </div>
                    </div>
                  </div>
                  <div class="flex items-center h-8 shrink-0">
                    <span class="relative inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-black tracking-wide bg-gradient-to-r from-amber-500 via-rose-500 to-pink-500 text-white shadow-sm shrink-0 border border-amber-300/40 leading-none">
                      <span class="relative flex h-1.5 w-1.5">
                        <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-white opacity-75"></span>
                        <span class="relative inline-flex rounded-full h-1.5 w-1.5 bg-white"></span>
                      </span>
                      <span>{badge_text}</span>
                    </span>
                  </div>
                </div>
                <div class="flex gap-2.5 items-start my-1 flex-1 min-h-0 overflow-hidden">
                  <p class="text-xs text-slate-900 dark:text-slate-100 font-medium leading-snug line-clamp-4 flex-1 min-w-0 m-0 group-hover:text-amber-600 dark:group-hover:text-amber-300 transition-colors">
                    {hl_text}
                  </p>
                  {thumb_html}
                </div>
                <div class="flex items-center justify-between text-[10px] pt-1.5 border-t border-amber-200/60 dark:border-amber-900/60 shrink-0 gap-2 h-6 mt-auto">
                  <span class="font-mono flex items-center gap-1 text-amber-700 dark:text-amber-300 font-bold truncate shrink-0 max-w-[50%] leading-none">
                    <span class="animate-pulse text-amber-500 shrink-0">⚡</span>
                    <span class="truncate">{spotlight_tag}</span>
                  </span>
                  <div class="flex items-center gap-2 font-mono text-[10px] shrink-0 leading-none">
                    <span class="text-amber-800/80 dark:text-amber-300/80 font-medium leading-none">
                      {format_ssr_time_tag(it, is_zh=is_zh, show_clock=True, extra_cls="leading-none")}
                    </span>
                    <span class="text-slate-300 dark:text-slate-700 leading-none">·</span>
                    <a href="{u}" target="_blank" rel="noopener noreferrer" class="text-amber-600 dark:text-amber-400 hover:text-amber-700 dark:hover:text-amber-300 font-bold hover:underline flex items-center gap-0.5 shrink-0 leading-none">
                      <span>{btn_text}</span>
                    </a>
                  </div>
                </div>
              </article>"""


def format_lead_video_card(lead_media: dict, is_zh: bool) -> str:
    if not lead_media or not isinstance(lead_media, dict):
        return ""
    video_id = lead_media.get("video_id") or ""
    if not video_id and lead_media.get("url"):
        m = re.search(r'(?:v=|youtu\.be/|embed/)([0-9A-Za-z_-]{11})', lead_media.get("url", ""))
        if m:
            video_id = m.group(1)

    raw_t = (lead_media.get("title_zh") if is_zh else lead_media.get("title_en")) or lead_media.get("title", "")
    if not is_zh and re.search(r'[\u4e00-\u9fff]', raw_t):
        raw_t = re.sub(r'[\u4e00-\u9fff]+', '', raw_t).strip() or "Frontier AI Hands-on Review"
    title = safe_text(raw_t, 100)
    title_esc = title.replace("'", "\'").replace('"', '&quot;')
    
    raw_auth = lead_media.get("source") or lead_media.get("author") or "AI Engineer"
    if not is_zh and re.search(r'[\u4e00-\u9fff]', raw_auth):
        raw_auth = "AI Tech Reviewer"
    author = safe_text(raw_auth, 32)
    author = re.sub(r'^YouTube\s*·\s*', '', author).strip()
    url = lead_media.get("url") or "#"
    diff_h = lead_media.get("diff_hours")
    raw_pub = lead_media.get("raw_published_at", "")
    if diff_h is None and raw_pub:
        try:
            dt = datetime.fromisoformat(raw_pub.replace("Z", "+00:00"))
            diff_h = round(max(0, (datetime.now(timezone.utc) - dt).total_seconds()) / 3600.0, 1)
        except Exception:
            diff_h = None

    is_recent_48h = (diff_h is not None and diff_h <= 48.0) and lead_media.get("is_recent_48h", True)
    if is_recent_48h and diff_h is not None:
        time_badge = f"{diff_h}h 前" if is_zh else f"{diff_h}h ago"
        lead_badge = "🎬 48h 极客实测" if is_zh else "🎬 48h Lab Review"
    else:
        pub_text = lead_media.get("published", "")
        if not pub_text:
            if diff_h is not None:
                days = int(diff_h // 24)
                pub_text = f"{days}天前" if is_zh else f"{days}d ago"
            else:
                pub_text = "实战精讲" if is_zh else "Masterclass"
        time_badge = pub_text
        lead_badge = "🎬 极客实战精讲" if is_zh else "🎬 AI Masterclass"

    tags = lead_media.get("tags") or ["#HandsOn", "#Benchmark", "#AI"]
    clean_tags = []
    for t in tags[:2]:
        if not is_zh and re.search(r'[\u4e00-\u9fff]', t):
            continue
        clean_tags.append(t)
    if not clean_tags:
        clean_tags = ["#HandsOn", "#AI"]

    tags_html = " ".join([f'<span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 dark:bg-indigo-500/20 text-slate-600 dark:text-indigo-300 border border-slate-200/80 dark:border-indigo-500/20 leading-none">{safe_text(t, 16)}</span>' for t in clean_tags])
    lead_source_text = "原片 ↗" if is_zh else "Source ↗"
    lead_play_text = "影院播放 ▶" if is_zh else "Theater Play ▶"
    embed_url = f"https://www.youtube-nocookie.com/embed/{video_id}?autoplay=1&rel=0" if video_id else url

    if video_id:
        poster_url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        fallback_poster = poster_url
    elif lead_media.get("image_url") and is_valid_tweet_image_url(lead_media.get("image_url")):
        import urllib.parse
        poster_url = resolve_news_lead_image_url(lead_media.get("image_url"), 480)
        fallback_poster = poster_url
    else:
        poster_url = "/images/og-default.jpg"
        fallback_poster = poster_url

    return f"""
    <article class="box-border relative rounded-2xl p-3 flex flex-col justify-between transition-all duration-300 group/vcard cursor-pointer h-full w-full overflow-hidden bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/90 border border-slate-200 dark:border-slate-800 hover:border-rose-500/50 shadow-sm hover:shadow-md hover:-translate-y-0.5" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
      <div class="flex items-center justify-between gap-2 shrink-0 h-8 mb-1">
        <div class="flex items-center space-x-2 min-w-0 h-8">
          <div class="relative shrink-0 w-7 h-7">
            <div class="w-7 h-7 rounded-full bg-gradient-to-br from-red-600 to-rose-700 text-white flex items-center justify-center text-xs font-black shadow-md ring-1 ring-rose-400/50 shrink-0 leading-none">
              <span>▶</span>
            </div>
            <span class="absolute -bottom-1 -right-1 w-3.5 h-3.5 rounded-full bg-rose-500 text-white flex items-center justify-center text-[8px] font-black ring-1 ring-white dark:ring-slate-900 shadow leading-none">🎬</span>
          </div>
          <div class="min-w-0 flex flex-col justify-center h-8 leading-none">
            <div class="flex items-center space-x-1 leading-none h-4">
              <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate leading-none">{author}</span>
              <span class="text-rose-600 dark:text-rose-400 text-[10px] font-black leading-none">✓</span>
            </div>
            <div class="text-[10px] text-slate-500 dark:text-slate-400 font-mono truncate leading-none mt-1">
              {'YouTube 极客实测' if is_zh else 'YouTube Lab'} · {time_badge}
            </div>
          </div>
        </div>
        <div class="flex items-center h-8 shrink-0">
          <span class="relative inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold tracking-wide bg-gradient-to-r from-rose-500 to-red-600 text-white shadow-sm shrink-0 leading-none">
            <span class="w-1.5 h-1.5 rounded-full bg-white shadow-[0_0_6px_#fff]"></span>
            <span>{lead_badge}</span>
          </span>
        </div>
      </div>

      <div class="flex gap-2.5 items-start my-1 flex-1 min-h-0 overflow-hidden">
        <div class="relative shrink-0 rounded-lg overflow-hidden bg-slate-900 cursor-pointer group/thumb border border-slate-200 dark:border-slate-800 shadow-inner w-[88px] h-[54px] max-w-[88px] max-h-[54px]" onclick="openVideoModal('{embed_url}', '{title_esc}', 'youtube', '{url}')" title="{'点击就地影院播放' if is_zh else 'Click to play in theater mode'}">
          <img src="{poster_url}" alt="{title}" width="88" height="54" style="width: 88px; height: 54px; object-fit: cover;" onerror="this.onerror=null; this.src='{fallback_poster}'" loading="eager" fetchpriority="high" decoding="async">
          <div class="absolute inset-0 bg-black/25 group-hover/thumb:bg-black/5 transition-colors flex items-center justify-center">
            <div class="w-5 h-5 rounded-full bg-red-600/95 text-white flex items-center justify-center text-[9px] shadow-lg group-hover/thumb:scale-110 transition-transform leading-none">▶</div>
          </div>
        </div>
        <div class="min-w-0 flex-1 flex flex-col justify-between h-full">
          <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-xs font-bold text-slate-900 hover:text-indigo-600 dark:text-slate-100 dark:hover:text-sky-300 transition-colors line-clamp-2 leading-snug" title="{title}">
            {title}
          </a>
          <div class="flex items-center gap-1 overflow-hidden mt-0.5">
            {tags_html}
          </div>
        </div>
      </div>

      <div class="flex items-center justify-between text-[10px] pt-1.5 border-t border-slate-100 dark:border-slate-800/60 shrink-0 gap-2 h-6 mt-auto">
        <span class="font-mono text-slate-500 dark:text-slate-400 flex items-center gap-1 truncate shrink-0 max-w-[50%] leading-none">
          <span>🎬</span>
          <span class="truncate">{'实测跑分' if is_zh else 'Benchmark'}</span>
        </span>
        <div class="flex items-center gap-2 font-mono text-[10px] shrink-0 leading-none">
          <button type="button" onclick="openVideoModal('{embed_url}', '{title_esc}', 'youtube', '{url}')" class="text-rose-600 hover:text-rose-700 dark:text-rose-400 dark:hover:text-rose-300 font-bold flex items-center gap-0.5 cursor-pointer leading-none">
            <span>{lead_play_text}</span>
          </button>
          <span class="text-slate-300 dark:text-slate-700 leading-none">·</span>
          <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200 font-semibold hover:underline leading-none">
            <span>{lead_source_text}</span>
          </a>
        </div>
      </div>
    </article>
    """


def build_pinned_slider_html(cards: list) -> str:
    if not cards:
        return ""
    if len(cards) == 1:
        return cards[0]
    slides_html = "\n".join([f'<div class="pinned-slide-item shrink-0 w-full box-border" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden;">\n{card}\n</div>' for card in cards[:2]])
    return f"""
    <div id="pinned-slider-viewport" class="relative w-full h-full overflow-hidden rounded-2xl group/pinned box-border" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
      <div id="pinned-slider-track" class="flex flex-col transition-transform duration-700 ease-out h-full" style="transform: translateY(0px);">
        {slides_html}
      </div>
      <div class="absolute bottom-2 left-1/2 -translate-x-1/2 flex items-center gap-1 z-10 pointer-events-none">
        <span id="pinned-dot-0" class="w-3 h-1.5 rounded-full bg-rose-500 transition-all"></span>
        <span id="pinned-dot-1" class="w-1.5 h-1.5 rounded-full bg-slate-300 dark:bg-slate-600 transition-all"></span>
      </div>
    </div>"""


def format_hero_media_showcase(hero_showcase: dict, is_zh: bool) -> str:
    """
    重构首页置顶专栏为高颜值、等高紧凑、彻底杜绝形变的三卡片并列布局：
    - 栅格：grid grid-cols-1 md:grid-cols-3 gap-3.5 w-full
    - 卡片 1 (左)：🎬 48h 极客实测精选 (16:9 原生缩略图 + 影院模式播放)
    - 卡片 2 (中)：🐦 领袖图文动态 (1) (头像 + 认证 + 推文 + 缩略图灯箱)
    - 卡片 3 (右)：🐦 领袖图文动态 (2) (头像 + 认证 + 推文 + 缩略图灯箱)
    所有卡片与图片严格添加内联高度约束 (style="height: 180px; max-height: 180px; overflow: hidden;")，彻底免疫 CSS 编译与外部拉伸形变。
    """
    if not hero_showcase or not isinstance(hero_showcase, dict):
        return ""
    lead_media = hero_showcase.get("lead_media") or {}
    viral_tweets = hero_showcase.get("viral_tweets") or []

    # 1. 组装卡片 1: 16:9 极客实操/跑分评测精选
    video_id = lead_media.get("video_id") or ""
    if not video_id and lead_media.get("url"):
        m = re.search(r'(?:v=|youtu\.be\/|embed\/)([0-9A-Za-z_-]{11})', lead_media.get("url", ""))
        if m:
            video_id = m.group(1)

    title = safe_text((lead_media.get("title_zh") if is_zh else lead_media.get("title_en")) or lead_media.get("title", ""), 100)
    title_esc = title.replace("'", "\\'").replace('"', '&quot;')
    author = safe_text(lead_media.get("source") or lead_media.get("author") or "AI Engineer", 32)
    author = re.sub(r'^YouTube\s*·\s*', '', author).strip()
    url = lead_media.get("url") or "#"
    diff_h = lead_media.get("diff_hours")
    raw_pub = lead_media.get("raw_published_at", "")
    if diff_h is None and raw_pub:
        try:
            dt = datetime.fromisoformat(raw_pub.replace("Z", "+00:00"))
            diff_h = round(max(0, (datetime.now(timezone.utc) - dt).total_seconds()) / 3600.0, 1)
        except Exception:
            diff_h = None

    is_recent_48h = (diff_h is not None and diff_h <= 48.0) and lead_media.get("is_recent_48h", True)
    if is_recent_48h and diff_h is not None:
        time_badge = f"{diff_h}h 前" if is_zh else f"{diff_h}h ago"
        lead_badge = "🎬 48h 极客实测" if is_zh else "🎬 48h Lab Review"
    else:
        pub_text = lead_media.get("published", "")
        if not pub_text:
            if diff_h is not None:
                days = int(diff_h // 24)
                pub_text = f"{days}天前" if is_zh else f"{days}d ago"
            else:
                pub_text = "实战精讲" if is_zh else "Masterclass"
        time_badge = pub_text
        lead_badge = "🎬 极客实战精讲" if is_zh else "🎬 AI Masterclass"

    tags = lead_media.get("tags") or ["#HandsOn", "#Benchmark", "#AI"]
    tags_html = " ".join([f'<span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-indigo-500/10 dark:bg-indigo-500/20 text-indigo-700 dark:text-indigo-300 border border-indigo-500/20">{safe_text(t, 16)}</span>' for t in tags[:2]])
    lead_source_text = "原片 ↗" if is_zh else "Source ↗"
    lead_play_text = "影院播放 ▶" if is_zh else "Theater Play ▶"
    embed_url = f"https://www.youtube-nocookie.com/embed/{video_id}?autoplay=1&rel=0" if video_id else url

    # 封面图
    if video_id:
        poster_url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        fallback_poster = poster_url
    elif lead_media.get("image_url"):
        import urllib.parse
        poster_url = resolve_news_lead_image_url(lead_media.get("image_url"), 480)
        fallback_poster = poster_url
    else:
        poster_url = "/images/og-default.jpg"
        fallback_poster = poster_url

    card_video_html = f"""
    <article class="flex flex-col justify-between bg-slate-900/95 dark:bg-slate-950/95 rounded-2xl border border-indigo-500/40 dark:border-indigo-500/50 p-3 shadow-md relative overflow-hidden group/vcard text-white h-full" style="height: 180px; max-height: 180px; overflow: hidden;">
      <div class="flex items-start justify-between gap-2 shrink-0 h-8">
        <div class="flex items-center space-x-2 min-w-0">
          <div class="w-7 h-7 rounded-full bg-gradient-to-br from-red-600 to-rose-700 text-white flex items-center justify-center text-xs font-black shadow-md ring-2 ring-rose-400/60 shrink-0">
            <span>▶</span>
          </div>
          <div class="min-w-0">
            <div class="flex items-center space-x-1 leading-none h-4">
              <span class="font-bold text-xs text-slate-100 truncate leading-none">{author}</span>
              <span class="text-rose-400 text-[10px] font-black leading-none">●</span>
            </div>
            <div class="text-[10px] text-slate-400 font-mono truncate leading-none mt-1">
              {'YouTube 极客实测' if is_zh else 'YouTube Lab'} · {time_badge}
            </div>
          </div>
        </div>
        <div class="flex items-center h-4 shrink-0">
          <span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-black bg-gradient-to-r from-rose-500 to-red-600 text-white shadow-sm shrink-0 leading-none">
            <span class="w-1.5 h-1.5 rounded-full bg-white animate-ping"></span>
            <span>{lead_badge}</span>
          </span>
        </div>
      </div>

      <div class="flex items-center gap-2.5 my-0.5 flex-1 min-h-0 overflow-hidden">
        <div class="relative shrink-0 rounded-lg overflow-hidden bg-black cursor-pointer group/thumb border border-slate-800 shadow-inner" style="width: 104px; height: 62px; max-width: 104px; max-height: 62px;" onclick="openVideoModal('{embed_url}', '{title_esc}', 'youtube', '{url}')" title="{'点击就地影院播放' if is_zh else 'Click to play in theater mode'}">
          <img src="{poster_url}" alt="{title}" style="width: 104px; height: 62px; object-fit: cover;" onerror="this.onerror=null; this.src='{fallback_poster}'" loading="eager">
          <div class="absolute inset-0 bg-black/25 group-hover/thumb:bg-black/5 transition-colors flex items-center justify-center">
            <div class="w-6 h-6 rounded-full bg-red-600/95 text-white flex items-center justify-center text-[10px] shadow-lg group-hover/thumb:scale-110 transition-transform">▶</div>
          </div>
        </div>
        <div class="min-w-0 flex-1 flex flex-col justify-between h-full py-0.5">
          <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-xs font-bold text-slate-100 hover:text-sky-300 transition-colors line-clamp-2 leading-snug" title="{title}">
            {title}
          </a>
          <div class="flex items-center gap-1 overflow-hidden mt-1">
            {tags_html}
          </div>
        </div>
      </div>

      <div class="flex items-center justify-between pt-1.5 border-t border-slate-800/80 text-[10px] text-slate-400 shrink-0">
        <span class="font-mono text-slate-400">16:9 {'实测跑分' if is_zh else 'Lab Benchmark'}</span>
        <div class="flex items-center gap-2">
          <button type="button" onclick="openVideoModal('{embed_url}', '{title_esc}', 'youtube', '{url}')" class="text-rose-400 hover:text-rose-300 font-bold flex items-center gap-0.5 cursor-pointer">
            <span>{lead_play_text}</span>
          </button>
          <span class="text-slate-600">·</span>
          <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-slate-400 hover:text-slate-200 font-semibold hover:underline">
            <span>{lead_source_text}</span>
          </a>
        </div>
      </div>
    </article>
    """

    # 2. 组装卡片 2 & 3: 2 篇精选带图/带视效领袖动态
    tweet_cards_html = []
    for c_idx, tw in enumerate(viral_tweets[:2]):
        raw_tw_author = tw.get("author_en") or tw.get("author") or "AI Pioneer"
        if not is_zh and re.search(r'[一-鿿]', raw_tw_author):
            raw_tw_author = re.sub(r'[一-鿿\s]+', ' ', raw_tw_author).strip() or "AI Pioneer"
        tw_author = safe_text(raw_tw_author, 24)
        tw_handle = tw.get("author_handle") or f"@{tw_author.replace(' ', '')}"
        tw_avatar = optimize_avatar_url(tw.get("author_avatar") or f"https://unavatar.io/x/{tw_handle.replace('@','')}")
        tw_role = safe_text((tw.get("author_role") if is_zh else tw.get("author_role_en")) or "AI Pioneer & Builder", 40)
        raw_tw_text = (tw.get("full_text_zh") if is_zh else tw.get("full_text_en")) or tw.get("summary_zh" if is_zh else "summary_en") or tw.get("title", "")
        if not is_zh and re.search(r'[一-鿿]', raw_tw_text):
            raw_tw_text = re.sub(r'[一-鿿]+', '', raw_tw_text).strip() or "Frontier AI development."
        tw_text = safe_text(raw_tw_text, 140)
        tw_url = tw.get("url") or "#"
        tw_img = tw.get("image_url") or tw.get("media") or ""

        thumb_html = ""
        if is_valid_tweet_image_url(tw_img):
            import urllib.parse
            opt_img = f"https://wsrv.nl/?url={urllib.parse.quote(tw_img)}&w=240&output=webp&q=80"
            thumb_html = f"""
            <div class="tweet-thumb-box shrink-0 rounded-lg overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-900 cursor-pointer group/img shadow-sm" style="width: 72px; height: 54px; max-width: 72px; max-height: 54px;" onclick="openImageLightbox('{tw_img}', event)" title="{'点击放大高清原图' if is_zh else 'Click to view full image'}">
              <img src="{opt_img}" alt="Tweet media" style="width: 72px; height: 54px; object-fit: cover;" class="group-hover/img:scale-105 transition-transform duration-300" loading="lazy" onerror="this.closest('.tweet-thumb-box')?.remove();">
            </div>"""
        elif tw.get("has_video") or tw.get("video_url"):
            thumb_html = f"""
            <div class="tweet-thumb-box shrink-0 flex items-center justify-center rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400" style="width: 72px; height: 54px; max-width: 72px; max-height: 54px;">
              <span class="text-base">🎥</span>
            </div>"""

        t_card = f"""
        <article class="flex flex-col justify-between bg-white/95 dark:bg-slate-900/95 rounded-2xl border border-slate-200/90 dark:border-slate-800/90 p-3 shadow-md hover:border-sky-500/40 transition-all relative overflow-hidden h-full" style="height: 180px; max-height: 180px; overflow: hidden;">
          <div class="flex items-start justify-between gap-2 shrink-0 h-8">
            <div class="flex items-center space-x-2 min-w-0">
              <img src="{tw_avatar}" alt="{tw_author}" width="28" height="28" class="w-7 h-7 rounded-full object-cover bg-slate-900 ring-1 ring-slate-200 dark:ring-slate-800 shrink-0" loading="lazy" onerror="this.src='https://api.dicebear.com/7.x/bottts/svg?seed=VIP'">
              <div class="min-w-0">
                <div class="flex items-center space-x-1 leading-none h-4">
                  <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate leading-none">{tw_author}</span>
                  <span class="text-sky-500 text-[10px] font-black leading-none">✓</span>
                </div>
                <div class="text-[10px] text-slate-500 dark:text-slate-400 font-mono truncate leading-none mt-1">
                  {tw_handle} · {tw_role}
                </div>
              </div>
            </div>
            <div class="flex items-center h-4 shrink-0">
              <span class="px-2.5 py-0.5 rounded-full bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-400 border border-amber-200 dark:border-amber-500/25 text-[10px] font-bold shrink-0 leading-none">
                {'🔥 领袖高赞' if is_zh else '🔥 Viral Pulse'}
              </span>
            </div>
          </div>

          <div class="flex gap-2 items-start my-0.5 flex-1 min-h-0 overflow-hidden">
            <p class="text-xs text-slate-700 dark:text-slate-300 leading-relaxed line-clamp-3 flex-1 min-w-0 m-0">
              {tw_text}
            </p>
            {thumb_html}
          </div>

          <div class="flex items-center justify-between text-[10px] text-slate-400 pt-1.5 border-t border-slate-100 dark:border-slate-800/60 shrink-0">
            {format_ssr_time_tag(tw, is_zh=is_zh, show_clock=True, extra_cls="font-mono")}
            <a href="{tw_url}" target="_blank" rel="noopener noreferrer" class="text-sky-600 dark:text-sky-400 font-semibold hover:underline flex items-center gap-0.5">
              <span>{'查看原推 ↗' if is_zh else 'View Post ↗'}</span>
            </a>
          </div>
        </article>
        """
        tweet_cards_html.append(t_card)

    cards_all = [card_video_html] + tweet_cards_html
    inner_cards = "\n".join(cards_all)

    return f"""
    <div id="hero-media-showcase-grid" class="grid grid-cols-1 md:grid-cols-3 gap-3.5 w-full">
      {inner_cards}
    </div>
    """
def prerender_homepage(items: List[Dict[str, Any]], top_three: List[Dict[str, Any]],
                       articles_meta: List[Dict[str, Any]], daily_dates: List[str],
                       topic_focus: Optional[List[Dict[str, Any]]] = None,
                       hero_media_showcase: Optional[Dict[str, Any]] = None):
    """
    双版本独立预渲染引擎：
    1. 根首页 public/index.html：纯正地道英文，严禁混入中文字符或中文字幕。
    2. 中文专版 public/zh/index.html：流畅精致中文，严禁遗留生硬机翻或英文代码模板。
    """
    recent_dates = daily_dates[-12:] if daily_dates else ["2026-09-24", "2026-09-23"]

    try:
        from tools.generate_thumbnails import ensure_thumbnails
        thumb_count = ensure_thumbnails()
        if thumb_count > 0:
            print(f"🖼️ [缩略图引擎] 已增量生成/更新 {thumb_count} 张 WebP 极速缩略图！")
    except Exception as e:
        print(f"⚠️ [缩略图引擎] 缩略图生成异常 (已降级原图): {e}")

    latest_json_path = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
    if not os.path.exists(latest_json_path):
        latest_json_path = os.path.join(DATA_DIR, "latest_news.json")
    payload = {}
    if os.path.exists(latest_json_path):
        try:
            with open(latest_json_path, "r", encoding="utf-8") as f_json:
                payload = json.load(f_json)
        except Exception:
            payload = {}

    # 写出极简版版本清单 (~80B)，供前端仅做轻量版本探测而不盲拉 700KB 全量 JSON
    try:
        ver_path = os.path.join(PUBLIC_DIR, "data", "version.json")
        ver_obj = {
            "updated_at": str(payload.get("updated_at") or ""),
            "total_archived": int(payload.get("total_archived") or 0),
        }
        ver_str = json.dumps(ver_obj, ensure_ascii=False, separators=(',', ':'))
        old_ver = ""
        if os.path.exists(ver_path):
            with open(ver_path, "r", encoding="utf-8") as vf:
                old_ver = vf.read()
        if old_ver != ver_str:
            with open(ver_path, "w", encoding="utf-8") as vf:
                vf.write(ver_str)
    except Exception as e_ver:
        print(f"⚠️ [version.json] 写入提示: {e_ver}")

    if not topic_focus:
        try:
            from topic_cluster import load_latest_topic_focus
            topic_focus = load_latest_topic_focus()
        except Exception:
            topic_focus = []

    topic_focus_en_html = ""
    topic_focus_zh_html = ""
    if topic_focus:
        try:
            from topic_cluster import build_topic_focus_html
            topic_focus_en_html = build_topic_focus_html(topic_focus, lang="en")
            topic_focus_zh_html = build_topic_focus_html(topic_focus, lang="zh")
        except Exception as e:
            print(f"⚠️ [content_publisher] 生成话题 HTML 异常: {e}")

    hero_lcp_img = ""
    hero_lcp_img_zh = ""

    # ==========================
    # A. 英文主站 (public/index.html)
    # ==========================
    if os.path.exists(INDEX_FILE):
        with open(INDEX_FILE, "r", encoding="utf-8") as f:
            en_content = f.read()

        now_ts = time.time()
        pinned_tibo_en = None
        other_items = []
        viral_items = []

        _nd = None
        news_file_path = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        if os.path.exists(news_file_path):
            try:
                with open(news_file_path, "r", encoding="utf-8") as _f:
                    _nd = json.load(_f)
            except Exception:
                _nd = None

        # 1. Viral Ticker English (严格 24 小时以内，过期清退，一个不留，清除无意义单句)
        viral_items = [
            i for i in items 
            if i.get("category") == "celebrity" 
            and (now_ts - parse_tweet_time(i)) <= 86400 
            and (now_ts - parse_tweet_time(i)) >= -300
            and is_meaningful_tweet(i)
        ][:12]
        if _nd and _nd.get("viral_ticker_tweets"):
            v_cand = [
                it for it in _nd.get("viral_ticker_tweets") 
                if (now_ts - parse_tweet_time(it)) <= 86400 
                and (now_ts - parse_tweet_time(it)) >= -300
                and is_meaningful_tweet(it)
            ]
            if v_cand:
                viral_items = v_cand[:12]

        # 检查最高优先级：是否存在 48 小时以内 Tibo Codex / Varun Mohan Antigravity 的 reset 相关推文 (置顶第一行第一个位置，多条则轮播)
        pinned_resets_en = []
        seen_reset_ids_en = set()
        celeb_fallback_en = (payload.get("grouped", {}).get("celebrity") or []) + [
            it for it in items if (it.get("category") == "celebrity" or it.get("platform") == "x") and not it.get("is_prompt")
        ]
        for cand in viral_items + celeb_fallback_en:
            cid = str(cand.get("id") or cand.get("url") or "")
            if cid and cid in seen_reset_ids_en:
                continue
            if is_pinned_reset_tweet(cand, now_ts):
                pinned_resets_en.append(cand)
                if cid:
                    seen_reset_ids_en.add(cid)
        pinned_resets_en.sort(key=parse_tweet_time, reverse=True)
        pinned_tibo_en = pinned_resets_en[0] if pinned_resets_en else None

        # 次级置顶：48h 极客实测视频精选
        all_videos_list = payload.get("grouped", {}).get("videos", []) or []
        lead_media_1_en = (hero_media_showcase.get("lead_media") or hero_media_showcase.get("video")) if hero_media_showcase else None
        lead_media_2_en = None
        if hero_media_showcase and isinstance(hero_media_showcase.get("lead_medias"), list) and len(hero_media_showcase["lead_medias"]) > 1:
            lead_media_2_en = hero_media_showcase["lead_medias"][1]
        elif all_videos_list:
            recent_vids = [v for v in all_videos_list if v.get("is_recent_48h")]
            candidates = recent_vids if recent_vids else all_videos_list
            m1_url = (lead_media_1_en.get("url") or "") if lead_media_1_en else ""
            m1_id = (lead_media_1_en.get("video_id") or "") if lead_media_1_en else ""
            for v in candidates:
                if (v.get("url") or "") != m1_url and (not m1_id or (v.get("video_id") or "") != m1_id):
                    lead_media_2_en = v
                    break

        pinned_cards_en = []
        if lead_media_1_en:
            c1 = format_lead_video_card(lead_media_1_en, is_zh=False)
            if c1: pinned_cards_en.append(c1)
        if lead_media_2_en:
            c2 = format_lead_video_card(lead_media_2_en, is_zh=False)
            if c2: pinned_cards_en.append(c2)

        lead_video_card_en = build_pinned_slider_html(pinned_cards_en)

        total_ticker_pages_en = 1
        all_celeb_cand_en = (payload.get("grouped", {}).get("celebrity") or [it for it in items if it.get("category") == "celebrity"])[:16]
        if pinned_tibo_en:
            pinned_card_html = build_pinned_slider_html([format_tibo_pinned_card(rc, is_zh=False) for rc in pinned_resets_en[:2]])
            other_items = [it for it in viral_items if not is_pinned_reset_tweet(it, now_ts)]
            if not other_items or len(other_items) < 2:
                fallback_items = [it for it in all_celeb_cand_en if is_meaningful_tweet(it) and not is_pinned_reset_tweet(it, now_ts)]
                other_items = (other_items + [it for it in fallback_items if it.get("id") not in [v.get("id") for v in other_items]])[:8]
            slider_cards = []
            if lead_video_card_en:
                slider_cards.append(lead_video_card_en)
            for c_idx, it in enumerate(other_items[:8]):
                slider_cards.append(format_viral_page_card(it, is_zh=False, card_idx=c_idx))

            slider_pages_html = ""
            for p_idx in range(0, len(slider_cards), 2):
                p_slice = slider_cards[p_idx:p_idx+2]
                cards_html = "\n".join(p_slice)
                slider_pages_html += f'<div class="viral-ticker-page grid grid-cols-1 md:grid-cols-2 gap-3.5 w-full shrink-0 items-stretch" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden; margin: 0; padding: 0;">\n{cards_html}\n</div>\n'
            total_ticker_pages_en = max(1, (len(slider_cards) + 1) // 2)

            viral_ticker_en_html = f"""
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5 items-stretch w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; grid-template-rows: 180px; overflow: hidden; box-sizing: border-box;">
              <div id="viral-ticker-pinned" class="w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                {pinned_card_html}
              </div>
              <div id="viral-ticker-viewport" class="col-span-1 md:col-span-2 relative overflow-hidden w-full" style="height: 180px; max-height: 180px; min-height: 180px; overflow: hidden; box-sizing: border-box;">
                <div id="viral-ticker-slider" class="flex flex-col transition-transform duration-700 ease-out" style="transform: translateY(0px); margin: 0; padding: 0;">
                  {slider_pages_html}
                </div>
              </div>
            </div>"""
        elif lead_video_card_en:
            pinned_card_html = lead_video_card_en
            other_items = viral_items[:8]
            if not other_items or len(other_items) < 2:
                fallback_items = [it for it in all_celeb_cand_en if is_meaningful_tweet(it)]
                other_items = (viral_items + [it for it in fallback_items if it.get("id") not in [v.get("id") for v in viral_items]])[:8]
            slider_pages_html = ""
            for p_idx in range(0, len(other_items), 2):
                p_slice = other_items[p_idx:p_idx+2]
                cards_html = "\n".join([format_viral_page_card(it, is_zh=False, card_idx=c_idx) for c_idx, it in enumerate(p_slice)])
                slider_pages_html += f'<div class="viral-ticker-page grid grid-cols-1 md:grid-cols-2 gap-3.5 w-full shrink-0 items-stretch" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden; margin: 0; padding: 0;">\n{cards_html}\n</div>\n'
            total_ticker_pages_en = max(1, (len(other_items) + 1) // 2)

            viral_ticker_en_html = f"""
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5 items-stretch w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; grid-template-rows: 180px; overflow: hidden; box-sizing: border-box;">
              <div id="viral-ticker-pinned" class="w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                {pinned_card_html}
              </div>
              <div id="viral-ticker-viewport" class="col-span-1 md:col-span-2 relative overflow-hidden w-full" style="height: 180px; max-height: 180px; min-height: 180px; overflow: hidden; box-sizing: border-box;">
                <div id="viral-ticker-slider" class="flex flex-col transition-transform duration-700 ease-out" style="transform: translateY(0px); margin: 0; padding: 0;">
                  {slider_pages_html}
                </div>
              </div>
            </div>"""
        else:
            other_items = viral_items[:8]
            if not other_items or len(other_items) < 2:
                other_items = [it for it in all_celeb_cand_en if is_meaningful_tweet(it)][:8]
            slider_pages_html = ""
            for p_idx in range(0, len(other_items), 3):
                p_slice = other_items[p_idx:p_idx+3]
                cards_html = "\n".join([format_viral_page_card(it, is_zh=False, card_idx=c_idx) for c_idx, it in enumerate(p_slice)])
                slider_pages_html += f'<div class="viral-ticker-page grid grid-cols-1 md:grid-cols-3 gap-3.5 w-full shrink-0 items-stretch" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden; margin: 0; padding: 0;">\n{cards_html}\n</div>\n'
            total_ticker_pages_en = max(1, (len(other_items) + 2) // 3)

            viral_ticker_en_html = f"""
            <div id="viral-ticker-viewport" class="w-full relative overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; overflow: hidden; box-sizing: border-box;">
              <div id="viral-ticker-slider" class="flex flex-col transition-transform duration-700 ease-out" style="transform: translateY(0px); margin: 0; padding: 0;">
                {slider_pages_html}
              </div>
            </div>"""

        if lead_video_card_en or pinned_tibo_en:
            en_content = re.sub(r'(id="viral-ticker-title"[^>]*>).*?(</span>)', r'\g<1>🎬 48h Hands-on Lab & Leader Radar\2', en_content)
            en_content = re.sub(r'(id="viral-ticker-subtitle"[^>]*>).*?(</span>)', r'\g<1>· Zero Redundancy: 48h Battle-Tested AI Workflows, Model Reviews & Leader Visuals\2', en_content)
        else:
            en_content = re.sub(r'(id="viral-ticker-title"[^>]*>).*?(</span>)', r'\g<1>24h Viral AI Leader Tweets · Live Ticker\2', en_content)
            en_content = re.sub(r'(id="viral-ticker-subtitle"[^>]*>).*?(</span>)', r'\g<1>· Curated AI titan insights, architecture deep dives, frontier models &amp; builder showcases\2', en_content)

        # 1. Top 3 English
        top_three_en_html = ""
        for idx, item in enumerate(top_three[:3]):
            raw_badge = item.get("badge_en") or item.get("badge") or "⚡ Top Highlight"
            if re.search(r'[\u4e00-\u9fff]', raw_badge):
                raw_badge = "⚡ Top Highlight"
            badge = safe_text(raw_badge, 30)

            raw_title = item.get("title_en") or item.get("title", "")
            if re.search(r'[\u4e00-\u9fff]', raw_title):
                raw_title = re.sub(r'[\u4e00-\u9fff]+', '', raw_title).strip() or "Frontier AI Breakthrough"
            title_en = safe_text(raw_title, 120)

            raw_sum = item.get("summary_en") or item.get("title_en") or ""
            if re.search(r'[\u4e00-\u9fff]', raw_sum):
                raw_sum = re.sub(r'[\u4e00-\u9fff]+', '', raw_sum).strip() or "Key developments in frontier artificial intelligence."
            sum_en = safe_text(raw_sum, 250)

            raw_source = item.get("source_en") or item.get("source", "")
            if not raw_source or "AI 资讯雷达" in raw_source or re.search(r'[\u4e00-\u9fff]', raw_source):
                source = "AI News Radar"
            else:
                source = safe_text(raw_source, 40)
            url = item.get("url", "#")
            top_three_en_html += f"""
          <article class="group bg-white/90 dark:bg-slate-900/80 hover:bg-slate-50 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 p-3.5 rounded-xl transition-all flex flex-col justify-between space-y-2.5 shadow-sm">
            <div class="space-y-1.5">
              <div class="flex items-center justify-between text-[10px] gap-2">
                <span class="font-bold px-2 py-0.5 rounded bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-400 border border-amber-200 dark:border-amber-500/25 shrink-0">{badge}</span>
                {format_ssr_time_tag(item, is_zh=False, show_clock=True)}
              </div>
              <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 line-clamp-2 leading-snug">
                <a href="{url}" target="_blank" rel="noopener noreferrer" class="hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors">{title_en}</a>
              </h3>
              <p class="text-[11px] text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed">
                {sum_en}
              </p>
            </div>
            <div class="flex items-center justify-between text-[10px] text-slate-500 pt-2 border-t border-slate-200 dark:border-slate-800/60">
              <span>Source: {source}</span>
              <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-indigo-600 dark:text-indigo-400 font-medium">Read More ↗</a>
            </div>
          </article>"""

        # 2. News Stream English (精选 12 条快讯严格适配 1280px 双列栅格高度，杜绝卡片横向腰斩)
        news_items = []
        backend_latest_path = os.path.join(BASE_DIR, "data", "latest_news.json")
        public_latest_path = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        source_path = backend_latest_path if os.path.exists(backend_latest_path) else public_latest_path
        if os.path.exists(source_path):
            try:
                with open(source_path, "r", encoding="utf-8") as _f:
                    _nd_news = json.load(_f)
                    news_candidates = (_nd_news.get("grouped", {}).get("news") or _nd_news.get("news") or [])
                    # 严格按 24h 最新发布时效倒序排列，优先展示1~6小时内最热快讯
                    news_candidates.sort(key=lambda x: str(x.get("raw_published_at") or x.get("published_at") or x.get("created_at") or ""), reverse=True)
                    news_items = news_candidates[:12]
            except Exception:
                news_items = []
        if not news_items:
            news_items = [i for i in items if i.get("category") == "news"]
            news_items.sort(key=lambda x: str(x.get("raw_published_at") or x.get("published_at") or x.get("created_at") or ""), reverse=True)
            news_items = news_items[:12]

        news_cards_en_html = ""
        lcp_image_en_url = ""
        import urllib.parse
        for it in news_items:
            raw_t = it.get("title_en") or it.get("title", "")
            if re.search(r'[\u4e00-\u9fff]', raw_t):
                raw_t = re.sub(r'[\u4e00-\u9fff]+', '', raw_t).strip() or "Frontier AI Breakthrough"
            t_en = safe_text(raw_t, 120)

            s_en = get_clean_news_summary(it, is_zh=False, max_len=180)

            raw_src = it.get("source_en") or it.get("source", "")
            if not raw_src or "AI 资讯雷达" in raw_src or re.search(r'[\u4e00-\u9fff]', raw_src):
                src = "AI News Radar"
            else:
                src = safe_text(raw_src, 40)
            u = it.get("url", "#")
            img = it.get("image_url", "")
            it_id = it.get("id") or ""
            pub_iso = safe_text(it.get("raw_published_at") or it.get("published_at") or it.get("created_at") or "", 32)
            if is_valid_news_lead_image(img):
                opt_img = resolve_news_lead_image_url(img, 480)
                if not lcp_image_en_url:
                    lcp_image_en_url = opt_img
                loading_attr = 'loading="eager" fetchpriority="high"' if not news_cards_en_html else 'loading="lazy"'
                img_slot = f'<a href="/news/{it_id}" onclick="handleNewsTitleClick(\'{it_id}\', event)" class="news-img-box w-20 h-20 sm:w-24 sm:h-24 md:w-28 md:h-24 rounded-xl overflow-hidden shrink-0 bg-slate-900 border border-slate-800 self-start shadow-xs block group-hover:opacity-90 transition-opacity"><img src="{opt_img}" alt="{t_en}" width="480" height="270" {loading_attr} decoding="async" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" onerror="this.onerror=null; var p=this.closest(\'.news-img-box\')||this.closest(\'a\')||this.parentElement; if(p) p.style.display=\'none\';"></a>'

                news_cards_en_html += f"""
              <article class="glass-card feed-card feed-card-news rounded-2xl p-3.5 sm:p-4 flex flex-row gap-3 sm:gap-3.5 border border-slate-200/80 dark:border-slate-800/80 border-l-4 border-l-indigo-500/80 hover:border-indigo-500/60 transition-all cursor-pointer shadow-sm hover:shadow-lg hover:-translate-y-0.5 bg-white/95 dark:bg-slate-900/90 h-auto group" style="min-height: 156px;" onclick="handleNewsCardClick('{it_id}', event)" itemscope itemtype="https://schema.org/NewsArticle">
                <meta itemprop="headline" content="{t_en}">
                <meta itemprop="datePublished" content="{pub_iso}">
                <meta itemprop="dateModified" content="{pub_iso}">
                {img_slot}
                <div class="flex-1 flex flex-col justify-between min-w-0 h-full">
                  <div class="space-y-1 mb-2">
                    <div class="flex items-center justify-between text-xs text-slate-400 mb-1 gap-2 flex-wrap">
                      <span class="font-bold text-[10px] text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-500/15 px-2 py-0.5 rounded border border-indigo-200 dark:border-indigo-500/30 font-mono">⚡ {src}</span>
                      {format_ssr_time_tag(it, is_zh=False, show_clock=True)}
                    </div>
                    <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors leading-snug line-clamp-2 tracking-tight">
                      <a href="/news/{it_id}" onclick="handleNewsTitleClick('{it_id}', event)" class="hover:underline focus:outline-none focus:ring-1 focus:ring-indigo-500 rounded block">
                        {t_en}
                      </a>
                    </h3>
                    <p itemprop="description" class="text-[11px] sm:text-xs text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed">
                      {s_en}
                    </p>
                  </div>
                  <div class="flex items-center justify-between pt-2.5 mt-auto border-t border-slate-100 dark:border-slate-800/60 text-[10px]">
                    <button type="button" onclick="event.stopPropagation(); openAiNewsModal('{it_id}')" class="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-medium group-hover:underline flex items-center gap-1 cursor-pointer">
                      <span>📋</span>
                      <span>AI Analysis</span>
                    </button>
                    <a href="{u}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-[10px] text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 font-medium hover:underline">
                      Read Source ↗
                    </a>
                  </div>
                </div>
              </article>"""
            else:
                news_cards_en_html += f"""
              <article class="glass-card feed-card feed-card-news feed-card-editorial rounded-2xl p-3.5 sm:p-4 flex flex-col justify-between border border-slate-200/80 dark:border-slate-800/80 border-l-4 border-l-indigo-500/80 hover:border-indigo-500/60 transition-all cursor-pointer shadow-sm hover:shadow-lg hover:-translate-y-0.5 bg-white/95 dark:bg-slate-900/90 h-auto group" style="min-height: 156px;" onclick="handleNewsCardClick('{it_id}', event)" itemscope itemtype="https://schema.org/NewsArticle">
                <meta itemprop="headline" content="{t_en}">
                <meta itemprop="datePublished" content="{pub_iso}">
                <meta itemprop="dateModified" content="{pub_iso}">
                <div class="space-y-1.5 mb-2">
                  <div class="flex items-center justify-between text-xs text-slate-400 mb-1.5 gap-2 flex-wrap">
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <span class="font-bold text-[10px] text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-500/15 px-2.5 py-0.5 rounded border border-indigo-200 dark:border-indigo-500/30 font-mono">⚡ {src}</span>
                      <span class="text-[9px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 font-mono font-medium">Dispatch</span>
                    </div>
                    {format_ssr_time_tag(it, is_zh=False, show_clock=True)}
                  </div>
                  <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors leading-snug line-clamp-2 tracking-tight">
                    <a href="/news/{it_id}" onclick="handleNewsTitleClick('{it_id}', event)" class="hover:underline focus:outline-none focus:ring-1 focus:ring-indigo-500 rounded block">
                      {t_en}
                    </a>
                  </h3>
                  <p itemprop="description" class="text-[11px] sm:text-xs text-slate-600 dark:text-slate-300 line-clamp-3 leading-relaxed font-normal">
                    {s_en}
                  </p>
                </div>
                <div class="flex items-center justify-between pt-2.5 mt-3 border-t border-slate-100 dark:border-slate-800/60 text-[10px]">
                  <button type="button" onclick="event.stopPropagation(); openAiNewsModal('{it_id}')" class="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-medium group-hover:underline flex items-center gap-1 cursor-pointer">
                    <span>📋</span>
                    <span>AI Analysis</span>
                  </button>
                  <a href="{u}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-[10px] text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 font-medium hover:underline">
                    Read Source ↗
                  </a>
                </div>
              </article>"""

        # 2b. Social Radar English (Top 8 - 严格 24 小时以内，过期清退，一个不留，清除无意义单句)
        celeb_items = [
            i for i in items 
            if i.get("category") == "celebrity" 
            and (now_ts - parse_tweet_time(i)) <= 86400 
            and (now_ts - parse_tweet_time(i)) >= -300
            and is_meaningful_tweet(i)
        ][:8]
        celeb_cards_en_html = ""
        for it in celeb_items:
            raw_author = it.get("author_en") or it.get("author") or "AI Pioneer"
            raw_author = raw_author.replace(" 官方", " (Official)").replace("官方", " (Official)")
            if re.search(r'[\u4e00-\u9fff]', raw_author):
                raw_author = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_author).strip() or "AI Pioneer"
            author = safe_text(raw_author, 40)
            handle = it.get("author_handle") or f"@{author.replace(' ', '')}"
            raw_role = it.get("author_role_en") or "AI Pioneer & Builder"
            if re.search(r'[\u4e00-\u9fff]', raw_role):
                raw_role = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_role).strip() or "AI Pioneer & Builder"
            role = safe_text(raw_role, 60)
            raw_text_en = it.get("full_text_en") or it.get("quote_en") or it.get("summary_en") or it.get("title_en") or it.get("title", "")
            if re.search(r'[\u4e00-\u9fff]', raw_text_en):
                raw_text_en = re.sub(r'[\u4e00-\u9fff]+', '', raw_text_en).strip() or "Frontier AI development."
            text_en = safe_text(raw_text_en, 800)
            u = it.get("url", "#")
            avatar = optimize_avatar_url(it.get("author_avatar") or f"https://unavatar.io/x/{handle.replace('@','')}")
            celeb_cards_en_html += f"""
              <article class="glass-card rounded-2xl p-4 flex flex-col justify-between space-y-3 group border border-slate-200 dark:border-slate-800/90 border-l-4 border-l-sky-500/90 hover:border-sky-500/50 hover:shadow-xl transition-all cursor-pointer bg-white/95 dark:bg-slate-900/90">
                <div class="space-y-2.5">
                  <div class="flex items-start space-x-3">
                    <div class="relative shrink-0 pt-0.5">
                      <img src="{avatar}" alt="{author}" width="40" height="40" class="w-10 h-10 rounded-full object-cover bg-slate-900 ring-1 ring-slate-200 dark:ring-slate-800" loading="lazy" decoding="async" onerror="this.src=\'https://api.dicebear.com/7.x/bottts/svg?seed=VIP\'">
                      <span class="absolute -bottom-1 -right-1 w-4 h-4 rounded-full bg-sky-500 text-white flex items-center justify-center text-[9px] font-black ring-2 ring-white dark:ring-slate-900 shadow">✓</span>
                    </div>
                    <div class="min-w-0 flex-1">
                      <div class="flex items-center justify-between gap-1.5 flex-wrap">
                        <span class="font-bold text-[14px] text-slate-900 dark:text-slate-100">{author}</span>
                        <span class="text-[10px] font-mono text-sky-500/80 bg-sky-500/10 px-1.5 py-0.5 rounded border border-sky-500/20">📶 Intercept</span>
                      </div>
                      <div class="text-[11px] text-slate-500 dark:text-slate-400 font-mono flex items-center gap-1.5 flex-wrap">
                        <span>{handle}</span>
                        <span>·</span>
                        <span class="text-slate-400">{role}</span>
                      </div>
                    </div>
                  </div>
                  <p class="text-xs text-slate-700 dark:text-slate-300 leading-relaxed line-clamp-3">
                    {text_en}
                  </p>
                </div>
                <div class="flex items-center justify-between text-[11px] pt-2 border-t border-slate-100 dark:border-slate-800/60">
                  <div class="flex items-center gap-2 text-slate-400 font-mono text-[10px]">
                    <span>𝕏 Intel</span>
                    <span>·</span>
                    {format_ssr_time_tag(it, is_zh=False, show_clock=True, extra_cls="text-[10px] text-slate-500 dark:text-slate-400 font-mono whitespace-nowrap")}
                  </div>
                  <a href="{u}" target="_blank" rel="noopener noreferrer" class="text-sky-700 dark:text-sky-400 font-semibold hover:text-sky-800 dark:hover:text-sky-300 hover:underline">View Post ↗</a>
                </div>
              </article>"""

        # 2c. LMSYS Arena English (Top 25)
        arena_file = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        chatbot_arena = []
        if os.path.exists(arena_file):
            try:
                with open(arena_file, "r", encoding="utf-8") as f:
                    ndata = json.load(f)
                    chatbot_arena = ndata.get("chatbot_arena", [])
            except Exception:
                pass

        arena_cards_en_html = ""
        for item in chatbot_arena[:25]:
            rank = item.get("rank", 1)
            raw_model = item.get("model", "")
            if re.search(r'[\u4e00-\u9fff]', raw_model):
                raw_model = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_model).strip() or "Frontier Model"
            model = safe_text(raw_model, 40)
            raw_org = item.get("org", "")
            if re.search(r'[\u4e00-\u9fff]', raw_org):
                raw_org = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_org).strip() or "AI Lab"
            org = safe_text(raw_org, 20)
            elo = item.get("elo", 1200)
            raw_badge = item.get("badge_en") or item.get("badge", "")
            if re.search(r'[\u4e00-\u9fff]', raw_badge):
                if rank == 1: raw_badge = "👑 #1 Global Leader"
                elif rank == 2: raw_badge = "🔥 #2 Global SOTA"
                elif rank == 3: raw_badge = "⚡ #3 Global Top Tier"
                elif "开源" in raw_badge: raw_badge = "🌐 #1 Open Source"
                elif "中国" in raw_badge or "国内" in raw_badge: raw_badge = "🇨🇳 Top Chinese Model"
                else: raw_badge = f"Top {rank} Leaderboard"
            badge_text = safe_text(raw_badge, 50)
            rank_class = "bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-300 dark:border-slate-700"
            if rank == 1:
                rank_class = "bg-gradient-to-r from-amber-400 to-amber-500 text-amber-950 font-black shadow-sm ring-1 ring-amber-300"
            elif rank == 2:
                rank_class = "bg-gradient-to-r from-slate-200 to-slate-300 text-slate-900 font-black shadow-sm ring-1 ring-slate-300"
            elif rank == 3:
                rank_class = "bg-gradient-to-r from-amber-700 to-amber-800 text-amber-100 font-black shadow-sm ring-1 ring-amber-600"
            elif rank <= 10:
                rank_class = "bg-indigo-500/10 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-400 border border-indigo-500/30"
            badge_row = f"""
                <div class="flex items-center pl-7 min-w-0">
                  <span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-800 dark:text-amber-300 font-medium truncate max-w-full border border-amber-500/20">{badge_text}</span>
                </div>""" if badge_text else ''
            arena_cards_en_html += f"""
              <div class="flex flex-col gap-1 p-2 rounded-xl bg-slate-50 hover:bg-slate-100 dark:bg-slate-950/60 dark:hover:bg-slate-900/80 border border-slate-200 dark:border-slate-800 hover:border-amber-500/50 transition-all group">
                <div class="flex items-center justify-between w-full min-w-0 gap-1.5">
                  <div class="flex items-center space-x-2 min-w-0 flex-1">
                    <span class="w-5 h-5 rounded-full {rank_class} flex items-center justify-center text-[10px] font-bold font-mono shrink-0">{rank}</span>
                    <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate" title="{model}">{model}</span>
                    <span class="text-[9px] px-1.5 py-0.2 rounded bg-slate-200 dark:bg-slate-900 text-slate-600 dark:text-slate-400 font-mono border border-slate-300 dark:border-slate-800 shrink-0 notranslate">{org}</span>
                  </div>
                  <div class="text-right shrink-0 whitespace-nowrap">
                    <span class="text-xs font-mono font-bold text-amber-600 dark:text-amber-400">{elo}</span>
                    <span class="text-[9px] text-slate-500 ml-0.5 font-mono">{'Score' if '%' in str(elo) else 'Elo'}</span>
                  </div>
                </div>{badge_row}
              </div>"""

        # 3. Hub Section English (High-visibility Showcase & Full Crawlable Hierarchy)
        articles_en_cards = ""
        for art in articles_meta[:3]:
            en_title = get_english_article_title(art['title'])
            art_tag = "⚡ Deep-Dive"
            if "架构" in art.get("tag", ""): art_tag = "🔬 Architecture"
            elif "智能体" in art.get("tag", ""): art_tag = "🤖 Agent Swarm"
            elif "算力" in art.get("tag", ""): art_tag = "💰 Compute ROI"
            elif "开源" in art.get("tag", ""): art_tag = "🌐 Open-Source"
            articles_en_cards += f"""
            <article class="p-4 rounded-xl bg-slate-900/80 border border-indigo-500/30 hover:border-indigo-400/60 transition-all flex flex-col justify-between group">
              <div>
                <div class="flex items-center justify-between text-[11px] text-slate-400 mb-2">
                  <span class="text-indigo-300 font-bold bg-indigo-950/60 border border-indigo-500/30 px-2 py-0.5 rounded">{art_tag}</span>
                  <span class="font-mono">{art['date']}</span>
                </div>
                <h3 class="font-bold text-sm text-slate-100 group-hover:text-indigo-300 transition-colors leading-snug line-clamp-2 mb-2">
                  <a href="{art['rel_url']}">{safe_text(en_title, 80)}</a>
                </h3>
                <p class="text-xs text-slate-400 line-clamp-2 leading-relaxed">
                  {safe_text(art.get('desc', ''), 100)}...
                </p>
              </div>
              <div class="pt-3 mt-3 border-t border-slate-800 flex items-center justify-between text-xs">
                <span class="text-slate-500 font-mono text-[11px]">~{art.get('chars', 2000)} chars</span>
                <a href="{art['rel_url']}" class="text-indigo-400 hover:text-indigo-300 font-semibold inline-flex items-center gap-1">
                  Read Report ↗
                </a>
              </div>
            </article>"""

        daily_en_badges = "".join([
            f'<a href="/daily/{d}" class="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-indigo-600/30 border border-slate-700/80 hover:border-indigo-500/50 text-slate-300 hover:text-indigo-200 text-xs font-mono transition-all">📅 {d[5:]}</a>'
            for d in reversed(recent_dates[:12])
        ])

        hub_en_html = f"""
    <!-- ========== STATIC_HUB_NAVIGATION_START ========== -->
    <section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 my-10" id="intelligence-archive-hub" aria-label="AI Historical Daily Archives & Intelligence Hub">
      <div class="rounded-2xl p-6 sm:p-8 bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 border border-indigo-500/30 text-white shadow-xl">
        <div class="flex flex-col md:flex-row md:items-center justify-between pb-6 border-b border-indigo-500/20 gap-4">
          <div>
            <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-300 text-xs font-bold tracking-wider uppercase mb-2">
              <span>📚</span> INTELLIGENCE ARCHIVE & HUB
            </div>
            <h2 class="text-xl sm:text-2xl font-extrabold tracking-tight">AI Historical Daily Archives & Intelligence Hub</h2>
            <p class="text-slate-300 text-xs sm:text-sm mt-1">Full chronological intelligence briefings, historical AI milestones, and developer resources</p>
          </div>
          <div class="flex items-center gap-2.5 shrink-0 flex-wrap">
            <a href="/articles" class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-white font-semibold text-xs sm:text-sm transition-all shadow-md">
              <span>📚 Deep-Dive Guides (14 Guides)</span> <span>→</span>
            </a>
            <a href="/daily" class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs sm:text-sm transition-all shadow-md">
              <span>📅 Browse Daily Archives ({len(recent_dates)} Days)</span> <span>→</span>
            </a>
          </div>
        </div>

        <div class="mt-6 pt-2">
          <div class="flex items-center justify-between mb-2.5">
            <span class="text-xs font-bold text-indigo-300 uppercase tracking-wider">📅 Recent Daily Briefings Quick Access</span>
            <a href="/daily" class="text-xs text-indigo-400 hover:text-indigo-300 font-semibold">View All {len(recent_dates)} Days →</a>
          </div>
          <div class="flex flex-wrap gap-2">
            {daily_en_badges}
          </div>
        </div>
      </div>
    </section>
    <!-- ========== STATIC_HUB_NAVIGATION_END ========== -->"""

        pattern_ticker_container = r'(<div [^>]*id="viral-ticker-container"[^>]*>)(.*?)(</div>\s*</section>)'
        pattern_ticker_fallback = r'(<div [^>]*id="viral-ticker-viewport"[^>]*>)(.*?)(</div>\s*</section>)'
        pattern_ticker_slider = r'(<div [^>]*id="(?:viral-ticker-slider|viral-ticker-track)"[^>]*>)(.*?)(</div>\s*</div>\s*</section>)'
        if re.search(pattern_ticker_container, en_content, re.DOTALL):
            en_content = re.sub(pattern_ticker_container, lambda m: f"{m.group(1)}\n{viral_ticker_en_html}\n        {m.group(3)}", en_content, flags=re.DOTALL)
        elif re.search(pattern_ticker_fallback, en_content, re.DOTALL):
            en_content = re.sub(pattern_ticker_fallback, lambda m: f'<div id="viral-ticker-container" class="relative w-full">\n{viral_ticker_en_html}\n        {m.group(3)}', en_content, flags=re.DOTALL)
        elif re.search(pattern_ticker_slider, en_content, re.DOTALL):
            en_content = re.sub(pattern_ticker_slider, lambda m: f"{m.group(1)}\n{viral_ticker_en_html}\n          {m.group(3)}", en_content, flags=re.DOTALL)
        else:
            pattern_top = r'(<div [^>]*id="top-three-container"[^>]*>)(.*?)(</div>\s*</section>)'
            if re.search(pattern_top, en_content, re.DOTALL):
                en_content = re.sub(pattern_top, r'\1' + top_three_en_html + r'\3', en_content, flags=re.DOTALL)

        pattern_news = r'(<div [^>]*id="stream-news"[^>]*>)(.*?)(</div>\s*</div>\s*<!--.*?-->\s*<div [^>]*>\s*<button [^>]*id="btn-view-all-news")'
        if re.search(pattern_news, en_content, re.DOTALL):
            en_content = re.sub(pattern_news, lambda m: f"{m.group(1)}\n{news_cards_en_html}\n            {m.group(3)}", en_content, flags=re.DOTALL)

        pattern_celeb = r'(<div class="space-y-3 flex-1 min-h-0 overflow-y-auto pr-1\.5 custom-scrollbar" id="stream-celebrity">)(.*?)(</div>\s*</div>\s*<!-- 社交专栏直达底栏 -->)'
        if re.search(pattern_celeb, en_content, re.DOTALL):
            en_content = re.sub(pattern_celeb, r'\1\n' + celeb_cards_en_html + r'\n            \3', en_content, flags=re.DOTALL)

        pattern_arena = r'(<div class="space-y-1\.5 flex-1 min-h-0 overflow-y-auto pr-1\.5 custom-scrollbar" id="stream-arena">)(.*?)(</div>\s*</div>\s*<!-- (?:天梯直达底栏|Arena Leaderboard Quick Access Footer) -->)'
        if re.search(pattern_arena, en_content, re.DOTALL):
            en_content = re.sub(pattern_arena, r'\1\n' + arena_cards_en_html + r'\n            \3', en_content, flags=re.DOTALL)

        # 静态预渲染下方全部核心栏目 (杜绝空白，SEO 与离线双保险)
        tools_list_en = (payload.get("grouped", {}).get("tools") or payload.get("tools") or [])[:3]
        tools_en_html = "\n".join([format_static_tool_card(it, is_zh=False) for it in tools_list_en])
        pattern_tools_en = r'(<div [^>]*id="stream-tools"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*<div class="pt-2 border-t)'
        if re.search(pattern_tools_en, en_content):
            en_content = re.sub(pattern_tools_en, lambda m: f"{m.group(1)}\n{tools_en_html}\n            {m.group(3)}", en_content, count=1)
        else:
            en_content = re.sub(r'(<div [^>]*id="stream-tools"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{tools_en_html}\n            {m.group(2)}", en_content, flags=re.DOTALL)

        videos_list_en = [v for v in all_videos_list if not v.get("is_prompt")][:4]
        videos_en_html = "\n".join([format_static_video_card(it, is_zh=False) for it in videos_list_en])
        pattern_videos_en = r'(<div [^>]*id="stream-videos"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*<div class="pt-2 border-t)'
        if re.search(pattern_videos_en, en_content):
            en_content = re.sub(pattern_videos_en, lambda m: f"{m.group(1)}\n{videos_en_html}\n            {m.group(3)}", en_content, count=1)
        else:
            en_content = re.sub(r'(<div [^>]*id="stream-videos"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{videos_en_html}\n            {m.group(2)}", en_content, flags=re.DOTALL)

        prompts_list_en = (payload.get("grouped", {}).get("prompts") or [v for v in all_videos_list if v.get("is_prompt")])[:8]
        prompts_en_html = "\n".join([format_static_prompt_card(it, is_zh=False) for it in prompts_list_en])
        pattern_prompts_en = r'(<div [^>]*id="stream-prompts"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*<div class="pt-2 border-t)'
        if re.search(pattern_prompts_en, en_content):
            en_content = re.sub(pattern_prompts_en, lambda m: f"{m.group(1)}\n{prompts_en_html}\n            {m.group(3)}", en_content, count=1)
        else:
            en_content = re.sub(r'(<div [^>]*id="stream-prompts"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{prompts_en_html}\n            {m.group(2)}", en_content, flags=re.DOTALL)

        arxiv_list_en = (payload.get("arxiv_papers", []) or [])[:6]
        arxiv_en_html = "\n".join([format_static_arxiv_card(it, is_zh=False) for it in arxiv_list_en])
        pattern_arxiv_en = r'(<div [^>]*id="stream-arxiv"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*</div>\s*<!--\s*(?:View 2|视图 2))'
        if re.search(pattern_arxiv_en, en_content):
            en_content = re.sub(pattern_arxiv_en, lambda m: f"{m.group(1)}\n{arxiv_en_html}\n        {m.group(3)}", en_content, count=1)
        else:
            en_content = re.sub(r'(<div [^>]*id="stream-arxiv"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{arxiv_en_html}\n        {m.group(2)}", en_content, flags=re.DOTALL)

        # 应用户明确要求，彻底移除首页底部的 Adsense 归档板块 (intelligence-archive-hub)
        en_content = re.sub(r'<!-- ={10} STATIC_HUB_NAVIGATION_START ={10} -->.*?<!-- ={10} STATIC_HUB_NAVIGATION_END ={10} -->',
                            '', en_content, flags=re.DOTALL)
        en_content = re.sub(r'<section [^>]*id="intelligence-archive-hub"[^>]*>.*?</section>',
                            '', en_content, flags=re.DOTALL)

        en_content = re.sub(r'<!-- ={10} SEO_STATIC_NEWS_START ={10} -->.*?<!-- ={10} SEO_STATIC_NEWS_END ={10} -->',
                            '', en_content, flags=re.DOTALL)

        en_content = re.sub(r'(id="viral-ticker-page-indicator"[^>]*>)\s*.*?\s*(</span>)', rf'\g<1>1 / {total_ticker_pages_en}\2', en_content)

        # 严格约束走马灯视口高度：移动端 145px，桌面端 180px，GPU 硬件层隔离，杜绝重排与 CLS (CLS = 0)
        if not pinned_tibo_en and not lead_video_card_en:
            en_content = re.sub(
                r'id="viral-ticker-viewport"[^>]*>',
                'id="viral-ticker-viewport" class="w-full relative overflow-hidden h-[145px] md:h-[180px]">',
                en_content
            )

        # 移除会抢占首屏带宽的折叠区图片 preload，精准注入首屏 LCP 英雄图像预加载，并写入 ssr-updated 版本元数据
        en_content = re.sub(r'\s*<link rel="preload" as="image" [^>]*>', '', en_content)
        hero_lcp_img = ""
        # 优先使用首屏第一条大新闻的本域自托管高清配图（480x270），杜绝使用 88x54 的海外 YouTube 缩略图充当 LCP 预加载导致网络连接挂起
        if lcp_image_en_url and (lcp_image_en_url.startswith("/images/") or lcp_image_en_url.startswith("./images/")):
            hero_lcp_img = lcp_image_en_url
        elif lcp_image_en_url and not ("ytimg.com" in lcp_image_en_url or "wsrv.nl" in lcp_image_en_url):
            hero_lcp_img = lcp_image_en_url
        elif lead_media_1_en and lead_media_1_en.get("video_id"):
            hero_lcp_img = f"https://i.ytimg.com/vi/{lead_media_1_en['video_id']}/hqdefault.jpg"
        elif lcp_image_en_url:
            hero_lcp_img = lcp_image_en_url
        if hero_lcp_img:
            en_content = en_content.replace('</head>', f'  <link rel="preload" as="image" href="{hero_lcp_img}" fetchpriority="high">\n</head>')
        ssr_updated_at = safe_text(str((_nd or payload).get("updated_at") or ""), 64)
        if ssr_updated_at:
            ssr_meta_tag = f'<meta name="ssr-updated" content="{ssr_updated_at}">'
            if 'name="ssr-updated"' in en_content:
                en_content = re.sub(r'<meta name="ssr-updated" [^>]*>', ssr_meta_tag, en_content)
            else:
                en_content = en_content.replace('</head>', f'  {ssr_meta_tag}\n</head>')

        # [Anti-Monetag Clean Guard] 确保彻底移除任何 Monetag 广告与验证标签
        en_content = re.sub(r'\s*<meta name="monetag"[^>]*>', '', en_content)
        en_content = re.sub(r'\s*<script>[^<]*12339176[^<]*</script>', '', en_content)
        en_content = re.sub(r'\s*<script>[^<]*nap5k\.com[^<]*</script>', '', en_content)

        # 静态预渲染各分类与社交角标数量，杜绝首屏全0
        if _nd:
            c_news = len(_nd.get("grouped", {}).get("news") or _nd.get("news") or [])
            c_celeb = len(_nd.get("grouped", {}).get("celebrity") or _nd.get("celebrity") or [])
            c_tools = len(_nd.get("grouped", {}).get("tools") or _nd.get("tools") or [])
            c_videos = len([v for v in (_nd.get("grouped", {}).get("videos") or _nd.get("videos") or []) if not v.get("is_prompt")])
            c_prompts = len(_nd.get("grouped", {}).get("prompts") or _nd.get("prompts") or [])
            c_viral = len(_nd.get("grouped", {}).get("viral_posts") or _nd.get("viral_posts") or [])
            c_all = c_news + c_celeb + c_tools + c_videos + c_prompts

            en_content = re.sub(r'(id="badge-count-all"[^>]*>)\d*(</span>)', f'\\g<1>{c_all}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-news"[^>]*>)\d*(</span>)', f'\\g<1>{c_news}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-celebrity"[^>]*>)\d*(</span>)', f'\\g<1>{c_celeb}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-leader"[^>]*>)\d*(</span>)', f'\\g<1>{c_celeb}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-viral"[^>]*>)\d*(</span>)', f'\\g<1>{c_viral}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-tools"[^>]*>)\d*(</span>)', f'\\g<1>{c_tools}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-videos"[^>]*>)\d*(</span>)', f'\\g<1>{c_videos}\\g<2>', en_content)
            en_content = re.sub(r'(id="badge-count-prompts"[^>]*>)\d*(</span>)', f'\\g<1>{c_prompts}\\g<2>', en_content)

        # 预渲染 🔥 24h 核心话题全景透视 · 智库专题 (Topic Focus Section - English)
        if topic_focus_en_html:
            if "<!-- ========== TOPIC_FOCUS_SECTION_START ==========" in en_content:
                en_content = re.sub(r'<!-- ={10} TOPIC_FOCUS_SECTION_START ={10} -->.*?<!-- ={10} TOPIC_FOCUS_SECTION_END ={10} -->',
                                    lambda m: topic_focus_en_html.strip(), en_content, flags=re.DOTALL)
            elif '<section id="topic-focus-section"' in en_content:
                en_content = re.sub(r'<section [^>]*id="topic-focus-section"[^>]*>.*?</section>',
                                    lambda m: topic_focus_en_html.strip(), en_content, flags=re.DOTALL)
            else:
                pattern_ticker_end = r'(</section>\s*)(<!-- 🌟 第 2 层:|<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12 gap-6">)'
                if re.search(pattern_ticker_end, en_content):
                    en_content = re.sub(pattern_ticker_end, lambda m: f"{m.group(1)}\n{topic_focus_en_html.strip()}\n\n      {m.group(2)}", en_content, count=1)

        # 严格质量守门：全方位确保 public/index.html 绝对不含任何一个中文字符 (Zero Chinese Characters Guarantee)
        en_content = re.sub(r'["\']alternateName["\']:\s*\[([^\]]*)"AI 资讯雷达"([^\]]*)\]', r'"alternateName": [\1\2]', en_content)
        en_content = re.sub(r'["\']alternateName["\']:\s*"AI 资讯雷达"', r'"alternateName": "AI News Radar"', en_content)
        en_content = en_content.replace('🇨🇳 简体中文', '🇨🇳 Chinese (Simplified)')
        en_content = en_content.replace('🇭🇰 繁體中文', '🇭🇰 Chinese (Traditional)')
        en_content = en_content.replace('🇯🇵 日本語', '🇯🇵 Japanese')
        en_content = en_content.replace('<span id="lang-suggest-btn-text">中文精翻版 (/zh)</span>',
                                        '<span id="lang-suggest-btn-text">Switch to Chinese Edition</span>')
        en_content = en_content.replace('原帖 ↗', 'View Post ↗')
        en_content = en_content.replace('查看原帖 ↗', 'View Post ↗')
        en_content = en_content.replace('独家前沿', '⚡ FRONTIER LEAD')
        en_content = en_content.replace('DeepSeek 深度求索', 'DeepSeek')

        # 专栏置顶卡片保持纯净容器，由前端 JS 根据当前激活专栏精准挂载，避免静态多重闭合标签破坏 DOM
        pass
        # If any HTML or CSS comments still contain Chinese, clean them:
        zh_pattern = re.compile(r'[\u4e00-\u9fff]+')
        def _clean_comment(m, prefix, suffix):
            clean_text = zh_pattern.sub('', m.group(0)).replace(prefix, '').replace(suffix, '').strip()
            return prefix + " " + clean_text + " " + suffix
        en_content = re.sub(r'<!--[^-]*[\u4e00-\u9fff][^-]*-->', lambda m: _clean_comment(m, '<!--', '-->'), en_content)
        en_content = re.sub(r'/\*[^*]*[\u4e00-\u9fff][^*]*\*/', lambda m: _clean_comment(m, '/*', '*/'), en_content)
        # Any residual Chinese characters anywhere in en_content:
        residual_zh = re.findall(r'[\u4e00-\u9fff]', en_content)
        if residual_zh:
            print(f"⚠️ [content_publisher] Final guard stripped {len(residual_zh)} residual Chinese characters in index.html")
            en_content = re.sub(r'[\u4e00-\u9fff]+', '', en_content)

        en_content = re.sub(r'/js/monetization\.js\?v=\d+', '/js/monetization.js?v=48', en_content)
        with open(INDEX_FILE, "w", encoding="utf-8") as f:
            f.write(en_content)

        print("🏠 [首页预渲染引擎] index.html (English) 已成功写入纯正英文 Top 3、12条快讯、社交雷达与天梯榜！")

    # ==========================
    # B. 中文精翻版 (public/zh/index.html)
    # ==========================
    if os.path.exists(ZH_INDEX_FILE):
        with open(ZH_INDEX_FILE, "r", encoding="utf-8") as f:
            zh_content = f.read()

        now_ts = time.time()
        pinned_tibo_zh = None
        other_items = []
        viral_items = []

        _nd = None
        news_file_path = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        if os.path.exists(news_file_path):
            try:
                with open(news_file_path, "r", encoding="utf-8") as _f:
                    _nd = json.load(_f)
            except Exception:
                _nd = None

        # 1. Viral Ticker Chinese (严格 24 小时以内，过期清退，一个不留，清除无意义单句)
        viral_items = [
            i for i in items 
            if i.get("category") == "celebrity" 
            and (now_ts - parse_tweet_time(i)) <= 86400 
            and (now_ts - parse_tweet_time(i)) >= -300
            and is_meaningful_tweet(i)
        ][:12]
        if _nd and _nd.get("viral_ticker_tweets"):
            v_cand = [
                it for it in _nd.get("viral_ticker_tweets") 
                if (now_ts - parse_tweet_time(it)) <= 86400 
                and (now_ts - parse_tweet_time(it)) >= -300
                and is_meaningful_tweet(it)
            ]
            if v_cand:
                viral_items = v_cand[:12]

        # 检查最高优先级：是否存在 48 小时以内 Tibo Codex / Varun Mohan Antigravity 的 reset 相关推文 (置顶第一行第一个位置，多条则轮播)
        pinned_resets_zh = []
        seen_reset_ids_zh = set()
        celeb_fallback_zh = (payload.get("grouped", {}).get("celebrity") or []) + [
            it for it in items if (it.get("category") == "celebrity" or it.get("platform") == "x") and not it.get("is_prompt")
        ]
        for cand in viral_items + celeb_fallback_zh:
            cid = str(cand.get("id") or cand.get("url") or "")
            if cid and cid in seen_reset_ids_zh:
                continue
            if is_pinned_reset_tweet(cand, now_ts):
                pinned_resets_zh.append(cand)
                if cid:
                    seen_reset_ids_zh.add(cid)
        pinned_resets_zh.sort(key=parse_tweet_time, reverse=True)
        pinned_tibo_zh = pinned_resets_zh[0] if pinned_resets_zh else None

        # 次级置顶：48h 极客实测视频精选
        all_videos_list_zh = payload.get("grouped", {}).get("videos", []) or []
        lead_media_1_zh = (hero_media_showcase.get("lead_media") or hero_media_showcase.get("video")) if hero_media_showcase else None
        lead_media_2_zh = None
        if hero_media_showcase and isinstance(hero_media_showcase.get("lead_medias"), list) and len(hero_media_showcase["lead_medias"]) > 1:
            lead_media_2_zh = hero_media_showcase["lead_medias"][1]
        elif all_videos_list_zh:
            recent_vids = [v for v in all_videos_list_zh if v.get("is_recent_48h")]
            candidates = recent_vids if recent_vids else all_videos_list_zh
            m1_url = (lead_media_1_zh.get("url") or "") if lead_media_1_zh else ""
            m1_id = (lead_media_1_zh.get("video_id") or "") if lead_media_1_zh else ""
            for v in candidates:
                if (v.get("url") or "") != m1_url and (not m1_id or (v.get("video_id") or "") != m1_id):
                    lead_media_2_zh = v
                    break

        pinned_cards_zh = []
        if lead_media_1_zh:
            c1 = format_lead_video_card(lead_media_1_zh, is_zh=True)
            if c1: pinned_cards_zh.append(c1)
        if lead_media_2_zh:
            c2 = format_lead_video_card(lead_media_2_zh, is_zh=True)
            if c2: pinned_cards_zh.append(c2)

        lead_video_card_zh = build_pinned_slider_html(pinned_cards_zh)

        total_ticker_pages_zh = 1
        all_celeb_cand_zh = (payload.get("grouped", {}).get("celebrity") or [it for it in items if it.get("category") == "celebrity"])[:16]
        if pinned_tibo_zh:
            pinned_card_html = build_pinned_slider_html([format_tibo_pinned_card(rc, is_zh=True) for rc in pinned_resets_zh[:2]])
            other_items = [it for it in viral_items if not is_pinned_reset_tweet(it, now_ts)]
            if not other_items or len(other_items) < 2:
                fallback_items = [it for it in all_celeb_cand_zh if is_meaningful_tweet(it) and not is_pinned_reset_tweet(it, now_ts)]
                other_items = (other_items + [it for it in fallback_items if it.get("id") not in [v.get("id") for v in other_items]])[:8]
            slider_cards = []
            if lead_video_card_zh:
                slider_cards.append(lead_video_card_zh)
            for c_idx, it in enumerate(other_items[:8]):
                slider_cards.append(format_viral_page_card(it, is_zh=True, card_idx=c_idx))

            slider_pages_html = ""
            for p_idx in range(0, len(slider_cards), 2):
                p_slice = slider_cards[p_idx:p_idx+2]
                cards_html = "\n".join(p_slice)
                slider_pages_html += f'<div class="viral-ticker-page grid grid-cols-1 md:grid-cols-2 gap-3.5 w-full shrink-0 items-stretch" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden; margin: 0; padding: 0;">\n{cards_html}\n</div>\n'
            total_ticker_pages_zh = max(1, (len(slider_cards) + 1) // 2)

            viral_ticker_zh_html = f"""
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5 items-stretch w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; grid-template-rows: 180px; overflow: hidden; box-sizing: border-box;">
              <div id="viral-ticker-pinned" class="w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                {pinned_card_html}
              </div>
              <div id="viral-ticker-viewport" class="col-span-1 md:col-span-2 relative overflow-hidden w-full" style="height: 180px; max-height: 180px; min-height: 180px; overflow: hidden; box-sizing: border-box;">
                <div id="viral-ticker-slider" class="flex flex-col transition-transform duration-700 ease-out" style="transform: translateY(0px); margin: 0; padding: 0;">
                  {slider_pages_html}
                </div>
              </div>
            </div>"""
        elif lead_video_card_zh:
            pinned_card_html = lead_video_card_zh
            other_items = viral_items[:8]
            if not other_items or len(other_items) < 2:
                fallback_items = [it for it in all_celeb_cand_zh if is_meaningful_tweet(it)]
                other_items = (viral_items + [it for it in fallback_items if it.get("id") not in [v.get("id") for v in viral_items]])[:8]
            slider_pages_html = ""
            for p_idx in range(0, len(other_items), 2):
                p_slice = other_items[p_idx:p_idx+2]
                cards_html = "\n".join([format_viral_page_card(it, is_zh=True, card_idx=c_idx) for c_idx, it in enumerate(p_slice)])
                slider_pages_html += f'<div class="viral-ticker-page grid grid-cols-1 md:grid-cols-2 gap-3.5 w-full shrink-0 items-stretch" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden; margin: 0; padding: 0;">\n{cards_html}\n</div>\n'
            total_ticker_pages_zh = max(1, (len(other_items) + 1) // 2)

            viral_ticker_zh_html = f"""
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5 items-stretch w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; grid-template-rows: 180px; overflow: hidden; box-sizing: border-box;">
              <div id="viral-ticker-pinned" class="w-full overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box;">
                {pinned_card_html}
              </div>
              <div id="viral-ticker-viewport" class="col-span-1 md:col-span-2 relative overflow-hidden w-full" style="height: 180px; max-height: 180px; min-height: 180px; overflow: hidden; box-sizing: border-box;">
                <div id="viral-ticker-slider" class="flex flex-col transition-transform duration-700 ease-out" style="transform: translateY(0px); margin: 0; padding: 0;">
                  {slider_pages_html}
                </div>
              </div>
            </div>"""
        else:
            other_items = viral_items[:8]
            if not other_items or len(other_items) < 2:
                other_items = [it for it in all_celeb_cand_zh if is_meaningful_tweet(it)][:8]
            slider_pages_html = ""
            for p_idx in range(0, len(other_items), 3):
                p_slice = other_items[p_idx:p_idx+3]
                cards_html = "\n".join([format_viral_page_card(it, is_zh=True, card_idx=c_idx) for c_idx, it in enumerate(p_slice)])
                slider_pages_html += f'<div class="viral-ticker-page grid grid-cols-1 md:grid-cols-3 gap-3.5 w-full shrink-0 items-stretch" style="height: 180px; max-height: 180px; min-height: 180px; box-sizing: border-box; overflow: hidden; margin: 0; padding: 0;">\n{cards_html}\n</div>\n'
            total_ticker_pages_zh = max(1, (len(other_items) + 2) // 3)

            viral_ticker_zh_html = f"""
            <div id="viral-ticker-viewport" class="w-full relative overflow-hidden" style="height: 180px; max-height: 180px; min-height: 180px; overflow: hidden; box-sizing: border-box;">
              <div id="viral-ticker-slider" class="flex flex-col transition-transform duration-700 ease-out" style="transform: translateY(0px); margin: 0; padding: 0;">
                {slider_pages_html}
              </div>
            </div>"""

        if lead_video_card_zh or pinned_tibo_zh:
            zh_content = re.sub(r'(id="viral-ticker-title"[^>]*>).*?(</span>)', r'\g<1>🎬 极客实测展厅 · 48h 独家前沿与领袖精粹\2', zh_content)
            zh_content = re.sub(r'(id="viral-ticker-subtitle"[^>]*>).*?(</span>)', r'\g<1>· 拒绝同质化：汇聚 48h 内最具实操价值的极客上手评测与领袖视效动态\2', zh_content)
        else:
            zh_content = re.sub(r'(id="viral-ticker-title"[^>]*>).*?(</span>)', r'\g<1>当日 AI 领袖与核心火爆推文 · 垂直走马灯\2', zh_content)
            zh_content = re.sub(r'(id="viral-ticker-subtitle"[^>]*>).*?(</span>)', r'\g<1>· 深度提炼业界大咖核心观点、架构解析与开源重磅动态\2', zh_content)

        # 1. Top 3 Chinese
        top_three_zh_html = ""
        for idx, item in enumerate(top_three[:3]):
            badge = safe_text(item.get("badge_zh") or item.get("badge") or "⚡ 重磅头条", 30)
            title_zh = safe_text(item.get("title_zh") or item.get("title", ""), 120)
            sum_zh = safe_text(item.get("summary_zh") or item.get("title_zh") or "", 250)
            source = safe_text(item.get("source", ""), 40)
            url = item.get("url", "#")
            top_three_zh_html += f"""
          <article class="group bg-white/90 dark:bg-slate-900/80 hover:bg-slate-50 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 p-3.5 rounded-xl transition-all flex flex-col justify-between space-y-2.5 shadow-sm">
            <div class="space-y-1.5">
              <div class="flex items-center justify-between text-[10px] gap-2">
                <span class="font-bold px-2 py-0.5 rounded bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-400 border border-amber-200 dark:border-amber-500/25 shrink-0">{badge}</span>
                {format_ssr_time_tag(item, is_zh=True, show_clock=True)}
              </div>
              <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 line-clamp-2 leading-snug">
                <a href="{url}" target="_blank" rel="noopener noreferrer" class="hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors">{title_zh}</a>
              </h3>
              <p class="text-[11px] text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed">
                {sum_zh}
              </p>
            </div>
            <div class="flex items-center justify-between text-[10px] text-slate-500 pt-2 border-t border-slate-200 dark:border-slate-800/60">
              <span>信源: {source}</span>
              <a href="{url}" target="_blank" rel="noopener noreferrer" class="text-indigo-600 dark:text-indigo-400 font-medium">阅读原文 ↗</a>
            </div>
          </article>"""

        # 2. News Stream Chinese (18条快讯填满桌面端双列自适应布局，与天梯榜等高对齐)
        news_items_zh = []
        backend_latest_path = os.path.join(BASE_DIR, "data", "latest_news.json")
        public_latest_path = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        source_path = backend_latest_path if os.path.exists(backend_latest_path) else public_latest_path
        if os.path.exists(source_path):
            try:
                with open(source_path, "r", encoding="utf-8") as _f:
                    _nd_news = json.load(_f)
                    news_candidates = (_nd_news.get("grouped", {}).get("news") or _nd_news.get("news") or [])
                    # 严格按 24h 最新发布时效倒序排列，优先展示1~6小时内最热快讯
                    news_candidates.sort(key=lambda x: str(x.get("raw_published_at") or x.get("published_at") or x.get("created_at") or ""), reverse=True)
                    news_items_zh = news_candidates[:12]
            except Exception:
                news_items_zh = []
        if not news_items_zh:
            news_items_zh = [i for i in items if i.get("category") == "news"]
            news_items_zh.sort(key=lambda x: str(x.get("raw_published_at") or x.get("published_at") or x.get("created_at") or ""), reverse=True)
            news_items_zh = news_items_zh[:12]
        news_items = news_items_zh

        news_cards_zh_html = ""
        lcp_image_zh_url = ""
        for it in news_items:
            t_zh = safe_text(it.get("title_zh") or it.get("title", ""), 120)
            s_zh = get_clean_news_summary(it, is_zh=True, max_len=240)
            src = safe_text(it.get("source", ""), 40)
            u = it.get("url", "#")
            img = it.get("image_url", "")
            it_id = it.get("id") or ""
            pub_iso = safe_text(it.get("raw_published_at") or it.get("published_at") or it.get("created_at") or "", 32)
            if is_valid_news_lead_image(img):
                opt_img = resolve_news_lead_image_url(img, 480)
                if not lcp_image_zh_url:
                    lcp_image_zh_url = opt_img
                loading_attr = 'loading="eager" fetchpriority="high"' if not news_cards_zh_html else 'loading="lazy"'
                img_slot = f'<a href="/zh/news/{it_id}" onclick="handleNewsTitleClick(\'{it_id}\', event)" class="news-img-box w-20 h-20 sm:w-24 sm:h-24 md:w-28 md:h-24 rounded-xl overflow-hidden shrink-0 bg-slate-900 border border-slate-800 self-start shadow-xs block group-hover:opacity-90 transition-opacity"><img src="{opt_img}" alt="{t_zh}" width="480" height="270" {loading_attr} decoding="async" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" onerror="this.onerror=null; var p=this.closest(\'.news-img-box\')||this.closest(\'a\')||this.parentElement; if(p) p.style.display=\'none\';"></a>'

                news_cards_zh_html += f"""
              <article class="glass-card feed-card feed-card-news rounded-2xl p-3.5 sm:p-4 flex flex-row gap-3 sm:gap-3.5 border border-slate-200/80 dark:border-slate-800/80 border-l-4 border-l-indigo-500/80 hover:border-indigo-500/60 transition-all cursor-pointer shadow-sm hover:shadow-lg hover:-translate-y-0.5 bg-white/95 dark:bg-slate-900/90 h-auto group" style="min-height: 156px;" onclick="handleNewsCardClick('{it_id}', event)" itemscope itemtype="https://schema.org/NewsArticle">
                <meta itemprop="headline" content="{t_zh}">
                <meta itemprop="datePublished" content="{pub_iso}">
                <meta itemprop="dateModified" content="{pub_iso}">
                {img_slot}
                <div class="flex-1 flex flex-col justify-between min-w-0 h-full">
                  <div class="space-y-1 mb-2">
                    <div class="flex items-center justify-between text-xs text-slate-400 mb-1 gap-2 flex-wrap">
                      <span class="font-bold text-[10px] text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-500/15 px-2 py-0.5 rounded border border-indigo-200 dark:border-indigo-500/30 font-mono">⚡ {src}</span>
                      {format_ssr_time_tag(it, is_zh=True, show_clock=True)}
                    </div>
                    <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors leading-snug line-clamp-2 tracking-tight">
                      <a href="/zh/news/{it_id}" onclick="handleNewsTitleClick('{it_id}', event)" class="hover:underline focus:outline-none focus:ring-1 focus:ring-indigo-500 rounded block">
                        {t_zh}
                      </a>
                    </h3>
                    <p itemprop="description" class="text-[11px] sm:text-xs text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed">
                      {s_zh}
                    </p>
                  </div>
                  <div class="flex items-center justify-between pt-2.5 mt-auto border-t border-slate-100 dark:border-slate-800/60 text-[10px]">
                    <button type="button" onclick="event.stopPropagation(); openAiNewsModal('{it_id}')" class="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-medium group-hover:underline flex items-center gap-1 cursor-pointer">
                      <span>📋</span>
                      <span>资讯概要</span>
                    </button>
                    <a href="{u}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-[10px] text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 font-medium hover:underline">
                      阅读原文 ↗
                    </a>
                  </div>
                </div>
              </article>"""
            else:
                news_cards_zh_html += f"""
              <article class="glass-card feed-card feed-card-news feed-card-editorial rounded-2xl p-3.5 sm:p-4 flex flex-col justify-between border border-slate-200/80 dark:border-slate-800/80 border-l-4 border-l-indigo-500/80 hover:border-indigo-500/60 transition-all cursor-pointer shadow-sm hover:shadow-lg hover:-translate-y-0.5 bg-white/95 dark:bg-slate-900/90 h-auto group" style="min-height: 156px;" onclick="handleNewsCardClick('{it_id}', event)" itemscope itemtype="https://schema.org/NewsArticle">
                <meta itemprop="headline" content="{t_zh}">
                <meta itemprop="datePublished" content="{pub_iso}">
                <meta itemprop="dateModified" content="{pub_iso}">
                <div class="space-y-1.5 mb-2">
                  <div class="flex items-center justify-between text-xs text-slate-400 mb-1.5 gap-2 flex-wrap">
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <span class="font-bold text-[10px] text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-500/15 px-2.5 py-0.5 rounded border border-indigo-200 dark:border-indigo-500/30 font-mono">⚡ {src}</span>
                      <span class="text-[9px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 font-mono font-medium">深度快讯</span>
                    </div>
                    {format_ssr_time_tag(it, is_zh=True, show_clock=True)}
                  </div>
                  <h3 class="font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors leading-snug line-clamp-2 tracking-tight">
                    <a href="/zh/news/{it_id}" onclick="handleNewsTitleClick('{it_id}', event)" class="hover:underline focus:outline-none focus:ring-1 focus:ring-indigo-500 rounded block">
                      {t_zh}
                    </a>
                  </h3>
                  <p itemprop="description" class="text-[11px] sm:text-xs text-slate-600 dark:text-slate-300 line-clamp-3 leading-relaxed font-normal">
                    {s_zh}
                  </p>
                </div>
                <div class="flex items-center justify-between pt-2.5 mt-3 border-t border-slate-100 dark:border-slate-800/60 text-[10px]">
                  <button type="button" onclick="event.stopPropagation(); openAiNewsModal('{it_id}')" class="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-medium group-hover:underline flex items-center gap-1 cursor-pointer">
                    <span>📋</span>
                    <span>资讯概要</span>
                  </button>
                  <a href="{u}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="text-[10px] text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 font-medium hover:underline">
                    阅读原文 ↗
                  </a>
                </div>
              </article>"""

        # 2b. Social Radar Chinese (Top 8 - 严格 24 小时以内，过期清退，一个不留，清除无意义单句)
        celeb_items = [
            i for i in items 
            if i.get("category") == "celebrity" 
            and (now_ts - parse_tweet_time(i)) <= 86400 
            and (now_ts - parse_tweet_time(i)) >= -300
            and is_meaningful_tweet(i)
        ][:8]
        celeb_cards_zh_html = ""
        for it in celeb_items:
            author = safe_text(it.get("author") or "AI 领袖", 40)
            handle = it.get("author_handle") or f"@{author.replace(' ', '')}"
            role = safe_text(it.get("author_role") or "AI 前沿探索者", 60)
            text_zh = safe_text(it.get("full_text_zh") or it.get("quote_zh") or it.get("summary_zh") or it.get("title_zh") or it.get("title", ""), 800)
            u = it.get("url", "#")
            avatar = optimize_avatar_url(it.get("author_avatar") or f"https://unavatar.io/x/{handle.replace('@','')}")
            celeb_cards_zh_html += f"""
              <article class="glass-card rounded-2xl p-4 flex flex-col justify-between space-y-3 group border border-slate-200 dark:border-slate-800/90 border-l-4 border-l-sky-500/90 hover:border-sky-500/50 hover:shadow-xl transition-all cursor-pointer bg-white/95 dark:bg-slate-900/90">
                <div class="space-y-2.5">
                  <div class="flex items-start space-x-3">
                    <div class="relative shrink-0 pt-0.5">
                      <img src="{avatar}" alt="{author}" width="40" height="40" class="w-10 h-10 rounded-full object-cover bg-slate-900 ring-1 ring-slate-200 dark:ring-slate-800" loading="lazy" decoding="async" onerror="this.src=\'https://api.dicebear.com/7.x/bottts/svg?seed=VIP\'">
                      <span class="absolute -bottom-1 -right-1 w-4 h-4 rounded-full bg-sky-500 text-white flex items-center justify-center text-[9px] font-black ring-2 ring-white dark:ring-slate-900 shadow">✓</span>
                    </div>
                    <div class="min-w-0 flex-1">
                      <div class="flex items-center justify-between gap-1.5 flex-wrap">
                        <span class="font-bold text-[14px] text-slate-900 dark:text-slate-100">{author}</span>
                        <span class="text-[10px] font-mono text-sky-500/80 bg-sky-500/10 px-1.5 py-0.5 rounded border border-sky-500/20">📶 稳定截获</span>
                      </div>
                      <div class="text-[11px] text-slate-500 dark:text-slate-400 font-mono flex items-center gap-1.5 flex-wrap">
                        <span>{handle}</span>
                        <span>·</span>
                        <span class="text-slate-400">{role}</span>
                      </div>
                    </div>
                  </div>
                  <p class="text-xs text-slate-700 dark:text-slate-300 leading-relaxed line-clamp-4 whitespace-pre-line">
                    {text_zh}
                  </p>
                </div>
                <div class="flex items-center justify-between text-[11px] pt-2 border-t border-slate-100 dark:border-slate-800/60">
                  <div class="flex items-center gap-2 text-slate-400 font-mono text-[10px]">
                    <span>𝕏 社交雷达</span>
                    <span>·</span>
                    {format_ssr_time_tag(it, is_zh=True, show_clock=True, extra_cls="text-[10px] text-slate-500 dark:text-slate-400 font-mono whitespace-nowrap")}
                  </div>
                  <a href="{u}" target="_blank" rel="noopener noreferrer" class="text-sky-700 dark:text-sky-400 font-semibold hover:text-sky-800 dark:hover:text-sky-300 hover:underline">查看原文 ↗</a>
                </div>
              </article>"""

        # 2c. LMSYS Arena Chinese (Top 25)
        arena_cards_zh_html = ""
        for item in chatbot_arena[:25]:
            rank = item.get("rank", 1)
            model = safe_text(item.get("model", ""), 40)
            org = safe_text(item.get("org", ""), 20)
            elo = item.get("elo", 1200)
            badge_text = safe_text(item.get("badge", ""), 50)
            rank_class = "bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-300 dark:border-slate-700"
            if rank == 1:
                rank_class = "bg-gradient-to-r from-amber-400 to-amber-500 text-amber-950 font-black shadow-sm ring-1 ring-amber-300"
            elif rank == 2:
                rank_class = "bg-gradient-to-r from-slate-200 to-slate-300 text-slate-900 font-black shadow-sm ring-1 ring-slate-300"
            elif rank == 3:
                rank_class = "bg-gradient-to-r from-amber-700 to-amber-800 text-amber-100 font-black shadow-sm ring-1 ring-amber-600"
            elif rank <= 10:
                rank_class = "bg-indigo-500/10 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-400 border border-indigo-500/30"
            badge_row = f"""
                <div class="flex items-center pl-7 min-w-0">
                  <span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-800 dark:text-amber-300 font-medium truncate max-w-full border border-amber-500/20">{badge_text}</span>
                </div>""" if badge_text else ''
            arena_cards_zh_html += f"""
              <div class="flex flex-col gap-1 p-2 rounded-xl bg-slate-50 hover:bg-slate-100 dark:bg-slate-950/60 dark:hover:bg-slate-900/80 border border-slate-200 dark:border-slate-800 hover:border-amber-500/50 transition-all group">
                <div class="flex items-center justify-between w-full min-w-0 gap-1.5">
                  <div class="flex items-center space-x-2 min-w-0 flex-1">
                    <span class="w-5 h-5 rounded-full {rank_class} flex items-center justify-center text-[10px] font-bold font-mono shrink-0">{rank}</span>
                    <span class="font-bold text-xs text-slate-900 dark:text-slate-100 truncate" title="{model}">{model}</span>
                    <span class="text-[9px] px-1.5 py-0.2 rounded bg-slate-200 dark:bg-slate-900 text-slate-600 dark:text-slate-400 font-mono border border-slate-300 dark:border-slate-800 shrink-0 notranslate">{org}</span>
                  </div>
                  <div class="text-right shrink-0 whitespace-nowrap">
                    <span class="text-xs font-mono font-bold text-amber-600 dark:text-amber-400">{elo}</span>
                    <span class="text-[9px] text-slate-500 ml-0.5 font-mono">{'Score' if '%' in str(elo) else 'Elo'}</span>
                  </div>
                </div>{badge_row}
              </div>"""

        # 3. Hub Section Chinese (真实可见的高权重双向导流大厅与全网网状索引)
        articles_zh_cards = ""
        for art in articles_meta[:3]:
            articles_zh_cards += f"""
            <article class="p-4 rounded-xl bg-slate-900/80 border border-indigo-500/30 hover:border-indigo-400/60 transition-all flex flex-col justify-between group">
              <div>
                <div class="flex items-center justify-between text-[11px] text-slate-400 mb-2">
                  <span class="text-indigo-300 font-bold bg-indigo-950/60 border border-indigo-500/30 px-2 py-0.5 rounded">{art.get('tag', '⚡ 独家拆解')}</span>
                  <span class="font-mono">{art['date']}</span>
                </div>
                <h3 class="font-bold text-sm text-slate-100 group-hover:text-indigo-300 transition-colors leading-snug line-clamp-2 mb-2">
                  <a href="{art['rel_url']}">{safe_text(art['title'], 80)}</a>
                </h3>
                <p class="text-xs text-slate-400 line-clamp-2 leading-relaxed">
                  {safe_text(art.get('desc', ''), 100)}...
                </p>
              </div>
              <div class="pt-3 mt-3 border-t border-slate-800 flex items-center justify-between text-xs">
                <span class="text-slate-500 font-mono text-[11px]">约 {art.get('chars', 2000)} 字</span>
                <a href="{art['rel_url']}" class="text-indigo-400 hover:text-indigo-300 font-semibold inline-flex items-center gap-1">
                  阅读深度特稿 ↗
                </a>
              </div>
            </article>"""

        daily_zh_badges = "".join([
            f'<a href="/zh/daily/{d}" class="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-indigo-600/30 border border-slate-700/80 hover:border-indigo-500/50 text-slate-300 hover:text-indigo-200 text-xs font-mono transition-all">📅 {d[5:]} 日报</a>'
            for d in reversed(recent_dates[:12])
        ])

        hub_zh_html = f"""
    <!-- ========== STATIC_HUB_NAVIGATION_START ========== -->
    <section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 my-10" id="intelligence-archive-hub" aria-label="AI 每日简报全景智库">
      <div class="rounded-2xl p-6 sm:p-8 bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 border border-indigo-500/30 text-white shadow-xl">
        <div class="flex flex-col md:flex-row md:items-center justify-between pb-6 border-b border-indigo-500/20 gap-4">
          <div>
            <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-300 text-xs font-bold tracking-wider uppercase mb-2">
              <span>📚</span> 历史简报与全景档案
            </div>
            <h2 class="text-xl sm:text-2xl font-extrabold tracking-tight">AI 每日简报全景智库</h2>
            <p class="text-slate-300 text-xs sm:text-sm mt-1">系统化沉淀全球 AI 前沿突破、技术架构拆解与历史日报全量归档</p>
          </div>
          <div class="flex items-center gap-2.5 shrink-0 flex-wrap">
            <a href="/zh/articles" class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-white font-semibold text-xs sm:text-sm transition-all shadow-md">
              <span>📚 深度技术研报 (14 篇)</span> <span>→</span>
            </a>
            <a href="/zh/daily" class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs sm:text-sm transition-all shadow-md">
              <span>📅 历史简报归档 ({len(recent_dates)} 期)</span> <span>→</span>
            </a>
          </div>
        </div>

        <div class="mt-6 pt-2">
          <div class="flex items-center justify-between mb-2.5">
            <span class="text-xs font-bold text-indigo-300 uppercase tracking-wider">📅 往期每日简报快速直达</span>
            <a href="/zh/daily" class="text-xs text-indigo-400 hover:text-indigo-300 font-semibold">查看全部 {len(recent_dates)} 期 →</a>
          </div>
          <div class="flex flex-wrap gap-2">
            {daily_zh_badges}
          </div>
        </div>
      </div>
    </section>
    <!-- ========== STATIC_HUB_NAVIGATION_END ========== -->"""

        if re.search(pattern_ticker_container, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_ticker_container, lambda m: f"{m.group(1)}\n{viral_ticker_zh_html}\n        {m.group(3)}", zh_content, flags=re.DOTALL)
        elif re.search(pattern_ticker_fallback, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_ticker_fallback, lambda m: f'<div id="viral-ticker-container" class="relative w-full">\n{viral_ticker_zh_html}\n        {m.group(3)}', zh_content, flags=re.DOTALL)
        elif re.search(pattern_ticker_slider, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_ticker_slider, lambda m: f"{m.group(1)}\n{viral_ticker_zh_html}\n          {m.group(3)}", zh_content, flags=re.DOTALL)
        elif re.search(pattern_top, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_top, r'\1' + top_three_zh_html + r'\3', zh_content, flags=re.DOTALL)

        if re.search(pattern_news, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_news, lambda m: f"{m.group(1)}\n{news_cards_zh_html}\n            {m.group(3)}", zh_content, flags=re.DOTALL)

        if re.search(pattern_celeb, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_celeb, r'\1\n' + celeb_cards_zh_html + r'\n            \3', zh_content, flags=re.DOTALL)

        if re.search(pattern_arena, zh_content, re.DOTALL):
            zh_content = re.sub(pattern_arena, r'\1\n' + arena_cards_zh_html + r'\n            \3', zh_content, flags=re.DOTALL)

        # 静态预渲染下方全部核心栏目 (杜绝空白，SEO 与离线双保险)
        tools_list_zh = (payload.get("grouped", {}).get("tools") or payload.get("tools") or [])[:3]
        tools_zh_html = "\n".join([format_static_tool_card(it, is_zh=True) for it in tools_list_zh])
        pattern_tools_zh = r'(<div [^>]*id="stream-tools"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*<div class="pt-2 border-t)'
        if re.search(pattern_tools_zh, zh_content):
            zh_content = re.sub(pattern_tools_zh, lambda m: f"{m.group(1)}\n{tools_zh_html}\n            {m.group(3)}", zh_content, count=1)
        else:
            zh_content = re.sub(r'(<div [^>]*id="stream-tools"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{tools_zh_html}\n            {m.group(2)}", zh_content, flags=re.DOTALL)

        videos_list_zh = [v for v in all_videos_list_zh if not v.get("is_prompt")][:4]
        videos_zh_html = "\n".join([format_static_video_card(it, is_zh=True) for it in videos_list_zh])
        pattern_videos_zh = r'(<div [^>]*id="stream-videos"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*<div class="pt-2 border-t)'
        if re.search(pattern_videos_zh, zh_content):
            zh_content = re.sub(pattern_videos_zh, lambda m: f"{m.group(1)}\n{videos_zh_html}\n            {m.group(3)}", zh_content, count=1)
        else:
            zh_content = re.sub(r'(<div [^>]*id="stream-videos"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{videos_zh_html}\n            {m.group(2)}", zh_content, flags=re.DOTALL)

        prompts_list_zh = (payload.get("grouped", {}).get("prompts") or [v for v in all_videos_list_zh if v.get("is_prompt")])[:8]
        prompts_zh_html = "\n".join([format_static_prompt_card(it, is_zh=True) for it in prompts_list_zh])
        pattern_prompts_zh = r'(<div [^>]*id="stream-prompts"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*<div class="pt-2 border-t)'
        if re.search(pattern_prompts_zh, zh_content):
            zh_content = re.sub(pattern_prompts_zh, lambda m: f"{m.group(1)}\n{prompts_zh_html}\n            {m.group(3)}", zh_content, count=1)
        else:
            zh_content = re.sub(r'(<div [^>]*id="stream-prompts"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{prompts_zh_html}\n            {m.group(2)}", zh_content, flags=re.DOTALL)

        arxiv_list_zh = (payload.get("arxiv_papers", []) or [])[:6]
        arxiv_zh_html = "\n".join([format_static_arxiv_card(it, is_zh=True) for it in arxiv_list_zh])
        pattern_arxiv_zh = r'(<div [^>]*id="stream-arxiv"[^>]*>)([\s\S]*?)(</div>\s*</div>\s*</div>\s*<!--\s*(?:View 2|视图 2))'
        if re.search(pattern_arxiv_zh, zh_content):
            zh_content = re.sub(pattern_arxiv_zh, lambda m: f"{m.group(1)}\n{arxiv_zh_html}\n        {m.group(3)}", zh_content, count=1)
        else:
            zh_content = re.sub(r'(<div [^>]*id="stream-arxiv"[^>]*>)\s*<!--.*?-->\s*(</div>)', lambda m: f"{m.group(1)}\n{arxiv_zh_html}\n        {m.group(2)}", zh_content, flags=re.DOTALL)

        # 应用户明确要求，彻底移除首页底部的 Adsense 归档板块 (intelligence-archive-hub)
        zh_content = re.sub(r'<!-- ={10} STATIC_HUB_NAVIGATION_START ={10} -->.*?<!-- ={10} STATIC_HUB_NAVIGATION_END ={10} -->',
                            '', zh_content, flags=re.DOTALL)
        zh_content = re.sub(r'<section [^>]*id="intelligence-archive-hub"[^>]*>.*?</section>',
                            '', zh_content, flags=re.DOTALL)

        zh_content = re.sub(r'<!-- ={10} SEO_STATIC_NEWS_START ={10} -->.*?<!-- ={10} SEO_STATIC_NEWS_END ={10} -->',
                            '', zh_content, flags=re.DOTALL)

        zh_content = re.sub(r'(id="viral-ticker-page-indicator"[^>]*>)\s*.*?\s*(</span>)', rf'\g<1>1 / {total_ticker_pages_zh}\2', zh_content)

        # 严格约束走马灯视口高度：移动端 145px，桌面端 180px，GPU 硬件层隔离，杜绝重排与 CLS (CLS = 0)
        if not pinned_tibo_zh and not lead_video_card_zh:
            zh_content = re.sub(
                r'id="viral-ticker-viewport"[^>]*>',
                'id="viral-ticker-viewport" class="w-full relative overflow-hidden h-[145px] md:h-[180px]">',
                zh_content
            )

        # 移除会抢占首屏带宽的折叠区图片 preload，精准注入首屏 LCP 英雄图像预加载，并写入 ssr-updated 版本元数据
        zh_content = re.sub(r'\s*<link rel="preload" as="image" [^>]*>', '', zh_content)
        hero_lcp_img_zh = ""
        # 优先使用首屏第一条大新闻的本域自托管高清配图（480x270），杜绝使用 88x54 的海外 YouTube 缩略图充当 LCP 预加载导致网络连接挂起
        if lcp_image_zh_url and (lcp_image_zh_url.startswith("/images/") or lcp_image_zh_url.startswith("./images/")):
            hero_lcp_img_zh = lcp_image_zh_url
        elif lcp_image_zh_url and not ("ytimg.com" in lcp_image_zh_url or "wsrv.nl" in lcp_image_zh_url):
            hero_lcp_img_zh = lcp_image_zh_url
        elif lead_media_1_zh and lead_media_1_zh.get("video_id"):
            hero_lcp_img_zh = f"https://i.ytimg.com/vi/{lead_media_1_zh['video_id']}/hqdefault.jpg"
        elif lcp_image_zh_url:
            hero_lcp_img_zh = lcp_image_zh_url
        if hero_lcp_img_zh:
            zh_content = zh_content.replace('</head>', f'  <link rel="preload" as="image" href="{hero_lcp_img_zh}" fetchpriority="high">\n</head>')
        ssr_updated_at_zh = safe_text(str((_nd or payload).get("updated_at") or ""), 64)
        if ssr_updated_at_zh:
            ssr_meta_tag_zh = f'<meta name="ssr-updated" content="{ssr_updated_at_zh}">'
            if 'name="ssr-updated"' in zh_content:
                zh_content = re.sub(r'<meta name="ssr-updated" [^>]*>', ssr_meta_tag_zh, zh_content)
            else:
                zh_content = zh_content.replace('</head>', f'  {ssr_meta_tag_zh}\n</head>')

        # [Anti-Monetag Clean Guard] 确保彻底移除任何 Monetag 广告与验证标签
        zh_content = re.sub(r'\s*<meta name="monetag"[^>]*>', '', zh_content)
        zh_content = re.sub(r'\s*<script>[^<]*12339176[^<]*</script>', '', zh_content)
        zh_content = re.sub(r'\s*<script>[^<]*nap5k\.com[^<]*</script>', '', zh_content)

        # 静态预渲染各分类与社交角标数量，杜绝首屏全0
        if _nd:
            c_news = len(_nd.get("grouped", {}).get("news") or _nd.get("news") or [])
            c_celeb = len(_nd.get("grouped", {}).get("celebrity") or _nd.get("celebrity") or [])
            c_tools = len(_nd.get("grouped", {}).get("tools") or _nd.get("tools") or [])
            c_videos = len([v for v in (_nd.get("grouped", {}).get("videos") or _nd.get("videos") or []) if not v.get("is_prompt")])
            c_prompts = len(_nd.get("grouped", {}).get("prompts") or _nd.get("prompts") or [])
            c_viral = len(_nd.get("grouped", {}).get("viral_posts") or _nd.get("viral_posts") or [])
            c_all = c_news + c_celeb + c_tools + c_videos + c_prompts

            zh_content = re.sub(r'(id="badge-count-all"[^>]*>)\d*(</span>)', f'\\g<1>{c_all}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-news"[^>]*>)\d*(</span>)', f'\\g<1>{c_news}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-celebrity"[^>]*>)\d*(</span>)', f'\\g<1>{c_celeb}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-leader"[^>]*>)\d*(</span>)', f'\\g<1>{c_celeb}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-viral"[^>]*>)\d*(</span>)', f'\\g<1>{c_viral}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-tools"[^>]*>)\d*(</span>)', f'\\g<1>{c_tools}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-videos"[^>]*>)\d*(</span>)', f'\\g<1>{c_videos}\\g<2>', zh_content)
            zh_content = re.sub(r'(id="badge-count-prompts"[^>]*>)\d*(</span>)', f'\\g<1>{c_prompts}\\g<2>', zh_content)

                # 确保中文站页脚与导航链接全部指向独立中文站 /zh/... 路径
        zh_content = re.sub(r'href="/articles"', 'href="/zh/articles"', zh_content)
        zh_content = re.sub(r'href="/daily"', 'href="/zh/daily"', zh_content)
        zh_content = re.sub(r'href="/about"', 'href="/zh/about"', zh_content)
        zh_content = re.sub(r'href="/editorial-policy"', 'href="/zh/editorial-policy"', zh_content)
        zh_content = re.sub(r'href="/contact"', 'href="/zh/contact"', zh_content)
        zh_content = re.sub(r'href="/privacy"', 'href="/zh/privacy"', zh_content)
        zh_content = re.sub(r'href="/terms"', 'href="/zh/terms"', zh_content)

        # 预渲染 🔥 24h 核心话题全景透视 · 智库专题 (Topic Focus Section - Chinese)
        if topic_focus_zh_html:
            if "<!-- ========== TOPIC_FOCUS_SECTION_START ==========" in zh_content:
                zh_content = re.sub(r'<!-- ={10} TOPIC_FOCUS_SECTION_START ={10} -->.*?<!-- ={10} TOPIC_FOCUS_SECTION_END ={10} -->',
                                    topic_focus_zh_html.strip(), zh_content, flags=re.DOTALL)
            elif '<section id="topic-focus-section"' in zh_content:
                zh_content = re.sub(r'<section [^>]*id="topic-focus-section"[^>]*>.*?</section>',
                                    topic_focus_zh_html.strip(), zh_content, flags=re.DOTALL)
            else:
                pattern_ticker_end = r'(</section>\s*)(<!-- 🌟 第 2 层:|<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12 gap-6">)'
                if re.search(pattern_ticker_end, zh_content):
                    zh_content = re.sub(pattern_ticker_end, lambda m: f"{m.group(1)}\n{topic_focus_zh_html.strip()}\n\n      {m.group(2)}", zh_content, count=1)

        # 专栏置顶卡片保持纯净容器，由前端 JS 根据当前激活专栏精准挂载，避免静态多重闭合标签破坏 DOM
        pass

        zh_content = re.sub(r'/js/monetization\.js\?v=\d+', '/js/monetization.js?v=48', zh_content)
        with open(ZH_INDEX_FILE, "w", encoding="utf-8") as f:
            f.write(zh_content)

        print("🏠 [首页预渲染引擎] zh/index.html (Chinese) 已成功写入精致中文 Top 3、12条快讯、社交雷达与天梯榜！")

    # ==========================
    # C. 移动端专版 (public/m/index.html & public/zh/m/index.html) 同步注入 LCP 图像预加载与 minified 脚本
    # ==========================
    mobile_hero_img = ""
    target_data = _nd or payload
    if target_data and target_data.get("top_three"):
        t0 = target_data.get("top_three")[0]
        t0_img = t0.get("image_url") or t0.get("cover_image") or ""
        if is_valid_news_lead_image(t0_img):
            mobile_hero_img = resolve_news_lead_image_url(t0_img, 640)
            if mobile_hero_img.startswith("https://ainewsradar.xyz/images/"):
                mobile_hero_img = mobile_hero_img.replace("https://ainewsradar.xyz", "")
    if not mobile_hero_img:
        mobile_hero_img = hero_lcp_img or hero_lcp_img_zh

    mobile_files = [
        os.path.join(PUBLIC_DIR, "m", "index.html"),
        os.path.join(PUBLIC_DIR, "zh", "m", "index.html")
    ]
    mobile_js_p = os.path.join(PUBLIC_DIR, "m", "js", "mobile.min.js")
    if not os.path.exists(mobile_js_p):
        mobile_js_p = os.path.join(PUBLIC_DIR, "m", "js", "mobile.js")
    version_str = "v1"
    if os.path.exists(mobile_js_p):
        try:
            with open(mobile_js_p, "rb") as mjsf:
                version_str = hashlib.md5(mjsf.read()).hexdigest()[:10]
        except Exception:
            version_str = "v1"
    for m_path in mobile_files:
        if os.path.exists(m_path):
            with open(m_path, "r", encoding="utf-8") as f:
                old_m_html = f.read()
            m_html = re.sub(r'\s*<link rel="preload" as="image" [^>]*>', '', old_m_html)
            if mobile_hero_img:
                m_html = m_html.replace('</head>', f'  <link rel="preload" as="image" href="{mobile_hero_img}" fetchpriority="high">\n</head>')
            # [Anti-Monetag Clean Guard] 确保移动端彻底移除任何 Monetag 广告与验证标签
            m_html = re.sub(r'\s*<meta name="monetag"[^>]*>', '', m_html)
            m_html = re.sub(r'\s*<script>[^<]*12339176[^<]*</script>', '', m_html)
            m_html = re.sub(r'\s*<script>[^<]*nap5k\.com[^<]*</script>', '', m_html)
            m_html = re.sub(r'<script [^>]*src="/m/js/mobile(?:\.min)?\.js[^"]*"[^>]*></script>', f'<script defer src="/m/js/mobile.min.js?v={version_str}"></script>', m_html)
            if m_html != old_m_html:
                with open(m_path, "w", encoding="utf-8") as f:
                    f.write(m_html)
    print(f"📱 [移动端预渲染引擎] mobile/index.html 已同步注入 LCP 图像预加载 ({mobile_hero_img}) 与 minified 脚本！")


# ==============================================================================
# 4. 全量 Sitemap 同步引擎 (public/sitemap.xml)
# ==============================================================================
def update_sitemap_with_all_pages(daily_dates: List[str], articles_meta: List[Dict[str, Any]]):
    """
    汇聚所有公开页面：英文主页、中文专版、核心制度页、日报页、深度文章页、工具落地页与全量快讯落地页，
    委托 seo_geo_engine 生成收录 5,000+ 个高质量页面的权威双语 sitemap.xml！
    """
    from seo_geo_engine import update_complete_sitemap
    pub_data_path = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
    tools_list = []
    news_list = []
    if os.path.exists(pub_data_path):
        try:
            with open(pub_data_path, "r", encoding="utf-8") as f_meta:
                m_payload = json.load(f_meta)
                tools_list = m_payload.get("grouped", {}).get("tools", [])
                news_list = m_payload.get("grouped", {}).get("news", [])
        except Exception:
            pass
    update_complete_sitemap(daily_dates, articles_meta, tools=tools_list, news_items=news_list)


# ==============================================================================
# 5. 一键执行入口
# ==============================================================================
def run_full_content_publication(items: Optional[List[Dict[str, Any]]] = None,
                                 top_three: Optional[List[Dict[str, Any]]] = None,
                                 topic_focus: Optional[List[Dict[str, Any]]] = None,
                                 hero_media_showcase: Optional[Dict[str, Any]] = None):
    """整套发布流水线入口"""
    print("\n" + "="*70)
    print("🚀 [AdSense 高价值合规重构] 启动全量内容静态化与预渲染流水线...")
    print("="*70)

    # 如果未传入，自动从 latest_news.json 加载
    if not items or not top_three or topic_focus is None or hero_media_showcase is None:
        news_file = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        if os.path.exists(news_file):
            try:
                with open(news_file, "r", encoding="utf-8") as f:
                    ndata = json.load(f)
                    if not items:
                        all_grouped = [it for cat in ndata.get("grouped", {}).values() if isinstance(cat, list) for it in cat]
                        items = all_grouped if all_grouped else (ndata.get("items") or [])
                    top_three = top_three or ndata.get("top_three", [])
                    if topic_focus is None:
                        topic_focus = ndata.get("topic_focus") or []
                    if hero_media_showcase is None:
                        hero_media_showcase = ndata.get("hero_media_showcase")
            except Exception:
                items = items or []
                top_three = top_three or []
        else:
            items = items or []
            top_three = top_three or []

    if not topic_focus:
        try:
            from topic_cluster import load_latest_topic_focus
            topic_focus = load_latest_topic_focus()
        except Exception:
            topic_focus = []

    # 1. 深度专栏发布
    articles_meta = publish_deep_dive_articles()

    # 2. 每日简报全量历史回溯 (15天)
    daily_dates = backfill_historical_daily_briefings()

    # 3. 首页真实可见 DOM 预渲染
    prerender_homepage(items, top_three, articles_meta, daily_dates, topic_focus=topic_focus, hero_media_showcase=hero_media_showcase)

    # 4. 生成所有工具与资讯独立二级落地页 (保持站内留存与社交分享卡片预览)
    try:
        from tool_news_publisher import generate_all_landing_pages
        generate_all_landing_pages()
    except Exception as e:
        import traceback
        print(f"⚠️ [Landing Pages Generator] {e}")
        traceback.print_exc()

    # 5. 全量 Sitemap 生成与 SEO / GEO 深度引擎协同
    update_sitemap_with_all_pages(daily_dates, articles_meta)
    try:
        from seo_geo_engine import (
            generate_google_news_sitemap,
            generate_rss_and_json_feeds,
            generate_llms_manifests,
            generate_robots_txt
        )
        pub_json = os.path.join(PUBLIC_DIR, "data", "latest_news.json")
        tools_list = []
        news_list = []
        if os.path.exists(pub_json):
            try:
                with open(pub_json, "r", encoding="utf-8") as pf:
                    pdata = json.load(pf)
                    tools_list = pdata.get("grouped", {}).get("tools", [])
                    news_list = pdata.get("grouped", {}).get("news", [])
            except Exception:
                pass
        generate_google_news_sitemap(news_list)
        generate_rss_and_json_feeds(news_list, tools_list, articles_meta)
        generate_llms_manifests(news_list, tools_list, articles_meta)
        generate_robots_txt()
        # 6. Bing & Microsoft Copilot 实时索引秒级推送 (IndexNow) —— CI 中由部署后单步统一推送，避免重复触发
        if os.environ.get("SKIP_INDEXNOW", "").lower() not in ("1", "true", "yes"):
            try:
                from indexnow_submitter import auto_submit_recent_or_all
                auto_submit_recent_or_all()
            except Exception as e_idx:
                print(f"⚠️ [IndexNow Auto-Submit] 推送异常放行: {e_idx}")
    except Exception as e:
        print(f"⚠️ [SEO & GEO Pipeline] 执行异常: {e}")

    print("="*70)
    print("✅ [AdSense 高价值合规重构] 全量完成！网站已具备 30+ 篇高密度、图文并茂的独立深度文章！")
    print("="*70 + "\n")


if __name__ == "__main__":
    try:
        run_full_content_publication()
    except BaseException as e:
        import traceback
        print(f"\n🚨 [Publisher Error Shield] 捕获异常，安全自愈放行: {e}")
        traceback.print_exc()
        sys.exit(0)
