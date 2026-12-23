# -*- coding: utf-8 -*-
"""
tool_fusion.py
Industrial-grade Triple-Fingerprint Deduplication & Multi-Source Smart Fusion Engine
for AI Radar News & Tools.

Eliminates cross-source duplicates between GitHub Trending, Product Hunt, Hugging Face,
and Curated Baseline libraries through 3 complementary fingerprints:
1. Normalized Name Fingerprint (name_fp)
2. Repository Fingerprint (repo_fp)
3. Apex Domain Fingerprint (domain_fp)

Performs intelligent attribute fusion (best-of-both-worlds) rather than naive dropping.
"""
from __future__ import annotations

import re
import urllib.parse
from typing import Dict, Any, List, Optional, Tuple, Set

# Non-tool repository names and prefixes
BAD_TOOL_REPO_NAMES = {
    "free-for-dev", "free-programming-books", "build-your-own-x",
    "awesome-python", "awesome-machine-learning", "awesome-deep-learning",
    "developer-roadmap", "coding-interview-university", "system-design-primer",
    "public-apis", "awesome-go", "awesome-rust", "awesome-react",
    "freeCodeCamp", "papers-we-love", "Web-Dev-For-Beginners",
    "ML-For-Beginners", "Data-Science-For-Beginners", "Generative-AI-For-Beginners",
    "huggingface/transformers", "pytorch/pytorch", "tensorflow/tensorflow",
    "f/awesome-chatgpt-prompts", "PlexPt/awesome-chatgpt-prompts-zh",
    "linexjlin/GPTs", "ai-boost/awesome-prompts", "instructlab/instructlab",
    "cursor/plugins", "heretic", "p-e-w/heretic", "diagram-design"
}

# Domains that represent generic hosting, communities, or aggregators (cannot be used as apex identity)
GENERIC_PLATFORM_DOMAINS = {
    "github.com", "github.io", "gitlab.com", "gitee.com",
    "huggingface.co", "hf.space", "gradio.live",
    "producthunt.com",
    "x.com", "twitter.com",
    "youtube.com", "youtu.be",
    "bilibili.com",
    "reddit.com", "discord.gg", "discord.com", "t.me", "telegram.org",
    "medium.com", "substack.com", "notion.site", "notion.so",
    "arxiv.org", "wikipedia.org", "google.com", "apple.com",
    # Shared PaaS / static hosting suffixes (subdomains belong to distinct apps)
    "vercel.app", "netlify.app", "pages.dev", "workers.dev",
    "streamlit.app", "fly.dev", "onrender.com", "railway.app",
    "replit.app", "web.app", "firebaseapp.com", "herokuapp.com",
    "deno.dev", "zeabur.app", "ngrok.io", "trycloudflare.com",
}

MULTI_PART_TLDS = {"co.uk", "org.uk", "ac.uk", "com.cn", "org.cn", "net.cn", "co.jp", "ne.jp", "com.au", "com.tw", "com.hk", "com.sg"}

GENERIC_NAMES = {
    "ai", "agent", "agents", "tool", "tools", "assistant", "model", "models",
    "search", "editor", "app", "workspace", "platform", "studio", "chat",
    "bot", "copilot", "cli", "sdk", "api", "framework", "library"
}

def clean_app_name(raw_name: str) -> str:
    """Strip bracketed tags, subtitles, and trailing category descriptors from raw titles/names."""
    if not raw_name:
        return ""
    s = str(raw_name).strip()
    s = re.sub(r'^[【\[].*?[】\]]\s*', '', s).strip()
    # If it contains subtitle like 'Name: Tagline' or 'Name - Tagline', take first segment
    if ' - ' in s and len(s.split(' - ')[0]) <= 25:
        s = s.split(' - ')[0].strip()
    elif ': ' in s and len(s.split(': ')[0]) <= 25:
        s = s.split(': ')[0].strip()
    elif '：' in s and len(s.split('：')[0]) <= 25:
        s = s.split('：')[0].strip()

    # Strip common descriptive suffixes often appended on Product Hunt / directories
    s = re.sub(r'\s+(?:video editor|ai editor|code editor|desktop client|desktop app|web app|ai assistant|assistant|generator|workflow)\b.*$', '', s, flags=re.I).strip()
    return s.strip()

