#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/finance_local_feed.py
-----------------------------
Local OKX Auto-Trading Integration Client, A+B Hybrid Sync Engine & Loopback HTTP Server.

Layer A (Primary, near-zero CPU): Conditional ETag GET of the cloud signal feed
(`https://ainewsradar.xyz/fin-desk-9k4x7m/data/finance_signals_feed.json`).
Layer B (Automatic Failover): Zero-image, low-CPU local lite crawl isolated in
`data/finance/local_okx_signals.json` whenever the website is unreachable or stale.

Usage as Python SDK (from OKX Auto Trader):
    from scripts.finance_local_feed import (
        sync_finance_signals,
        load_finance_signals,
        get_market_sentiment_snapshot,
    )
    sync_finance_signals()
    signals = load_finance_signals(min_impact="medium", assets=["BTC", "ETH"], since_hours=12)
    pulse = get_market_sentiment_snapshot(since_hours=12, asset="BTC")

Usage as CLI / Local HTTP Server:
    python scripts/finance_local_feed.py --sync
    python scripts/finance_local_feed.py --sync --force-local
    python scripts/finance_local_feed.py --watch --interval-minutes 10
    python scripts/finance_local_feed.py --check
    python scripts/finance_local_feed.py --serve --port 8788
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import sys
import time
import traceback
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

try:
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from crawlers.editorial_dom import get_proxies
from crawlers.content_filters import is_low_value_roundup_or_promo
from scripts.finance_news_pipeline import (
    ASSET_SENTIMENT_CONVENTION,
    FAST_DIRECT_RSS_SOURCES,
    MIN_TRADABLE_QUALITY_SCORE,
    SCHEMA_VERSION,
    SECONDARY_WIRE_SOURCES,
    atomic_write_json,
    compute_market_pulse,
    get_finance_api_key,
    is_tradable_signal_export,
    load_env_file,
    merge_deduplicated_signals,
    run_local_lite_finance_crawl,
)
from scripts.news_quality_scorer import (
    FINANCIAL_OVERRIDE_RE,
    HARD_OFF_TOPIC_NO_OVERRIDE_RE,
    OFF_TOPIC_NON_FINANCE_RE,
)

try:
    from curl_cffi import requests as cffi_requests
    HAS_CURL_CFFI = True
except ImportError:
    cffi_requests = None
    HAS_CURL_CFFI = False

REMOTE_SIGNALS_URL = "https://ainewsradar.xyz/fin-desk-9k4x7m/data/finance_signals_feed.json"
FINANCE_SIGNALS_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "finance_signals_feed.json")
FINANCE_FULL_NEWS_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "latest_finance_news.json")
LOCAL_OKX_SIGNALS_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "local_okx_signals.json")
LOCAL_OKX_STATE_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "local_okx_state.json")
LOCAL_OKX_LOG_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "local_okx_sync.log")
PUBLIC_DIR = os.path.join(WORKSPACE_DIR, "public")

_IMPACT_RANK: Dict[str, int] = {"low": 1, "medium": 2, "high": 3}


def _read_json(path: str) -> Dict[str, Any]:
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _parse_iso(ts: Any) -> Optional[datetime]:
    if not ts:
        return None
    try:
        s = str(ts).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _resolve_active_signals_path(explicit_path: Optional[str] = None) -> str:
    """Select explicitly provided path or whichever of local_okx_signals / finance_signals_feed is fresher."""
    if explicit_path:
        return explicit_path
    has_local = os.path.exists(LOCAL_OKX_SIGNALS_PATH)
    has_main = os.path.exists(FINANCE_SIGNALS_PATH)
    if has_local and not has_main:
        return LOCAL_OKX_SIGNALS_PATH
    if has_main and not has_local:
        return FINANCE_SIGNALS_PATH
    if has_local and has_main:
        dt_local = _parse_iso(_read_json(LOCAL_OKX_SIGNALS_PATH).get("updated_at"))
        dt_main = _parse_iso(_read_json(FINANCE_SIGNALS_PATH).get("updated_at"))
        if dt_local and dt_main:
            return LOCAL_OKX_SIGNALS_PATH if dt_local >= dt_main else FINANCE_SIGNALS_PATH
        return LOCAL_OKX_SIGNALS_PATH if dt_local else FINANCE_SIGNALS_PATH
    return LOCAL_OKX_SIGNALS_PATH


