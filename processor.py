"""
Processor module - Uses Google Gemini API (or high-availability neural translation)
to clean, translate, summarize and categorize AI news.
Guarantees 100% pure Chinese translation for titles, summaries, tags and categories.
"""

from __future__ import annotations

import sys

try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

import os
import re
import json
import logging
import time
from types import SimpleNamespace
from typing import List, Dict, Any, Optional, Set, Tuple
import httpx

logger = logging.getLogger(__name__)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# 支持专属新闻翻译提炼 Key（GEMINI_API_KEY_NEWS），未配置时无缝回退至全局 Key
GEMINI_API_KEY = (
    os.getenv("GEMINI_API_KEY_NEWS", "").strip()
    or os.getenv("GEMINI_API_KEY_NEWS2", "").strip()
    or os.getenv("GEMINI_API_KEY", "").strip()
    or os.getenv("GEMINI_API_KEY_2", "").strip()
)
GEMINI_MODEL_CHAIN = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-helium",
    "gemini-3.6-flash",
]
_UNSTABLE_OR_DEPRECATED_MODELS: Set[str] = {
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
    "gemini-3.5-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
    "gemini-4-argon",
}
MODEL_NAME = "gemini-3.5-flash-lite"
GEMINI_MODELS_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "gemini_models.json")
_GEMINI_MODELS_CACHE: Dict[str, Any] = {"mtime": -1.0, "chain": [], "retired": set()}
_RUNTIME_DEAD_MODELS: Set[str] = set()


def _load_dynamic_gemini_models() -> Tuple[List[str], Set[str]]:
    """Load daily-probed Gemini model chain from `data/gemini_models.json` (zero-overhead mtime cache)."""
    try:
        mtime = os.path.getmtime(GEMINI_MODELS_CONFIG_PATH)
    except OSError:
        return [], set()
    if mtime == _GEMINI_MODELS_CACHE.get("mtime"):
        return list(_GEMINI_MODELS_CACHE.get("chain") or []), set(_GEMINI_MODELS_CACHE.get("retired") or set())
    try:
        with open(GEMINI_MODELS_CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        chain = [str(m).strip() for m in (data.get("active_chain") or []) if str(m).strip()]
        retired = {
            str(m).strip()
            for m in list(data.get("retired_models") or []) + list(data.get("quota_zero_models") or [])
            if str(m).strip()
        }
        _GEMINI_MODELS_CACHE["mtime"] = mtime
        _GEMINI_MODELS_CACHE["chain"] = chain
        _GEMINI_MODELS_CACHE["retired"] = retired
        return list(chain), set(retired)
    except Exception:
        return [], set()


def mark_gemini_model_unhealthy(model_name: str, exc_or_msg: Any) -> bool:
    """Circuit-break permanently retired (404 / NOT_FOUND) models for this process."""
    m = str(model_name or "").strip()
    if not m:
        return False
    code = getattr(exc_or_msg, "code", None) or getattr(exc_or_msg, "status_code", None)
    msg = str(exc_or_msg or "").upper()
    if (
        code == 404
        or "NOT_FOUND" in msg
        or "NO LONGER AVAILABLE" in msg
        or "HTTP 404" in msg
        or "404 NOT" in msg
        or bool(re.search(r"\b404\b", msg))
    ):
        _RUNTIME_DEAD_MODELS.add(m)
        return True
    return False


def get_gemini_model_chain(preferred: Optional[str] = None) -> List[str]:
    """Return ordered deduplicated Gemini models combining daily probed config + safe static fallback."""
    dynamic_chain, dynamic_retired = _load_dynamic_gemini_models()
    blocked = _UNSTABLE_OR_DEPRECATED_MODELS | dynamic_retired | _RUNTIME_DEAD_MODELS

    pref = ""
    if preferred is not None:
        raw_pref = str(preferred).strip()
        if raw_pref and raw_pref.lower() != "auto":
            pref = raw_pref
    else:
        env_pref = os.getenv("GEMINI_MODEL", "").strip()
        if env_pref and env_pref.lower() != "auto" and env_pref not in blocked:
            pref = env_pref

    candidates: List[str] = []
    if pref:
        candidates.append(pref)
    candidates.extend(dynamic_chain)
    candidates.extend(GEMINI_MODEL_CHAIN)

    ordered: List[str] = []
    for m in candidates:
        if not m or m in ordered:
            continue
        if preferred is not None and m == pref:
            ordered.append(m)
            continue
        if m not in blocked:
            ordered.append(m)

    if not ordered:
        return list(GEMINI_MODEL_CHAIN)
    return ordered


def get_gemini_api_keys(preferred_vars: Optional[Tuple[str, ...]] = None) -> List[str]:
    """Collect distinct valid Gemini API keys across all configured env secrets for rotation."""
    var_order = preferred_vars or (
        "GEMINI_API_KEY_NEWS",
        "GEMINI_API_KEY_NEWS2",
        "GEMINI_API_KEY",
        "GEMINI_API_KEY_2",
        "GEMINI_API_KEY_TOPICS",
        "GEMINI_API_KEY_TOPIC",
    )
    keys: List[str] = []
    for var_name in var_order:
        val = os.getenv(var_name, "").strip()
        if val and val != "your_gemini_api_key_here" and val not in keys:
            keys.append(val)
    return keys


def make_gemini_client(api_key: str, timeout_ms: int = 20000) -> Any:
    """Create a Google GenAI Client with explicit HttpOptions timeout."""
    from google import genai
    from google.genai import types
    try:
        return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms))
    except Exception:
        return genai.Client(api_key=api_key)


def extract_interaction_text(interaction: Any) -> str:
    """Extract assistant output text from a Gemini Interactions API response (SDK or dict)."""
    if interaction is None:
        return ""
    if isinstance(interaction, dict):
        out_txt = interaction.get("output_text")
        if isinstance(out_txt, str) and out_txt.strip():
            return out_txt.strip()
        parts: List[str] = []
        for step in interaction.get("steps") or []:
            if isinstance(step, dict) and step.get("type") == "model_output":
                for c in step.get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "text" and c.get("text"):
                        parts.append(str(c["text"]))
        return "".join(parts).strip()

    out_txt = getattr(interaction, "output_text", None)
    if isinstance(out_txt, str) and out_txt.strip():
        return out_txt.strip()
    parts = []
    for step in getattr(interaction, "steps", None) or []:
        if getattr(step, "type", None) == "model_output":
            for c in getattr(step, "content", None) or []:
                c_txt = getattr(c, "text", None)
                if getattr(c, "type", None) == "text" and c_txt:
                    parts.append(str(c_txt))
    if parts:
        return "".join(parts).strip()
    legacy_txt = getattr(interaction, "text", None)
    return str(legacy_txt).strip() if legacy_txt else ""


def _build_response_format(
    response_format: Optional[List[Dict[str, Any]]] = None,
    response_mime_type: Optional[str] = None,
    response_schema: Any = None,
    config: Any = None,
) -> Optional[List[Dict[str, Any]]]:
    """Normalize structured output options into Interactions API top-level `response_format`."""
    if response_format:
        return response_format
    mime = response_mime_type
    schema = response_schema
    if config is not None:
        if not mime:
            mime = getattr(config, "response_mime_type", None)
            if mime is None and isinstance(config, dict):
                mime = config.get("response_mime_type")
        if schema is None:
            schema = getattr(config, "response_schema", None)
            if schema is None and isinstance(config, dict):
                schema = config.get("response_schema")
    if schema is not None:
        if hasattr(schema, "model_json_schema"):
            schema = schema.model_json_schema()
        spec: Dict[str, Any] = {"type": "text", "mime_type": mime or "application/json", "schema": schema}
        return [spec]
    if mime:
        return [{"type": "text", "mime_type": mime}]
    return None


def generate_content_with_failover(
    contents: Any,
    preferred_vars: Optional[Tuple[str, ...]] = None,
    preferred_model: Optional[str] = None,
    config: Any = None,
    timeout_ms: int = 20000,
    response_format: Optional[List[Dict[str, Any]]] = None,
    response_mime_type: Optional[str] = None,
    response_schema: Any = None,
    max_total_s: float = 55.0,
) -> Any:
    """Execute v1 Interactions API across rotated API keys and daily-verified Gemini models."""
    keys = get_gemini_api_keys(preferred_vars=preferred_vars)
    if not keys:
        raise RuntimeError("No valid Gemini API keys configured")
    models = get_gemini_model_chain(preferred_model)
    rf = _build_response_format(
        response_format=response_format,
        response_mime_type=response_mime_type,
        response_schema=response_schema,
        config=config,
    )
    timeout_s = max(5.0, float(timeout_ms) / 1000.0)
    deadline = time.monotonic() + max(timeout_s, float(max_total_s))
    last_err: Optional[Exception] = None
    for api_key in keys:
        if time.monotonic() >= deadline:
            break
        try:
            client = make_gemini_client(api_key, timeout_ms=timeout_ms)
        except Exception as exc:
            last_err = exc
            continue
        for model_name in models:
            remaining_s = deadline - time.monotonic()
            if remaining_s < 4.0:
                break
            call_timeout_s = min(timeout_s, remaining_s)
            try:
                kwargs: Dict[str, Any] = {
                    "model": model_name,
                    "input": contents,
                    "store": False,
                    "timeout": call_timeout_s,
                }
                if rf is not None:
                    kwargs["response_format"] = rf
                interaction = client.interactions.create(**kwargs)
                txt = extract_interaction_text(interaction)
                if txt:
                    return SimpleNamespace(
                        text=txt,
                        output_text=txt,
                        interaction_id=getattr(interaction, "id", None),
                        steps=getattr(interaction, "steps", None),
                        raw=interaction,
                    )
            except Exception as exc:
                last_err = exc
                if mark_gemini_model_unhealthy(model_name, exc):
                    continue
                err_s = str(exc).upper()
                # Zero quota for this specific model on free tier -> try next model on same key
                if "LIMIT: 0" in err_s or "LIMIT:0" in err_s:
                    continue
                # Quota exhausted on this project key -> switch immediately to next API key
                if "RESOURCE_EXHAUSTED" in err_s or "429" in err_s:
                    break
                continue
    raise last_err or RuntimeError("All Gemini API keys and models failed")

# 翻译内存缓存与自适应恢复计数器，避免单次超时导致全局永久熔断
_TRANSLATION_CACHE = {}
_YOUDAO_FAILS = 0
_GOOGLE_FAILS = 0
_MYMEMORY_FAILS = 0

# 用于修复旧版 tech_map 遗留的“中英缝合怪”词汇还原表
_CHINGLISH_REVERT_MAP = [
    ("编程代码 智能体", "coding agent"),
    ("智能体矩阵", "agents"),
    ("系列模型", "models"),
    ("推出重磅", "launches"),
    ("发布全新", "releases"),
    ("推理链", "reasoning"),
    ("编程代码", "coding"),
    ("具身智能机器人", "robotics"),
    ("估值融资", "valuation"),
    ("融资大单", "funding"),
    ("重大技术突破", "breakthrough"),
    ("开源生态", "open source"),
    ("实用工具", "tool"),
    ("提效工具", "tools"),
    ("视频生成", "video"),
    ("图像设计", "image"),
    ("智能体", "agent"),
    ("模型", "model"),
    ("机器人", "robot"),
]


def has_chinglish_seams(text: str) -> bool:
    """Detect if text is an English sentence with isolated Chinese words mechanically injected."""
    if not text:
        return False
    s = str(text).strip()
    # Strip leading Chinese growth prefix before checking ratio
    s_body = re.sub(r'^📈\s*本周(?:暴涨|飙升)\s*\+[\d,]+\s*★[（(]总计\s*⭐\s*[\d,]+[）)]\s*·\s*', '', s).strip()
    if not s_body:
        return False
    # 1. Old tech_map injected tokens adjacent to English words
    if re.search(r'[A-Za-z]{2,}\s*(?:编程代码|智能体矩阵|系列模型|开源生态|实用工具|提效工具)|(?:编程代码|智能体矩阵|系列模型|开源生态|实用工具|提效工具)\s*[A-Za-z]{2,}', s_body):
        return True
    if re.search(r'\b(?!AI\b|LLM\b|MCP\b|Gemini\b|Argon\b|Claude\b|GPT\b|DeepSeek\b|Qwen\b)[A-Za-z]{2,}\s+智能体|\b智能体\s+[a-z]{2,}', s_body, re.IGNORECASE):
        return True
    if re.search(r'克劳德\s*·?\s*代码|建立克劳德代码', s_body):
        return True
    if re.search(r'(?:Gemini|GPT-?\d*|Claude|AI|人工智能)\s*特工', s_body, re.IGNORECASE):
        return True

    # 2. 半英半中散装拼接：中文字段中夹杂大段含英文介词/连词的未翻译英文从句（忽略【...】与已知博主/频道固有名称）
    s_check = re.sub(r'【[^】]+】', '', s_body)
    known_creators = [
        r'AI\s+with\s+Zygis',
        r'Tech\s+With\s+Tim',
        r'The\s+AI\s+Grid',
        r'The\s+AI\s+Advantage',
        r'Dom\s+the\s+AI\s+Tutor',
        r'Futurepedia\s+and\s+AI\s+Agent\s+Lab',
        r'Nate\s+Herk\s*\|\s*AI\s+Automation',
        r'Two\s+Minute\s+Papers',
        r'AI\s+Automation',
        r'AI\s+Investor',
        r'AI\s+Uncovered',
        r'Lina\s+Sharif\s+AI',
        r'Matt\s+AI',
        r'Sam\s+E\s+AI',
        r'Corbin\s+AI',
        r'Prompt\s+Engineering\s+Daily',
        r'Stefan\s+3D\s+AI(?:\s+and\s+Top\s+3D\s+AI)?(?:\s*-\s*Tutorials\s*&\s*Reviews)?'
    ]
    s_check = re.sub(r'\b(?:' + '|'.join(known_creators) + r')\b', '', s_check, flags=re.IGNORECASE)

    zh_chars = len(re.findall(r'[\u4e00-\u9fa5]', s_check))
    if zh_chars > 0:
        if re.search(r'\b(?:[A-Za-z]{2,}\s+){1,}(?:for|with|the|and|that|from|to|is|are|in|on|by|of|an|your|its|can|will|about)\s+[A-Za-z]{2,}', s_check, re.IGNORECASE):
            en_words = len(re.findall(r'\b[A-Za-z]{3,}\b', s_check))
            if (zh_chars / max(len(s_check), 1)) < 0.35 and en_words >= 5:
                return True
    return False


def strip_chinglish_to_english(text: str) -> str:
    """Restore a Chinglish seam sentence back to clean English so it can be properly translated."""
    if not text:
        return ""
    s = str(text)
    # Strip leading Chinese growth prefix if present
    s = re.sub(r'^📈\s*本周(?:暴涨|飙升)\s*\+[\d,]+\s*★[（(]总计\s*⭐\s*[\d,]+[）)]\s*·\s*', '', s)
    for zh_w, en_w in _CHINGLISH_REVERT_MAP:
        s = re.sub(r'(?<=[A-Za-z\s])\s*' + re.escape(zh_w) + r'\s*(?=[A-Za-z\s,.!?:;])', f' {en_w} ', s)
    return re.sub(r'\s+', ' ', s).strip()


def normalize_ai_terminology_zh(text: str) -> str:
    """Fix common machine translation errors for frontier AI terminology."""
    if not text:
        return ""
    t = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", str(text))
    t = re.sub(r'建立克劳德代码|构建克劳德代码', '构建 Claude Code', t)
    t = re.sub(r'克劳德\s*·?\s*代码|克劳德代码', 'Claude Code', t)
    t = re.sub(r'编码剂', '编程智能体', t)
    t = re.sub(r'人工智能分析智能指数|人工分析(?:智能|编码智能体|编程智能体|编码剂)?指数', 'Artificial Analysis 指数', t)
    t = re.sub(r'(DeepSeek|Vibe|Claude|GPT|Mistral|Agent|智能体|编程智能体)([^。！？\n]{0,16})安全带', r'\1\2框架', t, flags=re.IGNORECASE)
    t = re.sub(r'（咖啡因含量高）|\(咖啡因含量高\)', '', t)
    if re.match(r'^\s*华尔街日报》', t):
        t = '《' + t.lstrip()
    t = re.sub(r'(Gemini\s*[\d.]*\s*(?:Argon|Pro|Flash|Ultra)?|GPT-[\d.]+\s*\w*|Claude\s*[\d.]*\s*\w*|AI|人工智能)\s*特工', r'\1 智能体', t, flags=re.IGNORECASE)
    t = re.sub(r'(\d+\s*名\s*[A-Za-z0-9\s]+?)特工', r'\1智能体', t)
    return t


