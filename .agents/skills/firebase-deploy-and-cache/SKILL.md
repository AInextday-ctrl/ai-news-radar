---
name: firebase-deploy-and-cache
description: Diagnoses GitHub Actions deployment failures, Cloudflare Pages (_headers) vs Firebase Hosting (firebase.json) cache parity, HTTP 429 Hosting storage quota blocks via version pruning, and CDN asset cache busting for AI News Radar. Use when GitHub Actions deploy fails, live pages or images stay stale after CI runs, firebase deploy fails with 429, or modifying _headers or firebase.json cache rules.
---

# Firebase Hosting Deploy & Cache Playbook

## 1. Diagnosing Stale Live Content & Old-Data Rollbacks

When `https://ainewsradar.xyz` or static assets appear unchanged or older than earlier runs after a push:

1. **Primary Cloudflare Pages vs Secondary Firebase Origin (`HTTP 509`)**:
   - **Primary production domain**: `https://ainewsradar.xyz` is served via **Cloudflare Pages** (`ainewsradar-xyz`, unlimited bandwidth) and MUST return `HTTP 200` with the latest `updated_at` in `/data/latest_news.json`.
   - **Secondary domain**: `https://ai-radar-news.web.app` is served by Firebase Hosting (Spark plan). If it returns **`HTTP 509 Quota Exceeded`**, Firebase's free monthly bandwidth quota is exhausted; treat `https://ainewsradar.xyz` as the authoritative production endpoint.
   - Because HTML pages (`/`, `/zh`) carry CDN caching headers, append a cache-busting query string (e.g. `https://ainewsradar.xyz/?cb=<ts>` and `https://ainewsradar.xyz/data/latest_news.json?cb=<ts>`) when verifying deploys immediately.
   - **Cloudflare TLS & PowerShell verification pitfalls**: Raw `requests.get("https://ainewsradar.xyz/...")` may receive `HTTP 403` from Cloudflare's TLS fingerprint check—use `curl_cffi.requests.get(..., impersonate="chrome124", proxies=...)` instead. In Windows PowerShell 5.1, avoid piping JSON or backticked multi-line `-c "..."` strings between native executables; use `@' ... '@ | python -`. When editing non-news datasets (`data/affiliate_products.json`, `data/finance/*`), run `git pull --rebase origin main` before running `tests/test_data_quality_gate.py` (`$env:SKIP_INDEXNOW='1'`) or `python tools/safe_sync.py` so stale `latest_news.json` never triggers Guard A rollbacks against unrelated edits.
2. **Stale-Data Rollback Diagnostics (3-Point Check)**:
   - Compare `updated_at` across local `data/latest_news.json`, `origin/main` (`git show HEAD:public/data/latest_news.json`), and live `https://ainewsradar.xyz/data/latest_news.json`.
   - Inspect Step 11 (`Commit Updated News Data to Repo`) in the last `[crawl]` Actions run: verify `tools/CODEBASE_INDEX.*` did not abort `git pull --rebase` (`Step 11` now resets `tools/CODEBASE_INDEX.*` drift before staging `data/ public/ .nojekyll`, uses `git diff --cached --quiet`, and retries `--autostash` 3 times).
   - Verify `.github/workflows/update_and_deploy.yml` keeps `paths-ignore: ['cloud_automation/**']` so Bot Worker pushes do not re-trigger static HTML builds over fresh crawls, and keep using `python tools/safe_sync.py` whose pre-commit & pre-push freshness guards block older local `data/` from overwriting newer `origin/main` (override only via `--allow-stale-data`). If hourly `[crawl]` advances `origin/main` while a multi-minute local scrub/publish task is running, avoid pushing stale snapshots or letting Guard A revert cleaned data silently: reset stale news snapshots with `git checkout HEAD -- data/ public/`, run `git pull --rebase --autostash origin main` to adopt the newest upstream snapshot while preserving code edits, re-scrub incrementally, verify D1 latest rows, and push via `tools/safe_sync.py`.