def _is_clean_okx_signal(sig: Dict[str, Any]) -> bool:
    """Strict noise guard ensuring advertorials, off-topic lifestyle/PR, and promo stubs never enter OKX reads."""
    if not isinstance(sig, dict) or not sig.get("id"):
        return False
    title = str(sig.get("title_en") or sig.get("title_zh") or "").strip()
    summary = str(sig.get("summary_en") or sig.get("summary_zh") or "").strip()
    url = str(sig.get("url") or "").strip()
    if not title:
        return False
    if is_low_value_roundup_or_promo(title=title, url=url, summary=summary):
        return False
    head_blob = f"{title} {summary}"
    if HARD_OFF_TOPIC_NO_OVERRIDE_RE.search(head_blob):
        return False
    if OFF_TOPIC_NON_FINANCE_RE.search(head_blob) and not FINANCIAL_OVERRIDE_RE.search(title):
        return False
    return True


def _signals_digest(signals: List[Dict[str, Any]]) -> str:
    raw = json.dumps(signals, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _fetch_remote_signals(url: str, etag: str = "") -> Tuple[int, Optional[Dict[str, Any]], str, str]:
    """Conditional GET remote signals JSON. Returns (status_code, payload_or_none, new_etag, err_msg)."""
    proxies = get_proxies()
    headers: Dict[str, str] = {"Accept": "application/json"}
    if etag:
        headers["If-None-Match"] = etag

    if HAS_CURL_CFFI and cffi_requests is not None:
        try:
            resp = cffi_requests.get(
                url,
                headers=headers,
                proxies=proxies,
                impersonate="chrome124",
                timeout=10,
                allow_redirects=True,
            )
            new_etag = str(resp.headers.get("ETag") or resp.headers.get("etag") or etag or "")
            if resp.status_code == 304:
                return 304, None, new_etag, ""
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict) and isinstance(data.get("signals"), list):
                    return 200, data, new_etag, ""
                return 502, None, etag, "invalid_json_schema"
            return resp.status_code, None, etag, f"http_{resp.status_code}"
        except Exception as exc:
            last_err = str(exc)
    else:
        last_err = ""

    try:
        resp2 = requests.get(url, headers=headers, proxies=proxies, timeout=10, allow_redirects=True)
        new_etag = str(resp2.headers.get("ETag") or resp2.headers.get("etag") or etag or "")
        if resp2.status_code == 304:
            return 304, None, new_etag, ""
        if resp2.status_code == 200:
            data = resp2.json()
            if isinstance(data, dict) and isinstance(data.get("signals"), list):
                return 200, data, new_etag, ""
            return 502, None, etag, "invalid_json_schema"
        return resp2.status_code, None, etag, f"http_{resp2.status_code}"
    except Exception as exc:
        return 0, None, etag, last_err or str(exc)


def _is_v2_compliant_signal(sig: Dict[str, Any]) -> bool:
    """Return True when a signal carries all required Schema 1.1 v2 fields."""
    if not isinstance(sig, dict):
        return False
    req_keys = ("primary_country", "is_forecast_or_scenario", "is_non_market_story")
    if any(k not in sig for k in req_keys):
        return False
    tier = str(sig.get("evidence_tier") or "").upper()
    if tier != "NOISE" and sig.get("asset_sentiment_engine") != "v2":
        return False
    return True


def _is_v2_compliant_feed(doc: Dict[str, Any]) -> bool:
    """Return True when a feed envelope and every non-NOISE signal conform to Schema 1.1 v2 contract."""
    if not isinstance(doc, dict):
        return False
    if str(doc.get("schema_version") or "") != SCHEMA_VERSION:
        return False
    conv = doc.get("asset_sentiment_convention")
    if not isinstance(conv, dict) or "bond_price_direction" not in str(conv.get("US10Y") or ""):
        return False
    sigs = doc.get("signals")
    if not isinstance(sigs, list):
        return False
    return all(_is_v2_compliant_signal(s) for s in sigs)