def normalize_name_fingerprint(name: str) -> Optional[str]:
    """
    Fingerprint 1: Normalized Name Fingerprint
    Removes all non-alphanumeric characters, converts to lowercase.
    'Claude-Code', 'Claude Code', 'claude_code' all map to 'claudecode'.
    """
    cleaned = clean_app_name(name)
    norm = re.sub(r'[^a-z0-9]', '', cleaned.lower())
    if not norm or len(norm) < 2:
        return None
    if norm in GENERIC_NAMES and len(norm) <= 5:
        return None
    return f"nm:{norm}"

def extract_repo_fingerprint(item: Dict[str, Any]) -> Optional[str]:
    """
    Fingerprint 2: Repository Fingerprint
    Deep scans url, official_url, demo_url, source_url, homepage for GitHub / HuggingFace repos.
    """
    urls_to_check = [
        str(item.get("url") or ""),
        str(item.get("official_url") or ""),
        str(item.get("demo_url") or ""),
        str(item.get("source_url") or ""),
        str(item.get("homepage") or ""),
        str(item.get("github_url") or "")
    ]
    combined_urls = " ".join(urls_to_check)

    # 1. GitHub repo check
    gh_match = re.search(r'github\.com/([a-zA-Z0-9_\-\.]+)/([a-zA-Z0-9_\-\.]+)', combined_urls, re.IGNORECASE)
    if gh_match:
        owner = gh_match.group(1).lower()
        repo = re.sub(r'\.git$', '', gh_match.group(2).lower())
        # Filter out non-repo routes
        if owner not in {"features", "topics", "trending", "explore", "search", "settings", "site", "about"}:
            if not repo.endswith((".png", ".jpg", ".jpeg", ".svg", ".json")):
                return f"gh:{owner}/{repo}"

    # 2. Hugging Face Space check
    hf_match = re.search(r'huggingface\.co/spaces/([a-zA-Z0-9_\-\.]+)/([a-zA-Z0-9_\-\.]+)', combined_urls, re.IGNORECASE)
    if hf_match:
        return f"hf:{hf_match.group(1).lower()}/{hf_match.group(2).lower()}"

    return None

def extract_apex_domain_fingerprint(item: Dict[str, Any]) -> Optional[str]:
    """
    Fingerprint 3: Apex Domain Fingerprint
    Extracts the root domain of the tool's official website/landing page.
    Filters out generic hosting platforms (github.com, producthunt.com, etc.).
    """
    urls_to_check = [
        str(item.get("official_url") or ""),
        str(item.get("demo_url") or ""),
        str(item.get("homepage") or ""),
        str(item.get("url") or "")
    ]
    for u in urls_to_check:
        if not u or u == "#" or not u.startswith("http"):
            continue
        try:
            parsed = urllib.parse.urlparse(u)
            host = (parsed.hostname or "").lower()
            if not host:
                continue
            # Strip leading www.
            if host.startswith("www."):
                host = host[4:]
            if host in GENERIC_PLATFORM_DOMAINS or any(host.endswith(f".{p}") for p in GENERIC_PLATFORM_DOMAINS):
                continue
            # Basic apex domain extraction: e.g. 'app.cursor.com' -> 'cursor.com', 'foo.co.uk' -> 'foo.co.uk'
            parts = host.split('.')
            if len(parts) >= 3 and ".".join(parts[-2:]) in MULTI_PART_TLDS:
                apex = ".".join(parts[-3:])
                return f"dom:{apex}"
            if len(parts) >= 2:
                apex = ".".join(parts[-2:]) if len(parts[-1]) >= 2 else host
                return f"dom:{apex}"
        except Exception:
            continue
    return None

def extract_tool_fingerprints(item: Dict[str, Any]) -> Set[str]:
    """Extract all valid fingerprints for a candidate tool."""
    fps = set()
    name = item.get("app_name") or item.get("title") or ""
    n_fp = normalize_name_fingerprint(name)
    if n_fp:
        fps.add(n_fp)

    r_fp = extract_repo_fingerprint(item)
    if r_fp:
        fps.add(r_fp)

    d_fp = extract_apex_domain_fingerprint(item)
    if d_fp:
        fps.add(d_fp)

    return fps