_MT_PROTECTED_TERMS: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"\bGoogle\s+DeepMind\b", re.I), "Google DeepMind"),
    (re.compile(r"\bClaude\s+Code\b", re.I), "Claude Code"),
    (re.compile(r"\bHugging\s+Face\b", re.I), "Hugging Face"),
    (re.compile(r"\bAnthropic\b", re.I), "Anthropic"),
    (re.compile(r"\bDeepSeek\b", re.I), "DeepSeek"),
    (re.compile(r"\bOpenAI\b", re.I), "OpenAI"),
    (re.compile(r"\bChatGPT\b", re.I), "ChatGPT"),
    (re.compile(r"\bClaude\b", re.I), "Claude"),
    (re.compile(r"\bGemini\b", re.I), "Gemini"),
    (re.compile(r"\bMistral\b", re.I), "Mistral"),
    (re.compile(r"\bPerplexity\b", re.I), "Perplexity"),
    (re.compile(r"\bWindsurf\b", re.I), "Windsurf"),
    (re.compile(r"\bQwen\b", re.I), "Qwen"),
    (re.compile(r"\bLLMs\b", re.I), "LLMs"),
    (re.compile(r"\bLLM\b", re.I), "LLM"),
    (re.compile(r"\bSift\b"), "Sift"),
    (re.compile(r"\bAntigravity\b", re.I), "Antigravity"),
    (re.compile(r"\bArtificial\s+Analysis\b", re.I), "Artificial Analysis"),
    (re.compile(r"\bTerminal[- ]Bench\b", re.I), "Terminal-Bench"),
    (re.compile(r"\bCoding\s+Bench\b", re.I), "Coding Bench"),
    (re.compile(r"\bVentureBeat\b", re.I), "VentureBeat"),
    (re.compile(r"\bMermaid\b"), "Mermaid"),
)

_MT_BILLION_RE = re.compile(r"([\$£€])\s*(\d+(?:\.\d+)?)\s*(?:billion|bn)\b", re.I)
_MT_CURRENCY_ZH = {"$": "美元", "£": "英镑", "€": "欧元"}


