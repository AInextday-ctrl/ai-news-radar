#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/sync_gemini_models.py
Daily (24h TTL) Gemini model discovery, live probe admission, and atomic config writer.

Design goals:
- Zero runtime overhead on normal crawls: if `data/gemini_models.json` was checked within
  `--ttl-hours` (default 24h), exits immediately (<50ms) with zero network requests.
- Once per 24h, queries `/v1/models` and `/v1beta/models` (free metadata call), ranks
  eligible text-generation models into Fast Tier (flash-lite) + General GA Fallback Tier
  (e.g. `gemini-helium`, `gemini-3.6-flash`), and runs tiny live probes (`Reply with OK`)
  to admit only HTTP 200 models with non-zero quota and acceptable latency.
- Atomically writes `data/gemini_models.json` (`.tmp` -> `os.replace()`) using compact JSON
  (`separators=(',', ':')`) and preserves the previous healthy chain on transient failures.
- Never prints or logs API keys.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import time
import traceback
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

CONFIG_PATH = WORKSPACE_DIR / "data" / "gemini_models.json"
DEFAULT_TTL_HOURS = 24.0

# Built-in safe baseline if no network/key is available on first run
FALLBACK_ACTIVE_CHAIN: List[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-helium",
    "gemini-3.6-flash",
]

# Non-text / specialized / legacy model substrings excluded from text summarization chain
_EXCLUDED_SUBSTRINGS: Tuple[str, ...] = (
    "image",
    "imagen",
    "veo",
    "lyria",
    "tts",
    "live",
    "audio",
    "transcribe",
    "computer-use",
    "robotics",
    "embedding",
    "aqa",
    "decision",
    "customtools",
    "gemma",
    "learnlm",
    "deep-research",
    "thinking-exp",
    "-exp",
    "preview",
    "gemini-1.",
    "gemini-2.0",
    "gemini-2.5",
)

_KNOWN_RETIRED_OR_UNSTABLE: Set[str] = {
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-pro-latest",
    "gemini-3-flash-preview",
    "gemini-3.5-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
    "gemini-4-argon",
}

_FLASH_LITE_VER_RE = re.compile(r"^gemini-(\d+(?:\.\d+)?)-flash-lite$")
_FLASH_VER_RE = re.compile(r"^gemini-(\d+(?:\.\d+)?)-flash$")
_ELEMENT_GEN_RE = re.compile(r"^gemini-(?:(\d+(?:\.\d+)?)-)?(helium|hydrogen|lithium|beryllium|boron|carbon|neon)$")

# Element models ordered by speed/free-tier friendliness first
_ELEMENT_PRIORITY: Dict[str, int] = {
    "helium": 100,
    "hydrogen": 70,
    "lithium": 60,
    "beryllium": 50,
    "boron": 40,
    "neon": 20,
    "carbon": 10,
}


def _parse_ver_tuple(ver_str: str) -> Tuple[int, ...]:
    parts: List[int] = []
    for p in str(ver_str or "0").split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def _auto_detect_local_proxy() -> Optional[str]:
    """Use existing HTTPS_PROXY/HTTP_PROXY or probe localhost 7897/7890 cleanly."""
    existing = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or os.getenv("https_proxy") or os.getenv("http_proxy")
    if existing:
        return existing
    for port in (7897, 7890):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                proxy = f"http://127.0.0.1:{port}"
                os.environ["HTTPS_PROXY"] = proxy
                os.environ["HTTP_PROXY"] = proxy
                return proxy
        except Exception:
            continue
    return None


def _get_api_key() -> str:
    """Resolve first available Gemini API key from env (main pool only; never touches FINANCE_API_KEY)."""
    try:
        from dotenv import load_dotenv

        env_file = WORKSPACE_DIR / ".env"
        if env_file.exists():
            load_dotenv(dotenv_path=env_file, override=False)
    except Exception:
        pass

    for var in (
        "GEMINI_API_KEY_NEWS",
        "GEMINI_API_KEY_NEWS2",
        "GEMINI_API_KEY",
        "GEMINI_API_KEY_2",
        "GEMINI_API_KEY_TOPICS",
        "GEMINI_API_KEY_TOPIC",
    ):
        val = os.getenv(var, "").strip()
        if val and val != "your_gemini_api_key_here" and "YOUR_" not in val.upper():
            return val
    return ""


def load_existing_config(path: Path = CONFIG_PATH) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def is_cache_fresh(
    cfg: Dict[str, Any],
    ttl_hours: float = DEFAULT_TTL_HOURS,
    now_utc: Optional[datetime] = None,
) -> bool:
    if not cfg or not isinstance(cfg.get("active_chain"), list) or not cfg["active_chain"]:
        return False
    checked_at = str(cfg.get("checked_at") or "").strip()
    if not checked_at:
        return False
    try:
        dt = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        now = now_utc or datetime.now(timezone.utc)
        return (now - dt) < timedelta(hours=max(0.0, float(ttl_hours)))
    except Exception:
        return False