def sync_finance_signals(
    max_cloud_age_hours: float = 2.5,
    force_local: bool = False,
    fast_local: bool = False,
    google_news_interval_minutes: float = 10.0,
    require_gemini_for_local: bool = True,
    max_per_source: int = 3,
    total_limit: int = 18,
    skip_gemini: bool = False,
    remote_url: str = REMOTE_SIGNALS_URL,
) -> Dict[str, Any]:
    """
    A+B Hybrid Sync for OKX Auto Trader:
    - Layer A: Conditional ETag pull from cloud `finance_signals_feed.json` (low CPU/bandwidth).
    - Layer B Fast-Wire (`fast_local=True`): Actively polls direct official RSS every cycle
      (and Google News secondary wires every `google_news_interval_minutes`) ONLY when local
      `FINANCE_API_KEY` is configured (or `require_gemini_for_local=False`), so signals never
      bypass Gemini unless Gemini is unavailable or fails.
    - Layer B Failover: Automatic zero-image local lite crawl if cloud is unreachable or stale.
    Always merges & deduplicates across both layers, preferring Gemini-enriched records.
    """
    load_env_file()
    state = _read_json(LOCAL_OKX_STATE_PATH)
    now_utc = datetime.now(timezone.utc)
    failover_reason = ""
    cloud_res: Optional[Dict[str, Any]] = None
    cloud_is_fresh = False

    if not force_local:
        local_existing_pre = _read_json(LOCAL_OKX_SIGNALS_PATH)
        shared_existing_pre = _read_json(FINANCE_SIGNALS_PATH)
        local_upd_pre = _parse_iso(local_existing_pre.get("updated_at"))
        shared_upd_pre = _parse_iso(shared_existing_pre.get("updated_at"))
        def _has_tradable_drift(doc: Dict[str, Any]) -> bool:
            if not doc.get("tradable_only"):
                return False
            sigs_c = doc.get("signals") or []
            if doc.get("push_window_hours") is None:
                return True
            win_h = float(doc.get("push_window_hours") or 24.0)
            win_cut = now_utc - timedelta(hours=win_h)
            for sc_it in sigs_c:
                if not is_tradable_signal_export(sc_it):
                    return True
                dt_sc = _parse_iso(sc_it.get("published_at"))
                if dt_sc is not None and dt_sc < win_cut:
                    return True
            return False

        schema_outdated = (
            (not os.path.exists(LOCAL_OKX_SIGNALS_PATH))
            or (not os.path.exists(FINANCE_SIGNALS_PATH))
            or (not _is_v2_compliant_feed(local_existing_pre))
            or (not _is_v2_compliant_feed(shared_existing_pre))
            or _has_tradable_drift(local_existing_pre)
            or _has_tradable_drift(shared_existing_pre)
            or (local_existing_pre.get("asset_sentiment_convention") != shared_existing_pre.get("asset_sentiment_convention"))
            or (local_upd_pre is not None and (shared_upd_pre is None or shared_upd_pre < local_upd_pre))
            or (shared_upd_pre is not None and (local_upd_pre is None or local_upd_pre < shared_upd_pre))
        )
        etag = "" if schema_outdated else str(state.get("etag") or "")
        code, remote_payload, new_etag, err_msg = _fetch_remote_signals(remote_url, etag=etag)

        if code == 304 and os.path.exists(LOCAL_OKX_SIGNALS_PATH) and not schema_outdated:
            local_doc = _read_json(LOCAL_OKX_SIGNALS_PATH)
            upd_dt = _parse_iso(local_doc.get("updated_at"))
            if upd_dt and (now_utc - upd_dt).total_seconds() <= (max_cloud_age_hours * 3600.0):
                state["last_sync_at"] = now_utc.isoformat()
                state["last_mode"] = "cloud_304"
                atomic_write_json(LOCAL_OKX_STATE_PATH, state)
                cloud_is_fresh = True
                cloud_res = {
                    "mode": "cloud_304",
                    "updated_at": local_doc.get("updated_at"),
                    "total_count": len(local_doc.get("signals") or []),
                    "new_count": 0,
                    "wrote_disk": False,
                }
            else:
                failover_reason = "cloud_304_cache_stale"

        elif code == 200 and remote_payload is not None:
            cloud_upd = _parse_iso(remote_payload.get("updated_at"))
            cloud_is_fresh = bool(
                cloud_upd and (now_utc - cloud_upd).total_seconds() <= (max_cloud_age_hours * 3600.0)
            )
            if cloud_is_fresh:
                remote_is_v2 = _is_v2_compliant_feed(remote_payload)
                remote_conv = remote_payload.get("asset_sentiment_convention")
                remote_schema = str(remote_payload.get("schema_version") or SCHEMA_VERSION)
                existing_local = _read_json(LOCAL_OKX_SIGNALS_PATH)
                existing_signals = [
                    s for s in (existing_local.get("signals") or [])
                    if _is_clean_okx_signal(s) and ((not remote_is_v2) or _is_v2_compliant_signal(s))
                ]
                cloud_signals = [
                    s for s in (remote_payload.get("signals") or [])
                    if _is_clean_okx_signal(s)
                ]
                push_window_h = int(remote_payload.get("push_window_hours") or 24)
                win_cutoff = (cloud_upd or now_utc) - timedelta(hours=float(push_window_h))
                merged = merge_deduplicated_signals(cloud_signals, existing_signals, max_items=150)
                pre_prune_cnt = len(merged)
                # Strictly enforce push_window_hours so >24h zombies never linger inside local_okx_signals.json
                merged = [
                    s for s in merged
                    if (_parse_iso(s.get("published_at")) is not None and _parse_iso(s.get("published_at")) >= win_cutoff)  # type: ignore[operator]
                ]
                if remote_payload.get("tradable_only"):
                    merged = [s for s in merged if is_tradable_signal_export(s)]
                local_pruned_cnt = max(0, pre_prune_cnt - len(merged))

                prev_digest = _signals_digest(existing_local.get("signals") or []) if existing_local.get("signals") else ""
                new_digest = _signals_digest(merged)
                prev_conv = existing_local.get("asset_sentiment_convention")
                local_upd_cur = _parse_iso(existing_local.get("updated_at"))
                cloud_newer = bool(cloud_upd is not None and (local_upd_cur is None or cloud_upd > local_upd_cur))
                schema_changed = (
                    str(existing_local.get("schema_version") or "") != remote_schema
                    or prev_conv != remote_conv
                )
                wrote_disk = (
                    (new_digest != prev_digest)
                    or schema_changed
                    or cloud_newer
                    or (not os.path.exists(LOCAL_OKX_SIGNALS_PATH))
                )
                cloud_updated_at = str(remote_payload.get("updated_at") or now_utc.isoformat())

                # Keep shared export `data/finance/finance_signals_feed.json` strictly aligned with cloud Feed envelope & payload
                shared_existing = _read_json(FINANCE_SIGNALS_PATH)
                shared_upd = _parse_iso(shared_existing.get("updated_at"))
                should_mirror_shared = (
                    (not os.path.exists(FINANCE_SIGNALS_PATH))
                    or (cloud_upd is not None and (shared_upd is None or cloud_upd >= shared_upd))
                    or (shared_existing.get("asset_sentiment_convention") != remote_conv)
                    or (remote_is_v2 and not _is_v2_compliant_feed(shared_existing))
                )
                if should_mirror_shared:
                    atomic_write_json(FINANCE_SIGNALS_PATH, remote_payload)

                if wrote_disk:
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
                        for s in merged
                    ]
                    out_doc = {
                        "schema_version": remote_schema,
                        "asset_sentiment_convention": remote_conv,
                        "tradable_only": bool(remote_payload.get("tradable_only", False)),
                        "push_window_hours": push_window_h,
                        "filtered_out_count": int(remote_payload.get("filtered_out_count") or 0) + local_pruned_cnt,
                        "producer_mode": "cloud_primary",
                        "sync_role": "cloud_mirror_signals_only",
                        "updated_at": cloud_updated_at,
                        "sync_source": "cloud_200",
                        "total_count": len(merged),
                        "market_pulse": compute_market_pulse(pseudo_items),
                        "signals": merged,
                    }
                    atomic_write_json(LOCAL_OKX_SIGNALS_PATH, out_doc)

                state["etag"] = new_etag
                state["last_sync_at"] = now_utc.isoformat()
                state["last_mode"] = "cloud_200"
                state["producer_mode"] = "cloud_primary"
                state["sync_role"] = "cloud_mirror_signals_only"
                state["last_error"] = ""
                atomic_write_json(LOCAL_OKX_STATE_PATH, state)
                cloud_res = {
                    "mode": "cloud_200",
                    "updated_at": remote_payload.get("updated_at"),
                    "total_count": len(merged),
                    "new_count": max(0, len(merged) - len(existing_signals)),
                    "wrote_disk": wrote_disk,
                }
            else:
                failover_reason = f"cloud_stale_{remote_payload.get('updated_at', 'unknown')}"
        else:
            failover_reason = err_msg or f"cloud_http_{code}"
    else:
        failover_reason = "forced_local"

    # Active Fast-Wire mode: poll direct official RSS every cycle (and Google News on throttled interval)
    if cloud_is_fresh and cloud_res is not None:
        if not fast_local:
            return cloud_res
        has_local_key = get_finance_api_key() is not None
        if require_gemini_for_local and not skip_gemini and not has_local_key:
            cloud_res["local_fast_skipped"] = "missing_local_finance_api_key"
            return cloud_res

        poll_sources = set(FAST_DIRECT_RSS_SOURCES)
        last_sec_dt = _parse_iso(state.get("last_secondary_poll_at"))
        due_secondary = (
            last_sec_dt is None
            or (now_utc - last_sec_dt).total_seconds() >= (max(1.0, float(google_news_interval_minutes)) * 60.0)
        )
        if due_secondary:
            poll_sources |= set(SECONDARY_WIRE_SOURCES)
            state["last_secondary_poll_at"] = now_utc.isoformat()

        lite_payload = run_local_lite_finance_crawl(
            max_per_source=max_per_source,
            total_limit=total_limit,
            skip_gemini=skip_gemini,
            allowed_sources=poll_sources,
            signals_only=True,
        )
        state["last_sync_at"] = now_utc.isoformat()
        state["last_mode"] = "hybrid_fast"
        state["last_error"] = ""
        atomic_write_json(LOCAL_OKX_STATE_PATH, state)
        return {
            "mode": "hybrid_fast",
            "cloud_mode": cloud_res["mode"],
            "polled_secondary": due_secondary,
            "sources_polled": sorted(poll_sources),
            "updated_at": lite_payload.get("updated_at"),
            "total_count": len(lite_payload.get("signals") or []),
            "gemini_active": has_local_key and not skip_gemini,
        }

    # Layer B: Automatic zero-image local lite failover crawl
    print(f"[HybridSync] Switching to Layer B Local Lite ({failover_reason})...", flush=True)
    lite_payload = run_local_lite_finance_crawl(
        max_per_source=max_per_source,
        total_limit=total_limit,
        skip_gemini=skip_gemini,
        allowed_sources=FAST_DIRECT_RSS_SOURCES | {"Reuters"},
        signals_only=True,
    )
    state["last_sync_at"] = now_utc.isoformat()
    state["last_mode"] = "local_lite_failover"
    state["last_error"] = failover_reason
    atomic_write_json(LOCAL_OKX_STATE_PATH, state)
    return {
        "mode": "local_lite_failover",
        "failover_reason": failover_reason,
        "updated_at": lite_payload.get("updated_at"),
        "total_count": len(lite_payload.get("signals") or []),
    }


