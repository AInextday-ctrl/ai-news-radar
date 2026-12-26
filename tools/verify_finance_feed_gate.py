#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/verify_finance_feed_gate.py
Live + local publishing gate verifying Schema 1.1 v2 contract parity across:
1. Remote cloud feed: https://ainewsradar.xyz/fin-desk-9k4x7m/data/finance_signals_feed.json
2. Shared repo export: data/finance/finance_signals_feed.json
3. Local OKX cache: data/finance/local_okx_signals.json
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REMOTE_URL = "https://ainewsradar.xyz/fin-desk-9k4x7m/data/finance_signals_feed.json"
SHARED_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "finance_signals_feed.json")
LOCAL_PATH = os.path.join(WORKSPACE_DIR, "data", "finance", "local_okx_signals.json")
TARGET_IDS = (
    "9221fe2028936b5b",
    "c302e9e5ac530a05",
    "57b31fca823a058c",
    "02a6c53bc7ae315e",
    "c3cb946f67954e36",
    "a1b4b921619618c0",
)


def _parse_iso(ts: Any) -> datetime:
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))


def _fetch_remote() -> Dict[str, Any]:
    from curl_cffi import requests as cffi_requests

    resp = cffi_requests.get(REMOTE_URL, impersonate="chrome124", timeout=15)
    resp.raise_for_status()
    return resp.json()


