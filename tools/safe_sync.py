"""
Safe Git Sync Tool - AI News Radar
Eliminates git lockfiles, enforces local proxy, and guarantees safe non-blocking push/pull.
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Optional

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _parse_iso_utc(ts: str) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string into a timezone-aware UTC datetime."""
    raw = (ts or "").strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _get_file_updated_at(rel_path: str) -> Optional[datetime]:
    """Read and parse `updated_at` from a JSON file in the local workspace."""
    abs_path = os.path.join(WORKSPACE_DIR, rel_path)
    if not os.path.exists(abs_path):
        return None
    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return _parse_iso_utc(str(data.get("updated_at") or ""))
    except Exception:
        return None


def _get_git_updated_at(ref: str, rel_path: str) -> Optional[datetime]:
    """Read and parse `updated_at` from a JSON file tracked at a Git ref."""
    git_path = rel_path.replace("\\", "/")
    try:
        res = subprocess.run(
            ["git", "show", f"{ref}:{git_path}"],
            cwd=WORKSPACE_DIR,
            capture_output=True,
            timeout=30,
        )
        if res.returncode != 0 or not res.stdout:
            return None
        data = json.loads(res.stdout.decode("utf-8"))
        return _parse_iso_utc(str(data.get("updated_at") or ""))
    except Exception:
        return None


def clean_git_locks() -> None:
    git_dir = os.path.join(WORKSPACE_DIR, ".git")
    if not os.path.exists(git_dir):
        return
    lock_patterns = [
        os.path.join(git_dir, "*.lock"),
        os.path.join(git_dir, "refs", "**", "*.lock"),
        os.path.join(git_dir, "objects", "**", "*.lock"),
    ]
    for pattern in lock_patterns:
        for f in glob.glob(pattern, recursive=True):
            try:
                os.remove(f)
                print(f"🧹 [SafeSync] Removed stale lockfile: {os.path.relpath(f, WORKSPACE_DIR)}")
            except Exception as e:
                print(f"⚠️ [SafeSync] Could not remove {f}: {e}")


def setup_proxy() -> None:
    import socket
    active_proxy = None
    for port in (7890, 7897):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                active_proxy = f"http://127.0.0.1:{port}"
                break
        except OSError:
            continue
    try:
        if active_proxy:
            subprocess.run(["git", "config", "http.proxy", active_proxy], cwd=WORKSPACE_DIR, check=True)
            subprocess.run(["git", "config", "https.proxy", active_proxy], cwd=WORKSPACE_DIR, check=True)
        # Unset postbuffer if set to avoid RAM explosion
        subprocess.run(["git", "config", "--unset", "http.postbuffer"], cwd=WORKSPACE_DIR, capture_output=True)
    except Exception as e:
        print(f"⚠️ [SafeSync] Proxy config warning: {e}")