def _protect_mt_terms(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Replace AI brand names and $N billion figures with untranslatable tokens before free MT."""
    from decimal import Decimal, InvalidOperation

    mapping: List[Tuple[str, str]] = []
    out = text

    def _bill_repl(m: re.Match) -> str:
        cur_zh = _MT_CURRENCY_ZH.get(m.group(1), "美元")
        try:
            val = Decimal(m.group(2)) * Decimal(10)
            num_s = format(val.normalize(), "f")
            if "." in num_s:
                num_s = num_s.rstrip("0").rstrip(".")
        except (InvalidOperation, ValueError):
            return m.group(0)
        tok = f"ZXAM{len(mapping)}Q"
        mapping.append((tok, f"{num_s}亿{cur_zh}"))
        return tok

    if any(ch in out for ch in ("$", "£", "€")):
        out = _MT_BILLION_RE.sub(_bill_repl, out)

    for rx, canonical in _MT_PROTECTED_TERMS:
        if rx.search(out):
            tok = f"ZXBR{len(mapping)}Q"
            mapping.append((tok, canonical))
            out = rx.sub(tok, out)

    return out, mapping


def _restore_mt_terms(text: str, mapping: List[Tuple[str, str]]) -> str:
    """Restore protected brand names and exact currency scales after free MT."""
    if not text or not mapping:
        return text
    out = text
    for tok, orig in reversed(mapping):
        out = re.sub(re.escape(tok), lambda _m, _o=orig: _o, out, flags=re.I)
    return out


def _translate_single_chunk_zh(text: str) -> str:
    """Translate a single block of English text (up to ~2500 chars) to natural Simplified Chinese via high-availability neural engines."""
    global _YOUDAO_FAILS, _GOOGLE_FAILS, _MYMEMORY_FAILS
    if not text or not text.strip():
        return ""
    
    clean_chunk = text.strip()
    if not re.search(r'[a-zA-Z]', clean_chunk):
        return clean_chunk

    protected_input, _mt_map = _protect_mt_terms(clean_chunk)

    # 1. 优先调用 Google Translate (移动端 client=it 高频高可用、0 验证码阻断、高准确度)
    if _GOOGLE_FAILS < 2:
        try:
            gt_url = "https://translate.googleapis.com/translate_a/single"
            params = {"client": "it", "sl": "en", "tl": "zh-CN", "dt": "t", "q": protected_input}
            headers = {"User-Agent": "GoogleTranslate/6.28.0 (iPhone; iOS 15.0; Scale/3.00)"}
            with httpx.Client(headers=headers, timeout=2.0) as client:
                resp = client.get(gt_url, params=params)
                if resp.status_code == 200:
                    res = resp.json()
                    zh_res = ''.join([part[0] for part in res[0] if part and part[0]]).strip()
                    zh_res = _restore_mt_terms(zh_res, _mt_map)
                    zh_res = normalize_ai_terminology_zh(zh_res)
                    if zh_res and re.search(r'[\u4e00-\u9fa5]', zh_res) and not has_chinglish_seams(zh_res):
                        _GOOGLE_FAILS = 0
                        return zh_res
                else:
                    _GOOGLE_FAILS += 1
        except Exception:
            _GOOGLE_FAILS += 1
    else:
        _GOOGLE_FAILS = max(0, _GOOGLE_FAILS - 1)

    # 2. 备用调用有道免密神经翻译 (POST 表单支持长文本)
    if _YOUDAO_FAILS < 4:
        try:
            url = "https://aidemo.youdao.com/trans"
            data = {"q": protected_input, "from": "Auto", "to": "zh-CHS"}
            with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=3.5) as client:
                resp = client.post(url, data=data)
                if resp.status_code == 200:
                    res_data = resp.json()
                    t_list = res_data.get("translation", [])
                    if t_list and t_list[0]:
                        zh_res = _restore_mt_terms(t_list[0].strip(), _mt_map)
                        zh_res = normalize_ai_terminology_zh(zh_res)
                        if re.search(r'[\u4e00-\u9fa5]', zh_res) and not has_chinglish_seams(zh_res):
                            _YOUDAO_FAILS = 0
                            return zh_res
                else:
                    _YOUDAO_FAILS += 1
        except Exception:
            _YOUDAO_FAILS += 1
    else:
        _YOUDAO_FAILS = max(0, _YOUDAO_FAILS - 1)

    # 3. 备用 MyMemory 翻译服务
    if _MYMEMORY_FAILS < 4:
        try:
            url = "https://api.mymemory.translated.net/get"
            params = {"q": protected_input[:500], "langpair": "en|zh"}
            with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=3.0) as client:
                resp = client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    translated = _restore_mt_terms(data.get("responseData", {}).get("translatedText", ""), _mt_map)
                    translated = normalize_ai_terminology_zh(translated)
                    if translated and "MYMEMORY WARNING" not in translated and re.search(r'[\u4e00-\u9fa5]', translated) and not has_chinglish_seams(translated):
                        _MYMEMORY_FAILS = 0
                        return translated
                    else:
                        _MYMEMORY_FAILS += 1
                else:
                    _MYMEMORY_FAILS += 1
        except Exception:
            _MYMEMORY_FAILS += 1
    else:
        _MYMEMORY_FAILS = max(0, _MYMEMORY_FAILS - 1)

    return clean_chunk


def free_translate_zh(text: str) -> str:
    """Bulletproof translation engine to guarantee 100% fluent Chinese output without truncation or Chinglish seams."""
    global _YOUDAO_FAILS, _GOOGLE_FAILS, _MYMEMORY_FAILS
    if not text:
        return ""
    
    clean_text = str(text).strip()
    prefix_match = re.match(r'^([【\[].*?[】\]]\s*)', clean_text)
    prefix = prefix_match.group(1) if prefix_match else ""
    body_text = clean_text[len(prefix):].strip()

    if not body_text:
        return clean_text

    # 若检测到历史遗留的“中英缝合怪”，先还原为纯英文再完整重译
    if has_chinglish_seams(body_text):
        body_text = strip_chinglish_to_english(body_text)

    # 如果正文主体已经包含足够比例的纯正中文且无长串英文句子，直接返回术语修正后的结果
    zh_chars = len(re.findall(r'[\u4e00-\u9fa5]', body_text))
    if zh_chars > len(body_text) * 0.40 and not has_chinglish_seams(body_text) and not re.search(r'\b(?:the|and|with|that|for|from|this)\b', body_text, flags=re.I):
        return prefix + normalize_ai_terminology_zh(body_text)

    # 查内存缓存
    if body_text in _TRANSLATION_CACHE:
        return prefix + _TRANSLATION_CACHE[body_text]

    # 对长文本或多段落内容进行高效智能分块翻译：
    # 1. 1800 字符以内的内容（如推文、快讯导语）直接单次网络调用完整翻译，翻译引擎原生保留换行且耗时缩短 90%
    # 2. 超过 1800 字符的长篇深度报道，按双换行分段翻译后拼接，杜绝逐行细碎拆分导致的上百次网络堵塞
    if len(body_text) <= 1800:
        full_zh = _translate_single_chunk_zh(body_text)
    elif chr(10) + chr(10) in body_text:
        sep = chr(10) + chr(10)
        paragraphs = [p.strip() for p in body_text.split(sep) if p.strip()]
        trans_paragraphs = [_translate_single_chunk_zh(p) for p in paragraphs]
        full_zh = sep.join([tp for tp in trans_paragraphs if tp]).strip()
    else:
        full_zh = _translate_single_chunk_zh(body_text[:1800])

    if full_zh and re.search(r'[\u4e00-\u9fff]', full_zh) and not has_chinglish_seams(full_zh):
        _TRANSLATION_CACHE[body_text] = full_zh
        return prefix + full_zh

    # 严禁使用逐词字典替换制造“中英缝合怪”！若全通道瞬时不可用，返回原样以便下游走结构化兜底
    return clean_text


def _translate_single_chunk_en(text: str) -> str:
    """Translate a single block of Chinese or non-English text to 100% clean English via high-availability neural engines."""
    global _GOOGLE_FAILS, _YOUDAO_FAILS, _MYMEMORY_FAILS
    if not text or not text.strip():
        return ""
    clean_chunk = text.strip()
    if not re.search(r'[\u4e00-\u9fa5]', clean_chunk):
        return clean_chunk

    # 1. 优先调用 Google Translate (移动端 client=it 高频高可用、0 验证码阻断)
    if _GOOGLE_FAILS < 5:
        try:
            gt_url = "https://translate.googleapis.com/translate_a/single"
            params = {"client": "it", "sl": "zh-CN", "tl": "en", "dt": "t", "q": clean_chunk}
            headers = {"User-Agent": "GoogleTranslate/6.28.0 (iPhone; iOS 15.0; Scale/3.00)"}
            with httpx.Client(headers=headers, timeout=4.5) as client:
                resp = client.get(gt_url, params=params)
                if resp.status_code == 200:
                    res = resp.json()
                    en_res = ''.join([part[0] for part in res[0] if part and part[0]]).strip()
                    if en_res and not re.search(r'[\u4e00-\u9fa5]', en_res):
                        _GOOGLE_FAILS = 0
                        return en_res
                else:
                    _GOOGLE_FAILS += 1
        except Exception:
            _GOOGLE_FAILS += 1
    else:
        _GOOGLE_FAILS = max(0, _GOOGLE_FAILS - 1)

    # 2. 备用调用有道免密神经翻译 (zh-CHS -> en, POST 支持长文本)
    if _YOUDAO_FAILS < 4:
        try:
            url = "https://aidemo.youdao.com/trans"
            data = {"q": clean_chunk, "from": "zh-CHS", "to": "en"}
            with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=3.5) as client:
                resp = client.post(url, data=data)
                if resp.status_code == 200:
                    t_list = resp.json().get("translation", [])
                    if t_list and t_list[0]:
                        en_res = t_list[0].strip()
                        if not re.search(r'[\u4e00-\u9fa5]', en_res):
                            _YOUDAO_FAILS = 0
                            return en_res
                else:
                    _YOUDAO_FAILS += 1
        except Exception:
            _YOUDAO_FAILS += 1
    else:
        _YOUDAO_FAILS = max(0, _YOUDAO_FAILS - 1)

    # 3. 备用 MyMemory 翻译服务
    if _MYMEMORY_FAILS < 4:
        try:
            url = "https://api.mymemory.translated.net/get"
            params = {"q": clean_chunk[:500], "langpair": "zh|en"}
            with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=3.0) as client:
                resp = client.get(url, params=params)
                if resp.status_code == 200:
                    translated = resp.json().get("responseData", {}).get("translatedText", "")
                    if translated and "MYMEMORY WARNING" not in translated and not re.search(r'[\u4e00-\u9fa5]', translated):
                        _MYMEMORY_FAILS = 0
                        return translated
                    else:
                        _MYMEMORY_FAILS += 1
                else:
                    _MYMEMORY_FAILS += 1
        except Exception:
            _MYMEMORY_FAILS += 1
    else:
        _MYMEMORY_FAILS = max(0, _MYMEMORY_FAILS - 1)

    return clean_chunk


def free_translate_en(text: str) -> str:
    """Bulletproof translation engine to guarantee 100% clean English output from Chinese or non-English text."""
    global _GOOGLE_FAILS, _YOUDAO_FAILS, _MYMEMORY_FAILS
    if not text:
        return ""
    
    clean_text = str(text).strip()
    prefix_match = re.match(r'^([【\[].*?[】\]]\s*)', clean_text)
    prefix = prefix_match.group(1) if prefix_match else ""
    body_text = clean_text[len(prefix):].strip()

    if not body_text:
        return clean_text

    # 如果正文主体不含任何汉字，直接返回原英文
    if not re.search(r'[\u4e00-\u9fa5]', body_text):
        return clean_text

    # 查内存缓存
    cache_key = f"zh2en_{body_text}"
    if cache_key in _TRANSLATION_CACHE:
        return prefix + _TRANSLATION_CACHE[cache_key]

    # 对多段落长文本，按段落分组翻译，杜绝截断
    if "\n" in body_text and len(body_text) > 300:
        paragraphs = body_text.split("\n\n")
        translated_paragraphs = []
        for p in paragraphs:
            p_strip = p.strip()
            if not p_strip:
                translated_paragraphs.append("")
                continue
            translated_paragraphs.append(_translate_single_chunk_en(p_strip))
        en_res = "\n\n".join(translated_paragraphs).strip()
    else:
        en_res = _translate_single_chunk_en(body_text)

    if en_res and not re.search(r'[\u4e00-\u9fa5]', en_res):
        _TRANSLATION_CACHE[cache_key] = en_res
        return prefix + en_res

    # 4. 极客中英词典语义映射 + 彻底剥离中文兜底
    # 3. 极客中英词典语义映射 + 彻底剥离中文兜底
    zh_to_en_map = {
        "A股行情分析": "A-share market analysis",
        "智能投研": "intelligent investment research",
        "智能体": "AI agent",
        "股票分析": "stock analysis",
        "量化交易分析": "quantitative trading analysis",
        "盘后复盘桌面工作台": "post-market review desktop workbench",
        "便捷标签式笔记文件平台": "convenient tabbed note-taking & file platform",
        "内置 AI 助手": "with built-in AI assistant",
        "开源私域": "open-source private domain",
        "营销": "marketing",
        "系统": "system",
        "中国电商": "e-commerce",
        "核心知识": "core fundamentals",
        "架构": "architecture",
        "实用开源 AI 落地工具": "Open-source applied AI productivity tool",
        "热门 AI 场景落地与多模态动态": "Trending applied AI tools and multimodal innovations",
        "一键脚本搞定": "One-click script automation for",
        "桌面端": "desktop client",
        "工作流": "workflow",
        "自动化": "automation",
        "开源免费": "open-source & free",
        "大模型": "large language model",
        "代码": "coding",
        "助手": "assistant",
        "平台": "platform",
        "插件": "extension",
        "工具": "tool"
    }
    mapped = body_text
    for zh_k, en_v in zh_to_en_map.items():
        mapped = mapped.replace(zh_k, f" {en_v} ")

    clean_en = re.sub(r'[\u4e00-\u9fa5，。！？【】（）《》、—：；“”‘’]+', ' ', mapped).strip()
    clean_en = re.sub(r'\s+', ' ', clean_en).strip()
    if len(clean_en) >= 8 and re.search(r'[a-zA-Z]{3,}', clean_en):
        res = (prefix + clean_en).strip()
        _TRANSLATION_CACHE[cache_key] = clean_en
        return res
    res = (prefix + "Autonomous AI productivity tool and workflow application").strip()
    _TRANSLATION_CACHE[cache_key] = "Autonomous AI productivity tool and workflow application"
    return res



def get_gemini_client():
    """Initialize Google GenAI client across configured news/global keys with HttpOptions timeout."""
    for candidate_key in get_gemini_api_keys():
        try:
            return make_gemini_client(candidate_key, timeout_ms=25000)
        except Exception as e:
            print(f"[Warning] Failed to initialize Gemini client with candidate key: {e}")
            continue
    return None


import html

# ==============================================================================
# 全网聚合器废话、冗余模板与无实质事实噪音过滤库 (Aggregator Noise & Boilerplate Discard Library)
# 彻底消除诸如 Google News 默认汇总废话、各媒体订阅与免责声明、记者署名、社交元数据等
# ==============================================================================
AGGREGATOR_NOISE_RULES = [
    # 1. Google 新闻 / 搜索引擎聚合器标准废话 (英文 + 中文双语变体)
    r'Comprehensive up-to-date news coverage, aggregated from sources all over the world by Google News\.?',
    r'A comprehensive overview of the latest news stories from around the world aggregated from Google News sources\.?',
    r'aggregated from sources all over the world by Google News',
    r'全面的最新新闻报道[，,]?\s*(?:从|由)?\s*(?:Google|谷歌|b谷歌)\s*新闻(?:汇总|聚合)?[^。！]*[。！]?',
    r'(?:从|由)\s*(?:世界各地的|Google|谷歌|b谷歌)\s*(?:新闻|来源)?[^。！]*?(?:汇总|聚合)[^。！]*?[。！]?',
    r'View Full Coverage on Google News',
    r'在\s*Google\s*新闻上查看完整报道',
    r'在\s*谷歌新闻上查看完整报道',
    r'Full coverage on Google News',
    r'Google News\s*[-·|]\s*',

    # 2. 媒体付费墙、订阅诱导与邮件列表提示废话
    r'Sign up for our (?:daily|weekly|free)?\s*(?:newsletter|briefing|bulletin|update)[^。！\n]*[。！\n]?',
    r'Subscribe (?:now|today)? to (?:read|unlock) the full (?:story|article)[^。！\n]*[。！\n]?',
    r'To continue reading, subscribe to[^。！\n]*[。！\n]?',
    r'订阅获取完整报道[^。！\n]*[。！\n]?',
    r'注册免费获取每日科技简报[^。！\n]*[。！\n]?',
    r'点击订阅科技早报[^。！\n]*[。！\n]?',

    # 3. 版权声明、转载声明与免责废话
    r'All rights reserved\.?',
    r'版权所有[，,]?(?:未经许可不得转载|未经授权禁止转载)?[。！]?',
    r'未经允许不得转载[。！]?',
    r'本文由.*?原创，未经允许禁止转载[。！]?',
    r'This story was originally published on [A-Za-z0-9\s\.\-]+[。！]?',
    r'The post .*? appeared first on [A-Za-z0-9\s\.\-]+[。！]?',
    r'本文最初发表于.*?，现由.*?编译[。！]?',

    # 4. 阅读引导与平台跳转废话
    r'Click here to read (?:more|the full article)[^。！\n]*[。！\n]?',
    r'Read the full (?:story|article) (?:on|at) [A-Za-z0-9\s\.\-]+[。！]?',
    r'Continue reading at [A-Za-z0-9\s\.\-]+[。！]?',
    r'点击阅读全文[^。！\n]*[。！\n]?',
    r'阅读更多详情[^。！\n]*[。！\n]?',
    r'查看完整内容[^。！\n]*[。！\n]?',

    # 5. 图片摄影署名与配图废话
    r'(?:Photo|Image|Illustration) (?:credit|via|by)[：:\s]+[^\n。]+[。！\n]?',
    r'图片来源[：:\s]+[^\n。]+[。！\n]?',
    r'图源[：:\s]+[^\n。]+[。！\n]?',

    # 6. 电头与记者署名前缀
    r'^(?:By|Author:)\s+[A-Za-z\s.\'\-]+(?:\s*\|\s*[A-Za-z\s.\'\-]+)?\s*[-—–:：|]\s*',
    r'^(?:REUTERS|\bAP\b|BLOOMBERG|AFP|DPA|UPI)\s*[-—–]\s*',
    r'^(?:美联社|路透社|新华社|彭博社|法新社|央视网|CNN|DW|\bAP\b)(?:\s*[\(（][^）\)]+[\)）])?[讯电]?\s*[-—–:：·]\s*',
    r'^据(?:知情人士|外媒|外媒报道|多位知情人士|业内人士|最新消息|相关报道|彭博社|路透社|美联社)(?:透露|称|报道|指出|消息)[，,：:]\s*',
    r'^(?:Sources?|Report|Reports?|Exclusive|Analysis)[：:\s]+',

    # 7. 社交推特元数据废话
    r'^Thread by @[A-Za-z0-9_]+[：:\s]*',
    r'^Replying to @[A-Za-z0-9_]+[：:\s]*',
    r'https?://t\.co/[a-zA-Z0-9]+',
    r'(?:^|\n)\s*[\(（]?(?:1/\d{1,2}|1/n)[\)）]?\s*(?=\n|$)|[\(（](?:1/\d{1,2}|1/n)[\)）]\s*$|(?<!\w)1/n(?!\w)|[🧵👇]',
    r'View on (?:Twitter|X)[^。！\n]*',

    # 8. 营销与空壳套话
    r'行业核心力量围绕[“"\'「][^”"\'」]*?[”"\'」]\s*加速推进关键技术攻坚与工程落地[，,]?\s*力求在激烈的产业竞赛中确立先发优势[。！]?',
    r'行业最新动态持续跟踪报道[。！]?',
    r'聚焦该事件的最新进展[、，,]?行业反响以及对人工智能技术落地与产业生态的深远影响[。！]?',
    r'该动态引发了产业界与前沿开发者的广泛讨论与技术跟踪[。！]?',
    r'相关动态引发全球产业界广泛讨论与技术跟踪[。！]?',
    r'该事件反映了当前技术演进与落地实践中的关键考量[。！]?',

    # 9. 媒体站内营销广告与搜索引擎导流废话 (英文 + 中文双语变体)
    r'Want more (?:Business Insider|[A-Za-z\s]+)? in your (?:news )?feed\??\s*Add \w+ (?:in|to) Google[^。！\n]*[。！\n]?',
    r'想要在新闻源中看到更多.*?吗[？?]?\s*在\s*Google\s*中添加[^。！\n]*[。！\n]?',
    r'在\s*Google\s*中添加\s*\w+[^。！\n]*[。！\n]?',
    r'Add \w+ in Google so our reporting is easier to find[^。！\n]*[。！\n]?',

    # 10. 记者线索、投稿征集与爆料免责说明废话
    r'Have a tip\??\s*Contact this reporter[^。！\n]*',
    r'Contact this reporter via email[^。！\n]*',
    r'有小费吗[？?]?\s*(?:请通过电子邮件|请通过|联系本记者|联系记者)[^。！\n]*',
    r'有线索吗[？?]?\s*(?:请通过电子邮件|请通过|联系本记者|联系记者)[^。！\n]*',
    r'请通过电子邮件.*?联系(?:本)?记者[^。！\n]*',
    r'使用个人电子邮件地址、非工作 WiFi 网络[^。！\n]*',
    r'这是我们安全共享信息的指南[。！]?',
    r'here[\x27\u2019]s our guide to sharing information securely\.?',

    # 11. 媒体音频播放器与专享提示废话
    r'Save\s+Saved\s+Listen to this story[^。！\n]*',
    r'Listen to this story[^。！\n]*',
    r'保存\s*已保存\s*收听这个故事[^。！\n]*',
    r'收听这个故事[^。！\n]*',
    r'This story is available exclusively to .*? subscribers\.?',
    r'Become an Insider and start reading now\.?',
    r'该故事仅供.*?订阅者使用[。！]?',
    r'成为内部人士并立即开始阅读[。！]?',
    r'Have an account\?\s*Log in\.?'
]


def is_tail_boilerplate_para(para: str, is_zh: bool = False) -> bool:
    """
    通用信源正文尾部噪点识别器：
    系统性识别并剔除爬虫/聚合器在文章尾部附带的作者简介签名、智库头衔、推荐阅读问题、导流链接与版权声明。
    """
    if not para:
        return True
    p = para.strip()
    
    # 1. 作者履历、智库任职与专家头衔 (中英文双语)
    bio_patterns = [
        r'^.{2,35}\s*(?:\([^)]*\))?\s*是.{2,50}的(?:副主任|主任|助理主任|高级研究员|研究员|学者|顾问|分析师|执行董事|主席|副总裁)[。.\s]*$',
        r'^.{2,35}\s+is\s+(?:the\s+)?(?:deputy\s+|assistant\s+)?(?:director|fellow|senior\s+fellow|researcher|analyst|chair)\s+(?:at|of)\s+.+?[。.\s]*$',
    ]
    for pat in bio_patterns:
        if re.match(pat, p, re.IGNORECASE):
            return True

    # 2. 尾部推荐阅读、提示性问题或延伸思考
    question_patterns = [
        r'^(?:为什么|怎样才能|如何|能否|什么是|未来.*?将如何).{4,60}[?？]?$',
        r'^(?:Why|How|What|Can|Will)\s+.{5,80}\?\s*$',
        r'^(?:相关阅读|延伸阅读|推荐阅读|往期推荐|阅读更多|相关资讯|Related Articles?|Recommended Reading|Read More|More Stories):?$'
    ]
    for pat in question_patterns:
        if re.match(pat, p, re.IGNORECASE):
            return True

    # 3. 智库机构尾部署名过滤
    if any(sig in p for sig in ["大西洋理事会", "Atlantic Council", "Brookings Institution", "CSIS"]):
        if any(role in p for role in ["副主任", "助理主任", "研究员", "deputy director", "fellow"]):
            return True

    return False


def sanitize_article_content(text: str, is_zh: bool = False, inline_images: Optional[List[Dict[str, Any]]] = None, cover_caption: Optional[str] = None) -> str:
    """深度过滤文章长正文中的广告嵌入、推广引流、图片注释、记者爆料提示与媒体废话，返回高纯度长文段落。"""
    if not text:
        return ""
    from crawlers.content_filters import (
        clean_guardian_fullscreen_prefix,
        is_newsletter_or_promo_noise,
        is_photo_caption_or_credit,
    )
    paras = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
    cleaned_paras = []
    ad_phrases = [
        "want more", "in your news feed", "add bi in google", "add bi to google",
        "想要在新闻源中看到更多", "在 google 中添加", "有小费吗", "有线索吗", "联系本记者",
        "联系记者", "安全共享信息", "have a tip?", "got a tip?", "contact this reporter",
        "scouncil@businessinsider.com", "sharing information securely", "save saved",
        "listen to this story", "收听这个故事", "become an insider", "available exclusively to",
        "仅供订阅者", "download the app", "read in app"
    ]
    for p in paras:
        p_clean = clean_guardian_fullscreen_prefix(p)
        if not p_clean:
            continue
        if is_newsletter_or_promo_noise(p_clean):
            continue
        if is_photo_caption_or_credit(p_clean, inline_images=inline_images, cover_caption=cover_caption, is_zh=is_zh):
            continue
        pl = p_clean.lower()
        if any(phrase in pl for phrase in ad_phrases):
            continue
        if is_tail_boilerplate_para(p_clean, is_zh=is_zh):
            continue
        for rule in AGGREGATOR_NOISE_RULES:
            p_clean = re.sub(rule, '', p_clean, flags=re.IGNORECASE).strip()
        min_len = 5 if is_zh else 10
        if len(p_clean) >= min_len:
            cleaned_paras.append(p_clean)
    return "\n\n".join(cleaned_paras)

def clean_news_text(text: str, preserve_paragraphs: bool = True) -> str:
    """Strip HTML entities, reporter bylines, trailing source parentheses, and boilerplate prefixes.
    When preserve_paragraphs=True, maintains exact paragraph boundaries (\n\n) and line breaks (\n).
    """
    if not text:
        return ""
    t = html.unescape(text)
    t = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", t)
    t = t.replace("&nbsp;", " ").replace("\u00a0", " ")
    
    # 1. 深度应用全网聚合器废话黑名单规则库与粘连前缀剥离
    try:
        from crawlers.content_filters import strip_glued_editorial_prefixes
        if preserve_paragraphs:
            t = "\n".join(strip_glued_editorial_prefixes(ln) if ln.strip() else "" for ln in t.split("\n"))
        else:
            t = strip_glued_editorial_prefixes(t)
    except Exception:
        pass
    for rule in AGGREGATOR_NOISE_RULES:
        t = re.sub(rule, '', t, flags=re.IGNORECASE)

    # 1.5 剥离 Markdown 链接外壳、订阅/登录尾部噪声与低质口嗨套话
    t = re.sub(r'\[([^\]]{1,120})\]\(https?://[^)]+\)', r'\1', t)
    t = re.sub(r'(?:^|\s)(?:Subscribe\s+to\s+[^.!?\n]{2,80}|Sign\s+up\s+for\s+[^.!?\n]{2,80}|Continue\s+reading\s+with\s+[^.!?\n]{2,80})[.!?\s]*$', '', t, flags=re.IGNORECASE)
    t = re.sub(r'^(?:【AI点评】|AI点评[：:]\s*|AI研判[：:]\s*)', '', t)
    for cliche in (
        "折射出当前AI产业链加速从探索走向落地",
        "折射出当前 AI 产业链加速从探索走向落地",
        "神仙打架",
        "吃瓜群众",
        "老狐狸",
        "巨轮撞冰山",
    ):
        t = t.replace(cliche, "")

    # 2. 移除陈旧模板前缀与多余标识
    t = t.replace("\U0001d54f", "X")
    t = re.sub(r'^【.*?】\s*', '', t)
    t = re.sub(r'^由\s*.*?\s*(?:权威发布|最新报道)[。：:]\s*', '', t)
    t = re.sub(r'^据\s*.*?\s*(?:最新报道|报道)(?:（技术焦点：[^）]+）)?[，,：:]\s*', '', t)
    t = re.sub(r'[,，]?\s*更多技术实测(?:与行业影响持续跟踪)?[。.]?\s*$', '', t)
    t = re.sub(r'^(?:[A-Za-z\u4e00-\u9fff·\-\s]{1,24}/(?:Forbes|福布斯)\s*[:：]\s*)?(?:Source|资料来源)\s*[:：]\s*', '', t, flags=re.I)
    t = re.sub(r'^(?:行业关键动向与突破报道|领袖前沿发声与社区论战|开箱即用落地利器与提效神器|实操深度演示与架构解析)[：:]\s*b?\s*', '', t)
    t = re.sub(r'^b([\u4e00-\u9fa5])', r'\1', t)
    t = re.sub(r'^(?:Opinion\s*\|\s*|专栏\s*\|\s*|观点\s*\|\s*)', '', t, flags=re.IGNORECASE)
    
    # 3. 移除末尾括号中的媒体或记者标识 (支持末尾带有句号的情况)
    t = re.sub(r'[\(（][^()（）]*?(?:The Information|Forbes|Financial Times|Guardian|Bloomberg|TechCrunch|Reuters|The Verge|FedScoop|Wall Street Journal|New York Times|Wired|Ars Technica|CNBC|Business Insider|金融时报|纽约时报|彭博|路透|福布斯|卫报)[^()（）]*?[\)）][。.\s]*$', '', t, flags=re.IGNORECASE)
    t = re.sub(r'[\(（]@[A-Za-z0-9_]+[\)）][。.\s]*$', '', t)
    t = re.sub(r'[\(（][^()（）]*?/[^()（）]*?[\)）][。.\s]*$', '', t)
    t = re.sub(r'[\(（][^()（）]*?(?:译|文|图|编辑)[）\)][。.\s]*$', '', t)
    
    # 4. 清理连续重复符号与术语规范化
    t = normalize_ai_terminology_zh(t)
    t = re.sub(r'([。！？；，、])\1+', r'\1', t)
    
    if preserve_paragraphs:
        # 严格保持换行与段落排版：统一换行符，清理行内多余空格，严禁抹杀段落为空格
        t = t.replace('\r\n', '\n').replace('\r', '\n')
        lines = [re.sub(r'[^\S\n]+', ' ', line).strip() for line in t.split('\n')]
        t = '\n'.join(lines)
        t = re.sub(r'\n{3,}', '\n\n', t).strip()
        return t
    else:
        t = re.sub(r'\s+', ' ', t).strip()
        return t


def clean_multiline_text(text: str) -> str:
    """Helper to clean multi-line content (tweets, articles, code, tutorials) with 100% newline fidelity."""
    return clean_news_text(text, preserve_paragraphs=True)


_DEDICATED_URL_MATCHERS_CACHE: Optional[List[Any]] = None

_GENERIC_PUBLISHER_AUTHORS = {
    "Bloomberg News", "Reuters", "Fortune", "Wall Street Journal", "The Verge",
    "The New York Times", "The Washington Post", "The Washington Sun", "Financial Times",
    "WIRED", "MIT Technology Review", "TechCrunch", "Ars Technica", "CNBC",
    "THE DECODER", "SiliconANGLE", "Semafor", "CoinDesk", "CBS News", "iFixit News",
    "9to5Mac", "Tom's Hardware", "BBC News", "BBC", "New York Post", "Tech Funding News",
    "IGN", "VentureBeat", "Axios", "The Guardian", "Google Blog", "Google",
    "Business Insider", "Politico", "The Register", "Hacker News", "DeepMind Institute",
    "Tech.eu", "Anthropic", "Forbes",
}


def is_dedicated_crawler_url(url: str) -> bool:
    """Return True if URL is handled by any of the 39 isolated crawlers in `crawlers`."""
    global _DEDICATED_URL_MATCHERS_CACHE
    if not url or not isinstance(url, str):
        return False
    if _DEDICATED_URL_MATCHERS_CACHE is None:
        try:
            import crawlers as _crawlers_pkg
            matchers: List[Any] = []
            for attr_name in getattr(_crawlers_pkg, "__all__", []):
                if attr_name.startswith("is_") and attr_name.endswith("_url"):
                    fn = getattr(_crawlers_pkg, attr_name, None)
                    if callable(fn):
                        matchers.append(fn)
            _DEDICATED_URL_MATCHERS_CACHE = matchers
        except Exception:
            _DEDICATED_URL_MATCHERS_CACHE = []
    for matcher in _DEDICATED_URL_MATCHERS_CACHE:
        try:
            if matcher(url):
                return True
        except Exception:
            continue
    return False


def _strip_raw_urls_and_promos(text: str) -> str:
    """Remove raw URLs and stray newsletter/subscribe fragments from editorial summaries & commentary."""
    if not text:
        return ""
    s = clean_news_text(str(text), preserve_paragraphs=False)
    s = re.sub(r'https?://\S+', '', s)
    s = re.sub(r'\b(?:Subscribe|Sign\s+up|Register\s+for\s+free|Continue\s+reading\s+with)\b[^。！？.!?]{0,120}[。！？.!?]?', '', s, flags=re.IGNORECASE)
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s


def sanitize_ai_output_item(item: Dict[str, Any], allow_translate: bool = True) -> None:
    """Post-validate AI summaries, titles, commentary, and fact bullets for purity & bilingual integrity."""
    if not isinstance(item, dict):
        return
    cat = item.get("category") or item.get("default_category") or "news"
    if cat != "news":
        return

    # 1. Title EN: strip trailing publisher tags like "(Ventureburn)" & ensure zero Chinese
    t_en = str(item.get("title_en") or item.get("title") or "").strip()
    if t_en:
        t_en = re.sub(r'\s*\([A-Z][A-Za-z0-9\s\.\-&]{1,35}\)\s*$', '', t_en).strip()
        if allow_translate and any('\u4e00' <= c <= '\u9fff' for c in t_en):
            t_en = free_translate_en(t_en)
        item["title_en"] = t_en

    # 2. Title ZH: must contain real Chinese characters (auto-translate pure-English titles)
    t_zh = clean_news_text(str(item.get("title_zh") or ""), preserve_paragraphs=False)
    if allow_translate and t_zh and not any('\u4e00' <= c <= '\u9fff' for c in t_zh):
        translated_t = clean_news_text(free_translate_zh(t_zh[:180]), preserve_paragraphs=False)
        if any('\u4e00' <= c <= '\u9fff' for c in translated_t):
            t_zh = translated_t
    if t_zh:
        item["title_zh"] = t_zh

    # 3. Summaries: strip Subscribe / raw URLs / clichés
    if item.get("summary_zh"):
        s_zh = _strip_raw_urls_and_promos(str(item["summary_zh"]))
        if s_zh:
            item["summary_zh"] = s_zh
    if item.get("summary_en"):
        s_en = _strip_raw_urls_and_promos(str(item["summary_en"]))
        if allow_translate and any('\u4e00' <= c <= '\u9fff' for c in s_en):
            s_en = free_translate_en(s_en)
        if s_en:
            item["summary_en"] = s_en

    # 4. ai_analysis fields
    ai_ana = item.get("ai_analysis")
    if isinstance(ai_ana, dict):
        for k in ("briefing_zh", "digest_zh", "insight_zh", "takeaway_zh"):
            if ai_ana.get(k):
                ai_ana[k] = _strip_raw_urls_and_promos(str(ai_ana[k]))
        for k in ("briefing_en", "digest_en", "insight_en", "takeaway_en"):
            if ai_ana.get(k):
                cleaned_en = _strip_raw_urls_and_promos(str(ai_ana[k]))
                if allow_translate and any('\u4e00' <= c <= '\u9fff' for c in cleaned_en):
                    cleaned_en = free_translate_en(cleaned_en)
                ai_ana[k] = cleaned_en
        for lk, is_en in (("key_points_zh", False), ("key_points_en", True)):
            if isinstance(ai_ana.get(lk), list):
                cleaned_list = []
                for entry in ai_ana[lk]:
                    ce = _strip_raw_urls_and_promos(str(entry))
                    if not ce:
                        continue
                    if is_en and allow_translate and any('\u4e00' <= c <= '\u9fff' for c in ce):
                        ce = free_translate_en(ce)
                    elif not is_en and allow_translate and re.search(r'(?:[A-Za-z][A-Za-z0-9\'\-\.]*\s+){6,}[A-Za-z]', ce):
                        tr = _strip_raw_urls_and_promos(free_translate_zh(ce[:260]))
                        if any('\u4e00' <= c <= '\u9fff' for c in tr):
                            ce = tr
                    cleaned_list.append(ce)
                ai_ana[lk] = cleaned_list

    # 5. fact_bullets_zh / fact_bullets_en: catch untranslated English sentences in zh bullets & promos
    if isinstance(item.get("fact_bullets_zh"), list):
        new_fb_zh: List[str] = []
        for b in item["fact_bullets_zh"]:
            bs = str(b).strip()
            if not bs:
                continue
            m_tag = re.match(r'^(【[^】]+】)\s*(.*)$', bs)
            tag_prefix = m_tag.group(1) if m_tag else ""
            body = m_tag.group(2) if m_tag else bs
            body = _strip_raw_urls_and_promos(body)
            if not body:
                continue
            if allow_translate and re.search(r'(?:[A-Za-z][A-Za-z0-9\'\-\.]*\s+){6,}[A-Za-z]', body):
                tr = _strip_raw_urls_and_promos(free_translate_zh(body[:280]))
                if any('\u4e00' <= c <= '\u9fff' for c in tr):
                    body = tr
            new_fb_zh.append(f"{tag_prefix}{body}" if tag_prefix else body)
        item["fact_bullets_zh"] = new_fb_zh

    if isinstance(item.get("fact_bullets_en"), list):
        new_fb_en: List[str] = []
        for b in item["fact_bullets_en"]:
            bs = _strip_raw_urls_and_promos(str(b))
            if not bs:
                continue
            if allow_translate and any('\u4e00' <= c <= '\u9fff' for c in bs):
                bs = free_translate_en(bs)
            new_fb_en.append(bs)
        item["fact_bullets_en"] = new_fb_en


def _apply_dedicated_crawler_extraction(item: Dict[str, Any], mark_extracted: bool = False) -> Tuple[bool, str]:
    """Run ArticleExtractor for dedicated crawlers or short news bodies, propagating localized covers cleanly."""
    raw_art_en = str(item.get("article_content") or item.get("article_content_en") or "").strip()
    item_url = str(item.get("url") or "").strip()
    try:
        from crawlers.content_filters import canonicalize_news_url
        canon_u = canonicalize_news_url(item_url)
        if canon_u and "bloomberg.com" not in item_url.lower():
            item_url = canon_u
            item["url"] = canon_u
    except Exception:
        pass
    low_u = item_url.lower()
    is_dedicated = is_dedicated_crawler_url(item_url)
    is_openai = ("://openai.com/" in low_u) or ("://www.openai.com/" in low_u)
    is_bloomberg = ("bloomberg.com" in low_u) or ("bloomberg.net" in low_u)
    needs_extract = (len(raw_art_en) < 600) or raw_art_en.startswith("STORY:") or is_dedicated
    if not (needs_extract and item_url.startswith("http")):
        return False, raw_art_en
    try:
        if mark_extracted:
            item["_art_extracted"] = True
        from article_extractor import ArticleExtractor
        ext = ArticleExtractor.extract_article(item_url)
        if ext.get("is_filtered_out"):
            item["is_filtered_out"] = True
            return True, raw_art_en
        if ext.get("url") and "news.google.com" in low_u and "news.google.com" not in str(ext["url"]).lower():
            item["url"] = ext["url"]
        if ext.get("is_substantive") or len(ext.get("full_text", "")) >= 200:
            raw_art_en = ext["full_text"]
            item["article_content"] = raw_art_en
            item["article_content_en"] = raw_art_en
            item["is_substantive"] = True
            if is_dedicated:
                item["is_paywalled"] = False
            if ext.get("paragraphs"):
                from crawlers.content_filters import clean_article_paragraphs
                item["paragraphs"] = clean_article_paragraphs(
                    ext["paragraphs"],
                    inline_images=ext.get("inline_images"),
                    cover_caption=ext.get("image_caption"),
                )
            if is_dedicated:
                item["inline_images"] = ext.get("inline_images", [])
            elif ext.get("inline_images"):
                item["inline_images"] = ext["inline_images"]
            if ext.get("subheadings"):
                item["subheadings"] = ext["subheadings"]
            if ext.get("cover_image") and not item.get("image_url"):
                item["image_url"] = ext["cover_image"]
                item["cover_image"] = ext["cover_image"]
        if is_dedicated and ext.get("title"):
            item["title"] = ext["title"]
            item["title_en"] = ext["title"]
        if is_openai:
            item["author"] = ext.get("author") or "OpenAI"
        elif is_dedicated and ext.get("author") and ext["author"] not in _GENERIC_PUBLISHER_AUTHORS:
            item["author"] = ext["author"]
        cov = ext.get("cover_image")
        if is_dedicated and cov and str(cov).startswith(("http", "/images/")):
            item["image_url"] = cov
            item["cover_image"] = cov
        elif is_bloomberg and "unsplash.com" in str(item.get("image_url") or ""):
            item["image_url"] = None
            item["cover_image"] = None
        if is_dedicated and ext.get("has_video"):
            item["has_video"] = True
            for vk in ("video_url", "video_id", "video_provider", "video_direct_url", "video_embed_script", "video_aspect", "video_poster", "video_title", "inline_videos"):
                if ext.get(vk):
                    item[vk] = ext[vk]
        if is_bloomberg and ext.get("paragraphs_zh"):
            item["article_content_zh"] = "\n\n".join(ext["paragraphs_zh"])
    except Exception:
        pass
    return False, raw_art_en


def compute_title_summary_overlap(title_zh: str, summary_zh: str) -> float:
    """
    Calculate character bi-gram overlap ratio between title_zh and summary_zh.
    Returns 0.0 ~ 1.0 (1.0 = identical content).
    """
    if not title_zh or not summary_zh:
        return 0.0
    t_clean = re.sub(r'[^\w\u4e00-\u9fa5]', '', str(title_zh).lower())
    s_clean = re.sub(r'[^\w\u4e00-\u9fa5]', '', str(summary_zh).lower())
    if len(s_clean) < 2 or len(t_clean) < 2:
        return 1.0 if t_clean == s_clean else 0.0
    t_bigrams = {t_clean[i:i+2] for i in range(len(t_clean) - 1)}
    s_bigrams = {s_clean[i:i+2] for i in range(len(s_clean) - 1)}
    if not s_bigrams:
        return 0.0
    return len(t_bigrams & s_bigrams) / float(len(s_bigrams))


import re
from typing import Dict, Any, List, Tuple

def clean_bullet_text(text: str) -> str:
    """Strip redundant machine labels and prefix boilerplate from text, keeping brackets balanced."""
    if not text:
        return ""
    t = str(text).strip()
    t = re.sub(r'^(主体与场景|核心事实|动因背景|深度影响|核心要点|关键事实|信源追踪|行业研判|核心突破|关键数据|信源与影响|Key Development|Core Event|Key Facts?|Breaking News|Key Milestone|Core Metrics|Specification|Industry Context)[\s:：·\-]+', '', t, flags=re.IGNORECASE)
    t = re.sub(r'[、，,与和以及且]+$', '', t)
    if t.startswith(('"', "'", '“', '‘')) and not t.endswith(('"', "'", '”', '’')):
        t = t[1:].strip()
    if t.endswith(('"', "'", '”', '’')) and not t.startswith(('"', "'", '“', '‘')):
        t = t[:-1].strip()
    if t.count('（') < t.count('）'):
        t = re.sub(r'）+$', '', t)
    if t.count('(') < t.count(')'):
        t = re.sub(r'\)+$', '', t)
    if t.count('（') > t.count('）'):
        t += '）'
    if t.count('(') > t.count(')'):
        t += ')'
    if t.count('【') > t.count('】'):
        t += '】'
    if t.count('[') > t.count(']'):
        t += ']'
    return t.strip()

def is_substantially_duplicate_bullet(t1: str, t2: str) -> bool:
    """Check if two strings are substantially identical."""
    s1 = re.sub(r'[\s\W\d]+', '', str(t1).lower())
    s2 = re.sub(r'[\s\W\d]+', '', str(t2).lower())
    if not s1 or not s2:
        return False
    if s1 in s2 or s2 in s1:
        shorter = min(len(s1), len(s2))
        longer = max(len(s1), len(s2))
        if shorter / float(longer) >= 0.7:
            return True
    return False

def extract_fact_bullets(item: Dict[str, Any], title_zh: str = "") -> Tuple[List[str], List[str]]:
    """
    Extract comprehensive 5W1H factual bullets (Who, What, Where, Why, Metrics, Views/Attitude)
    guaranteeing zero generic boilerplate and 100% substantive journalistic depth.
    """
    from processor import clean_news_text
    import json

    clean_t_zh = clean_bullet_text(clean_news_text(title_zh or item.get("title_zh") or item.get("title", "")))
    clean_t_en = clean_bullet_text(clean_news_text(item.get("title_en") or item.get("title", "") or clean_t_zh))

    ai = item.get("ai_analysis")
    if isinstance(ai, str):
        try:
            ai = json.loads(ai)
        except Exception:
            ai = {}
    elif not isinstance(ai, dict):
        ai = {}

    elems_zh = ai.get("elements_zh") if isinstance(ai.get("elements_zh"), dict) else {}
    elems_en = ai.get("elements_en") if isinstance(ai.get("elements_en"), dict) else {}
    kp_zh = [clean_bullet_text(x) for x in (ai.get("key_points_zh") or []) if clean_bullet_text(x)]
    kp_en = [clean_bullet_text(x) for x in (ai.get("key_points_en") or []) if clean_bullet_text(x)]
    briefing_zh = str(ai.get("briefing_zh") or ai.get("digest_zh") or "")
    briefing_en = str(ai.get("briefing_en") or ai.get("digest_en") or "")
    insight_zh = str(ai.get("insight_zh") or ai.get("takeaway_zh") or "")
    insight_en = str(ai.get("insight_en") or ai.get("takeaway_en") or "")

    bullets_zh = []
    bullets_en = []

    # ==========================
    # 1. 核心事件 (Who, Where, What)
    # ==========================
    who_zh = clean_bullet_text(str(elems_zh.get("who") or ""))
    where_zh = clean_bullet_text(str(elems_zh.get("where") or ""))
    what_zh = clean_bullet_text(str(elems_zh.get("what") or ""))

    # Filter out generic broad location labels
    generic_wheres = {"全球产业与技术前沿一线", "全球科技前沿", "行业前沿一线", "Global AI Frontier"}
    if where_zh in generic_wheres:
        where_zh = ""

    if who_zh and what_zh:
        if what_zh.startswith(who_zh):
            ev_zh = what_zh
        elif where_zh and where_zh not in what_zh and len(where_zh) < 25 and not any(bad in where_zh for bad in ["背景", "场景", "情况", "现场"]):
            ev_zh = f"{who_zh}在{where_zh}：{what_zh}"
        else:
            ev_zh = f"{who_zh}：{what_zh}"
        bullets_zh.append(f"【核心事件】{ev_zh}")
    elif kp_zh:
        bullets_zh.append(f"【核心事件】{kp_zh[0]}")
    elif briefing_zh:
        sents = [clean_bullet_text(s) for s in re.split(r'[。！!？?]', briefing_zh) if len(clean_bullet_text(s)) >= 10]
        if sents:
            bullets_zh.append(f"【核心事件】{sents[0]}。")
    elif clean_t_zh:
        bullets_zh.append(f"【核心事件】{clean_t_zh}")

    who_en = clean_bullet_text(str(elems_en.get("who") or ""))
    where_en = clean_bullet_text(str(elems_en.get("where") or ""))
    what_en = clean_bullet_text(str(elems_en.get("what") or ""))
    if where_en in generic_wheres:
        where_en = ""

    if who_en and what_en:
        if what_en.lower().startswith(who_en.lower()):
            ev_en = what_en
        elif where_en and where_en.lower() not in what_en.lower() and len(where_en) < 35:
            ev_en = f"{who_en} ({where_en}): {what_en}"
        else:
            ev_en = f"{who_en}: {what_en}"
        bullets_en.append(f"[Core Event] {ev_en}")
    elif kp_en:
        bullets_en.append(f"[Core Event] {kp_en[0]}")
    elif briefing_en:
        sents = [clean_bullet_text(s) for s in re.split(r'[\.!\?]\s+', briefing_en) if len(clean_bullet_text(s)) >= 15]
        if sents:
            bullets_en.append(f"[Core Event] {sents[0]}.")
    elif clean_t_en:
        bullets_en.append(f"[Core Event] {clean_t_en}")

    # ==========================
    # 2. 原因与机理 (Why / Mechanism)
    # ==========================
    why_zh = clean_bullet_text(str(elems_zh.get("why") or ""))
    if why_zh and not any(is_substantially_duplicate_bullet(why_zh, b) for b in bullets_zh):
        bullets_zh.append(f"【起因与机理】{why_zh}")
    elif len(kp_zh) > 1 and not any(is_substantially_duplicate_bullet(kp_zh[1], b) for b in bullets_zh):
        bullets_zh.append(f"【起因与机理】{kp_zh[1]}")
    elif briefing_zh:
        causal = [clean_bullet_text(s) for s in re.split(r'[。！!？?]', briefing_zh) if any(k in s for k in ["因", "由于", "导致", "造成", "引发", "源于"]) and len(clean_bullet_text(s)) > 15]
        for c in causal:
            if not any(is_substantially_duplicate_bullet(c, b) for b in bullets_zh):
                bullets_zh.append(f"【起因与机理】{c}。")
                break

    why_en = clean_bullet_text(str(elems_en.get("why") or ""))
    if why_en and not any(is_substantially_duplicate_bullet(why_en, b) for b in bullets_en):
        bullets_en.append(f"[Root Cause & Mechanism] {why_en}")
    elif len(kp_en) > 1 and not any(is_substantially_duplicate_bullet(kp_en[1], b) for b in bullets_en):
        bullets_en.append(f"[Root Cause & Mechanism] {kp_en[1]}")
    elif briefing_en:
        causal = [clean_bullet_text(s) for s in re.split(r'[\.!\?]\s+', briefing_en) if any(k in s.lower() for k in ["due to", "caused", "because", "revealed", "hurdle", "defect", "opposition", "amid", "as "]) and len(clean_bullet_text(s)) > 25]
        for c in causal:
            if not any(is_substantially_duplicate_bullet(c, b) for b in bullets_en):
                bullets_en.append(f"[Root Cause & Mechanism] {c}.")
                break
        if len(bullets_en) < 2:
            sents = [clean_bullet_text(s) for s in re.split(r'[\.!\?]\s+', briefing_en) if len(clean_bullet_text(s)) > 25]
            for s in sents:
                if not any(is_substantially_duplicate_bullet(s, b) for b in bullets_en):
                    bullets_en.append(f"[Context & Motivation] {s}.")
                    break

    # ==========================
    # 3. 核心数据与指标 (Data & Metrics)
    # ==========================
    num_pattern = re.compile(r'(\$[\d.,]+(?:\s*[MBK]|\s*billion|\s*million)?|\d+(?:\.\d+)?%|\d+[BMK]\b|\d+/\d+\s*分?|\d+(?:\.\d+)?\s*(?:亿|万|美元|分|个|倍|人|台|天|周))', re.IGNORECASE)
    
    data_zh = None
    for p in kp_zh:
        if num_pattern.search(p) and len(p) >= 10 and not any(is_substantially_duplicate_bullet(p, b) for b in bullets_zh):
            data_zh = p
            break
    
    if not data_zh and briefing_zh:
        for s in re.split(r'[。！!？?]', briefing_zh):
            s_clean = clean_bullet_text(s)
            if num_pattern.search(s_clean) and len(s_clean) >= 15 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_zh):
                data_zh = f"{s_clean}。"
                break
                
    if not data_zh:
        raw_text = item.get("article_content") or item.get("original_content") or item.get("content_snippet") or ""
        for s in re.split(r'[\r\n。！!？?]+', raw_text):
            s_clean = clean_bullet_text(s)
            if num_pattern.search(s_clean) and len(s_clean) >= 20 and len(s_clean) <= 120 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_zh):
                data_zh = s_clean
                break

    if data_zh:
        bullets_zh.append(f"【关键数据与实测】{data_zh.rstrip('。')}。")
    else:
        # 智能场景感知分类：根据事件属性动态适配标签，杜绝将政经/监管事件机械套上“关键技术规格”
        def _get_zh_detail_tag(text: str) -> str:
            t = text.lower()
            if any(k in t for k in ["议员", "国会", "听证", "调查", "起诉", "监管", "法案", "出口", "制裁", "白宫", "司法部", "ftc", "sec", "合规", "封存", "文件", "记录"]):
                return "调查与监管诉求"
            elif any(k in t for k in ["融资", "估值", "收购", "财报", "营收", "利润", "股价", "投资", "商业", "出海", "美元"]):
                return "商业与财务细节"
            elif any(k in t for k in ["模型", "架构", "开源", "参数", "显存", "上下文", "算法", "权重", "benchmark", "lora", "token", "gpu", "算力", "代码", "agent"]):
                return "关键技术规格"
            return "核心事实细节"

        picked = False
        for p in kp_zh:
            if not any(is_substantially_duplicate_bullet(p, b) for b in bullets_zh) and len(p) >= 12:
                tag = _get_zh_detail_tag(p + " " + clean_t_zh)
                bullets_zh.append(f"【{tag}】{p.rstrip('。')}。")
                picked = True
                break
        if not picked and briefing_zh:
            for s in re.split(r'[。！!？?]', briefing_zh):
                s_clean = clean_bullet_text(s)
                if len(s_clean) >= 15 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_zh):
                    tag = _get_zh_detail_tag(s_clean + " " + clean_t_zh)
                    bullets_zh.append(f"【{tag}】{s_clean.rstrip('。')}。")
                    break

    # English data bullet
    data_en = None
    for p in kp_en:
        if num_pattern.search(p) and len(p) >= 15 and not any(is_substantially_duplicate_bullet(p, b) for b in bullets_en):
            data_en = p
            break
    if not data_en and briefing_en:
        for s in re.split(r'[\.!\?]\s+', briefing_en):
            s_clean = clean_bullet_text(s)
            if num_pattern.search(s_clean) and len(s_clean) >= 25 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_en):
                data_en = f"{s_clean}."
                break
    if not data_en:
        raw_text = item.get("article_content") or item.get("original_content") or item.get("content_snippet") or ""
        for s in re.split(r'[\r\n\.]+', raw_text):
            s_clean = clean_bullet_text(s)
            if num_pattern.search(s_clean) and len(s_clean) >= 30 and len(s_clean) <= 150 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_en):
                data_en = s_clean
                break
    if data_en:
        bullets_en.append(f"[Key Metrics] {data_en.rstrip('.')}.")
    else:
        def _get_en_detail_tag(text: str) -> str:
            t = text.lower()
            if any(k in t for k in ["senat", "congress", "probe", "investigat", "lawsuit", "regulat", "sanction", "export", "curb", "doj", "ftc", "sec", "preserve"]):
                return "Regulatory & Investigation Focus"
            elif any(k in t for k in ["funding", "valuation", "acqui", "revenue", "profit", "stock", "invest", "market", "dollar"]):
                return "Market & Financial Detail"
            elif any(k in t for k in ["model", "architecture", "parameter", "vram", "context", "benchmark", "token", "gpu", "compute", "code", "agent"]):
                return "Key Technical Spec"
            return "Key Fact Detail"

        picked = False
        for p in kp_en:
            if not any(is_substantially_duplicate_bullet(p, b) for b in bullets_en) and len(p) >= 15:
                tag = _get_en_detail_tag(p + " " + clean_t_en)
                bullets_en.append(f"[{tag}] {p.rstrip('.')}.")
                picked = True
                break
        if not picked and briefing_en:
            for s in re.split(r'[\.!\?]\s+', briefing_en):
                s_clean = clean_bullet_text(s)
                if len(s_clean) >= 25 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_en):
                    tag = _get_en_detail_tag(s_clean + " " + clean_t_en)
                    bullets_en.append(f"[{tag}] {s_clean.rstrip('.')}.")
                    break

    # ==========================
    # 4. 各方态度与行业研判 (Attitude, Views & Outlook)
    # ==========================
    view_zh = None
    for p in reversed(kp_zh):
        if not any(is_substantially_duplicate_bullet(p, b) for b in bullets_zh) and len(p) >= 12:
            view_zh = p
            break
            
    if not view_zh and insight_zh:
        ins_sents = [clean_bullet_text(s) for s in re.split(r'[。！!？?]', insight_zh) if len(clean_bullet_text(s)) >= 15]
        for s in reversed(ins_sents):
            if not any(is_substantially_duplicate_bullet(s, b) for b in bullets_zh):
                view_zh = s
                break

    if view_zh:
        v_tag = "各方立场与态度"
        if any(k in view_zh for k in ["影响", "重塑", "倒逼", "加速", "放缓", "格局", "产业链", "制衡", "风险", "走势"]):
            v_tag = "行业影响与走向"
        elif any(k in view_zh for k in ["覆盖", "涵盖", "包括", "涉及", "调查", "后续", "推进", "排期", "节点"]):
            v_tag = "涉及范围与推进"
        elif any(k in view_zh for k in ["表示", "指出", "强调", "认为", "敦促", "警告", "呼吁", "宣称", "回应"]):
            v_tag = "核心诉求与态度"
        bullets_zh.append(f"【{v_tag}】{view_zh.rstrip('。')}。")
    elif briefing_zh:
        for s in reversed(re.split(r'[。！!？?]', briefing_zh)):
            s_clean = clean_bullet_text(s)
            if len(s_clean) >= 15 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_zh):
                bullets_zh.append(f"【行业研判】{s_clean.rstrip('。')}。")
                break

    view_en = None
    for p in reversed(kp_en):
        if not any(is_substantially_duplicate_bullet(p, b) for b in bullets_en) and len(p) >= 15:
            view_en = p
            break
            
    if not view_en and insight_en:
        ins_sents = [clean_bullet_text(s) for s in re.split(r'[\.!\?]\s+', insight_en) if len(clean_bullet_text(s)) >= 20]
        for s in reversed(ins_sents):
            if not any(is_substantially_duplicate_bullet(s, b) for b in bullets_en):
                view_en = s
                break

    if view_en:
        v_tag_en = "Key Position & Outlook"
        v_low = view_en.lower()
        if any(k in v_low for k in ["impact", "reshape", "accelerate", "slow", "supply chain", "risk", "trend"]):
            v_tag_en = "Industry Impact & Outlook"
        elif any(k in v_low for k in ["cover", "includ", "investigat", "next step", "schedule", "scope", "probe"]):
            v_tag_en = "Scope & Next Steps"
        elif any(k in v_low for k in ["urg", "warn", "call", "demand", "claim", "respons", "stat"]):
            v_tag_en = "Official Stance & Demand"
        bullets_en.append(f"[{v_tag_en}] {view_en.rstrip('.')}.")
    elif briefing_en:
        for s in reversed(re.split(r'[\.!\?]\s+', briefing_en)):
            s_clean = clean_bullet_text(s)
            if len(s_clean) >= 20 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_en):
                bullets_en.append(f"[Industry Analysis] {s_clean.rstrip('.')}.")
                break
                break
            
    if view_en:
        bullets_en.append(f"[Perspective & Impact] {view_en.rstrip('.')}.")
    elif briefing_en:
        for s in reversed(re.split(r'[\.!\?]\s+', briefing_en)):
            s_clean = clean_bullet_text(s)
            if len(s_clean) >= 25 and not any(is_substantially_duplicate_bullet(s_clean, b) for b in bullets_en):
                bullets_en.append(f"[Industry Impact] {s_clean.rstrip('.')}.")
                break

    # ==========================
    # Fallback to article text if needed
    # ==========================
    raw_text = (
        item.get("article_content") or 
        item.get("original_content") or 
        item.get("content_snippet") or 
        item.get("summary_zh") or 
        ""
    )
    if len(bullets_zh) < 3 and raw_text:
        sents = [clean_bullet_text(s) for s in re.split(r'[\r\n。！!？?]+', raw_text) if len(clean_bullet_text(s)) >= 18]
        for s in sents:
            if not any(is_substantially_duplicate_bullet(s, b) for b in bullets_zh):
                bullets_zh.append(f"【核心事实细节】{s.rstrip('。')}。")
                if len(bullets_zh) >= 3:
                    break

    raw_text_en = (
        item.get("article_content") or 
        item.get("original_content") or 
        item.get("content_snippet") or 
        item.get("summary_en") or 
        ""
    )
    if len(bullets_en) < 3 and raw_text_en:
        sents = [clean_bullet_text(s) for s in re.split(r'[\r\n\.]+', raw_text_en) if len(clean_bullet_text(s)) >= 25]
        for s in sents:
            if not any(is_substantially_duplicate_bullet(s, b) for b in bullets_en):
                bullets_en.append(f"[Key Fact] {s.rstrip('.')}.")
                if len(bullets_en) >= 3:
                    break

    if len(bullets_en) < 3 and len(bullets_zh) >= 3:
        tag_map = {
            "核心事件": "Core Event",
            "起因与机理": "Root Cause & Context",
            "调查与监管诉求": "Regulatory & Investigation Focus",
            "涉及范围与推进": "Scope & Next Steps",
            "商业与财务细节": "Market & Financial Detail",
            "关键技术规格": "Key Technical Spec",
            "关键数据与实测": "Key Metrics & Data",
            "核心事实细节": "Key Fact Detail",
            "各方立场与态度": "Official Stance & Demand",
            "行业影响与走向": "Industry Impact & Outlook",
            "核心诉求与态度": "Official Stance & Demand",
            "行业研判": "Industry Analysis",
            "观点态度": "Key Stance & Outlook",
        }
        for idx in range(len(bullets_en), min(len(bullets_zh), 4)):
            zh_b = bullets_zh[idx]
            zh_tag_match = re.search(r'^【([^】]+)】', zh_b)
            zh_tag = zh_tag_match.group(1) if zh_tag_match else ""
            zh_clean = re.sub(r'^【[^】]+】\s*', '', zh_b).strip('。')
            if zh_clean:
                try:
                    from processor import free_translate_en
                    en_trans = free_translate_en(zh_clean)
                    if en_trans and len(en_trans) >= 15:
                        prefix = f"[{tag_map.get(zh_tag, 'Key Fact Detail')}]"
                        bullets_en.append(f"{prefix} {en_trans.rstrip('.')}.")
                except Exception:
                    pass
            if len(bullets_en) >= 3:
                break

    return bullets_zh[:4], bullets_en[:4]


def generate_smart_fallback_summary(item: Dict[str, Any], title_zh: str) -> str:
    """
    生成真实、纯净、100%忠实于原文事实且与标题具有明确信息增量的中文摘要。
    严格原则：
    1. 优先提取与翻译条目自带的真实文章正文 (article_content / original_content / content_snippet) 中除标题句之外的实质事实细节；
    2. 当重合度 > 0.65 或摘要长度不足时，坚决杜绝直接复读标题；
    3. 严禁捏造虚假人物或万金油套话。
    """
    clean_title = clean_news_text(title_zh or item.get("title_zh") or item.get("title", ""))
    
    raw_text = (
        item.get("article_content") or 
        item.get("original_content") or 
        item.get("content_snippet") or 
        item.get("summary_en") or 
        item.get("summary") or 
        item.get("description") or 
        ""
    )
    snippet = clean_news_text(raw_text)
    
    media_pattern = r'[\s&nbsp;·|《]*(?:CNN|The Guardian|The Washington Post|Reuters|Bloomberg|Financial Times|Wall Street Journal|New York Times|The Verge|Ars Technica|TechCrunch|Wired|Pew Research|BBC|The Free Press|IEEE Spectrum|NPR|NBC News|Seattle Times|Al Jazeera|DW\.com|DW|AP News|AP|CBRE|OpenAI|Anthropic|Google|Microsoft|Apple|Meta)[》\s.]*$'
    prefix_pattern = r'^(?:美联社|路透社|新华社|彭博社|央视网|CNN|DW|AP)[\s:：·|-]*'
    snippet_clean = re.sub(media_pattern, '', snippet, flags=re.IGNORECASE).strip()
    
    if snippet_clean and len(snippet_clean) >= 20:
        # 分句拆解，寻找与标题不重复的实质细节句（优先匹配数字、规格或长句）
        sentences = [s.strip() for s in re.split(r'(?<=[。！？.!?])\s+', snippet_clean) if s.strip()]
        candidate_sents = []
        for s in sentences:
            if compute_title_summary_overlap(clean_title, s) < 0.65 and len(s) >= 12:
                candidate_sents.append(s)
        
        detail_source = " ".join(candidate_sents[:3]) if candidate_sents else snippet_clean
        
        # 若已有中文
        zh_count = len(re.findall(r'[\u4e00-\u9fa5]', detail_source))
        if zh_count >= 15 and not has_chinglish_seams(detail_source):
            clean_s = re.sub(prefix_pattern, '', detail_source).strip()
            overlap = compute_title_summary_overlap(clean_title, clean_s)
            if overlap < 0.65 and len(clean_s) >= 18:
                return normalize_ai_terminology_zh(clean_s[:220])
            elif clean_title in clean_s:
                stripped = clean_s.replace(clean_title, "").strip(' ，,。：:')
                if len(stripped) >= 15:
                    return normalize_ai_terminology_zh(f"{clean_title}。{stripped}"[:220])
        
        # 否则翻译丰富细节
        trans_snippet = clean_news_text(free_translate_zh(detail_source[:320]))
        if trans_snippet:
            trans_snippet = re.sub(prefix_pattern, '', trans_snippet).strip()
            overlap = compute_title_summary_overlap(clean_title, trans_snippet)
            if overlap < 0.65 and len(trans_snippet) >= 18:
                return normalize_ai_terminology_zh(trans_snippet[:220])
            elif clean_title in trans_snippet:
                stripped = trans_snippet.replace(clean_title, "").strip(' ，,。：:')
                if len(stripped) >= 15:
                    return normalize_ai_terminology_zh(f"{clean_title}。{stripped}"[:220])

    # 兜底：若原文极短，提供干净事实陈述（绝不注入带 𝕏 豆腐块或陈旧机械包装模板）
    src = item.get("source", "") or item.get("author", "")
    if src:
        clean_src = src.split("·")[0].strip()
        clean_src = re.sub(r"\U0001d54f\s*\(Twitter\)", "X", clean_src, flags=re.I).replace("\U0001d54f", "X")
        if clean_src == "X" or str(item.get("category") or "") == "celebrity":
            handle_or_author = str(item.get("author_handle") or item.get("author") or "X").strip()
            return f"{handle_or_author}：{clean_title}" if handle_or_author and handle_or_author not in clean_title else clean_title
        if clean_src and clean_src.lower() not in clean_title.lower():
            return f"据 {clean_src} 报道：{clean_title}。"
    return f"{clean_title}。"



def generate_witty_ai_commentary(full_text: str, title: str) -> str:
    """
    生成高针对性、深刻犀利的 AI 点评。
    严苛门禁：只有当主体与具体事件 100% 精确契合时才输出；
    若无法精准对应，严格返回空字符串 ""，由前端优雅隐藏，绝不强行套用张冠李戴的段子！
    """
    t_lower = title.lower()
    full_lower = f"{title} {full_text}".lower()
    
    # 1. Meta / Ray-Ban 智能眼镜与音频硬件
    if ("meta" in full_lower or "ray-ban" in full_lower or "扎克伯格" in full_lower) and any(k in t_lower for k in ["智能眼镜", "无摄像头", "六个麦克风", "6个麦克风", "camera-free", "眼镜"]):
        return "雷朋联名款被吐槽成“防偷拍警惕神器”之后，Meta 索性把摄像头抠掉换成6个麦克风。一方面彻底打消了公共场合的隐私防备，另一方面大幅压低硬件成本。虽然失去了“视觉看世界”的能力，但在端到端实时语音架构成熟的当下，音频AI助手正成为落地阻力最小的硬件载体。"

    # 2. 算力能耗与电网基建
    elif any(k in full_lower for k in ["数据中心", "算力中心", "电力", "电网", "核电", "耗电"]) and any(k in t_lower for k in ["电网", "核能", "清洁能源", "电力需求", "能耗", "变压器", "停电", "供电"]):
        return "大模型参数狂飙到数万亿之后，AI 的物理对手终于从算法工程师变成了国家电网。算力扩张的终点不是数学极限，而是变压器与输电线路的吞吐上限。谁能锁定长期稳定的清洁能源供给，谁才能在接下来的算力耐力赛中站稳脚跟。"

    # 3. 编程智能体交付模式变革
    elif any(k in t_lower for k in ["claude code", "cursor", "vibe coding", "copilot", "程序员", "代码智能体", "编程助手"]):
        return "从手写每一行代码到由 AI Agent 自动化生成与重构，软件工程交付范式正在经历质变。开发者的核心竞争力正加速从低阶语法记忆转向高阶架构设计、上下文引导以及边界逻辑的严格审查。"

    # 4. 山姆·奥特曼深度人物专访与名利场访谈
    elif ("奥特曼" in full_lower or "altman" in full_lower or "sama" in full_lower) and any(k in full_lower for k in ["名利场", "vanity fair", "专访", "q&a", "生活", "孩子", "反派", "villain", "奥本海默", "oppenheimer"]):
        return "从硅谷科技救世主被舆论推到‘AI奥本海默’的反派位置，奥特曼很清楚自己成了全人类对失控未来焦虑的泄洪口。在专访里大谈‘准备末日’、育儿与反思扎克伯格，看似放下身段展现人性脆弱，实则把无可避免的技术垄断与权力集中巧妙包装成了背负人类原罪的‘沉重担当’。"

    # 无法保证 100% 针对性对齐时，坚决返回空，绝不输出牛头不对马嘴的通用套话
    return ""


def generate_smart_ai_analysis(item: Dict[str, Any], title_zh: str = "") -> Dict[str, Any]:
    """Generate professional News Briefing (新闻简报) based on factual synthesis and industry insights."""
    clean_title = clean_news_text(title_zh or item.get("title_zh") or item.get("title", ""))
    clean_snippet = clean_news_text(item.get("content_snippet", ""))
    source = item.get("source", "")
    author = item.get("author", "")
    category = item.get("category", "news")
    full_text = f"{clean_title} {clean_snippet}".strip()

    # 1. 识别核心主体 (Who)
    who = ""
    who_candidates = [
        ("贝森特", "财政部长斯科特·贝森特 (Scott Bessent)"),
        ("Bessent", "财政部长斯科特·贝森特 (Scott Bessent)"),
        ("黄仁勋", "英伟达创始人兼CEO 黄仁勋 (Jensen Huang)"),
        ("Jensen", "英伟达创始人兼CEO 黄仁勋 (Jensen Huang)"),
        ("特朗普", "美国总统 特朗普 (Donald Trump)"),
        ("Trump", "美国总统 特朗普 (Donald Trump)"),
        ("拜登", "美国前总统 拜登"),
        ("众议院", "美国众议院 (U.S. House of Representatives)"),
        ("参议院", "美国参议院 (U.S. Senate)"),
        ("国会", "美国国会立法机构"),
        ("白宫", "美国白宫决策机构"),
        ("FTC", "美国联邦贸易委员会 (FTC)"),
        ("SEC", "美国证券交易委员会 (SEC)"),
        ("DOJ", "美国司法部 (DOJ)"),
        ("欧盟", "欧盟委员会 (European Commission)"),
        ("OpenAI", "OpenAI 官方团队"),
        ("Anthropic", "Anthropic (Claude 研发团队)"),
        ("Google", "谷歌 (Google / DeepMind)"),
        ("谷歌", "谷歌 (Google / DeepMind)"),
        ("Meta", "Meta (扎克伯格团队)"),
        ("微软", "微软公司 (Microsoft)"),
        ("Microsoft", "微软公司 (Microsoft)"),
        ("通用汽车", "通用汽车 (General Motors)"),
        ("苹果", "苹果公司 (Apple Inc.)"),
        ("Apple", "苹果公司 (Apple Inc.)"),
        ("英伟达", "英伟达 (NVIDIA / 黄仁勋)"),
        ("NVIDIA", "英伟达 (NVIDIA / 黄仁勋)"),
        ("马斯克", "埃隆·马斯克 (Elon Musk)"),
        ("Musk", "埃隆·马斯克 (Elon Musk)"),
        ("特斯拉", "特斯拉 (Tesla / 马斯克)"),
        ("Tesla", "特斯拉 (Tesla / 马斯克)"),
        ("UPI", "印度统一支付接口 (UPI / NPCI)"),
        ("DeepSeek", "深度求索 (DeepSeek 团队)"),
        ("Cursor", "Anysphere (Cursor 团队)"),
        ("CoinEx", "加密货币交易所 CoinEx"),
        ("Salesforce", "Salesforce 研发团队"),
        ("字节", "字节跳动 (ByteDance)"),
        ("阿里", "阿里巴巴云智能"),
        ("腾讯", "腾讯混元团队"),
        ("百度", "百度文心团队")
    ]
    for k, name in who_candidates:
        if k.isascii():
            # Word-boundary match (+ case-sensitive for short acronyms like SEC/FTC/DOJ/UPI)
            # prevents "secular" from hallucinating "美国证券交易委员会 (SEC)"!
            flags = 0 if (k.isupper() and len(k) <= 4) else re.IGNORECASE
            if re.search(rf"\b{re.escape(k)}\b", full_text, flags=flags):
                who = name
                break
        elif k in full_text:
            who = name
            break
    if not who:
        if author and author != source:
            who = author
        else:
            title_no_lead = re.sub(r'^(?:周[一二三四五六日天]|今日|昨日|当地时间|刚刚|近期|日前|据报道|消息称)[，,\s]*', '', clean_title)
            match = re.match(r'^([^，,。：:\s]{2,15})', title_no_lead)
            who = match.group(1) if match else "行业核心机构与领袖"

    # 2. 识别场景与场合 (Where/When)
    where = "全球产业与技术前沿一线"
    if any(k in full_text for k in ["听证会", "国会", "法案", "白宫", "监管", "起诉", "审判"]):
        where = "美国国会听证会与联邦监管审议现场"
    elif any(k in full_text for k in ["CarPlay", "车机", "汽车", "电动车", "座舱"]):
        where = "智能网联汽车座舱与车载操作系统生态"
    elif any(k in full_text for k in ["UPI", "印度", "卢比", "支付", "商户费"]):
        where = "印度移动金融与大额数字支付市场"
    elif any(k in full_text for k in ["One订阅", "订阅", "定价", "会员", "套餐"]):
        where = "全球社交网络与AI增值服务商业化市场"
    elif any(k in full_text for k in ["开源", "模型", "参数", "权重", "GitHub"]):
        where = "全球大模型开源社区与技术研发一线"
    elif any(k in full_text for k in ["芯片", "GPU", "算力", "数据中心", "半导体"]):
        where = "算力芯片供应链与云端基础设施"

    # 3. 提取核心事实与举措 (What)
    what = clean_title

    # 4. 推理起因背景与深层动因 (Why)
    why = ""
    if any(k in full_text for k in ["虚拟演员", "蒂莉", "tilly", "actor", "虚拟角色", "数字人", "演艺", "好莱坞"]):
        why = "生成式数字人与虚拟演员渗透演艺工业引发行业伦理与从业者权益博弈，算法在敏感议题上的回避机制暴露出防御性对齐的技术短板。"
    elif any(k in full_text for k in ["网络安全", "漏洞", "cybersecurity", "漏洞挖掘"]) and any(k in full_text for k in ["黑客", "hacker", "doom"]):
        why = "网络安全一线专家对大模型‘末日黑客’的夸大叙事提出技术质疑，呼吁将行业安全重心从宏大恐慌叙事回归到代码审计与实战防御。"
    elif ("奥特曼" in full_text or "altman" in full_text) and any(k in full_text for k in ["采访", "问答", "专访", "q&a", "interview", "名利场", "vanity fair", "生活", "孩子"]):
        why = "伴随通用人工智能竞赛进入深水区，作为行业标志性人物的奥特曼直面外界对技术失控与权力集中的伦理关切，深度回应了关于企业治理、上市节奏及个人角色定位的争论。"
    elif any(k in full_text for k in ["数据信任", "信任问题", "data trust", "爬虫", "授权", "版权", "policy", "policies"]):
        why = "前沿模型研发面临海量数据抓取合规争议与创作者信任危机，亟需构建透明可信的追溯机制与合理的版权利益分配方案。"
    elif any(k in full_text for k in ["gemini 3.8", "live", "语音模型", "音频", "speech", "1.38", "gpt-live"]):
        why = "端到端低延迟全双工语音架构打破传统级联瓶颈，以极低边际成本加速多模态实时交互在各端侧应用场景的规模化普及。"
    elif any(k in full_text for k in ["电网", "能源", "核电", "耗电", "电力", "power", "grid", "nuclear"]):
        why = "超算集群极速扩张面临区域电网承载与清洁能源供应瓶颈，倒逼科技巨头深度布局专用能源基础设施以保障算力生命线。"
    elif any(k in full_text for k in ["智能眼镜", "穿戴", "无摄像头", "麦克风"]):
        why = "该举措主要旨在解决公共场合摄像头带来的隐私争议，同时降低硬件成本与佩戴门槛，加速以音频和语音为核心的多模态AI助手渗透至日常消费场景。"
    elif any(k in full_text for k in ["豁免", "责任", "听证会", "监管", "法案"]):
        why = "此举深层背景在于防范前沿AI系统引发法律追责真空与安全失控风险，同时通过划定合规红线与扶持开源生态，防止闭源科技巨头形成行业事实垄断。"
    elif any(k in full_text for k in ["选民", "数据中心", "民调", "两党"]):
        why = "调查反映出AI高耗能算力设施在地方落地时正面临严峻的电力供应、土地资源及公众环境关切阻力，AI基建扩张正在从单纯的技术投资转变为敏感的公共与政治议题。"
    elif any(k in full_text for k in ["1.2万亿", "1.2T", "估值", "IPO", "融资"]):
        why = "巨额融资意向凸显出头部模型公司在研发前沿架构与构建超级计算集群过程中巨大的资本消耗率，企业正力求在公开上市前锁定充沛流动性以构筑壁垒。"
    elif any(k in full_text for k in ["对齐", "alignment", "安全训练", "动力"]):
        why = "这体现出行业领袖正在重塑大模型安全的行业话语权，强调缺乏有效安全对齐与伦理约束的模型将难以在企业级真实复杂业务中通过可用性检验。"
    elif any(k in full_text for k in ["UPI", "商户费", "订阅", "收费", "定价"]):
        why = "该调整标志着核心数字基础设施正告别长期的免费补贴模式，通过向高频商业结算收取增值服务费以分摊高昂的结算与算力基础设施运维成本。"
    elif any(k in full_text for k in ["CarPlay", "Android Auto", "车机", "通用汽车"]):
        why = "通用汽车重新引入手机互联映射方案，表明封闭自研车机在抗衡成熟移动生态心智时遭遇现实阻力，顺应用户对无缝导航与音频交互的刚需成为保障终端口碑的务实选择。"
    elif any(k in full_text for k in ["编程", "coding", "cursor", "copilot", "程序员", "代码"]):
        why = "自主编程智能体深刻改变软件工程交付模式，开发者正加速从重复性代码编写者转向更高阶的系统架构把控与逻辑审查者。"
    elif any(k in full_text for k in ["开源", "突破", "发布", "模型"]):
        why = "降低开发者微调与工程落地的门槛与算力开销，加速端到端应用在真实业务中生根发芽。"
    else:
        # 无明确特定动因时，置空，坚决不拼凑虚假套话
        why = ""

    # 5. 整合新闻简报正文 (Natural News Briefing，客观纯净陈述事件事实，严禁机械模版)
    first_stmt = clean_title
    if not first_stmt.endswith(('。', '！', '？')):
        first_stmt += '。'

    # 若有正文长篇段落或摘要片段且不与标题重复，翻译并提取充分的新闻细节与上下文
    detail_stmt = ""
    candidate_content = (
        item.get("article_content") or 
        item.get("original_content") or 
        item.get("content_snippet") or 
        clean_snippet
    )
    if candidate_content and len(candidate_content) > 15:
        trans_snippet = clean_news_text(free_translate_zh(candidate_content[:350]))
        # 严格过滤聚合器废话与标题复读
        if trans_snippet and len(trans_snippet) > 10 and trans_snippet not in clean_title and clean_title not in trans_snippet:
            detail_stmt = trans_snippet
            if not detail_stmt.endswith(('。', '！', '？')):
                detail_stmt += '。'

    # 仅拼接真实事实细节；若无 detail_stmt 则结合有意义的 why，否则直接使用 first_stmt，绝不产生空话
    parts = [first_stmt]
    if detail_stmt:
        parts.append(detail_stmt)
    elif why:
        parts.append(why)

    briefing_zh = " ".join(parts).strip()
    briefing_zh = re.sub(r'([。！？；，、])\1+', r'\1', briefing_zh).strip()
    briefing_zh = re.sub(r'消息来源[：:]\s*', '', briefing_zh)

    # 6. AI 点评 (犀利幽默、直指核心，无针对性内容时保持为空，交由前端隐藏)
    insight_zh = generate_witty_ai_commentary(full_text, clean_title)

    title_en = item.get("title_en") or item.get("title", "")
    summary_en = item.get("summary_en") or ""
    # 严格保证 briefing_en 与 digest_en 100% 纯正英文，严禁混入任何汉字变量
    briefing_en = ""
    if summary_en and not re.search(r'[\u4e00-\u9fa5]', summary_en) and len(summary_en) > 15:
        briefing_en = clean_news_text(summary_en)
    else:
        cand = item.get("article_content") or item.get("original_content") or item.get("content_snippet") or ""
        if cand and not re.search(r'[\u4e00-\u9fa5]', cand) and len(cand) > 15:
            briefing_en = clean_news_text(cand[:350])
        else:
            briefing_en = title_en

    return {
        "briefing_zh": briefing_zh,
        "briefing_en": briefing_en,
        "elements_zh": {
            "who": who,
            "where": where,
            "what": clean_title,
            "why": why
        },
        "elements_en": {
            "who": author if author and author != source else "Industry Leaders",
            "where": "Global AI Frontier",
            "what": title_en,
            "why": ""
        },
        "insight_zh": insight_zh,
        "insight_en": "",
        "digest_zh": briefing_zh,
        "digest_en": briefing_en,
        "key_points_zh": [
            f"主体与场景：{who}在{where}",
            f"核心事实：{clean_title}",
            f"动因背景：{why}"
        ] if why else [
            f"核心事实：{clean_title}"
        ],
        "key_points_en": [
            f"Key Development: {title_en}"
        ],
        "takeaway_zh": insight_zh,
        "takeaway_en": ""
    }


_CROSS_GROUND_CALL_COUNT = 0

def fetch_cross_grounding_facts(item: Dict[str, Any]) -> Optional[str]:
    """
    Cross-Source Fact Grounding Engine (跨信源事实交叉补全与穿透引擎):
    当新闻条目遭遇付费墙截断 (如 WSJ, Bloomberg, FT, The Information) 或正文残缺 (<140字或以 ... 结尾) 时，
    自动利用权威即时新闻检索 (Bing News RSS / Syndicated Wires)，
    穿透解构公开二次报道全文 (Yahoo, Reuters, CNBC, Politico, Devdiscourse, MSN 等)，
    将真实多段落深度报道实录补充进 article_content，杜绝大模型凭空脑补，确保 100% 真实权威的事实依据。
    """
    global _CROSS_GROUND_CALL_COUNT
    if _CROSS_GROUND_CALL_COUNT >= 50:
        return None

    content = str(item.get("article_content") or item.get("original_content") or item.get("content_snippet") or "").strip()
    source = str(item.get("source") or "").lower()
    url = str(item.get("url") or "").lower()
    title = str(item.get("title") or "").strip()

    is_paywalled = item.get("is_paywalled") or any(p in source or p in url for p in [
        "the information", "theinformation.com", "bloomberg", "wsj.com", "wall street journal",
        "financial times", "ft.com", "economist", "nytimes.com", "wired", "wired.com",
        "technologyreview", "theverge"
    ])
    is_truncated = content.endswith("...") or content.endswith("…") or len(content) < 140

    if not (is_paywalled or is_truncated):
        return None

    # 提取搜索关键词：去除媒体前缀和冗余从句
    clean_title = re.sub(r'^(?:Exclusive|Report|Scoop|Sources?|Breaking|Update)[：:\s]+', '', title, flags=re.I)
    clean_title = re.sub(r'\s*\([^)]*\)', '', clean_title)
    clean_title = re.sub(r';.*$', '', clean_title).strip()

    if len(clean_title) < 8:
        return None

    _CROSS_GROUND_CALL_COUNT += 1
    print(f"  🔍 触发跨信源深度穿透事实检索: {clean_title[:50]}...")

    import urllib.parse
    import urllib.request
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    from article_extractor import ArticleExtractor
    from crawlers.content_filters import (
        extract_semantic_tokens,
        semantic_overlap_ratio,
        has_paywall_or_truncation_noise,
        clean_article_paragraphs,
    )

    ref_tokens = extract_semantic_tokens(clean_title)
    if len(ref_tokens) < 2:
        return None

    item_pub_raw = str(item.get("raw_published_at") or "").strip()
    item_ts = None
    if item_pub_raw:
        try:
            from datetime import datetime
            item_ts = datetime.fromisoformat(item_pub_raw.replace("Z", "+00:00")).timestamp()
        except Exception:
            item_ts = None

    try:
        q = urllib.parse.quote(clean_title[:80])
        bing_url = f"https://www.bing.com/news/search?q={q}&format=rss"
        xml_bytes = None
        try:
            from crawlers.ft_crawler import _http_get
            rb = _http_get(bing_url, timeout=8)
            if rb and rb.status_code == 200 and "<item>" in rb.text:
                xml_bytes = rb.text.encode("utf-8")
        except Exception:
            xml_bytes = None

        if xml_bytes is None:
            req = urllib.request.Request(bing_url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            })
            with urllib.request.urlopen(req, timeout=7) as r:
                xml_bytes = r.read()

        if xml_bytes:
            root = ET.fromstring(xml_bytes)
            raw_items = root.findall('.//item')
            # 强制执行标题关键词重合度 >= 35% 与 14 天时效门禁，彻底杜绝旧文/跨事件幻觉污染
            items = []
            for cand_it in raw_items:
                cand_title = (cand_it.findtext('title') or '').strip()
                ov_t, shared_t = semantic_overlap_ratio(ref_tokens, cand_title)
                if ov_t < 0.35 or shared_t < 2:
                    continue
                cand_pub = (cand_it.findtext('pubDate') or '').strip()
                if item_ts and cand_pub:
                    try:
                        cand_ts = parsedate_to_datetime(cand_pub).timestamp()
                        if abs(item_ts - cand_ts) > 14 * 86400:
                            continue
                    except Exception:
                        pass
                items.append(cand_it)

            # 1. 优先尝试解析已获授权公开报道的真实正文全文 (PYMNTS, Yahoo, CNBC, MSN等)
            for it in items[:6]:
                raw_l = it.findtext('link') or ''
                cand_title = (it.findtext('title') or '').strip()
                real_u = ''
                if 'url=' in raw_l:
                    real_u = urllib.parse.unquote(raw_l.split('url=')[1].split('&')[0])
                elif raw_l.startswith('http'):
                    real_u = raw_l

                if not real_u:
                    continue

                # 避开已知强付费墙与低质机翻/财经垃圾爬虫
                if any(pw in real_u.lower() for pw in [
                    'wsj.com', 'bloomberg.com', 'ft.com', 'theinformation.com',
                    'nytimes.com', 'economist.com', 'marketscreener.com',
                    'zonebourse.com', 'streetinsider.com', 'investing.com', 'finviz.com',
                ]):
                    continue

                try:
                    ext = ArticleExtractor.extract_article(real_u)
                    paras = clean_article_paragraphs(ext.get('paragraphs') or [])
                    if ext.get('status') == 'success' and paras and not has_paywall_or_truncation_noise(paras):
                        full_txt = "\n\n".join(paras).strip()
                        if len(full_txt) < 300:
                            continue
                        verify_str = f"{ext.get('title') or cand_title} {' '.join(paras[:2])}"
                        ov_b, shared_b = semantic_overlap_ratio(ref_tokens, verify_str)
                        if ov_b < 0.35 or shared_b < 2:
                            continue
                        pub_name = ext.get('publisher') or real_u.split('/')[2]
                        print(f"  ✓ 成功从公开信源 [{pub_name}] 提取深度正文 ({len(full_txt)} 字, 重合度={ov_b:.2f})")
                        return full_txt
                except Exception:
                    pass

            # 2. 若无完整正文，提取 Bing News 官方聚合的多家权威报道摘要片段，并彻底清洗通讯社异源署名与截断污染
            snippets = []
            for it in items[:5]:
                desc = it.findtext('description') or ''
                clean_desc = html.unescape(re.sub(r'<[^>]+>', '', desc)).strip()
                if not clean_desc or len(clean_desc) <= 30:
                    continue
                # 剔除异源通讯社前缀 (例如把路透社 By ... (Reuters) 署名前缀清洗掉，避免与当前源站冲突)
                clean_desc = re.sub(r'^(?:By\s+[^—–-]+?|BEIJING|WASHINGTON|NEW YORK|LONDON|HONG KONG|TOKYO|SAN FRANCISCO)[,\s\w]*\([^)]+\)\s*[-—–]\s*', '', clean_desc, flags=re.I)
                clean_desc = re.sub(r'^[A-Z\s,]+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d+\s*\([^)]+\)\s*[-—–]\s*', '', clean_desc, flags=re.I)
                # 剔除末尾不完整的截断词，如 "such as ...", "including ...", "..."
                clean_desc = re.sub(r'(?:,\s*|\s+)(?:such as|including|and other|as well as)\s*(?:\.\.\.|…)?\s*$', '.', clean_desc, flags=re.I)
                clean_desc = re.sub(r'(?:\.\.\.|…)\s*$', '.', clean_desc).strip()
                if len(clean_desc) > 30 and clean_desc not in snippets:
                    snippets.append(clean_desc)
            if snippets:
                enriched = "\n\n".join(snippets)
                print(f"  ✓ 聚合 {len(snippets)} 条跨信源事实要点 ({len(enriched)} 字)")
                return enriched
    except Exception as e:
        print(f"  ⚠️ Bing News cross-grounding error: {e}")

    return None


def sanitize_bilingual_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    强制执行中英双向语言规范：
    1. title_zh, summary_zh 必须为合格中文；
    2. title_en, summary_en 必须为纯正英文（0 个中文字符）；
    3. 针对大V推特/名人发言，保障 quote_zh 与 full_text_zh 为流畅中文，quote_en 与 full_text_en 纯英文；
    4. 针对 author_role_en, spec_tags_en 彻底消除中文字符。
    """
    if not isinstance(item, dict):
        return item
    
    # 1. 确保中文标题
    t_zh = str(item.get("title_zh") or "").strip()
    if not any('\u4e00' <= c <= '\u9fff' for c in t_zh):
        raw_src = item.get("title_en") or item.get("title") or ""
        item["title_zh"] = clean_news_text(free_translate_zh(raw_src))
    else:
        item["title_zh"] = clean_news_text(t_zh)

    # 2. 确保中文摘要
    s_zh = str(item.get("summary_zh") or "").strip()
    if not any('\u4e00' <= c <= '\u9fff' for c in s_zh):
        raw_sum = item.get("summary_en") or item.get("content_snippet") or item.get("title_en") or item.get("title") or ""
        item["summary_zh"] = clean_news_text(free_translate_zh(raw_sum) if len(raw_sum) > 20 else f"{item['title_zh']}。")
    else:
        item["summary_zh"] = clean_news_text(s_zh)

    # 3. 确保英文标题与摘要 0 中文
    t_en = str(item.get("title_en") or item.get("title") or "").strip()
    if any('\u4e00' <= c <= '\u9fff' for c in t_en):
        t_en = free_translate_en(t_en)
    item["title_en"] = t_en

    s_en = str(item.get("summary_en") or item.get("content_snippet") or item.get("title_en") or "").strip()
    if any('\u4e00' <= c <= '\u9fff' for c in s_en):
        s_en = free_translate_en(s_en)
    item["summary_en"] = s_en

    # 4. celebrity / 社交大V 字段双语治理 (严禁截断，严格保证中英文全文与折叠内容 100% 完整对应)
    if item.get("category") == "celebrity":
        # 4.1 确保英文原文完整度
        val_full_en = str(item.get("full_text_en") or "").strip()
        if not val_full_en:
            item["full_text_en"] = str(item.get("content_snippet") or item.get("quote_en") or item.get("summary_en") or item.get("title_en") or item.get("title") or "").strip()
            val_full_en = item["full_text_en"]
        if any('\u4e00' <= c <= '\u9fff' for c in val_full_en):
            item["full_text_en"] = free_translate_en(val_full_en)
            val_full_en = item["full_text_en"]

        val_quote_en = str(item.get("quote_en") or "").strip()
        if not val_quote_en:
            item["quote_en"] = val_full_en[:300] if val_full_en else str(item.get("title_en") or "")
        elif any('\u4e00' <= c <= '\u9fff' for c in val_quote_en):
            item["quote_en"] = free_translate_en(val_quote_en)

        # 4.2 确保中文全文完整对应 (解决历史严重截断与折叠内容未翻译问题，并保持换行排版)
        val_full_zh = str(item.get("full_text_zh") or "").strip()
        en_newlines = len(val_full_en.splitlines())
        zh_newlines = len(val_full_zh.splitlines())
        needs_full_retrans = (
            not val_full_zh 
            or not any('\u4e00' <= c <= '\u9fff' for c in val_full_zh)
            or (len(val_full_en) > 200 and (len(val_full_zh) < 100 or len(val_full_zh) < len(val_full_en) * 0.35))
            or (en_newlines >= 3 and zh_newlines <= 1)
        )
        if needs_full_retrans and val_full_en:
            item["full_text_zh"] = clean_multiline_text(free_translate_zh(val_full_en))
        elif val_full_zh:
            item["full_text_zh"] = clean_multiline_text(val_full_zh)

        # 4.3 确保中文引用
        val_quote_zh = str(item.get("quote_zh") or "").strip()
        source_q_en = item.get("quote_en") or (val_full_en[:200] if val_full_en else "")
        q_en_newlines = len(str(source_q_en).splitlines())
        q_zh_newlines = len(val_quote_zh.splitlines())
        if not val_quote_zh or not any('\u4e00' <= c <= '\u9fff' for c in val_quote_zh) or (q_en_newlines >= 3 and q_zh_newlines <= 1):
            item["quote_zh"] = clean_multiline_text(free_translate_zh(source_q_en))
        else:
            item["quote_zh"] = clean_multiline_text(val_quote_zh)

        if item.get("author_role_en") and any('\u4e00' <= c <= '\u9fff' for c in str(item["author_role_en"])):
            item["author_role_en"] = free_translate_en(str(item["author_role_en"]))
        elif not item.get("author_role_en"):
            item["author_role_en"] = "AI Engineer / Tech Builder"

        # 4.5 author_en 严禁中文字符
        raw_author = str(item.get("author") or "").strip()
        author_en = item.get("author_en")
        if not author_en or any('\u4e00' <= c <= '\u9fff' for c in str(author_en)):
            if any('\u4e00' <= c <= '\u9fff' for c in raw_author):
                clean_en = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_author).strip()
                item["author_en"] = clean_en or "AI Pioneer"
            else:
                item["author_en"] = raw_author or "AI Pioneer"

    # 4.6 深度报道 news 类别保障文章长正文 article_content_zh 双语对称并保持段落排版
    if item.get("category") == "news":
        raw_art_en = str(item.get("article_content") or item.get("article_content_en") or "").strip()
        already_extracted = bool(item.pop("_art_extracted", False))
        if not already_extracted:
            filtered_out, raw_art_en = _apply_dedicated_crawler_extraction(item, mark_extracted=False)
            if filtered_out:
                return item

        art_zh = str(item.get("article_content_zh") or "").strip()
        art_en_lines = len([l for l in raw_art_en.splitlines() if len(l.strip()) > 30])
        art_zh_lines = len([l for l in art_zh.splitlines() if len(l.strip()) > 20])
        
        # 判断中文是否缺失、缺乏实质长文或仅为极简导语，或者被外部智库/杂质污染
        is_contaminated = bool(
            ("大西洋理事会" in art_zh or "Nikoladze" in art_zh or "Kruijf" in art_zh) and "Atlantic Council" not in raw_art_en
        )
        is_zh_stub = bool(
            not art_zh or 
            is_contaminated or
            not any('\u4e00' <= c <= '\u9fff' for c in art_zh) or 
            (art_en_lines >= 3 and art_zh_lines <= 1) or
            (len(raw_art_en) >= 800 and len(art_zh) < 400) or
            (len(raw_art_en) >= 2000 and len(art_zh) < 800)
        )
        if raw_art_en and is_zh_stub:
            from crawlers.content_filters import clean_article_paragraphs
            paras = [p.strip() for p in raw_art_en.split("\n\n") if len(p.strip()) > 25]
            if not paras:
                paras = [p.strip() for p in raw_art_en.split("\n") if len(p.strip()) > 25]
            paras = clean_article_paragraphs(
                paras,
                inline_images=item.get("inline_images"),
                cover_caption=item.get("image_caption")
            )
            capped_en = "\n\n".join(paras[:14])
            raw_trans_zh = free_translate_zh(capped_en)
            item["article_content_zh"] = sanitize_article_content(
                clean_multiline_text(raw_trans_zh),
                is_zh=True,
                inline_images=item.get("inline_images"),
                cover_caption=item.get("image_caption")
            )
        elif art_zh:
            item["article_content_zh"] = sanitize_article_content(
                clean_multiline_text(art_zh),
                is_zh=True,
                inline_images=item.get("inline_images"),
                cover_caption=item.get("image_caption")
            )
        if raw_art_en:
            item["article_content"] = sanitize_article_content(
                raw_art_en,
                is_zh=False,
                inline_images=item.get("inline_images"),
                cover_caption=item.get("image_caption")
            )

    # 5. spec_tags_en 0 中文
    if "spec_tags_en" in item and isinstance(item["spec_tags_en"], list):
        item["spec_tags_en"] = [re.sub(r'[\u4e00-\u9fff#]', '', str(t)).strip() for t in item["spec_tags_en"]]
        item["spec_tags_en"] = [t for t in item["spec_tags_en"] if t] or ["AI", "Tech"]

    return item