def load_finance_signals(
    min_impact: str = "low",
    min_crypto_relevance: float = 0.0,
    min_quality_score: float = 0.0,
    exclude_watch_stubs: bool = False,
    tradable_only: bool = False,
    require_gemini: bool = False,
    assets: Optional[Iterable[str]] = None,
    sectors: Optional[Iterable[str]] = None,
    since_hours: float = 24.0,
    limit: int = 50,
    signals_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Load and filter structured trading signals for local OKX automated strategies."""
    target_path = _resolve_active_signals_path(signals_path)
    payload = _read_json(target_path)
    raw_signals = payload.get("signals") or []
    if not isinstance(raw_signals, list):
        return []

    min_rank = _IMPACT_RANK.get(str(min_impact or "low").lower(), 1)
    min_q = float(min_quality_score or 0.0)
    asset_filter = {str(a).upper().strip() for a in (assets or []) if str(a).strip()}
    sector_filter = {str(s).lower().strip() for s in (sectors or []) if str(s).strip()}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=float(since_hours)) if since_hours > 0 else None

    out: List[Dict[str, Any]] = []
    for sig in raw_signals:
        if not _is_clean_okx_signal(sig):
            continue
        if require_gemini and not (bool(sig.get("ai_enriched")) or str(sig.get("signal_source") or "") == "gemini"):
            continue
        if exclude_watch_stubs and (
            bool(sig.get("is_watch_stub"))
            or str(sig.get("title_en") or "").startswith("Watch ")
        ):
            continue
        if tradable_only and not is_tradable_signal_export(sig):
            continue
        if min_q > 0.0 and float(sig.get("quality_score") or 0.0) < min_q:
            continue
        imp = str(sig.get("impact_level") or "low").lower()
        if _IMPACT_RANK.get(imp, 1) < min_rank:
            continue
        crel = float(sig.get("crypto_relevance") or 0.0)
        if crel < float(min_crypto_relevance):
            continue
        if sector_filter and str(sig.get("sector") or "").lower() not in sector_filter:
            continue
        if asset_filter:
            sig_assets = {str(a).upper().strip() for a in (sig.get("related_assets") or [])}
            if not (sig_assets & asset_filter):
                continue
        if cutoff is not None:
            pub_dt = _parse_iso(sig.get("published_at"))
            if pub_dt is not None and pub_dt < cutoff:
                continue
        out.append(sig)

    out.sort(key=lambda x: str(x.get("published_at") or ""), reverse=True)
    return out[:max(1, int(limit))] if limit and limit > 0 else out


def get_market_sentiment_snapshot(
    since_hours: float = 12.0,
    asset: Optional[str] = None,
    stale_after_hours: float = 4.0,
    signals_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute real-time aggregated sentiment snapshot & high-impact alerts for OKX."""
    target_path = _resolve_active_signals_path(signals_path)
    payload = _read_json(target_path)
    updated_at = str(payload.get("updated_at") or "")
    upd_dt = _parse_iso(updated_at)
    is_stale = True
    if upd_dt is not None:
        is_stale = (datetime.now(timezone.utc) - upd_dt).total_seconds() > (stale_after_hours * 3600.0)

    assets = [asset] if asset else None
    matched = load_finance_signals(
        min_impact="low",
        assets=assets,
        since_hours=since_hours,
        limit=200,
        signals_path=target_path,
    )

    scores: List[float] = []
    bull_cnt = bear_cnt = neut_cnt = 0
    high_alerts: List[Dict[str, Any]] = []
    for s in matched:
        sc = float(s.get("sentiment_score") or 0.0)
        scores.append(sc)
        sent = str(s.get("sentiment") or "neutral").lower()
        if sent == "bullish":
            bull_cnt += 1
        elif sent == "bearish":
            bear_cnt += 1
        else:
            neut_cnt += 1
        if str(s.get("impact_level") or "").lower() == "high":
            high_alerts.append({
                "id": s.get("id"),
                "published_at": s.get("published_at"),
                "source": s.get("source"),
                "title_en": s.get("title_en"),
                "title_zh": s.get("title_zh"),
                "sentiment": sent,
                "sentiment_score": sc,
                "related_assets": s.get("related_assets") or [],
                "macro_events": s.get("macro_events") or [],
            })

    return {
        "updated_at": updated_at,
        "sync_source": str(payload.get("sync_source") or "cloud_or_pipeline"),
        "signals_file": os.path.basename(target_path),
        "is_stale": is_stale,
        "window_hours": float(since_hours),
        "asset_filter": str(asset).upper() if asset else None,
        "matched_count": len(matched),
        "bullish_count": bull_cnt,
        "bearish_count": bear_cnt,
        "neutral_count": neut_cnt,
        "sentiment_avg": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "high_impact_alerts": high_alerts[:15],
    }


def _make_handler(signals_path: Optional[str], full_news_path: str, public_dir: str) -> Any:
    class LocalFinanceHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any) -> None:
            body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _serve_static(self, rel_path: str) -> None:
            safe_rel = os.path.normpath(rel_path.lstrip("/")).replace("\\", "/")
            if safe_rel.startswith(".."):
                self.send_error(403)
                return
            target = os.path.join(public_dir, safe_rel.replace("/", os.sep))
            if os.path.isdir(target):
                target = os.path.join(target, "index.html")
            if not os.path.isfile(target):
                self.send_error(404)
                return
            ctype, _ = mimetypes.guess_type(target)
            with open(target, "rb") as f:
                raw = f.read()
            self.send_response(200)
            self.send_header(
                "Content-Type",
                f"{ctype or 'application/octet-stream'}; charset=utf-8"
                if (ctype or "").startswith("text/")
                or (ctype or "").endswith("javascript")
                or (ctype or "").endswith("json")
                else (ctype or "application/octet-stream"),
            )
            self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/health":
                snap = get_market_sentiment_snapshot(signals_path=signals_path)
                self._send_json(200, {
                    "status": "ok",
                    "updated_at": snap["updated_at"],
                    "sync_source": snap["sync_source"],
                    "is_stale": snap["is_stale"],
                    "signals_count": snap["matched_count"],
                })
                return

            if path == "/api/v1/signals":
                asset_q = [a for a in qs.get("asset", []) if a]
                sector_q = [s for s in qs.get("sector", []) if s]
                min_impact = (qs.get("min_impact") or ["low"])[0]
                min_crypto = float((qs.get("min_crypto") or ["0.0"])[0])
                min_quality = float((qs.get("min_quality") or ["0.0"])[0])
                exclude_watch = str((qs.get("exclude_watch") or ["0"])[0]).lower() in ("1", "true", "yes")
                tradable_only = str((qs.get("tradable_only") or ["0"])[0]).lower() in ("1", "true", "yes")
                require_gemini = str((qs.get("require_gemini") or ["0"])[0]).lower() in ("1", "true", "yes")
                hours = float((qs.get("hours") or ["24"])[0])
                limit = int((qs.get("limit") or ["50"])[0])
                items = load_finance_signals(
                    min_impact=min_impact,
                    min_crypto_relevance=min_crypto,
                    min_quality_score=min_quality,
                    exclude_watch_stubs=exclude_watch,
                    tradable_only=tradable_only,
                    require_gemini=require_gemini,
                    assets=asset_q or None,
                    sectors=sector_q or None,
                    since_hours=hours,
                    limit=limit,
                    signals_path=signals_path,
                )
                self._send_json(200, {"count": len(items), "signals": items})
                return

            if path == "/api/v1/pulse":
                hours = float((qs.get("hours") or ["12"])[0])
                asset_val = (qs.get("asset") or [None])[0]
                self._send_json(200, get_market_sentiment_snapshot(since_hours=hours, asset=asset_val, signals_path=signals_path))
                return

            if path == "/api/v1/news":
                self._send_json(200, _read_json(full_news_path))
                return

            self._serve_static(path)

    return LocalFinanceHandler