3. **Inspect GitHub Actions runs & logs on Windows (no `gh` CLI)**:
   - `gh` is not installed in this environment. Public read-only endpoints `https://api.github.com/repos/AInextday-ctrl/ai-news-radar/actions/runs?per_page=25` and `/actions/runs/{run_id}/jobs` work anonymously without a token to diagnose `cancelled` / timed-out steps quickly (only `/logs` returns `HTTP 403` and requires auth).
   - Do not hardcode `7890` (often closed when local proxy listens on `7897`) and do not rely solely on `urllib.request.getproxies()` returning non-empty in background PowerShell sessions: probe `(7897, 7890)` via TCP socket or honor env vars before calling authenticated endpoints.
   - Retrieve the GitHub token via `git credential fill` (`protocol=https\nhost=github.com\n\n`).
   - **Pitfall**: Never use `urllib.request` for `/actions/jobs/{job_id}/logs` — GitHub's `302` redirect to Azure Blob Storage rejects forwarded `Authorization` headers with `401`. Always use `requests.get(...)` (which strips `Authorization` cross-origin) and decode via `r.content.decode('utf-8', errors='replace')`.
4. **Fail loud in CI**:
   - Never swallow Firebase deploy errors with `|| echo`, and emit `::error::` if Step 11 fails after 3 push attempts.
5. **Triggering CI verification when pushing via `tools/safe_sync.py`**:
   - `tools/safe_sync.py` auto-commits dirty working trees with `[skip ci]`, which skips GitHub Actions.
   - When pushing workflow/deploy fixes that need an immediate CI verification run, pass an explicit commit message without `[skip ci]` (or containing `[crawl]` for full crawl + Gemini summary), e.g. `python tools/safe_sync.py "fix: ... [crawl]"`.
   - Note: `tools/safe_sync.py` auto-probes `(7890, 7897)` for git proxy settings, supports `-h`/`--help` and optional `--allow-stale-data`. When checking live URLs with `requests` on Windows, rely on system proxy resolution instead of hardcoding a port.
   - **Git proxy fallback & deploy trigger nuance**: Local proxy `127.0.0.1:7897` can cause `git fetch/pull/push` either to fail (`curl 28` / `bad pack header`) or **hang silently**; because `tools/safe_sync.py` sets `http.proxy` to `7890`/`7897`, retry direct via `git -c http.proxy= -c https.proxy= fetch|pull|push origin main` when stalled. Because Cloudflare Pages (`ainewsradar.xyz`) is deployed by `.github/workflows/update_and_deploy.yml` on push to `main`, push `public/`/`data/` rollouts **without** `[skip ci]`, keep following up with `schedule` one-shot wakeups until the run reaches `completed/success` (re-schedule while `queued`/`in_progress`), and verify live `https://ainewsradar.xyz` HTTP `200` before declaring completion.

## 2. Resolving `HTTP 429: Hosting storage quota exceeded`

Even with `retainedReleaseCount` configured, frequent 24x7 deploys can leave orphaned `FINALIZED` versions consuming tens of GB and silently halting new releases.

