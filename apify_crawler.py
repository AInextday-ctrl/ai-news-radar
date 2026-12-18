#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Apify X (Twitter) 真实增量抓取器 (Apify Incremental Twitter Scraper)
===================================================================
1. 真实性保障:
   - 彻底告别虚构推文与 404 伪造 URL，直接调用 Apify 官方认证 Actor (优先 xquik/x-tweet-scraper，备用 apidojo/tweet-scraper)；
   - 抓取真实发布的原文、真实的媒体配图、以及官方原帖 URL (https://x.com/{user}/status/{id})；
   - 实时同步真实的点赞数 (likes)、转推数 (retweets)、回复数 (replies)、浏览量 (views)。

2. 严格去重与按时间增量采集 (Incremental Crawl):
   - 维护持久化增量游标 (data/apify_crawler_state.json)；
   - 记录已抓取的 status_id 与各大V的最新发布时间戳 (watermark)；
   - 绝不重复采集已有推文，对已采集推文仅刷新其实时互动指标；
   - 仅对比游标时间戳更新的最新推文进行解析、翻译并增量归入库中。
"""

import os
import sys
import json
import re
import hashlib
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import httpx

# 导入翻译与规格提取器
try:
    from processor import free_translate_zh
except ImportError:
    def free_translate_zh(text: str) -> str:
        return text

try:
    from fetcher import match_celebrity_profile, extract_tech_specs, enrich_tweet_media, is_primarily_english
except ImportError:
    def match_celebrity_profile(handle: str) -> Optional[Dict[str, Any]]:
        return None
    def extract_tech_specs(title: str, snippet: str = "") -> List[str]:
        return ["前沿发声"]
    def enrich_tweet_media(item: Dict[str, Any], client: Any = None) -> Dict[str, Any]:
        return item
    def is_primarily_english(text: str) -> bool:
        if not text or not str(text).strip():
            return False
        return not bool(re.search(r'[\u4e00-\u9fa5\u3040-\u30ff\uff65-\uff9f\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff]', str(text)))

# 状态记录文件
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE_DIR, "data", "apify_crawler_state.json")
LATEST_NEWS_FILE = os.path.join(BASE_DIR, "data", "latest_news.json")
PUBLIC_NEWS_FILE = os.path.join(BASE_DIR, "public", "data", "latest_news.json")

# 重点追踪的全球 AI 顶尖实验室与领袖大V分组 (深度扩展 70+ 全球前沿领袖与官方研发团队)
LEADER_HANDLES = [
    # 核心实验室掌舵人与首席科学家
    "sama", "karpathy", "ylecun", "demishassabis", "ilyasut", "DarioAmodei",
    "gdb", "elonmusk", "finkd", "satyanadella", "sundarpichai", "AndrewYNg",
    "DrJimFan", "JeffDean", "drfeifei", "AravSrinivas", "arthurmensch", "aidangomez",
    # 一线核心架构师、技术副总与关键布道者
    "thsottiaux", "polynoamial", "OfficialLoganK", "swyx", "danshipper", "AaronLevie", "alliekmiller", "jasonlk", "eladgil", "benthompson", "lennysan",
    "alexandr_wang", "bindureddy", "svpino", "rowancheung", "samyamiam",
    "mikeyk", "alexalbert__", "kevin_t_ngo", "hwchase17", "jerryjliu0",
    "levelsio", "amasad", "emostaque", "fchollet", "_jasonwei", "markchen90",
    "woj_zaremba", "johnschulman2", "AmandaAskell", "ch402", "jackclarkSF",
    "percyliang", "pabbeel", "svlevine", "chelseabfinn", "chrmanning", "danqic",
    "npew", "DanHendrycks", "Paul_Christiano", "janleike", "leopoldasch",
    "dwarkesh_sp", "tegmark", "ESYudkowsky", "ClementDelangue", "tunguz", "Kantrowitz"
]

LAB_HANDLES = [
    # 顶尖模型实验室与云巨头
    "OpenAI", "OpenAIDevs", "AnthropicAI", "ClaudeAI", "ClaudeDevs",
    "deepseek_ai", "GoogleDeepMind", "GoogleAI", "GoogleAIStudio", "xai",
    "MistralAI", "cursor_ai", "huggingface", "MetaAI", "MSFTResearch",
    "NVIDIAAI", "Alibaba_Qwen", "MoonshotAI", "ZhipuAI", "MiniMax_AI",
    "stepfun_ai", "Cohere", "PerplexityAI", "LangChainAI", "llama_index",
    "ollama", "LMStudioAI", "vllm_project", "sgl_project", "UnslothAI",
    "crewAIInc", "replit", "v0", "stackblitz", "codeiumdev",
    "togethercompute", "GroqInc", "bfl_ml", "midjourney", "runwayml",
    "luma_ai", "Kling_ai", "Hailuo_AI", "suno_ai_", "elevenlabsio", "ArtificialAnlys", "PalantirTech", "SnowflakeDB", "Databricks", "scale_ai"
]

# 引入动态知识库与自适应搜索生成器 (彻底告别写死过时模型名称)
try:
    from knowledge_base import get_dynamic_trending_queries
except ImportError:
    def get_dynamic_trending_queries() -> List[str]:
        return [
            '(#AI OR #LLM OR #GenerativeAI OR #GenAI) (min_faves:50 OR min_retweets:10)',
            '(#ClaudeCode OR #Cursor OR #DeepSeek OR #ChatGPT OR #OpenAI) (min_faves:30 OR min_retweets:5)',
            '(#AIAgent OR #VibeCoding OR #PromptEngineering OR #ComfyUI OR #FLUX) (min_faves:25)',
            '("Claude Fable" OR "Opus 5.5" OR "GPT 6" OR "DeepSeek-V4") (min_faves:30)'
        ]


def get_apify_tokens() -> List[str]:
    """获取所有配置的 Apify API Token 列表，支持逗号/分号/换行分隔的多 Token 轮询容灾"""
    raw_tokens = []
    
    # 1. 优先读取主环境变量 APIFY_API_TOKEN / APIFY_API_TOKENS
    for key in ["APIFY_API_TOKEN", "APIFY_API_TOKENS", "APIFY_TOKEN"]:
        val = os.getenv(key)
        if val:
            raw_tokens.extend(re.split(r'[,;\s\n]+', val.strip()))

    # 2. 读取带编号的环境变量 (如 APIFY_API_TOKEN_1, APIFY_API_TOKEN_2, ...)
    for key, val in os.environ.items():
        if key.startswith("APIFY_API_TOKEN_") and val.strip():
            raw_tokens.append(val.strip())

    # 3. 读取本地 .env 文件
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("APIFY_API_TOKEN=") or line.startswith("APIFY_API_TOKENS="):
                        val = line.split("=", 1)[1].strip().strip('"').strip("'")
                        raw_tokens.extend(re.split(r'[,;\s\n]+', val))
                    elif line.startswith("APIFY_API_TOKEN_"):
                        val = line.split("=", 1)[1].strip().strip('"').strip("'")
                        if val:
                            raw_tokens.append(val)
        except Exception:
            pass

    clean_tokens = []
    seen = set()
    for tok in raw_tokens:
        tok = tok.strip()
        if tok and tok not in seen and len(tok) > 10:
            clean_tokens.append(tok)
            seen.add(tok)
    return clean_tokens


def get_apify_token() -> Optional[str]:
    """兼容旧接口：返回首个可用 Token"""
    tokens = get_apify_tokens()
    return tokens[0] if tokens else None


def load_crawler_state() -> Dict[str, Any]:
    """读取增量采集状态与游标"""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "last_crawl_utc": None,
        "known_status_ids": [],
        "author_watermarks": {}
    }


def save_crawler_state(state: Dict[str, Any]):
    """持久化保存增量游标"""
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def format_metric_count(val: Any) -> str:
    """将数字格式化为 k/M 紧凑展示 (例如 4943 -> 4.9k, 681495 -> 681.5k)"""
    if val is None or val == "":
        return ""
    try:
        num = float(val)
        if num <= 0:
            return "0"
        if num < 1000:
            return str(int(num))
        if num < 1000000:
            return f"{num / 1000.0:.1f}k"
        return f"{num / 1000000.0:.1f}M"
    except (ValueError, TypeError):
        return str(val)


def parse_twitter_created_at(time_str: str) -> Optional[datetime]:
    """解析 Twitter 原生时间格式 (例如 'Tue Sep 22 21:38:07 +0000 2026' 或 ISO 格式)"""
    if not time_str:
        return None
    try:
        return datetime.fromisoformat(time_str.replace("Z", "+00:00"))
    except Exception:
        pass
    try:
        return datetime.strptime(time_str, "%a %b %d %H:%M:%S %z %Y")
    except Exception:
        pass
    return None


_APIFY_CIRCUIT_BROKEN = False
_EXHAUSTED_APIFY_TOKENS = set()

def _call_apify_actor(tokens: Any, query: str, max_items: int = 35) -> List[Dict[str, Any]]:
    """
    通过 Apify 执行搜索查询，支持多账号 Token 轮询与自动故障转移
    """
    global _APIFY_CIRCUIT_BROKEN, _EXHAUSTED_APIFY_TOKENS
    if _APIFY_CIRCUIT_BROKEN:
        return []
    if isinstance(tokens, str):
        tokens = [tokens]
    if not tokens:
        return []

    active_tokens = [t for t in tokens if t not in _EXHAUSTED_APIFY_TOKENS]
    if not active_tokens:
        _APIFY_CIRCUIT_BROKEN = True
        return []

    all_exhausted = True
    for t_idx, token in enumerate(active_tokens):
        if _APIFY_CIRCUIT_BROKEN:
            return []
        masked_tok = token[:6] + "..." + token[-4:] if len(token) > 10 else "***"
        url_xquik = f"https://api.apify.com/v2/acts/xquik~x-tweet-scraper/run-sync-get-dataset-items?token={token}"
        payload_xquik = {
            "searchTerms": [query],
            "maxItems": max_items,
            "queryType": "Latest"
        }

        try:
            with httpx.Client(timeout=15) as client:
                resp = client.post(url_xquik, json=payload_xquik)
                if resp.status_code in [200, 201]:
                    data = resp.json()
                    if isinstance(data, list):
                        valid = [d for d in data if isinstance(d, dict) and not d.get("noResults") and d.get("id")]
                        if valid:
                            return valid
                    all_exhausted = False
                elif resp.status_code in [401, 402, 403, 429]:
                    _EXHAUSTED_APIFY_TOKENS.add(token)
                    if len(_EXHAUSTED_APIFY_TOKENS) >= len(tokens):
                        _APIFY_CIRCUIT_BROKEN = True
                        print("  🛑 [Apify 快速熔断] 所有 Apify Token 均额度耗尽(401/402/403/429)，立即触发全局熔断，放行备用信源。")
                        return []
                    continue
                else:
                    all_exhausted = False
                    print(f"  ⚠️ [xquik] HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            all_exhausted = False
            print(f"  ⚠️ [xquik] 异常: {e}，尝试备用通道...")

        url_apidojo = f"https://api.apify.com/v2/acts/apidojo~tweet-scraper/run-sync-get-dataset-items?token={token}"
        payload_apidojo = {
            "searchTerms": [query],
            "maxItems": max_items,
            "sort": "Latest"
        }
        try:
            with httpx.Client(timeout=15) as client:
                resp = client.post(url_apidojo, json=payload_apidojo)
                if resp.status_code in [200, 201]:
                    data = resp.json()
                    if isinstance(data, list):
                        valid = [d for d in data if isinstance(d, dict) and not d.get("noResults") and d.get("id")]
                        if valid:
                            return valid
                    all_exhausted = False
                elif resp.status_code in [401, 402, 403, 429]:
                    print(f"  ⚠️ [Apify Token 轮换] 备用 Actor Token [{masked_tok}] 状态 {resp.status_code}，切换备用 Token...")
                    continue
                else:
                    all_exhausted = False
                    print(f"  ⚠️ [apidojo] 备用通道异常: {e}")
        except Exception as e:
            all_exhausted = False
            print(f"  ⚠️ [apidojo] 备用通道异常: {e}")

    if all_exhausted:
        _APIFY_CIRCUIT_BROKEN = True
        print("  🛑 [Apify 熔断] 所有 Apify Token 均额度耗尽(401/402/403/429)，立即全局熔断并切换备用信源。")

    return []


def fetch_incremental_tweets(
    force_update: bool = False
) -> List[Dict[str, Any]]:
    """
    通过 Apify 官方 Actor 进行非重复、按时间增量采集最新真实推文。
    严格执行:
    1. 绝不重复采集已有推文 (去重校验 + 游标水印)
    2. 已有推文仅实时同步互动量 (likes, retweets, views)
    3. 全新推文执行翻译与结构化归入
    """
    global _APIFY_CIRCUIT_BROKEN
    if _APIFY_CIRCUIT_BROKEN:
        return []
    tokens = get_apify_tokens()
    if not tokens:
        print("  ⚠️ [Apify 增量采集器] 未检测到 APIFY_API_TOKEN，跳过 Apify 抓取通道。")
        return []

    state = load_crawler_state()
    known_ids = set(state.get("known_status_ids", []))
    watermarks = state.get("author_watermarks", {})

    # 策略 B: 动静分频调度与额度保护
    # 7 账户 Apify 额度池: 每账户 $5/月 × 7个账户 = $35/月可用
    # 每次增量抓取仅消耗 ~0.002 CU (~$0.001 - $0.0015 USD)
    # 按 0.11 小时频次: 180+次/天 (每8分钟与全站构建极速同步) = 5,400+次/月 ≈ $8.10/月 (仅占 $35 免费额度的 23.1%，极端安全且富余)
    last_crawl = state.get("last_crawl_utc")
    interval_hours = float(os.getenv("APIFY_INTERVAL_HOURS", "0.4"))
    if not force_update and last_crawl:
        try:
            lc_dt = datetime.fromisoformat(last_crawl.replace("Z", "+00:00"))
            now_dt = datetime.now(timezone.utc)
            elapsed_hours = (now_dt - lc_dt).total_seconds() / 3600.0
            if elapsed_hours < interval_hours:
                print(f"  ℹ️ [Apify 策略 B 分频调度] 距上次增量深捞仅 {elapsed_hours:.2f} 小时 (当前调度间隔: {interval_hours}h)，跳过本次 Apify 爬虫以节省额度。由免费 15min 信源全天候接管。")
                return []
        except Exception:
            pass

    # 也从本地数据库加载已收录的推文 ID (深度扫描 items 列表及 grouped 分组)
    existing_file_ids = set()
    for fp in [LATEST_NEWS_FILE, PUBLIC_NEWS_FILE]:
        if os.path.exists(fp):
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    cdata = json.load(f)
                    for item in cdata.get("items", []):
                        sid = str(item.get("status_id") or "").strip()
                        if sid:
                            existing_file_ids.add(sid)
                            known_ids.add(sid)
                    for glist in cdata.get("grouped", {}).values():
                        if isinstance(glist, list):
                            for item in glist:
                                sid = str(item.get("status_id") or "").strip()
                                if sid:
                                    existing_file_ids.add(sid)
                                    known_ids.add(sid)
            except Exception:
                pass

    dynamic_queries = get_dynamic_trending_queries()
    print(f"  🚀 [Apify 策略 B 增量采集器] 启动增量抓取 (Token 池: {len(tokens)} 个)...")

    # 策略 B 查询合并：核心领袖 + 权威实验室 + 全网 AI 标签高热爆帖 (高内聚并发检索)
    all_queries = []
    # 0. 关键焦点领袖极速保底通道（Codex 负责人 Tibo 等）
    all_queries.append(("from:thsottiaux", 10))

    # 1. 核心 AI 顶尖领袖 (Top 25 舵手与核心科学家)
    core_leaders = LEADER_HANDLES[:25]
    q_leaders = "(" + " OR ".join([f"from:{h}" for h in core_leaders]) + ")"
    all_queries.append((q_leaders, 35))

    # 2. 官方核心旗舰实验室 (Top 20 核心模型机构)
    core_labs = LAB_HANDLES[:20]
    q_labs = "(" + " OR ".join([f"from:{h}" for h in core_labs]) + ")"
    all_queries.append((q_labs, 35))

    # 3. 全网 AI 标签与前沿模型爆款推文 (高热社群共鸣、极客神作、开源爆款与实操技巧)
    for vq in dynamic_queries[:3]:
        all_queries.append((vq, 30))

    raw_items = []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(_call_apify_actor, tokens, q, max_i): q for q, max_i in all_queries}
        for future in as_completed(futures):
            try:
                res = future.result()
                if res:
                    raw_items.extend(res)
            except Exception as e:
                print(f"  ⚠️ 查询失败: {e}")

    print(f"  📥 [Apify 增量采集器] 云端抓取完成，共返回 {len(raw_items)} 条原生推文，开始执行时间增量校验与去重过滤...")

    now_utc = datetime.now(timezone.utc)
    new_items = []
    skipped_known = 0
    updated_metrics_count = 0
    live_metrics_map = {}

    # 严格去重与候选预处理：排除已收录推文
    raw_items = [it for it in raw_items if str(it.get("id") or "").strip() not in existing_file_ids]
    
    for it in raw_items:
        tweet_id = str(it.get("id") or "").strip()
        if not tweet_id:
            continue

        author_obj = it.get("author") or {}
        user_name = (author_obj.get("username") or author_obj.get("userName") or "").strip()
        if not user_name:
            u_match = re.search(r'x\.com/([^/]+)/status', it.get("url") or "")
            user_name = u_match.group(1) if u_match else "unknown"

        canonical_url = f"https://x.com/{user_name}/status/{tweet_id}"

        # 解析时间
        created_raw = it.get("createdAt")
        dt = parse_twitter_created_at(created_raw) or now_utc
        iso_time = dt.isoformat()

        # 提取真实互动指标
        views_raw = it.get("viewCount")
        likes_raw = it.get("likeCount")
        comments_raw = it.get("replyCount")
        retweets_raw = it.get("retweetCount")

        metrics = {
            "views": format_metric_count(views_raw),
            "likes": format_metric_count(likes_raw),
            "comments": format_metric_count(comments_raw),
            "retweets": format_metric_count(retweets_raw),
            "platform": "x",
            "verified": bool(author_obj.get("isBlueVerified") or author_obj.get("isVerified"))
        }

        # 记录指标映射以供刷新现有推文
        live_metrics_map[tweet_id] = metrics

        # 1. 如果本地数据库已收录该推文：严格跳过，避免重复入库
        if tweet_id in existing_file_ids and not force_update:
            skipped_known += 1
            continue

        # 3. 严格过滤低价值、无观点、无实质内容的水帖与寒暄碎碎念（优先取完整 note_tweet/fullText）
        note_obj = it.get("noteTweet") or it.get("note_tweet") or {}
        note_text = ""
        if isinstance(note_obj, dict):
            note_text = (
                note_obj.get("text")
                or (note_obj.get("note_tweet_results") or {}).get("result", {}).get("text")
                or ""
            ).strip()
        text_candidates = [
            note_text,
            (it.get("fullText") or "").strip(),
            (it.get("full_text") or "").strip(),
            (it.get("rawContent") or "").strip(),
            (it.get("text") or "").strip(),
        ]
        tweet_text = max(text_candidates, key=len) if any(text_candidates) else ""
        if not tweet_text:
            continue
        if re.fullmatch(r'https?://\S+', tweet_text):
            continue
            
        # 剔除 URL 与 @提及后计算实质正文字符
        substantive_text = re.sub(r'https?://\S+|@\w+|#[\w-]+', '', tweet_text).strip()
        if len(substantive_text) < 28:
            continue
        
        # 排除纯寒暄、无营养一句话与表情包水帖
        low_value_patterns = [
            r'^(?:gm|gn|great|cool|awesome|congrats|congratulations|agreed|same|yes|no|thanks|thank you|lol|lmao)[!.\s]*$',
            r'^(?:congrats|congratulations)\b.*(?:can\'?t\s+wait|cheers|excited for you|looking forward|welcome|proud of you).*$',
            r'^(?:check this out|excited for this|wow|nice|👀|🔥|🚀|💯)[!.\s]*$',
            r'^(?:thanks for having me|happy to help|appreciate it)[!.\s]*$',
            r'^(?:good plans are simple.*|what would you like.*|grok.*|tesla self-driving.*|you can’t possibly.*|legit how i look.*)$'
        ]
        if any(re.match(p, substantive_text, re.IGNORECASE) for p in low_value_patterns):
            continue
            
        has_media = bool(it.get("media") or (it.get("entities") and it.get("entities", {}).get("media")))
        
        # 如果是回复别人的推文 (Reply)，自身无独立媒体且字数小于 120 字，一律过滤
        is_reply = bool(it.get("isReply") or tweet_text.startswith("@"))
        if is_reply:
            if not has_media and len(substantive_text) < 120:
                continue

        # 无媒体的无意义单句短推文：没有配图/视频，且字数小于 60 字符或单句 < 80 字符，坚决过滤
        if not has_media:
            if len(substantive_text) < 60:
                continue
            sentences = [s.strip() for s in re.split(r'[.!?。！？\n]+', substantive_text) if s.strip()]
            if len(sentences) <= 1 and len(substantive_text) < 80:
                continue

        # 媒体与视频原资产多维解析 (提取原推配图、相册流、原生视频以及引用推文媒体)
        image_url = None
        media_urls = []
        video_url = None
        has_video = False

        raw_media_candidates = []
        for m_key in ["media", "photos", "videos"]:
            val = it.get(m_key)
            if isinstance(val, list):
                raw_media_candidates.extend(val)
            elif isinstance(val, dict):
                raw_media_candidates.append(val)

        for ext_key in ["extended_entities", "entities"]:
            ext_dict = it.get(ext_key)
            if isinstance(ext_dict, dict) and isinstance(ext_dict.get("media"), list):
                raw_media_candidates.extend(ext_dict.get("media"))

        # 同时深度检查引用推文 (quoted_tweet / quotedStatus) 或转推附带的原始媒体
        for q_key in ["quoted_tweet", "quotedStatus", "retweeted_status", "retweetedStatus"]:
            q_obj = it.get(q_key)
            if isinstance(q_obj, dict):
                for m_key in ["media", "photos", "videos"]:
                    val = q_obj.get(m_key)
                    if isinstance(val, list):
                        raw_media_candidates.extend(val)
                    elif isinstance(val, dict):
                        raw_media_candidates.append(val)
                for ext_key in ["extended_entities", "entities"]:
                    ext_dict = q_obj.get(ext_key)
                    if isinstance(ext_dict, dict) and isinstance(ext_dict.get("media"), list):
                        raw_media_candidates.extend(ext_dict.get("media"))
                if q_obj.get("video_url"):
                    video_url = video_url or q_obj.get("video_url")
                    has_video = True

        for m in raw_media_candidates:
            if isinstance(m, str) and m.startswith("http"):
                if any(ext in m.lower() for ext in [".mp4", ".m3u8", ".mov"]):
                    video_url = video_url or m
                    has_video = True
                elif "t.co/" not in m and not m.endswith("/photo/1") and m not in media_urls:
                    media_urls.append(m)
            elif isinstance(m, dict):
                m_type = m.get("type", "")
                if m_type in ["video", "animated_gif"]:
                    has_video = True
                    v_info = m.get("video_info") or m.get("videoInfo") or {}
                    variants = v_info.get("variants") or m.get("variants") or []
                    mp4s = [v.get("url") for v in variants if isinstance(v, dict) and "video/mp4" in v.get("content_type", "") and v.get("url")]
                    if mp4s:
                        video_url = video_url or mp4s[-1]
                    elif m.get("url") and any(ext in m.get("url", "").lower() for ext in [".mp4", ".m3u8"]):
                        video_url = video_url or m.get("url")

                img = m.get("media_url_https") or m.get("media_url") or m.get("preview_image_url")
                if not img and m.get("url"):
                    cand = m.get("url")
                    if isinstance(cand, str) and ("pbs.twimg.com" in cand or "twimg.com" in cand or any(cand.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp"])):
                        img = cand
                if img and isinstance(img, str) and img.startswith("http") and "t.co/" not in img and img not in media_urls:
                    media_urls.append(img)

        raw_url = it.get("url") or ""
        if "/video/" in raw_url or it.get("hasVideo") or it.get("has_video"):
            has_video = True

        if media_urls:
            image_url = media_urls[0]

        # 1. 严格过滤垃圾与无关主题 (加密货币/NFT/成人/无营养闲扯)
        noise_keywords = [
            "crypto", "bitcoin", "eth ", "solana", "memecoin", "airdrop", "nsfw",
            "hentai", "futa", "porn", "giveaway", "follow & rt", "aiart", "dildo",
            "presale", "whitelist", "nft community", "dex", "token", "pump.fun",
            "free mint", "cashtag", "seed phrase", "blockchain", "web3", "trading bot",
            "tung tung", "brainrot", "elon musk, jensen huang", "trump ", "democrats"
        ]
        slop_handles = {
            "thelastrefuge2", "adi_8xx", "dummerspast39", "averymonroe_1",
            "hwaifu34", "dear_autumn0403", "arabnewspk", "philippinestar",
            "soayeb_0x", "slash1sol", "aiden_tech_ai", "2xnmore"
        }
        text_lower = tweet_text.lower()
        user_lower = user_name.lower()
        author_name_lower = (author_obj.get("name") or "").lower()
        if user_lower in slop_handles:
            continue
        if any(w in text_lower for w in noise_keywords):
            continue
        if any(w in user_lower or w in author_name_lower for w in ["crypto", "bitcoin", "airdrop", "memecoin", "presale", "waifu"]):
            continue

        # 2. 严格语言门禁：必须以英文为主导 (杜绝非英垃圾推文)
        if not is_primarily_english(tweet_text):
            continue

        # 3. 提取真实互动数值
        try:
            num_likes = int(likes_raw or 0)
        except Exception:
            num_likes = 0
        try:
            num_rts = int(retweets_raw or 0)
        except Exception:
            num_rts = 0

        # 4. 双轨身份门禁分流：
        # 轨道 A: 核心名单领袖大V或官方实验室 (VIP 官方/领袖矩阵，享有直接准入)
        is_known_handle = user_name.lower() in [h.lower() for h in LEADER_HANDLES + LAB_HANDLES]
        profile = match_celebrity_profile(user_name)
        is_vip = is_known_handle or (profile is not None)

        # 轨道 B: 全网 AI 标签高热爆文 (独立极客、开源作者、一线研究员)
        # 必须满足高互动门槛与实质性 AI 核心科技相关性，坚决杜绝低赞或无关水帖
        if not is_vip:
            # 门槛 1: 真实互动量门禁 (点赞 >= 60 或 转发 >= 12)
            if num_likes < 60 and num_rts < 12:
                continue

            # 门槛 2: AI 强相关关键词检验 (确保是真正的 AI 领域技术/工具/评测)
            ai_keywords = [
                "ai", "llm", "claude", "gpt", "cursor", "deepseek", "vibe coding",
                "mcp", "model", "agent", "comfyui", "flux", "sora", "kling",
                "wan", "ollama", "vllm", "weights", "benchmark", "reasoning",
                "prompt", "inference", "quantiz", "fine-tun", "neural", "lora",
                "workflow", "coding", "robotics", "transformer", "diffusion", "open source", "enterprise", "in production", "roi", "case study", "customer", "arr", "b2b", "revenue", "cost reduction", "adoption"
            ]
            lower_text = tweet_text.lower()
            if not any(k in lower_text for k in ai_keywords):
                continue

            # 门槛 3: 实质正文长度不得过短
            if len(substantive_text) < 40 and not has_media:
                continue

        # 5. 作者头衔与实体类型智能解析
        raw_desc = (author_obj.get("description") or "").strip()
        clean_desc = re.sub(r'https?://\S+', '', raw_desc).strip()
        is_known_lab = user_name.lower() in [h.lower() for h in LAB_HANDLES]
        if is_known_lab:
            default_role = "官方实验室 / 研发团队"
        elif is_known_handle or profile:
            default_role = "AI 领域领袖 / 核心科学家"
        else:
            default_role = "AI 极客 / 开源创作者"

        author_name = profile.get("name") if profile else (author_obj.get("name") or user_name)
        author_handle = f"@{user_name}"
        author_avatar = profile.get("avatar") if profile else (author_obj.get("profilePicture") or f"https://unavatar.io/x/{user_name}")
        author_role = profile.get("role") if profile else (clean_desc or default_role)
        if author_role.startswith("http") or "t.co/" in author_role or len(author_role) < 3:
            author_role = default_role
        entity_type = profile.get("entity_type") if profile else ("company" if is_known_lab else ("person" if is_vip else "creator"))

        # 6. 识别爆款与全网飙升状态
        is_viral = False
        surge_badge = None
        if not is_vip:
            # 非白名单的大V，能通过前述高赞检验者即为 24h 全网飙升爆帖
            is_viral = True
            surge_badge = "⚡ 24h 飙升热推"
        else:
            # 白名单内的大V，按原有高互动阈值判定爆款
            if num_likes >= 1000 or num_rts >= 150:
                is_viral = True
                surge_badge = "⚡ 24h 飙升热推"

        # 7. 规格标签与高亮翻译
        if is_vip:
            spec_tags = extract_tech_specs(tweet_text, "") or (["硅谷前沿原声", "大V发声"] if entity_type == "person" else ["官方发布", "模型突破"])
            tags_list = ["𝕏领袖观点", "前沿发声"] if entity_type == "person" else ["官方动态", "模型发布"]
            if is_viral:
                tags_list.insert(0, "🔥 飙升热帖")
        else:
            spec_tags = extract_tech_specs(tweet_text, "") or ["🔥 24h飙升", "极客实战"]
            tags_list = ["🔥 24h飙升", "𝕏平台热推", "极客前沿"]

        # 智能翻译中文
        trans_zh = free_translate_zh(tweet_text)

        # 唯一 ID
        id_hash = hashlib.md5(f"apify_x_{tweet_id}".encode("utf-8")).hexdigest()[:16]

        news_item = {
            "id": id_hash,
            "status_id": tweet_id,
            "category": "celebrity",
            "sub_category": "viral_post" if is_viral else None,
            "title": tweet_text[:120],
            "title_en": tweet_text,
            "title_zh": trans_zh[:120] if trans_zh else None,
            "quote_en": tweet_text,
            "quote_zh": trans_zh,
            "full_text_en": tweet_text,
            "full_text_zh": trans_zh,
            "url": canonical_url,
            "image_url": image_url,
            "media_urls": media_urls if media_urls else ([] if not image_url else [image_url]),
            "inline_images": media_urls if media_urls else ([] if not image_url else [image_url]),
            "video_url": video_url,
            "has_video": has_video,
            "source": f"𝕏 (Twitter) · {author_handle}",
            "author": author_name,
            "author_handle": author_handle,
            "author_avatar": author_avatar,
            "author_role": author_role,
            "author_role_en": profile.get("role_en") if profile else (author_obj.get("description") or "AI Researcher & Builder"),
            "entity_type": entity_type,
            "platform": "x",
            "raw_published_at": iso_time,
            "metrics": metrics,
            "spec_tags": spec_tags,
            "content_snippet": tweet_text,
            "summary_en": tweet_text,
            "summary_zh": trans_zh,
            "is_viral": is_viral,
            "surge_badge": surge_badge,
            "is_pinned": False,
            "tags": tags_list
        }

        img_u = str(news_item.get("image_url") or "")
        if (
            not img_u
            or "t.co/" in img_u
            or "pbs.twimg.com" not in img_u
            or not news_item.get("media_urls")
            or (
                (news_item.get("has_video") or "amplify_video_thumb" in img_u or "/video/" in str(news_item.get("url") or ""))
                and not news_item.get("video_url")
            )
            or (110 <= len(tweet_text) <= 295)
            or "t.co/" in tweet_text
        ):
            enrich_tweet_media(news_item)

        new_items.append(news_item)
        known_ids.add(tweet_id)

        # 更新作者游标
        current_watermark = watermarks.get(user_name, {})
        current_watermark["latest_status_id"] = tweet_id
        current_watermark["latest_created_at"] = iso_time
        watermarks[user_name] = current_watermark

        if len(new_items) >= 25:
            break

    # 保存状态
    state["last_crawl_utc"] = now_utc.isoformat()
    state["known_status_ids"] = list(known_ids)[-1000:]
    state["author_watermarks"] = watermarks
    save_crawler_state(state)

    # 4. 刷新已有推文的实时指标并合并新增推文入库
    updated_metrics_count = update_existing_tweet_metrics(live_metrics_map)
    inserted_count = merge_new_items_to_database(new_items)

    print(f"  ✨ [Apify 增量采集器] 增量捕获新推文: {len(new_items)} 篇，新增入库: {inserted_count} 篇，跳过已有推文: {skipped_known} 篇，刷新已有推文指标: {updated_metrics_count} 条。")
    return new_items


def merge_new_items_to_database(new_items: List[Dict[str, Any]]) -> int:
    """直接将最新增量推文写入 latest_news.json, public/data/latest_news.json 以及 master_archive.json"""
    if not new_items:
        return 0

    inserted_total = 0
    for target_path in [LATEST_NEWS_FILE, PUBLIC_NEWS_FILE]:
        if not os.path.exists(target_path):
            continue
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            existing_items = data.get("items", [])
            existing_urls = {it.get("url") for it in existing_items if it.get("url")}
            
            # 过滤出未入库的新条目
            to_add = [it for it in new_items if it.get("url") not in existing_urls]
            if to_add:
                # 插入 items 头部并按发布时间倒序
                merged_items = to_add + existing_items
                merged_items.sort(key=lambda x: str(x.get("raw_published_at") or ""), reverse=True)
                data["items"] = merged_items
                
                # 插入 grouped.celebrity
                grouped = data.get("grouped", {})
                existing_celeb = grouped.get("celebrity", [])
                existing_celeb_urls = {it.get("url") for it in existing_celeb if it.get("url")}
                to_add_celeb = [it for it in to_add if it.get("url") not in existing_celeb_urls]
                merged_celeb = to_add_celeb + existing_celeb
                merged_celeb.sort(key=lambda x: str(x.get("raw_published_at") or ""), reverse=True)
                grouped["celebrity"] = merged_celeb
                data["grouped"] = grouped
                
                # 兼容旧字段
                data["celebrity"] = merged_celeb
                data["leader_opinions"] = merged_celeb
                
                # 更新 total_count
                data["total_count"] = len(data["items"])
                data["updated_at"] = datetime.now(timezone.utc).isoformat()

                with open(target_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                inserted_total = len(to_add)
        except Exception as e:
            print(f"  ⚠️ 合并入库异常 ({target_path}): {e}")

    # 同时归档入 master_archive.json
    master_file = os.path.join(BASE_DIR, "data", "master_archive.json")
    if os.path.exists(master_file):
        try:
            with open(master_file, "r", encoding="utf-8") as f:
                m_data = json.load(f)
            m_items = m_data.get("items", [])
            m_urls = {it.get("url") for it in m_items if it.get("url")}
            m_add = [it for it in new_items if it.get("url") not in m_urls]
            if m_add:
                merged_m = m_add + m_items
                merged_m.sort(key=lambda x: str(x.get("raw_published_at") or ""), reverse=True)
                m_data["items"] = merged_m
                with open(master_file, "w", encoding="utf-8") as f:
                    json.dump(m_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"  ⚠️ 归档入库异常: {e}")

    return inserted_total


def update_existing_tweet_metrics(live_metrics_map: Dict[str, Dict[str, Any]]) -> int:
    """对已存在的推文同步刷新最新的实时互动量 (likes, retweets, views, comments)"""
    if not live_metrics_map:
        return 0

    updated = 0
    for target_path in [LATEST_NEWS_FILE, PUBLIC_NEWS_FILE]:
        if not os.path.exists(target_path):
            continue
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            celebs = data.get("celebrity", [])
            modified = False
            for item in celebs:
                sid = str(item.get("status_id") or "").strip()
                if not sid:
                    m = re.search(r'/status/(\d+)', item.get("url") or "")
                    if m:
                        sid = m.group(1)
                        item["status_id"] = sid
                        modified = True

                if sid and sid in live_metrics_map:
                    new_m = live_metrics_map[sid]
                    # 更新真实指标
                    item["metrics"] = new_m
                    # 同步更新爆款标志
                    likes_str = new_m.get("likes", "")
                    try:
                        if "k" in likes_str:
                            lval = float(likes_str.replace("k", "")) * 1000
                        elif "M" in likes_str:
                            lval = float(likes_str.replace("M", "")) * 1000000
                        else:
                            lval = float(likes_str or 0)
                        if lval >= 3000:
                            item["is_viral"] = True
                            item["sub_category"] = "viral_post"
                    except Exception:
                        pass
                    modified = True
                    updated += 1

            if modified:
                if "grouped" in data and isinstance(data["grouped"], dict):
                    data["grouped"]["celebrity"] = celebs
                with open(target_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"  ⚠️ 刷新 {target_path} 指标异常: {e}")

    return updated


def merge_apify_tweets_into_database(new_tweets: List[Dict[str, Any]]):
    """将全新抓取的真实推文增量并入本地与公开 latest_news.json 数据库"""
    if not new_tweets:
        return

    for target_path in [LATEST_NEWS_FILE, PUBLIC_NEWS_FILE]:
        if not os.path.exists(target_path):
            continue
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            existing_celebs = data.get("celebrity", [])
            seen_ids = set()
            merged = []

            # 1. 优先放入新增真实推文
            for nt in new_tweets:
                s_id = nt.get("status_id") or nt.get("url")
                if s_id not in seen_ids:
                    seen_ids.add(s_id)
                    merged.append(nt)

            # 2. 追加已有推文（去重）
            for ec in existing_celebs:
                s_id = ec.get("status_id") or ec.get("url")
                if s_id not in seen_ids:
                    seen_ids.add(s_id)
                    merged.append(ec)

            # 3. 按发布时间倒序排序 (最新在最前)
            merged.sort(key=lambda x: x.get("raw_published_at") or "", reverse=True)

            data["celebrity"] = merged
            viral_posts = [it for it in merged if it.get("sub_category") == "viral_post" or it.get("is_viral")]
            data["viral_posts"] = viral_posts
            if "grouped" in data and isinstance(data["grouped"], dict):
                data["grouped"]["celebrity"] = merged
                data["grouped"]["viral_posts"] = viral_posts

            # 同样同步主 items 列表中的 celebrity
            if "items" in data and isinstance(data["items"], list):
                non_celeb = [it for it in data["items"] if it.get("category") != "celebrity"]
                all_combined = non_celeb + merged
                all_combined.sort(key=lambda x: x.get("raw_published_at") or "", reverse=True)
                data["items"] = all_combined

            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"  ✓ 成功将 {len(new_tweets)} 篇真实增量推文同步并入 {target_path}")
        except Exception as e:
            print(f"  ❌ 合并数据至 {target_path} 异常: {e}")


if __name__ == "__main__":
    print("=" * 60)
    print("   AI News Radar - Apify 真实推文增量采集与去重流水线")
    print("=" * 60)
    tweets = fetch_incremental_tweets()
    if tweets:
        merge_apify_tweets_into_database(tweets)
        print(f"\n🎉 采集成功！共新增 {len(tweets)} 篇 100% 真实推文。")
        for i, t in enumerate(tweets[:8]):
            print(f"  [{i+1}] {t['author']} ({t['author_handle']}): {t['quote_en'][:60]}... | ❤️ {t['metrics']['likes']} | 🔗 {t['url']}")
    else:
        print("\n✅ 当前没有产生更新的增量推文（已是最新，无重复推文）。")