def _configure_silent_io(log_file: Optional[str] = None, max_bytes: int = 1024 * 1024) -> bool:
    """Redirect stdout/stderr to a bounded rolling UTF-8 log when running under pythonw.exe or --log-file."""
    is_headless = (sys.stdout is None) or (sys.stderr is None)
    target = log_file or (LOCAL_OKX_LOG_PATH if is_headless else "")
    if not target:
        return False
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    if os.path.exists(target) and os.path.getsize(target) > max_bytes:
        try:
            with open(target, "rb") as rf:
                rf.seek(-min(os.path.getsize(target), max_bytes // 5), os.SEEK_END)
                tail = rf.read()
            tmp_log = f"{target}.tmp"
            with open(tmp_log, "wb") as wf:
                wf.write(tail)
            os.replace(tmp_log, target)
        except Exception:
            pass
    fh = open(target, "a", encoding="utf-8", buffering=1)
    if sys.stdout is None or log_file:
        sys.stdout = fh
    if sys.stderr is None or log_file:
        sys.stderr = fh
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Local OKX finance signal feed SDK, A+B hybrid sync & loopback HTTP server.")
    parser.add_argument("--sync", action="store_true", help="Run one-shot A+B hybrid sync (Cloud ETag -> Local Lite failover)")
    parser.add_argument("--fast-sync", action="store_true", help="Run one-shot active Fast-Wire sync (direct RSS + throttled secondary + cloud merge)")
    parser.add_argument("--cloud-only", action="store_true", help="In --watch mode, disable active local RSS polling and only ETag-pull cloud")
    parser.add_argument("--google-news-interval-minutes", type=float, default=10.0, help="Throttle interval for Google News wires (default: 10m)")
    parser.add_argument("--force-local", action="store_true", help="Force Layer B zero-image local lite crawl")
    parser.add_argument("--max-cloud-age-hours", type=float, default=2.5, help="Max cloud feed age before local failover (default: 2.5h)")
    parser.add_argument("--watch", action="store_true", help="Run A+B hybrid Fast-Wire sync continuously on an interval")
    parser.add_argument("--interval-minutes", type=float, default=3.0, help="Hybrid sync watch interval in minutes (default: 3)")
    parser.add_argument("--log-file", type=str, default="", help="Optional rolling UTF-8 log path for silent background execution")
    parser.add_argument("--check", action="store_true", help="Print current market pulse & sample OKX signals")
    parser.add_argument("--serve", action="store_true", help="Start loopback HTTP server on 127.0.0.1")
    parser.add_argument("--port", type=int, default=8788, help="Loopback server port (default: 8788)")
    args = parser.parse_args()

    is_silent_log = _configure_silent_io(args.log_file or None)

    if args.watch:
        interval_sec = max(60.0, float(args.interval_minutes) * 60.0)
        while True:
            try:
                res = sync_finance_signals(
                    max_cloud_age_hours=args.max_cloud_age_hours,
                    force_local=args.force_local,
                    fast_local=not args.cloud_only,
                    google_news_interval_minutes=args.google_news_interval_minutes,
                )
                print(f"[{datetime.now(timezone.utc).isoformat()}] {json.dumps(res, ensure_ascii=False)}", flush=True)
            except BaseException as exc:
                print(f"[{datetime.now(timezone.utc).isoformat()}] [HybridSync WATCH ERROR] {exc}", flush=True)
                traceback.print_exc()
            time.sleep(interval_sec)
    elif args.sync or args.fast_sync or args.force_local:
        res = sync_finance_signals(
            max_cloud_age_hours=args.max_cloud_age_hours,
            force_local=args.force_local,
            fast_local=args.fast_sync,
            google_news_interval_minutes=args.google_news_interval_minutes,
        )
        if is_silent_log:
            print(f"[{datetime.now(timezone.utc).isoformat()}] {json.dumps(res, ensure_ascii=False)}", flush=True)
        else:
            print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.serve:
        handler = _make_handler(None, FINANCE_FULL_NEWS_PATH, PUBLIC_DIR)
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
        print(f"[FinanceLocalFeed] Listening on http://127.0.0.1:{args.port}")
        print(f"  - OKX Signals API: http://127.0.0.1:{args.port}/api/v1/signals")
        print(f"  - Market Pulse:    http://127.0.0.1:{args.port}/api/v1/pulse")
        print(f"  - Local Web Desk:  http://127.0.0.1:{args.port}/fin-desk-9k4x7m/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.shutdown()
    else:
        snap = get_market_sentiment_snapshot(since_hours=72.0)
        signals = load_finance_signals(since_hours=72.0, limit=5)
        print(json.dumps({"snapshot": snap, "sample_signals": signals}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        _configure_silent_io(None)
        print(f"[{datetime.now(timezone.utc).isoformat()}] [FinanceLocalFeed FATAL SELF-HEAL] {exc}", flush=True)
        traceback.print_exc()
        sys.exit(0)