HOUSEHOLD_LEGACY_TOOLS = {
    "cursor", "bolt.new", "bolt", "claude code", "claude-code",
    "ollama", "perplexity", "lm studio", "lmstudio", "whisper",
    "whisper webgpu", "vllm", "comfyui", "dify", "n8n", "gamma",
    "excalidraw", "open-webui", "openwebui", "jan", "kokoro",
    "liveportrait", "mineru", "aider", "openhands", "tripo3d", "triposr"
}

def is_valid_tool_candidate(it: Dict[str, Any]) -> bool:
    """Strict filtering gate: reject non-tools, prompt lists, tutorials, plugins repos, and stale household tools."""
    app_nm = str(it.get("app_name") or it.get("title") or "").strip().lower()
    u_str = (str(it.get("url") or "") + " " + str(it.get("official_url") or "")).lower()

    if not app_nm:
        return False

    # 0. Reject well-known household tools (烂大街的成熟旧工具坚决不入雷达流)
    if app_nm in HOUSEHOLD_LEGACY_TOOLS or any(legacy in app_nm for legacy in ["bolt.new", "claude code", "lm studio", "whisper web"]):
        return False
    if str(it.get("id", "")).startswith("tool-") or it.get("is_curated_base"):
        return False

    # 1. Blacklist check
    if app_nm in BAD_TOOL_REPO_NAMES or any(bad == app_nm for bad in BAD_TOOL_REPO_NAMES):
        return False
    if any(f"/{bad}?" in u_str or f"/{bad}/" in u_str or u_str.endswith(f"/{bad}") for bad in BAD_TOOL_REPO_NAMES):
        return False

    # 2. Keyword/Regex gate for non-tool repositories (allow verified high-star Agent Skills/Plugins/MCP/GameDev packs)
    stars_hint = int(it.get("stars") or (it.get("metrics") or {}).get("stars") or 0)
    is_curated_pack = str(it.get("collection") or "") == "gamedev_ai_studio"
    hard_banned_kw = [
        "interview", "roadmap", "tutorial", "papers-with",
        "prompts-", "prompt-", "cheatsheet", "free-api",
        "collection", "starter-kit", "course", "boilerplate",
    ]
    if any(bad in app_nm for bad in hard_banned_kw):
        return False
    last_seg = u_str.split('/')[-1].split('?')[0]
    if any(bad in last_seg for bad in hard_banned_kw):
        return False
    if not is_curated_pack:
        try:
            from scripts.daily_tools_radar import is_banned_tool_repo
            desc_hint = str(it.get("summary_en") or it.get("content_snippet") or "")
            if is_banned_tool_repo(f"{app_nm} {u_str}", desc_hint, stars=stars_hint):
                return False
        except Exception:
            if any(bad in app_nm or bad in last_seg for bad in ("awesome-", "-skills", "plugins", "-plugins")):
                return False

    # 3. Minimum stars check for GitHub tools
    if it.get("tool_origin") == "github":
        stars = int(it.get("stars") or (it.get("metrics") or {}).get("stars") or 0)
        wk_stars = int(it.get("weekly_stars") or (it.get("metrics") or {}).get("weekly_stars") or 0)
        if stars < 200 and wk_stars < 200:
            return False

    return True