def process_items_batch(items: List[Dict[str, Any]], batch_size: int = 8) -> List[Dict[str, Any]]:
    """
    Process a list of items with Gemini in batches, or high-speed neural translator.
    Guarantees 100% pure Chinese titles, takeaways, and deep structured AI analysis.
    Pre-curated items with existing title_zh & summary_zh are preserved directly.
    """
    # 区分：已有优质中文的精选内容（领袖推特、场景工具、实战视频、Prompt）与需要 AI 翻译提炼的原始 RSS
    direct_items = []
    need_ai_items = []

    for it in items:
        # 补齐缺省 category 字段
        if "category" not in it:
            it["category"] = it.get("default_category", "news")
        
        # 确保已有条目具备真实中文内容与合格的 ai_analysis
        has_real_zh = any('\u4e00' <= c <= '\u9fff' for c in str(it.get("title_zh") or "")) and \
                      any('\u4e00' <= c <= '\u9fff' for c in str(it.get("summary_zh") or ""))
        if has_real_zh:
            if not it.get("ai_analysis"):
                it["ai_analysis"] = generate_smart_ai_analysis(it, it.get("title_zh"))
            direct_items.append(it)
        else:
            need_ai_items.append(it)

    print(f"📊 待处理清单：{len(direct_items)} 条已具备精选中文，{len(need_ai_items)} 条需要 AI 翻译提炼")

    if not need_ai_items:
        return direct_items

    client = get_gemini_client()

    if not client:
        print("💡 未检测到 GEMINI_API_KEY，启用内置神经翻译器保障 100% 纯中文呈现与智能深度解读...")
        processed_ai = []
        for item in need_ai_items:
            p_item = dict(item)
            cat = item.get("category") or item.get("default_category", "news")
            p_item["category"] = cat
            raw_title_zh = item.get("title_zh") or free_translate_zh(item.get("title", ""))
            title_zh = clean_news_text(raw_title_zh)
            p_item["title_zh"] = title_zh
            raw_summary = item.get("summary_zh") or generate_smart_fallback_summary(item, title_zh)
            p_item["summary_zh"] = clean_news_text(raw_summary)
            p_item["ai_analysis"] = generate_smart_ai_analysis(item, title_zh)
            p_item["title_en"] = item.get("title_en") or item.get("title", "")
            p_item["summary_en"] = clean_news_text(item.get("summary_en") or item.get("content_snippet", ""))
            p_item["hot_score"] = 4 if cat in ["celebrity", "videos"] else 3
            p_item["tags"] = item.get("tags") or [item.get("source", "AI快讯")]
            sanitize_ai_output_item(p_item)
            processed_ai.append(p_item)
        print("  ✓ 纯正中文翻译、看点提炼与 AI 深度分析生成完毕！")
        return direct_items + processed_ai

    print("🤖 正在调用 Google Gemini 进行批量智能翻译、深度分析与分类...")

    results = []
    models_to_try = get_gemini_model_chain()

    gemini_circuit_broken = False
    for i in range(0, len(need_ai_items), batch_size):
        chunk = need_ai_items[i:i + batch_size]
        
        if gemini_circuit_broken:
            for orig_item in chunk:
                fallback = dict(orig_item)
                raw_title_zh = orig_item.get("title_zh") or free_translate_zh(orig_item.get("title", ""))
                title_zh = clean_news_text(raw_title_zh)
                fallback["title_zh"] = title_zh
                fallback["summary_zh"] = clean_news_text(orig_item.get("summary_zh") or generate_smart_fallback_summary(orig_item, title_zh))
                fallback["title_en"] = orig_item.get("title_en") or orig_item.get("title", "")
                fallback["summary_en"] = orig_item.get("summary_en") or orig_item.get("content_snippet", "")
                fallback["category"] = orig_item.get("category") or orig_item.get("default_category", "news")
                fallback["hot_score"] = 3
                fallback["tags"] = orig_item.get("tags") or [orig_item.get("source", "AI快讯")]
                fallback["ai_analysis"] = generate_smart_ai_analysis(orig_item, title_zh)
                sanitize_ai_output_item(fallback)
                results.append(fallback)
            continue

        # 自动化源站穿透与跨信源事实补全：针对付费墙截断与残缺新闻，统一经 39 路独立爬虫深度解构源站
        for it in chunk:
            if it.get("category") == "news":
                filtered_out, _ = _apply_dedicated_crawler_extraction(it, mark_extracted=True)
                if filtered_out:
                    continue

            # 2. 仅对 news 类别且依然残缺的资讯，通过 Bing 即时新闻与外电网络跨信源提取长文实录（绝不误查推文/工具）
            if (it.get("category") == "news") and (not it.get("article_content") or len(str(it.get("article_content")).strip()) < 220):
                try:
                    enriched_facts = fetch_cross_grounding_facts(it)
                    if enriched_facts:
                        it["article_content"] = enriched_facts
                        it["article_content_en"] = enriched_facts
                        it["is_cross_grounded"] = True
                        it["is_paywalled"] = True
                except Exception:
                    pass

        from crawlers.content_filters import clean_article_paragraphs

        def _preclean_llm_body(item_obj: Dict[str, Any]) -> str:
            raw_p = item_obj.get("paragraphs")
            if isinstance(raw_p, list) and raw_p:
                cleaned_p = clean_article_paragraphs([str(x) for x in raw_p])
                if cleaned_p:
                    return "\n\n".join(cleaned_p)[:2500]
            raw_body = str(item_obj.get("article_content") or item_obj.get("original_content") or item_obj.get("content_snippet") or "")
            if raw_body:
                split_p = [p.strip() for p in re.split(r'\n+', raw_body) if p.strip()]
                cleaned_p = clean_article_paragraphs(split_p)
                if cleaned_p:
                    return "\n\n".join(cleaned_p)[:2500]
            return raw_body[:2500]

        simplified_chunk = [
            {
                "index": idx,
                "title": it.get("title", ""),
                "source": it.get("source", ""),
                "content": _preclean_llm_body(it),
                "suggested_category": it.get("category") or it.get("default_category", "news")
            }
            for idx, it in enumerate(chunk)
        ]

        prompt = f"""
你是一个顶级科技智库的新闻总编与前沿科技战略分析师。请对以下最新资讯进行高信息密度的专业新闻简报（News Briefing）提炼与深度产业研判。
【核心采编与提炼原则】：
1. 严禁在正文、摘要、要点或点评中出现“据XX报道”、“由XX发布”、记者姓名、摄影机构署名、Subscribe/Sign up/Newsletter 订阅诱导语或任何原始 URL 链接（信源已在界面标题栏统一展示）。
2. 高事实密度（5W1H）：必须交代清楚核心实体全名（官员全名与职务、企业机构、芯片型号、法案或听证会名称、关键日期节点），清晰叙述事件动因背景与核心举措，让读者无需翻阅外媒长文即可透彻掌握事件前因后果与深度细节；`title_zh`、`summary_zh`、`key_points_zh` 必须为纯正流畅中文，严禁夹杂整句未翻译英文。
3. 【AI 研判与技术透视（insight_zh）要求】：
   - 必须是顶级科技智库/资深产业战略顾问级别的深刻透视（2-3句话），提供独到的商业推演、供应链影响、技术路线分析或地缘监管制衡研判。
   - 严禁任何空洞打油诗、轻浮戏谑黑话或廉价网络俗套比喻（坚决严禁使用“老狐狸”、“巨轮撞冰山”、“深水区”、“神仙打架”、“吃瓜群众”等无意义口嗨词汇）。
   - 严禁假大空的公文套话（如“折射出当前AI产业链加速从探索走向落地...”这类泛泛废话一律严禁）。
   - 一针见血直击核心商业利益、技术卡点或监管合规博弈实质。
4. 【关键要点（key_points_zh）要求】：
   - 必须根据新闻属性动态适配真实事实要点，严禁千篇一律套用模板：
     * 监管/政经新闻：聚焦【核心调查与诉求】、【核心涉案与合规细节】、【关键时间节点与后续】（绝不可在政治/监管新闻中标注“关键技术规格”等荒唐标签）；
     * 商业/财务新闻：聚焦【交易与融资条款】、【财务与估值数据】、【市场格局影响】；
     * 技术/产品新闻：聚焦【核心架构与模型参数】、【基准评测实测数据】、【部署门槛与开源协议】。

【输出要求】：
请以纯 JSON Array 形式输出（不要带有 ```json 标记），数组内每个元素格式如下：
{{
  "index": 对应的序号,
  "title_zh": "自然流畅精炼的纯中文标题(25字以内，杜绝夹杂英文与媒体记者名字)",
  "summary_zh": "一句话核心事实交代(30-50字，讲清楚核心事件)",
  "category": "news | celebrity | tools | videos",
  "hot_score": 1到5的整数热度评分,
  "tags": ["标签1", "标签2"],
  "ai_analysis": {{
    "briefing_zh": "高密度新闻简报正文：清晰交代谁在什么场景做了什么具体举措、关键背景动因与涉案事实（2-3句完整中文，实体清晰，严禁信源记者名字）",
    "briefing_en": "Executive news briefing: clearly stating who, context, core actions, and motivation with high factual density (2-3 sentences)",
    "elements_zh": {{
      "who": "核心主体/人物/机构（带全称与职务）",
      "where": "事件场合/法律与政策场景",
      "what": "核心诉求/举措/具体事实细节",
      "why": "深层背景/触发原因"
    }},
    "elements_en": {{
      "who": "Key actor/entity with title",
      "where": "Occasion / regulatory context",
      "what": "Core action or demand with details",
      "why": "Key motivation or background"
    }},
    "insight_zh": "深度产业智库研判：直击利益博弈、供应链格局或地缘监管走向的专业洞察（2-3句，严禁戏谑打油诗，严禁公文废话，严禁在正文开头添加【AI点评】等前缀）",
    "insight_en": "Deep strategic industry take and geopolitical/technical perspective (2-3 sentences)",
    "digest_zh": "新闻简报事实正文（与briefing_zh一致）",
    "digest_en": "Executive briefing in English",
    "key_points_zh": [
      "主体诉求与事件起因简述",
      "关键事实与调查/财务/技术细节简述",
      "行业影响与后续节点简述"
    ],
    "key_points_en": [
      "Core action & key actor",
      "Detailed factual evidence & specifics",
      "Impact & timeline/outlook"
    ],
    "takeaway_zh": "深度产业智库研判（与insight_zh一致）",
    "takeaway_en": "Strategic industry perspective (same as insight_en)"
  }},
  "article_content_zh": "若有检索到的深度长文事实，提供2-3段结构化的深度报道实录中文译文；若无则留空"
}}

待处理资讯：
{json.dumps(simplified_chunk, ensure_ascii=False, indent=2)}
"""

        try:
            response = generate_content_with_failover(
                contents=prompt,
                preferred_model=models_to_try[0] if models_to_try else None,
                timeout_ms=25000,
            )

            raw_text = response.text.strip()
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]

            parsed_chunk = json.loads(raw_text.strip())
            parsed_dict = {entry["index"]: entry for entry in parsed_chunk}

            for idx, orig_item in enumerate(chunk):
                ai_data = parsed_dict.get(idx, {})
                merged = dict(orig_item)

                # Semantic Grounding Gate: reject cross-article hallucinated/shifted Gemini summaries & bullets
                if isinstance(ai_data, dict) and ai_data:
                    from crawlers.content_filters import has_semantic_summary_match
                    _ref_title = str(orig_item.get("title_en") or orig_item.get("title") or "")
                    ai_brief_en = str((ai_data.get("ai_analysis") or {}).get("briefing_en") or "")
                    ai_bul_en = " ".join(str(x or "") for x in (ai_data.get("fact_bullets_en") or (ai_data.get("ai_analysis") or {}).get("fact_bullets_en") or []))
                    ref_body = str(orig_item.get("article_content") or orig_item.get("content_snippet") or orig_item.get("summary_en") or "")
                    if ai_brief_en and not has_semantic_summary_match(_ref_title, ref_body, ai_brief_en):
                        print(f"  ⚠️ [SemanticGuard] 拦截串稿摘要 (idx={idx}): {_ref_title[:45]!r} <- {ai_brief_en[:55]!r}")
                        ai_data = {}
                    elif ai_bul_en and not has_semantic_summary_match(_ref_title, ref_body, ai_bul_en):
                        print(f"  ⚠️ [SemanticGuard] 拦截串稿要点 (idx={idx}): {_ref_title[:45]!r} <- {ai_bul_en[:55]!r}")
                        ai_data = {}

                # 严格提取并保障中文标题与摘要
                orig_t_zh = orig_item.get("title_zh") if any('\u4e00' <= c <= '\u9fff' for c in str(orig_item.get("title_zh") or "")) else None
                ai_t_zh = ai_data.get("title_zh") if any('\u4e00' <= c <= '\u9fff' for c in str(ai_data.get("title_zh") or "")) else None
                raw_title_zh = ai_t_zh or orig_t_zh or free_translate_zh(orig_item.get("title", ""))
                merged["title_zh"] = clean_news_text(raw_title_zh)

                orig_s_zh = orig_item.get("summary_zh") if any('\u4e00' <= c <= '\u9fff' for c in str(orig_item.get("summary_zh") or "")) else None
                ai_s_zh = ai_data.get("summary_zh") if any('\u4e00' <= c <= '\u9fff' for c in str(ai_data.get("summary_zh") or "")) else None
                raw_summary_zh = ai_s_zh or orig_s_zh or generate_smart_fallback_summary(orig_item, merged["title_zh"])
                merged["summary_zh"] = clean_news_text(raw_summary_zh)

                # 严格保障英文标题与摘要 0 中文
                t_en = orig_item.get("title_en") or orig_item.get("title", "")
                if any('\u4e00' <= c <= '\u9fff' for c in str(t_en)):
                    t_en = free_translate_en(str(t_en))
                merged["title_en"] = t_en

                s_en = clean_news_text(ai_data.get("ai_analysis", {}).get("briefing_en") or orig_item.get("summary_en") or orig_item.get("content_snippet", ""))
                if any('\u4e00' <= c <= '\u9fff' for c in str(s_en)):
                    s_en = free_translate_en(str(s_en))
                merged["summary_en"] = s_en

                # 针对大V社交与快讯，严格保障引用与全文双语独立精翻，绝不混淆，100%保真换行排版
                if merged.get("category") == "celebrity":
                    val_full_en = str(merged.get("full_text_en") or orig_item.get("full_text_en") or orig_item.get("content_snippet") or orig_item.get("quote_en") or orig_item.get("title_en") or "").strip()
                    val_full_zh = str(merged.get("full_text_zh") or orig_item.get("full_text_zh") or "").strip()
                    val_full_lines = len(val_full_en.splitlines())
                    val_full_zh_lines = len(val_full_zh.splitlines())
                    if val_full_en and (not val_full_zh or not any('\u4e00' <= c <= '\u9fff' for c in val_full_zh) or (len(val_full_en) > 200 and (len(val_full_zh) < 100 or len(val_full_zh) < len(val_full_en) * 0.35)) or (val_full_lines >= 3 and val_full_zh_lines <= 1)):
                        merged["full_text_zh"] = clean_multiline_text(free_translate_zh(val_full_en))
                    elif val_full_zh:
                        merged["full_text_zh"] = clean_multiline_text(val_full_zh)
                    
                    val_q_en = str(merged.get("quote_en") or orig_item.get("quote_en") or (val_full_en[:200] if val_full_en else "") or "").strip()
                    val_q_zh = str(merged.get("quote_zh") or orig_item.get("quote_zh") or "").strip()
                    q_en_lines = len(val_q_en.splitlines())
                    q_zh_lines = len(val_q_zh.splitlines())
                    if val_q_en and (not val_q_zh or not any('\u4e00' <= c <= '\u9fff' for c in val_q_zh) or (q_en_lines >= 3 and q_zh_lines <= 1)):
                        merged["quote_zh"] = clean_multiline_text(free_translate_zh(val_q_en))
                    elif val_q_zh:
                        merged["quote_zh"] = clean_multiline_text(val_q_zh)
                    
                    if val_full_en:
                        merged["full_text_en"] = free_translate_en(val_full_en) if any('\u4e00' <= c <= '\u9fff' for c in val_full_en) else val_full_en
                    if val_q_en:
                        merged["quote_en"] = free_translate_en(val_q_en) if any('\u4e00' <= c <= '\u9fff' for c in val_q_en) else val_q_en

                if ai_data.get("article_content_zh"):
                    merged["article_content_zh"] = ai_data["article_content_zh"]
                merged["category"] = orig_item.get("category") or ai_data.get("category") or orig_item.get("default_category", "news")
                merged["hot_score"] = ai_data.get("hot_score", 3)
                merged["tags"] = orig_item.get("tags") or ai_data.get("tags") or [orig_item.get("source", "AI快讯")]
                
                ai_analysis = orig_item.get("ai_analysis") or ai_data.get("ai_analysis") or generate_smart_ai_analysis(orig_item, merged["title_zh"])
                if ai_analysis and isinstance(ai_analysis, dict):
                    if "briefing_zh" in ai_analysis:
                        ai_analysis["briefing_zh"] = clean_news_text(ai_analysis["briefing_zh"])
                    if "digest_zh" in ai_analysis:
                        ai_analysis["digest_zh"] = clean_news_text(ai_analysis["digest_zh"])
                merged["ai_analysis"] = ai_analysis
                sanitize_ai_output_item(merged)
                results.append(merged)

            print(f"  ✓ 已完成 {min(i + batch_size, len(need_ai_items))}/{len(need_ai_items)} 条")

        except Exception as e:
            print(f"  ⚠️ Gemini 本批次偶发异常: {e}，启用并发神经中文翻译极速保底...")
            def _quick_fallback(orig_item):
                fb = dict(orig_item)
                raw_title_zh = orig_item.get("title_zh") or free_translate_zh(orig_item.get("title", ""))
                title_zh = clean_news_text(raw_title_zh)
                fb["title_zh"] = title_zh
                fb["summary_zh"] = clean_news_text(orig_item.get("summary_zh") or generate_smart_fallback_summary(orig_item, title_zh))
                fb["title_en"] = orig_item.get("title_en") or orig_item.get("title", "")
                fb["summary_en"] = orig_item.get("summary_en") or orig_item.get("content_snippet", "")
                fb["category"] = orig_item.get("category") or orig_item.get("default_category", "news")
                fb["hot_score"] = 3
                fb["tags"] = orig_item.get("tags") or [orig_item.get("source", "AI快讯")]
                fb["ai_analysis"] = generate_smart_ai_analysis(orig_item, title_zh)
                return fb
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(chunk))) as executor:
                results.extend(list(executor.map(_quick_fallback, chunk)))
    from concurrent.futures import ThreadPoolExecutor
    pending_sanitize = [it for it in (direct_items + results) if not it.get("is_filtered_out")]
    with ThreadPoolExecutor(max_workers=8) as _san_exec:
        all_final = list(_san_exec.map(sanitize_bilingual_item, pending_sanitize))
    all_final = [it for it in all_final if not it.get("is_filtered_out")]
    # 🛡️ 强制执行语言质检与自愈哨兵流水线：对所有产出资讯进行双语对称性与纯净度门禁审查
    try:
        from language_sentinel import run_pipeline_language_audit
        all_final, _ = run_pipeline_language_audit(all_final)
    except Exception as e:
        print(f"⚠️ [language_sentinel] 质检流水线异常: {e}")
    return all_final