def _audit_feed(label: str, doc: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if str(doc.get("schema_version") or "") != "1.1":
        errors.append(f"{label}: schema_version={doc.get('schema_version')!r} != '1.1'")
    conv = doc.get("asset_sentiment_convention")
    if not isinstance(conv, dict):
        errors.append(f"{label}: asset_sentiment_convention is {type(conv).__name__}, expected dict")
    elif "bond_price_direction" not in str(conv.get("US10Y") or ""):
        errors.append(f"{label}: asset_sentiment_convention['US10Y'] missing 'bond_price_direction'")

    sigs = doc.get("signals") or []
    non_noise = [s for s in sigs if str(s.get("evidence_tier") or "").upper() != "NOISE"]
    v2_non_noise = [s for s in non_noise if s.get("asset_sentiment_engine") == "v2"]
    cov = (len(v2_non_noise) / len(non_noise) * 100.0) if non_noise else 100.0
    if len(v2_non_noise) != len(non_noise):
        errors.append(f"{label}: non-NOISE v2 coverage={len(v2_non_noise)}/{len(non_noise)} ({cov:.1f}%) != 100%")

    missing_fields = sum(
        1 for s in sigs
        if any(k not in s for k in ("primary_country", "is_forecast_or_scenario", "is_non_market_story"))
    )
    if missing_fields:
        errors.append(f"{label}: {missing_fields} signals missing primary_country/is_forecast_or_scenario/is_non_market_story")

    me_viol = [
        str(s.get("id") or "")[:12]
        for s in sigs
        if (s.get("is_watch_stub") or s.get("is_price_stub") or s.get("url_slug_conflict") or s.get("summary_mismatch_blocked"))
        and (s.get("is_market_actionable") or s.get("is_major_breaking"))
    ]
    if me_viol:
        errors.append(f"{label}: mutual exclusivity violations={me_viol}")

    zero_viol = [
        (str(s.get("id") or "")[:12], s.get("sentiment_score"), s.get("asset_sentiment"))
        for s in sigs
        if (
            str(s.get("evidence_tier") or "").upper() == "NOISE"
            or s.get("summary_mismatch_blocked")
            or any("yield_number_mismatch" in str(f) for f in (s.get("integrity_flags") or []))
            or not s.get("is_market_actionable", True)
        )
        and (
            abs(float(s.get("sentiment_score") or 0.0)) > 0.0
            or any(abs(float(v or 0.0)) > 0.0 for v in (s.get("asset_sentiment") or {}).values())
        )
    ]
    if zero_viol:
        errors.append(f"{label}: NOISE/non-actionable non-zero sentiment violations={zero_viol}")

    missing_v11_ext = sum(
        1 for s in sigs
        if any(k not in s for k in ("primary_event_summary", "macro_backdrop_note", "bill_status"))
    )
    if missing_v11_ext:
        errors.append(f"{label}: {missing_v11_ext} signals missing primary_event_summary/macro_backdrop_note/bill_status")

    nz_counts = Counter(
        json.dumps(s.get("asset_sentiment") or {}, sort_keys=True)
        for s in sigs
        if any(abs(float(v or 0.0)) > 0 for v in (s.get("asset_sentiment") or {}).values())
    )
    dups = [(k, c) for k, c in nz_counts.items() if c > 1]
    if dups:
        errors.append(f"{label}: duplicate non-zero asset_sentiment dicts={dups}")

    if doc.get("tradable_only"):
        non_trad_leaks = [
            str(s.get("id") or "")[:12]
            for s in sigs
            if str(s.get("sector") or "").lower() == "deals"
            or str(s.get("evidence_tier") or "").upper() == "NOISE"
            or s.get("is_opinion_or_video")
            or s.get("is_retrospective_or_roundup")
            or s.get("is_non_market_story")
        ]
        if non_trad_leaks:
            errors.append(f"{label}: tradable_only feed leaked non-tradable signals={non_trad_leaks}")

    print(
        f"[{label}] updated_at={doc.get('updated_at')} schema={doc.get('schema_version')} "
        f"conv_type={type(conv).__name__} tradable_only={doc.get('tradable_only')} n={len(sigs)} "
        f"non_noise_v2={len(v2_non_noise)}/{len(non_noise)} ({cov:.1f}%) "
        f"missing_meta={missing_fields} me_viol={len(me_viol)} dup_as={len(dups)}"
    )
    return errors


def main() -> int:
    remote = _fetch_remote()
    with open(SHARED_PATH, "r", encoding="utf-8") as f:
        shared = json.load(f)
    with open(LOCAL_PATH, "r", encoding="utf-8") as f:
        local = json.load(f)

    errors: List[str] = []
    errors.extend(_audit_feed("REMOTE", remote))
    errors.extend(_audit_feed("SHARED", shared))
    errors.extend(_audit_feed("LOCAL ", local))

    # Sync freshness parity across all three files
    r_dt = _parse_iso(remote["updated_at"])
    s_dt = _parse_iso(shared["updated_at"])
    l_dt = _parse_iso(local["updated_at"])
    if abs((r_dt - s_dt).total_seconds()) > 300:
        errors.append(f"SHARED lag vs REMOTE exceeds 5m: {(r_dt - s_dt).total_seconds()/60:.2f}m")
    if abs((r_dt - l_dt).total_seconds()) > 300:
        errors.append(f"LOCAL lag vs REMOTE exceeds 5m: {(r_dt - l_dt).total_seconds()/60:.2f}m")
    if remote.get("asset_sentiment_convention") != shared.get("asset_sentiment_convention"):
        errors.append("REMOTE vs SHARED asset_sentiment_convention mismatch")
    if remote.get("asset_sentiment_convention") != local.get("asset_sentiment_convention"):
        errors.append("REMOTE vs LOCAL asset_sentiment_convention mismatch")

    print("\n=== TARGET SIGNALS IN LIVE REMOTE JSON ===")
    sigs = remote.get("signals") or []
    remote_latest: Dict[str, Any] = {}
    try:
        from curl_cffi import requests as cffi_requests

        r_lat = cffi_requests.get(
            "https://ainewsradar.xyz/fin-desk-9k4x7m/data/latest_finance_news.json",
            impersonate="chrome124",
            timeout=15,
        )
        if r_lat.status_code == 200:
            remote_latest = r_lat.json()
    except Exception:
        remote_latest = {}
    lat_items = remote_latest.get("items") or []
    for pfx in TARGET_IDS:
        m = next((s for s in sigs if str(s.get("id") or "").startswith(pfx)), None)
        if m is None:
            lm = next((x for x in lat_items if str(x.get("id") or "").startswith(pfx)), None)
            if lm is None:
                print(f"  {pfx}: ABSENT from live signals & latest_finance_news.json")
            else:
                reason = (
                    "blocked(summary_mismatch_blocked=True)"
                    if lm.get("summary_mismatch_blocked")
                    else "folded_cluster_member(lead=False,stage=False)"
                )
                brief_l = {
                    "id": lm.get("id"),
                    "in_push_feed": False,
                    "reason": reason,
                    "updated_at": remote_latest.get("updated_at"),
                    "event_cluster_id": lm.get("event_cluster_id"),
                    "evidence_tier": lm.get("evidence_tier"),
                    "bill_status": lm.get("bill_status"),
                    "is_market_actionable": lm.get("is_market_actionable"),
                    "summary_mismatch_blocked": lm.get("summary_mismatch_blocked"),
                    "asset_sentiment_engine": lm.get("asset_sentiment_engine"),
                    "asset_sentiment": lm.get("asset_sentiment"),
                    "integrity_flags": lm.get("integrity_flags"),
                }
                print(f"  {pfx}: {json.dumps(brief_l, ensure_ascii=False)}")
        else:
            brief = {
                "id": m.get("id"),
                "in_push_feed": True,
                "updated_at": remote.get("updated_at"),
                "primary_country": m.get("primary_country"),
                "issuer_entity": m.get("issuer_entity"),
                "evidence_tier": m.get("evidence_tier"),
                "bill_status": m.get("bill_status"),
                "impact_level": m.get("impact_level"),
                "is_forecast_or_scenario": m.get("is_forecast_or_scenario"),
                "is_non_market_story": m.get("is_non_market_story"),
                "summary_mismatch_blocked": m.get("summary_mismatch_blocked"),
                "is_market_actionable": m.get("is_market_actionable"),
                "sentiment": m.get("sentiment"),
                "sentiment_score": m.get("sentiment_score"),
                "asset_sentiment_engine": m.get("asset_sentiment_engine"),
                "asset_sentiment": m.get("asset_sentiment"),
                "event_cluster_id": m.get("event_cluster_id"),
                "integrity_flags": m.get("integrity_flags"),
                "primary_event_summary": (m.get("primary_event_summary") or "")[:120],
                "macro_backdrop_note": (m.get("macro_backdrop_note") or "")[:120],
            }
            print(f"  {pfx}: {json.dumps(brief, ensure_ascii=False)}")

    if errors:
        print("\n[FAIL] Finance Feed Gate Errors:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("\n[PASS] All live + shared + local Schema 1.1 v2 assertions passed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