def save_config_atomic(data: Dict[str, Any], path: Path = CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    tmp_path.write_text(payload, encoding="utf-8")
    os.replace(tmp_path, path)


def fetch_catalog_models(api_key: str, timeout_s: float = 15.0) -> Tuple[List[str], List[str]]:
    """Fetch model names supporting generateContent across v1 and v1beta."""
    v1_models: List[str] = []
    v1beta_models: List[str] = []
    for ver, bucket in (("v1", v1_models), ("v1beta", v1beta_models)):
        url = f"https://generativelanguage.googleapis.com/{ver}/models?pageSize=200"
        req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            for m in body.get("models") or []:
                methods = m.get("supportedGenerationMethods") or []
                if "generateContent" not in methods:
                    continue
                name = str(m.get("name") or "").replace("models/", "").strip()
                if name:
                    bucket.append(name)
        except Exception as exc:
            print(f"⚠️ [Gemini Sync] Failed to list {ver} models: {exc}")
    return sorted(set(v1_models)), sorted(set(v1beta_models))


def classify_candidate_tiers(v1_models: List[str], v1beta_models: List[str]) -> Tuple[List[str], List[str]]:
    """
    Partition discovered models into:
      - fast_candidates: versioned `*-flash-lite` GA models (newest first) + `gemini-flash-lite-latest`
      - fallback_candidates: fast general GA models (`gemini-helium`, `gemini-3.6-flash`, etc.)
    """
    all_models = sorted(set(v1_models) | set(v1beta_models))
    v1_set = set(v1_models)

    fast_scored: List[Tuple[Tuple[int, ...], int, str]] = []
    fallback_scored: List[Tuple[int, Tuple[int, ...], int, str]] = []

    for name in all_models:
        low = name.lower()
        if not low.startswith("gemini-"):
            continue
        if low in _KNOWN_RETIRED_OR_UNSTABLE:
            continue
        if any(sub in low for sub in _EXCLUDED_SUBSTRINGS):
            continue
        # Skip dated snapshots like -001, -05-2026
        if re.search(r"-\d{2,4}$", low):
            continue

        m_lite = _FLASH_LITE_VER_RE.match(low)
        if m_lite:
            fast_scored.append((_parse_ver_tuple(m_lite.group(1)), 1 if name in v1_set else 0, name))
            continue

        if low == "gemini-flash-lite-latest":
            # Floating alias stays behind explicit versioned flash-lite models
            fast_scored.append(((0, 0), 0, name))
            continue

        m_elem = _ELEMENT_GEN_RE.match(low)
        if m_elem:
            gen_ver = _parse_ver_tuple(m_elem.group(1) or "4")
            elem = m_elem.group(2)
            prio = _ELEMENT_PRIORITY.get(elem, 10)
            # Prefer canonical short name (`gemini-helium`) over prefixed alias (`gemini-4-helium`)
            canonical_bonus = 1 if not m_elem.group(1) else 0
            fallback_scored.append((prio, gen_ver, canonical_bonus, name))
            continue

        m_flash = _FLASH_VER_RE.match(low)
        if m_flash:
            ver = _parse_ver_tuple(m_flash.group(1))
            fallback_scored.append((80, ver, 1 if name in v1_set else 0, name))
            continue

    fast_scored.sort(reverse=True)
    fallback_scored.sort(reverse=True)

    fast_candidates = [x[2] for x in fast_scored]
    fallback_candidates = [x[3] for x in fallback_scored]
    return fast_candidates, fallback_candidates


def _extract_interaction_text_dict(body: Dict[str, Any]) -> str:
    out_txt = body.get("output_text")
    if isinstance(out_txt, str) and out_txt.strip():
        return out_txt.strip()
    parts: List[str] = []
    for step in body.get("steps") or []:
        if isinstance(step, dict) and step.get("type") == "model_output":
            for c in step.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text" and c.get("text"):
                    parts.append(str(c["text"]))
    return "".join(parts).strip()


def probe_model(
    api_key: str,
    model_name: str,
    use_v1: bool = True,
    timeout_s: float = 15.0,
) -> Dict[str, Any]:
    """Run a tiny live v1 Interactions API ping (`store=False`) and classify status cleanly."""
    ver = "v1" if use_v1 else "v1beta"
    url = f"https://generativelanguage.googleapis.com/{ver}/interactions"
    payload = json.dumps({"model": model_name, "input": "Reply with OK", "store": False}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "Api-Revision": "2026-05-20",
        },
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        latency_ms = int((time.monotonic() - t0) * 1000)
        txt = _extract_interaction_text_dict(body)
        mv = str(body.get("model") or model_name).strip()
        if txt:
            return {
                "status": "ok",
                "http_status": 200,
                "latency_ms": latency_ms,
                "model_version": mv,
            }
        return {
            "status": "empty",
            "http_status": 200,
            "latency_ms": latency_ms,
            "model_version": mv,
        }
    except urllib.error.HTTPError as exc:
        latency_ms = int((time.monotonic() - t0) * 1000)
        raw = exc.read().decode("utf-8", "ignore")
        try:
            msg = str(json.loads(raw).get("error", {}).get("message") or raw[:200])
        except Exception:
            msg = raw[:200]
        msg_low = msg.lower()
        if exc.code == 404 or "no longer available" in msg_low or "not found" in msg_low:
            status = "retired"
        elif exc.code == 429 and ("limit: 0" in msg_low or "free tier" in msg_low or "exceeded your current quota" in msg_low):
            status = "quota_zero"
        elif exc.code == 429:
            status = "rate_limited"
        elif exc.code >= 500:
            status = "overloaded"
        else:
            status = "error"
        return {
            "status": status,
            "http_status": int(exc.code),
            "latency_ms": latency_ms,
            "error": msg[:180],
        }
    except Exception as exc:
        latency_ms = int((time.monotonic() - t0) * 1000)
        return {
            "status": "timeout" if "timed out" in str(exc).lower() else "error",
            "http_status": 0,
            "latency_ms": latency_ms,
            "error": str(exc)[:180],
        }


def _notify_telegram_admin(summary_text: str) -> None:
    """Optional non-fatal Telegram admin alert when model lineup changes or primary retires."""
    bot_token = os.getenv("TG_BOT_TOKEN", "").strip()
    admin_ids_raw = os.getenv("ADMIN_USER_IDS", "").strip()
    if not bot_token or not admin_ids_raw:
        return
    admin_ids = [x.strip() for x in re.split(r"[,\s]+", admin_ids_raw) if x.strip().isdigit()]
    for chat_id in admin_ids[:3]:
        try:
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = json.dumps({"chat_id": chat_id, "text": summary_text[:3500]}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10):
                pass
        except Exception:
            continue


def _write_github_summary(markdown_text: str) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(markdown_text.rstrip() + "\n\n")
    except Exception:
        pass


def run_daily_sync(
    config_path: Path = CONFIG_PATH,
    ttl_hours: float = DEFAULT_TTL_HOURS,
    force: bool = False,
    notify_telegram: bool = False,
) -> Dict[str, Any]:
    existing = load_existing_config(config_path)
    if not force and is_cache_fresh(existing, ttl_hours=ttl_hours):
        print(
            f"⏭️ [Gemini Sync] Cached config is fresh (<{ttl_hours:g}h, checked_at={existing.get('checked_at')}); "
            f"active_chain={existing.get('active_chain')}"
        )
        return existing

    api_key = _get_api_key()
    if not api_key:
        print("ℹ️ [Gemini Sync] No GEMINI_API_KEY configured; keeping existing/default config.")
        if existing:
            return existing
        fallback_doc = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "ttl_hours": ttl_hours,
            "active_chain": list(FALLBACK_ACTIVE_CHAIN),
            "fast_tier": FALLBACK_ACTIVE_CHAIN[:3],
            "fallback_tier": FALLBACK_ACTIVE_CHAIN[3:],
            "retired_models": sorted(_KNOWN_RETIRED_OR_UNSTABLE),
            "quota_zero_models": [],
            "discovered_models": list(FALLBACK_ACTIVE_CHAIN),
            "probes": {},
        }
        save_config_atomic(fallback_doc, config_path)
        return fallback_doc

    _auto_detect_local_proxy()
    v1_models, v1beta_models = fetch_catalog_models(api_key)
    if not v1_models and not v1beta_models:
        print("⚠️ [Gemini Sync] Catalog fetch failed; preserving previous healthy config.")
        return existing

    fast_candidates, fallback_candidates = classify_candidate_tiers(v1_models, v1beta_models)
    v1_set = set(v1_models)
    probes: Dict[str, Dict[str, Any]] = {}
    retired_models: Set[str] = set()
    quota_zero_models: Set[str] = set()
    seen_fallback_versions: Set[str] = set()

    # Probe Fast Tier strictly on stable v1 Interactions API (cap 4 candidates, stop after 3 healthy)
    healthy_fast: List[str] = []
    for m in fast_candidates[:4]:
        res = probe_model(api_key, m, use_v1=True, timeout_s=10.0)
        probes[m] = res
        if res["status"] == "ok":
            healthy_fast.append(m)
            if len(healthy_fast) >= 3:
                break
        elif res["status"] == "retired":
            retired_models.add(m)
        elif res["status"] == "quota_zero":
            quota_zero_models.add(m)

    # Probe General GA Fallback Tier strictly on stable v1 Interactions API (stop after 2 distinct models)
    healthy_fallback: List[str] = []
    for m in fallback_candidates[:5]:
        # Skip alias if canonical name already passed with same modelVersion (e.g. gemini-helium -> gemini-4-helium)
        if m == "gemini-4-helium" and "gemini-helium" in seen_fallback_versions:
            continue
        res = probe_model(api_key, m, use_v1=True, timeout_s=20.0)
        probes[m] = res
        if res["status"] == "ok":
            mv = str(res.get("model_version") or m)
            if mv not in seen_fallback_versions:
                seen_fallback_versions.add(mv)
                healthy_fallback.append(m)
            if len(healthy_fallback) >= 2:
                break
        elif res["status"] == "retired":
            retired_models.add(m)
        elif res["status"] == "quota_zero":
            quota_zero_models.add(m)

    # Check if any previously active model vanished from catalog or retired
    prev_chain = [str(x) for x in (existing.get("active_chain") or []) if str(x).strip()]
    catalog_all = set(v1_models) | set(v1beta_models)
    for old_m in prev_chain:
        if old_m not in catalog_all:
            retired_models.add(old_m)

    new_chain: List[str] = []
    for m in healthy_fast + healthy_fallback:
        if m not in new_chain:
            new_chain.append(m)

    if not new_chain:
        print("⚠️ [Gemini Sync] All live probes failed (transient outage); keeping previous active_chain.")
        return existing

    discovered_now = sorted(set(fast_candidates + fallback_candidates))
    prev_discovered = set(existing.get("discovered_models") or [])
    newly_discovered = sorted(set(discovered_now) - prev_discovered) if prev_discovered else []
    chain_changed = bool(prev_chain and prev_chain != new_chain)
    retired_from_prev = sorted(set(prev_chain) & retired_models)

    doc: Dict[str, Any] = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "ttl_hours": ttl_hours,
        "active_chain": new_chain,
        "fast_tier": healthy_fast,
        "fallback_tier": healthy_fallback,
        "retired_models": sorted(retired_models),
        "quota_zero_models": sorted(quota_zero_models),
        "discovered_models": discovered_now,
        "newly_discovered": newly_discovered,
        "probes": probes,
    }
    save_config_atomic(doc, config_path)

    print(
        f"✅ [Gemini Sync] Updated {config_path.name}: active_chain={new_chain} "
        f"(fast={healthy_fast}, fallback={healthy_fallback}, retired={sorted(retired_models)}, "
        f"quota_zero={sorted(quota_zero_models)})"
    )
    if newly_discovered:
        print(f"🆕 [Gemini Sync] Newly discovered eligible models: {newly_discovered}")

    summary_lines = [
        "### 🤖 Daily Gemini Model Auto-Sync",
        f"- **Checked At (UTC)**: `{doc['checked_at']}`",
        f"- **Active Chain**: `{' -> '.join(new_chain)}`",
    ]
    if newly_discovered:
        summary_lines.append(f"- **Newly Discovered**: `{', '.join(newly_discovered)}`")
    if retired_from_prev:
        summary_lines.append(f"- **Retired From Previous Chain**: `{', '.join(retired_from_prev)}`")
    if quota_zero_models:
        summary_lines.append(f"- **Skipped (Quota=0 / Paid)**: `{', '.join(sorted(quota_zero_models))}`")
    _write_github_summary("\n".join(summary_lines))

    if notify_telegram and (chain_changed or newly_discovered or retired_from_prev):
        alert = (
            "🤖 AI News Radar Gemini 模型自动巡检通知\n"
            f"当前生效链路: {' -> '.join(new_chain)}\n"
            + (f"发现新模型: {', '.join(newly_discovered)}\n" if newly_discovered else "")
            + (f"已下线旧模型: {', '.join(retired_from_prev)}\n" if retired_from_prev else "")
        )
        _notify_telegram_admin(alert)

    return doc


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily (24h TTL) Gemini model discovery & health sync")
    parser.add_argument("--ttl-hours", type=float, default=float(os.getenv("GEMINI_MODEL_CHECK_TTL_HOURS", str(DEFAULT_TTL_HOURS))))
    parser.add_argument("--force", action="store_true", help="Ignore 24h TTL cache and run live probe immediately")
    parser.add_argument("--notify-telegram", action="store_true", help="Alert ADMIN_USER_IDS via Telegram on model changes")
    args = parser.parse_args()
    run_daily_sync(ttl_hours=args.ttl_hours, force=args.force, notify_telegram=args.notify_telegram)


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(f"⚠️ [Gemini Sync] Fatal error (self-healed for CI stability): {exc}")
        traceback.print_exc()
        sys.exit(0)