def run_sync(
    commit_msg: str = "chore: automated safe sync baseline [skip ci]",
    allow_stale_data: bool = False,
) -> bool:
    print("🚀 [SafeSync] Starting automated resilient Git sync...")
    allow_stale = bool(allow_stale_data or os.environ.get("ALLOW_STALE_DATA") == "1")
    clean_git_locks()
    setup_proxy()

    # Prefetch origin/main so freshness anti-rollback guards compare against current remote state.
    subprocess.run(
        ["git", "fetch", "origin", "main"],
        cwd=WORKSPACE_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )

    # Pre-commit Guard A: prevent dirty stale local news/archive snapshots from overwriting newer origin/main
    # Scope strictly to core news/archive snapshots so non-news stores (e.g. affiliate_products.json, data/finance/*) are never reverted.
    news_snapshot_paths = (
        "data/latest_news.json",
        "public/data/latest_news.json",
        "data/master_archive.json",
        "data/archive_news.json",
        "data/archive_celebrity.json",
        "data/processed_news_ledger.json",
        "data/curated_column_highlights.json",
        "public/data/archive_news.json",
        "public/data/archive_celebrity.json",
        "public/data/archive_prompts.json",
        "public/data/archive_tools.json",
        "public/data/archive_videos.json",
        "public/data/curated_column_highlights.json",
        "public/data/vol_*.json",
    )
    status_data = subprocess.run(
        ["git", "status", "--porcelain", "--", *news_snapshot_paths],
        cwd=WORKSPACE_DIR,
        capture_output=True,
        text=True,
    )
    if not allow_stale and status_data.stdout.strip():
        dirty_news_paths = []
        for raw_line in status_data.stdout.splitlines():
            if len(raw_line) > 3 and not raw_line.startswith("??"):
                p = raw_line[3:].strip()
                if " -> " in p:
                    p = p.split(" -> ", 1)[1].strip()
                dirty_news_paths.append(p.strip('"'))
        for rel_path in ("data/latest_news.json", "public/data/latest_news.json"):
            if rel_path not in dirty_news_paths:
                continue
            local_dt = _get_file_updated_at(rel_path)
            remote_dt = _get_git_updated_at("origin/main", rel_path)
            if local_dt and remote_dt and local_dt < remote_dt:
                print(
                    f"🛡️ [SafeSync Guard] Blocked stale {rel_path} "
                    f"({local_dt.isoformat()} < origin/main {remote_dt.isoformat()}); "
                    f"restoring dirty news snapshots ({len(dirty_news_paths)} files) to HEAD..."
                )
                subprocess.run(
                    ["git", "checkout", "HEAD", "--", *dirty_news_paths],
                    cwd=WORKSPACE_DIR,
                    capture_output=True,
                )
                break

    # Step 1: Commit any pending changes
    status = subprocess.run(["git", "status", "--porcelain"], cwd=WORKSPACE_DIR, capture_output=True, text=True)
    if status.stdout.strip():
        print("📦 [SafeSync] Staging and committing local changes...")
        subprocess.run(["git", "add", "-A"], cwd=WORKSPACE_DIR, check=True)
        commit_res = subprocess.run(
            ["git", "commit", "-m", commit_msg],
            cwd=WORKSPACE_DIR,
            capture_output=True,
            text=True
        )
        print("   " + (commit_res.stdout.strip() or "Committed."))

    # Step 2: Fetch and rebase with -X theirs (rebase semantics: ours=upstream, theirs=local commits) to keep local fixes on top
    print("🔄 [SafeSync] Pulling latest robot syncs from origin/main with rebase (-X theirs, keeping local commits)...")
    clean_git_locks()
    pull_res = subprocess.run(
        ["git", "pull", "--rebase", "-X", "theirs", "origin", "main"],
        cwd=WORKSPACE_DIR,
        capture_output=True,
        text=True,
        timeout=180
    )
    if pull_res.returncode != 0:
        print(f"⚠️ [SafeSync] Rebase encountered issue: {pull_res.stderr.strip()[:200]}")
        clean_git_locks()
        subprocess.run(["git", "rebase", "--abort"], cwd=WORKSPACE_DIR, capture_output=True)
        print("   Attempting clean merge pull...")
        subprocess.run(["git", "pull", "--no-rebase", "-X", "ours", "origin", "main", "--no-edit"], cwd=WORKSPACE_DIR, check=True)

    # Pre-push Guard B: verify HEAD data is not strictly older than origin/main before pushing
    subprocess.run(
        ["git", "fetch", "origin", "main"],
        cwd=WORKSPACE_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if not allow_stale:
        for rel_path in ("data/latest_news.json", "public/data/latest_news.json"):
            head_dt = _get_git_updated_at("HEAD", rel_path)
            remote_dt = _get_git_updated_at("origin/main", rel_path)
            if head_dt and remote_dt and head_dt < remote_dt:
                print(
                    f"🛑 [SafeSync Guard] BLOCKED PUSH: HEAD {rel_path} ({head_dt.isoformat()}) "
                    f"is older than origin/main ({remote_dt.isoformat()}). "
                    "Set ALLOW_STALE_DATA=1 or pass --allow-stale-data to override."
                )
                return False

    # Step 3: Push to origin/main
    print("⬆️ [SafeSync] Pushing to origin/main...")
    clean_git_locks()
    push_res = subprocess.run(["git", "push", "origin", "main"], cwd=WORKSPACE_DIR, capture_output=True, text=True, timeout=180)
    if push_res.returncode == 0:
        print("✅ [SafeSync] Successfully pushed to origin/main! Cloud CI is now in sync.")
        return True
    else:
        print(f"⚠️ [SafeSync] Push attempt failed: {push_res.stderr.strip()[:200]}")
        return False


if __name__ == "__main__":
    raw_args = sys.argv[1:]
    if "-h" in raw_args or "--help" in raw_args:
        print("Usage: python tools/safe_sync.py [commit_msg] [--allow-stale-data]")
        sys.exit(0)
    allow_flag = "--allow-stale-data" in raw_args
    pos_args = [a for a in raw_args if a != "--allow-stale-data"]
    msg_arg = pos_args[0] if pos_args else "chore: automated safe sync baseline [skip ci]"
    success = run_sync(commit_msg=msg_arg, allow_stale_data=allow_flag)
    sys.exit(0 if success else 1)