1. **Prune stale versions via Hosting REST API**:
   - In Windows PowerShell behind a local proxy, detect or set the active proxy env vars first (`7897` or `7890`, check via `urllib.request.getproxies()`):
     ```powershell
     $env:HTTP_PROXY='http://127.0.0.1:7897'; $env:HTTPS_PROXY='http://127.0.0.1:7897'
     ```
   - Inject `GCP_ACCESS_TOKEN` using the project-owning account `ladyvibeslofi@gmail.com` (other local `gcloud` accounts such as `lofishirley@gmail.com` return `403 PERMISSION_DENIED` on `ai-radar-news`):
     ```powershell
     $env:GCP_ACCESS_TOKEN = (gcloud.CMD auth print-access-token --account ladyvibeslofi@gmail.com)
     python tools/prune_firebase_versions.py 2
     ```
   - Implementation notes in `tools/prune_firebase_versions.py`:
     - Calls `firebasehosting.googleapis.com/v1beta1` with `X-Goog-User-Project: ai-radar-news`.
     - Token priority: `GCP_ACCESS_TOKEN` -> `FIREBASE_TOKEN` (exchanged dynamically via `firebase-tools/lib/auth.js` pointed to by `FIREBASE_TOOLS_AUTH_JS` or npm/npx cache; never hardcode OAuth secrets) -> `gcloud auth print-access-token`.
     - Queries `/versions` with `filter='status="FINALIZED" OR status="CREATED"'` (graceful fallback on 400) so thousands of historical `DELETED` versions never exhaust pagination.
     - Preserves `channels/live` and the newest `keep` versions (`keep=2` by default), deleting older `FINALIZED` versions concurrently (`ThreadPoolExecutor(max_workers=8)`).
2. **Pre-deploy CI protection**:
   - `.github/workflows/update_and_deploy.yml` installs `firebase-tools` once into `$RUNNER_TEMP/fbtools`, exports `FIREBASE_TOOLS_AUTH_JS`, and executes `python tools/prune_firebase_versions.py 2` pre-deploy (and `1` on quota retry) in **both** the `SA_KEY` and `FIREBASE_TOKEN` branches.
3. **Manual fallback deploy**:
   - After pruning locally (with proxy env vars active if on Windows behind `(7897 / 7890)`), trigger:
     ```bash
     npx --no-install firebase-tools deploy --only hosting --project ai-radar-news --non-interactive
     ```

## 3. Immutable vs Mutable Asset Caching Rules (`public/_headers` + `firebase.json`)

- **Maintain strict parity between Cloudflare Pages (`public/_headers`) and `firebase.json`**:
  - Primary production domain `https://ainewsradar.xyz` reads `public/_headers`; secondary Firebase Hosting reads `firebase.json`. Every cache header change or new asset rule MUST be applied to **both** files.
- **Do not trap mutable product photos under `immutable` 1-year headers**:
  - `firebase.json` globally applies `max-age=31536000, immutable` to `**/*.webp`, which locks browsers into stale images if an image is replaced under the same filename.
  - Keep explicit overrides for mutable catalog assets in both `public/_headers` and `firebase.json`:
    - `/images/products/*` (`firebase.json`: `/images/products/**`) -> `Cache-Control: public, max-age=86400, stale-while-revalidate=604800`
    - Scripts/styles (`/js/*`, `/css/*`, `**/*.@(js|css|mjs)`) -> `Cache-Control: no-cache, must-revalidate`
- **Publisher Single-Entry Rule**: `content_publisher.py` already calls `tool_news_publisher.generate_all_landing_pages()`; never run both back-to-back locally (~7,876 pages regenerated twice). Offload full ~8,000-page static rebuilds + crawl to CI (`[crawl]`) whenever possible to avoid git rebase races against hourly cron runs.
- **Instant invalidation when replacing assets or UI behavior**:
  - Bump query cache-busters (`PHOTO_VER` in `public/js/monetization.js` and `?v=<N>` query params on `monetization.js` / `page_theme.js` in static publishers and HTML).
  - For `public/js/app-v746.min.js` (matched by `**/js/*-v*.min.js` `immutable` 1-year rule, and filename-locked by CI Assertion 22), keep the filename intact and bump `/js/app-v746.min.js?v=<N>` in `public/index.html` and `public/zh/index.html`.