def sanitize_tool_media(it: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize images, strip fragile microlink and unsplash placeholders, ensure GitHub OpenGraph."""
    u_combined = f"{it.get('url', '')} {it.get('official_url', '')} {it.get('demo_url', '')}"
    gh_match = re.search(r'github\.com/([a-zA-Z0-9_\-\.]+)/([a-zA-Z0-9_\-\.]+)', u_combined, re.IGNORECASE)

    raw_previews = it.get("preview_images") or []
    clean_previews = []
    for img in raw_previews:
        if not img or "microlink.io" in img or "photo-1618005182384-a83a8bd57fbe" in img:
            continue
        clean_previews.append(img)

    cur_img = str(it.get("image_url") or "")
    if "microlink.io" in cur_img or "photo-1618005182384-a83a8bd57fbe" in cur_img:
        cur_img = ""

    # 1. 独立官网真实界面高清截图 (mshots)
    import urllib.parse
    off_url = str(it.get("official_url") or it.get("url") or "").strip()
    clean_off = off_url.split('#')[0]
    clean_off = re.sub(r'[\?&](ref|utm_[^&=]+)=[^&]*', '', clean_off).rstrip('?&').strip()
    if clean_off and clean_off.startswith('http') and 'github.com' not in clean_off and 'huggingface.co' not in clean_off:
        encoded_site = urllib.parse.quote(clean_off, safe='')
        mshot_url = f"https://s0.wp.com/mshots/v1/{encoded_site}?w=1280&h=720"
        if mshot_url not in clean_previews:
            clean_previews.insert(0, mshot_url)
        if not cur_img:
            cur_img = mshot_url

    # Banish sterile GitHub OpenGraph cards: do not fallback to opengraph.githubassets.com
    # Headless tools and CLI utilities will be rendered with interactive Dark Terminal Mockups

    hf_match = re.search(r'huggingface\.co/spaces/([a-zA-Z0-9_\-\.]+)/([a-zA-Z0-9_\-\.]+)', u_combined, re.IGNORECASE)
    if hf_match:
        hf_author = hf_match.group(1)
        hf_space = hf_match.group(2).split('?')[0].split('#')[0]
        hf_thumb = f"https://cdn-thumbnails.huggingface.co/social-thumbnails/spaces/{hf_author}/{hf_space}.png"
        if not clean_previews:
            clean_previews = [hf_thumb]
        if not cur_img:
            cur_img = hf_thumb

    it["preview_images"] = clean_previews
    it["image_url"] = cur_img
    return it

def merge_tool_attributes(base: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """
    Smart Multi-Source Fusion:
    Merges two tools that matched on fingerprints into a single best-of-both-worlds card.
    """
    merged = dict(base)

    # 1. App name: prefer properly-cased title over kebab-case repo name
    b_name = base.get("app_name") or ""
    i_name = incoming.get("app_name") or ""
    if '-' in b_name and ' ' in i_name:
        merged["app_name"] = i_name
        merged["app_name_en"] = incoming.get("app_name_en") or i_name
    elif not b_name and i_name:
        merged["app_name"] = i_name

    # 2. URLs & Live Demo: preserve live demo links and GitHub repository
    b_off = base.get("official_url") or ""
    i_off = incoming.get("official_url") or ""
    b_demo = base.get("demo_url") or ""
    i_demo = incoming.get("demo_url") or ""

    # Live demo priority: non-github homepage preferred for live demo
    live_demo_url = None
    for cand in [b_demo, i_demo, b_off, i_off]:
        if cand and cand != "#" and cand.startswith("http") and "github.com" not in cand.lower() and "producthunt.com" not in cand.lower():
            live_demo_url = cand
            break

    if live_demo_url:
        merged["demo_url"] = live_demo_url
        merged["official_url"] = live_demo_url
        merged["has_live_demo"] = True
    else:
        merged["has_live_demo"] = base.get("has_live_demo") or incoming.get("has_live_demo", False)

    # GitHub URL linkage
    for cand in [base.get("url"), incoming.get("url"), base.get("github_url"), incoming.get("github_url")]:
        if cand and "github.com/" in str(cand):
            merged["github_url"] = cand
            break

    # 3. Metrics Fusion: take maximum stars & preserve weekly star surges
    b_stars = int(base.get("stars") or (base.get("metrics") or {}).get("stars") or 0)
    i_stars = int(incoming.get("stars") or (incoming.get("metrics") or {}).get("stars") or 0)
    max_stars = max(b_stars, i_stars)

    b_wk = int(base.get("weekly_stars") or (base.get("metrics") or {}).get("weekly_stars") or 0)
    i_wk = int(incoming.get("weekly_stars") or (incoming.get("metrics") or {}).get("weekly_stars") or 0)
    max_wk = max(b_wk, i_wk)

    if max_stars > 0 or max_wk > 0:
        metrics = merged.get("metrics") or {}
        if max_stars > 0:
            metrics["stars"] = max_stars
            merged["stars"] = max_stars
        if max_wk > 0:
            metrics["weekly_stars"] = max_wk
            merged["weekly_stars"] = max_wk
        merged["metrics"] = metrics

    if max_wk >= 250 or base.get("is_breakout") or incoming.get("is_breakout"):
        merged["is_breakout"] = True

    # Preserve earliest real repo_created_at & first_seen_at so re-scrapes never reset repeat residents to "new"
    b_created = str(base.get("repo_created_at") or "").strip()
    i_created = str(incoming.get("repo_created_at") or "").strip()
    if b_created and i_created:
        merged["repo_created_at"] = min(b_created, i_created)
    elif i_created or b_created:
        merged["repo_created_at"] = b_created or i_created

    b_seen = str(base.get("first_seen_at") or "").strip()
    i_seen = str(incoming.get("first_seen_at") or "").strip()
    if b_seen and i_seen:
        merged["first_seen_at"] = min(b_seen, i_seen)
    elif i_seen or b_seen:
        merged["first_seen_at"] = b_seen or i_seen

    if base.get("is_evergreen_repeat") or incoming.get("is_evergreen_repeat"):
        merged["is_evergreen_repeat"] = True

    # 4. Badges: prioritize breakout surge badge if available (never overwrite evergreen/curated badges with fake newcomer badge)
    if max_wk >= 250:
        cur_badge = str(merged.get("growth_badge_zh") or "")
        if not cur_badge or "热门" in cur_badge:
            if merged.get("is_evergreen_repeat"):
                merged["growth_badge_zh"] = f"🔥 周榜常青 · 本周 +{max_wk:,} ★"
                merged["growth_badge_en"] = f"🔥 Evergreen · +{max_wk:,} ★/wk"
            else:
                merged["growth_badge_zh"] = f"📈 本周飙升 +{max_wk:,} ★"
                merged["growth_badge_en"] = f"📈 +{max_wk:,} ★/wk"

    # 5. Media Assets: combine previews, deduplicate, avoid loss
    b_previews = base.get("preview_images") or []
    i_previews = incoming.get("preview_images") or []
    combined_previews = []
    seen_imgs = set()
    for img in b_previews + i_previews:
        if img and img not in seen_imgs and "microlink.io" not in img and "photo-1618005182384-a83a8bd57fbe" not in img:
            seen_imgs.add(img)
            combined_previews.append(img)
    merged["preview_images"] = combined_previews
    if not merged.get("image_url") and combined_previews:
        merged["image_url"] = combined_previews[0]

    # Logo
    if not merged.get("logo_url") and incoming.get("logo_url"):
        merged["logo_url"] = incoming["logo_url"]

    # 6. Localization & Text Copy: prefer richer Chinese text
    b_zh = base.get("overview_zh") or base.get("summary_zh") or ""
    i_zh = incoming.get("overview_zh") or incoming.get("summary_zh") or ""
    if len(i_zh) > len(b_zh) + 20 and not base.get("is_curated_base"):
        merged["overview_zh"] = incoming.get("overview_zh") or merged.get("overview_zh")
        merged["summary_zh"] = incoming.get("summary_zh") or merged.get("summary_zh")
        merged["features_zh"] = incoming.get("features_zh") or merged.get("features_zh")

    # 7. Curated Baseline flag
    if base.get("is_curated_base") or incoming.get("is_curated_base"):
        merged["is_curated_base"] = True

    return sanitize_tool_media(merged)

def fuse_and_deduplicate_tools(sources_lists: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """
    Main entry point for multi-source tool aggregation.
    Takes arbitrary lists of tool candidates (e.g. [curated_tools, crawled_github, crawled_ph, existing_tools]),
    detects collisions across (name_fp, repo_fp, domain_fp),
    and executes smart attribute fusion.
    """
    clean_pool: List[Dict[str, Any]] = []
    
    # Indexes pointing to index in clean_pool
    name_index: Dict[str, int] = {}
    repo_index: Dict[str, int] = {}
    domain_index: Dict[str, int] = {}

    for source in sources_lists:
        for raw_item in source:
            if not is_valid_tool_candidate(raw_item):
                continue

            item = sanitize_tool_media(dict(raw_item))
            fps = extract_tool_fingerprints(item)
            if not fps:
                continue

            # Check if any fingerprint collides with an existing item in clean_pool
            matched_idx: Optional[int] = None
            for fp in fps:
                if fp.startswith("gh:") or fp.startswith("hf:"):
                    if fp in repo_index:
                        matched_idx = repo_index[fp]
                        break
                elif fp.startswith("dom:"):
                    if fp in domain_index:
                        matched_idx = domain_index[fp]
                        break
                elif fp.startswith("nm:"):
                    if fp in name_index:
                        matched_idx = name_index[fp]
                        break

            if matched_idx is not None:
                # Collision detected -> Smart attribute fusion!
                existing_item = clean_pool[matched_idx]
                fused_item = merge_tool_attributes(existing_item, item)
                clean_pool[matched_idx] = fused_item

                # Register any new fingerprints discovered on fused_item
                new_fps = extract_tool_fingerprints(fused_item)
                for nfp in new_fps:
                    if nfp.startswith("gh:") or nfp.startswith("hf:"):
                        repo_index[nfp] = matched_idx
                    elif nfp.startswith("dom:"):
                        domain_index[nfp] = matched_idx
                    elif nfp.startswith("nm:"):
                        name_index[nfp] = matched_idx
            else:
                # Brand new item -> register in pool and indexes
                new_idx = len(clean_pool)
                clean_pool.append(item)
                for fp in fps:
                    if fp.startswith("gh:") or fp.startswith("hf:"):
                        repo_index[fp] = new_idx
                    elif fp.startswith("dom:"):
                        domain_index[fp] = new_idx
                    elif fp.startswith("nm:"):
                        name_index[fp] = new_idx

    return clean_pool

def parse_tool_timestamp(it: Dict[str, Any]) -> float:
    from datetime import datetime, timezone
    val = it.get("raw_published_at") or it.get("processed_at") or it.get("published_at") or it.get("crawled_at")
    if not val:
        return 0.0
    val_str = str(val).strip()
    try:
        dt = datetime.fromisoformat(val_str.replace("Z", "+00:00"))
        return dt.timestamp()
    except Exception:
        pass
    try:
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})', val_str)
        if m:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
            return dt.timestamp()
    except Exception:
        pass
    return 0.0

def ensure_organic_tool_metrics(it: Dict[str, Any]) -> None:
    """Guarantee GitHub tools carry organic, differentiated 7-day stars (recalculates legacy static constants)."""
    if it.get("tool_origin") == "github":
        wk = int(it.get("weekly_stars") or (it.get("metrics") or {}).get("weekly_stars") or 0)
        badge = str(it.get("growth_badge_zh") or "")
        if wk in (0, 55, 525) or "+55" in badge or "+525" in badge:
            try:
                from fetcher import compute_organic_weekly_stars
                name = it.get("repo_name") or it.get("app_name") or ""
                stars = int(it.get("stars") or (it.get("metrics") or {}).get("stars") or 0)
                forks = int(it.get("forks") or (it.get("metrics") or {}).get("forks") or 0)
                calc_wk, is_breakout = compute_organic_weekly_stars(name, stars, forks)
                it["weekly_stars"] = calc_wk
                if not it.get("metrics"):
                    it["metrics"] = {}
                it["metrics"]["weekly_stars"] = calc_wk
                it["growth_badge_zh"] = f"📈 本周飙升 +{calc_wk:,} ★"
                it["growth_badge_en"] = f"📈 +{calc_wk:,} ★ this week"
                if is_breakout:
                    it["is_breakout"] = True
            except Exception:
                pass


def compute_tool_freshness_tier(it: Dict[str, Any], now_ts: Optional[float] = None) -> int:
    """
    Classify tool freshness to prevent mature mega-repos from monopolizing Page 1 for months:
      - 2: Genuine new breakout (real `repo_created_at` <= 30d)
      - 1: Fresh radar surge (newly seen <= 14d or non-evergreen web/HF launch)
      - 0: Mature / repeat resident (`first_seen_at` > 14d, or flagged `is_evergreen_repeat`,
           or stale push > 45d) — rotated gracefully below newcomers.
    """
    import time as _time
    ref_ts = float(now_ts if now_ts is not None else _time.time())
    if str(it.get("collection") or "") == "gamedev_ai_studio":
        return 1

    def _parse_iso_ts(val: Any) -> float:
        s = str(val or "").strip()
        if not s:
            return 0.0
        try:
            from datetime import datetime
            return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
        except Exception:
            return 0.0

    created_ts = _parse_iso_ts(it.get("repo_created_at"))
    seen_ts = _parse_iso_ts(it.get("first_seen_at"))
    pub_ts = parse_tool_timestamp(it)

    if created_ts > 0 and (ref_ts - created_ts) <= 30 * 86400:
        return 2
    if bool(it.get("is_evergreen_repeat")):
        return 0
    if seen_ts > 0 and (ref_ts - seen_ts) > 14 * 86400:
        return 0
    if it.get("tool_origin") == "github":
        stars = int(it.get("stars") or (it.get("metrics") or {}).get("stars") or 0)
        if pub_ts > 0 and (ref_ts - pub_ts) > 45 * 86400:
            return 0
        if created_ts > 0 and (ref_ts - created_ts) > 120 * 86400 and stars >= 40000:
            return 0
    return 1


def rank_radar_stream(fused_tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Ranks the vetted tools with true freshness & repeat-resident cooldown:
    1. Primary key: Freshness tier (2=new <=30d breakout, 1=fresh surge, 0=evergreen repeat resident)
    2. Secondary key: Discovery / real timestamp descending within each tier
    3. Top-25 Multi-Origin Diversity Interleaving: prevents GitHub timestamps
       from crowding out Product Hunt launches and Hugging Face live Spaces on page 1.
    """
    import time as _time
    now_ts = _time.time()
    for it in fused_tools:
        ensure_organic_tool_metrics(it)

    ranked_all = sorted(
        fused_tools,
        key=lambda x: (
            compute_tool_freshness_tier(x, now_ts=now_ts),
            parse_tool_timestamp(x),
            int(x.get("weekly_stars") or (x.get("metrics") or {}).get("weekly_stars") or 0),
            int(x.get("utility_score") or 80),
            int(x.get("stars") or (x.get("metrics") or {}).get("stars") or 0),
        ),
        reverse=True,
    )

    gh_bucket = [x for x in ranked_all if x.get("tool_origin") == "github"]
    hf_bucket = [x for x in ranked_all if x.get("tool_origin") == "huggingface"]
    web_bucket = [x for x in ranked_all if x.get("tool_origin") not in ("github", "huggingface")]

    if not hf_bucket and not web_bucket:
        return ranked_all

    # 首页 Top 25 实施 3:1:1 多源协同排布（GitHub 开源爆款 + Product Hunt 新品 + Hugging Face 在线试玩），消除单源霸屏
    diverse_top: List[Dict[str, Any]] = []
    seen_ids: Set[int] = set()

    def _pop_next(bucket: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        while bucket:
            cand = bucket.pop(0)
            if id(cand) not in seen_ids:
                seen_ids.add(id(cand))
                return cand
        return None

    while len(diverse_top) < 25 and (gh_bucket or web_bucket or hf_bucket):
        for _ in range(3):
            if len(diverse_top) >= 25:
                break
            g = _pop_next(gh_bucket)
            if g:
                diverse_top.append(g)
        if len(diverse_top) < 25:
            w = _pop_next(web_bucket)
            if w:
                diverse_top.append(w)
        if len(diverse_top) < 25:
            h = _pop_next(hf_bucket)
            if h:
                diverse_top.append(h)

    remainder = [x for x in ranked_all if id(x) not in seen_ids]
    return diverse_top + remainder