- **Cloudflare Edge `404` Caching Trap & Versioned Media Assets**:
  - **Never** probe a newly committed `/images/<asset>.jpg` on `https://ainewsradar.xyz` *before* the GitHub Actions `Deploy to Cloudflare Pages (Unlimited Bandwidth)` step finishes: hitting Cloudflare Edge early causes Edge to cache the temporary `404` response (`cf-cache-status: HIT`), hiding the asset for callers/Telegram fetches even after Pages deployment completes.
  - When replacing live channel banners or static images (e.g., `/images/tg-banner-*-v4.jpg`), always use an incremented `-v2`/`-v3`/`-v4` filename instead of overwriting an edge-cached path.

## 4. Cloud CI Diagnostics, `[crawl]` Handoff & Multi-Account Git Auth

1. **Diagnosing CI `cancelled` / `startup_failure`, Queuing & Silent Stale-Data Loops**:
   - **Check `Step 11` push health via `git log origin/main`**: If `Step 12` deploys fresh timestamps to Firebase Hosting yet `origin/main` receives zero `github-actions[bot]` commits, inspect `data/master_archive.json` and `data/archive_news.json` sizes—crossing **100 MiB** triggers GitHub `GH001` push rejections that may be masked by concurrent-push fallback handlers, forcing subsequent runs to re-crawl stale history for 19–30 min and collide with 15-min `workflow_dispatch` schedules (`cancelled` / `startup_failure`).
   - **Concurrency Queuing & Cloudflare Pages Target**: `.github/workflows/update_and_deploy.yml` sets `concurrency: group: ai-radar-sync, cancel-in-progress: false`, so a manual `[crawl]` dispatch waits in queue behind an active cron run rather than canceling it; Cloudflare Pages deploys `public` to `${CF_PAGES_PROJECT:-ainewsradar-xyz}`.
   - **30m Crawl Timeout Starvation Diagnosis**: If `ainewsradar.xyz` stays stale while Finance Fast Wire keeps syncing, query `/actions/runs?per_page=25` + `/jobs` and check whether Step 6 (`Run Fetcher & AI Summarizer`) hits `completed/cancelled` around 26–30 min. Keep `processor.generate_content_with_failover(..., max_total_s=55.0)` bounded with `time.monotonic()`, set `SKIP_CONTENT_PUBLISH: '1'` inside CI Step 6 (eliminates duplicate `content_publisher.py` + 24-assertion pass), keep workflow `timeout-minutes: 40`, and bound steps (`timeout 18m` for `main.py`, `timeout 3m` for arena/curator, `timeout 7m` for finance wire). Treat secondary `ai-radar-news.web.app` `HTTP 509` as Spark bandwidth exhaustion; verify `ainewsradar.xyz` with a `?cb=<ts>` cache-buster.
   - **Keep runs well under the 15-min trigger interval**: Ensure `save_news()` never re-translates historical (>72h) archive entries over HTTP and cap `master_archive.json` `<= 85 MB` compact JSON.
   - **Prevent `indent=2` bloat & local dirty finance feed collisions**: Never write `data/master_archive.json` with `indent=2` (e.g., `scripts/localize_tool_images.py` once inflated it from `84.0 MB` to `91.4 MB`); always use `separators=(',',':')` + `.tmp`/`os.replace()`. When `git merge`/`pull --rebase` fails on local `data/finance/finance_signals_feed.json` modified by a background local task, reset it cleanly with `git checkout -- data/finance/finance_signals_feed.json` first.
   - **Post-CI resurrection check after cleanup pushes**: If a data-cleanup push overlaps an older `[crawl]` run (whose Step 11 rebases with `-X theirs`), verify **after** both runs finish that `origin/main` `data/latest_news.json` still has `dups=0` and `removed_bad_ids == set()`, deleted `/news/<id>` URLs return `HTTP 404` on `https://ainewsradar.xyz`, and `/fin-desk-9k4x7m/data/latest_finance_news.json` retains the scrub.
   - **Disable unused GitHub Pages artifact noise**: Keep `Setup/Upload/Deploy GitHub Pages` gated behind `if: success() && vars.ENABLE_GITHUB_PAGES == 'true'` when serving via Firebase Hosting (`Pages API: 404`).

2. **Cloud-First `[crawl]` Handoff**:
   - Do not run slow multi-minute full-network crawls locally behind a proxy when cloud CI is healthy. Verify modified Python modules locally via imports + `content_publisher.py` + `tools/verify_code_integrity.py` + `tests/test_data_quality_gate.py`, restore `data/` and `public/` if only testing locally (`git checkout -- data/ public/`), commit with `[crawl]`, push via `python tools/safe_sync.py`, and monitor the triggered Actions run until `Step 12` completes and both live domains return HTTP 200.

3. **Multi-Account GitHub Coexistence (`AInextday-ctrl` + `vinsonYim102`)**:
   - Never delete global/other-project credentials (`vinsonYim102`) in Windows Credential Manager (`cmdkey`).
   - Isolate repository auth cleanly via per-repo Git config:
     ```powershell
     git remote set-url origin https://AInextday-ctrl@github.com/AInextday-ctrl/ai-news-radar.git
     git config --local credential.https://github.com.username AInextday-ctrl
     ```
   - Because agent background shells lack an attached Windows desktop/TTY (`CONOUT$`), `git credential-manager github login --browser` / `--device` prompts cannot surface interactively from agent tools. Ask the user to run the one-line auth + sync command in a normal desktop PowerShell/IDE terminal:
     ```powershell
     $env:HTTP_PROXY='http://127.0.0.1:7890'; $env:HTTPS_PROXY='http://127.0.0.1:7890'; git credential-manager github login --username AInextday-ctrl --browser; python tools/safe_sync.py
     ```

## 5. Resolving Cloudflare Pages `20,000`-File Limit

When `update_and_deploy.yml` or `finance_fast_wire.yml` fails with `Pages only supports up to 20,000 files in a deployment for your current plan`:

1. **Cause**: `wrangler pages deploy public` uploads every file under `public/` and does **not** honor `.assetsignore` or `.cfignore`.
2. **Diagnose exact distribution** (local `os.walk("public")` or GitHub Git Trees API on `heads/main` -> `public` tree `?recursive=1`): inspect `news`, `zh/news`, `tools`, `zh/tools`, `images`, `images/thumbnails`, and `assets/tool-previews`.
3. **Built-in caps & safe pruning (zero archive data loss)**:
   - `tool_news_publisher.py` enforces `MAX_STATIC_NEWS_PAGES=800` (always preserves `latest_news.json`, `curated_column_highlights.json`, `sitemap.xml`, `news-sitemap.xml`, `feed.xml`, and `llms.txt` IDs plus newest historical pages; deletes older static HTML & orphaned `tools/*.html` only—never touches `data/master_archive.json`, `public/data/archive/*/vol_*.json`, `daily/`, `articles/`, or D1).
   - For fast local pruning without hanging on live Bloomberg/Forbes/Tech.eu/DeepMind crawl fallbacks behind Windows proxy inside `content_publisher.py`, run:
     ```powershell
     python tool_news_publisher.py --prune-only
     python -c "from tools.generate_thumbnails import prune_redundant_thumbnails; print(prune_redundant_thumbnails())"
     ```
   - `tools/generate_thumbnails.py` skips `SKIP_THUMB_PREFIXES` (`fin_`, `tg-banner`, `tg-avatar`, `favicon`, `apple-touch`, `logo`) while preserving `og-default.webp` (referenced via `app.js` `optimizeImageUrl()`).
4. **Pre-deploy guardrails**: Both workflows print `CF_FILE_COUNT=$(find public -type f | wc -l)`, emit `::warning::` at `>=18500`, and fail loudly at `>20000`.
5. **Long-term scaling**: Archived images (`public/images/` + `thumbnails/`) still grow with every crawl. When approaching ~18,000 again, migrate historical `/images/` to Cloudflare R2 or switch `ainewsradar-xyz` to Cloudflare Workers Static Assets Paid (100,000-file cap).
