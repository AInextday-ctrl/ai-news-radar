---
name: telegram-bot-ops
description: Operates, tests, and deploys the AI News Radar Cloudflare Worker Telegram bot (@AINewsRadarxyBot), inspects Cloudflare D1 push/VIP state, configures webhooks and multi-language menus, and triggers telegram_sync.py. Use when editing cloud_automation/telegram_bot_worker/, testing ranking or broadcast logic, deploying with Wrangler, or syncing news to Telegram channels.
---

# Telegram Bot Worker Operations Runbook

This skill guides testing, deploying, and operating `cloud_automation/telegram_bot_worker/` (`@AINewsRadarxyBot`, public channel `@AINewsRadarDaily`, and private VIP channel `TG_VIP_CHAT_ID`).

## 1. Prerequisites & Rules

- Read `cloud_automation/telegram_bot_worker/AGENTS.md` before modifying any file in `src/` or `tests/`.
- GitHub Actions (`update_and_deploy.yml`) ignores `cloud_automation/**` on `push` and does **not** deploy the Cloudflare Worker; you must deploy Worker edits manually with Wrangler.
- Worker endpoints:
  - Worker URL: `https://ai-news-radar-telegram-bot.ainewsradar.workers.dev`
  - D1 database: `ai_news_radar_tg`

## 2. Unit Testing & Deploying the Worker

Always run the unit test suite before deploying:

```powershell
cd "e:\AI\Antigravity\AI News\cloud_automation\telegram_bot_worker"
node --test tests/core.test.mjs
.\node_modules\.bin\wrangler deploy
.\node_modules\.bin\wrangler deploy --env finance
```

Verification:
- `node --test tests/core.test.mjs` prints 0 failures.
- Both AI (`ai-news-radar-telegram-bot`) and Finance (`macro-finance-radar-bot`) `wrangler deploy` commands exit 0 with active `schedule: */1 * * * *` cron triggers.
- Probe both Workers' live single-track reader endpoints (`/reader` returns `HTTP 200` with `/reader.js?v=5` and `repeat(3, minmax(0, 1fr))`; `/reader.js?v=5` contains `vipUnlockedBadge`, `formatCardTime`, and omits mixed `READING HALL` / `双轨阅读大厅` copy):
  ```powershell
  foreach ($base in @("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev", "https://macro-finance-radar-bot.ainewsradar.workers.dev")) {
    $h = Invoke-WebRequest -Uri "$base/reader" -UseBasicParsing -TimeoutSec 15
    $j = Invoke-WebRequest -Uri "$base/reader.js?v=5" -UseBasicParsing -TimeoutSec 15
    Write-Output "$base | html=$($h.StatusCode) v5=$($h.Content -match '/reader\.js\?v=5') grid3=$($h.Content -match 'repeat\(3,\s*minmax\(0,\s*1fr\)\)') | js=$($j.StatusCode) time=$($j.Content -match 'formatCardTime') mixed=$(($j.Content -match 'READING HALL') -or ($j.Content -match '双轨阅读大厅')) vipBadge=$($j.Content -match 'vipUnlockedBadge')"
  }
  ```

## 3. Channel Setup, Webhook & Localized Menus

Re-register the Telegram webhook, 6-language bot command menus, and the 5-language pinned navigation card in `@AINewsRadarDaily`:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/admin/setup?pin=1" `
  -Headers @{ Authorization = "Bearer $env:TG_SYNC_SECRET" }
```

Expected output: `ok: True`, `webhookRes.ok: True`, `localizedCommandsCount: 6`.

## 4. News Sync & Public/VIP Broadcast Verification

Push news items from `data/` to the Worker (supports `--seed` for initial backfill and `--push-digest` for immediate channel digest):

```powershell
cd "e:\AI\Antigravity\AI News"
python scripts/telegram_sync.py
# Or backfill + immediate digest:
python scripts/telegram_sync.py --seed --push-digest
```

## 5. Inspecting D1 State, Schema & Freshness Audits

Exact core schema column names (from `schema.sql` — do **not** guess `last_checkin_date`, `is_premium`, or `read_at` on checkins/reads tables):
- `users(user_id, username, first_name, lang, lang_manual, vip_until, fin_vip_until, realtime_enabled, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset, last_morning_digest_date, last_reminded_day, pending_article_id, created_at, updated_at)`
- `articles(id, category, source, is_premium, title_en, title_zh, summary_en, summary_zh, bullets_en, bullets_zh, body_en, body_zh, cover_image, inline_images, video_url, inline_videos, quality_score, quality_grade, source_url, web_url, author, published_at, synced_at, pushed_public, pushed_vip)`
- `orders(order_id, user_id, plan_code, product_line, days, network, base_amount, pay_amount, pay_address, status, tx_hash, created_at, expires_at, paid_at)` (`product_line` separates AI / Finance / dual-track bundle)
- `daily_checkins(user_id, checkin_date, streak_days, created_at)`
- `daily_reads(user_id, read_date, article_id, tier, created_at)` (`tier IN ('premium', 'standard', 'finance')`)

Use Wrangler D1 remote queries to verify live sync freshness, zero-bad-image health, dual-track schedules (`DIGEST_UTC_SLOTS`, `FINANCE_UTC_SLOTS`), VIP status, and isolated cross-wave anti-repetition state (never trust CI green or `/health` alone when `telegram_sync.py` wraps errors cleanly):

```powershell
cd "e:\AI\Antigravity\AI News\cloud_automation\telegram_bot_worker"
# 1) Verify article sync freshness by track & zero poisoned/ad cover images (target bad_cnt = 0):
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT category, COUNT(*) AS cnt, MAX(synced_at) AS latest_sync FROM articles GROUP BY category; SELECT COUNT(*) AS bad_cnt FROM articles WHERE cover_image LIKE '%static-content%' OR cover_image LIKE '%e-paper%' OR cover_image LIKE '%cts.businesswire.com%'"

# 2) Cross-wave anti-repetition, finance breaking cooldown/cap & digest slots:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT key, substr(value, 1, 180) AS preview, updated_at FROM system_state ORDER BY updated_at DESC LIMIT 15"

# 2a) After bumping AUTO_BRANDING_TAG, verify both channels refreshed pinned panels, menus & avatars (next */1 * * * * Cron):
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT key, value, updated_at FROM system_state WHERE key LIKE 'branding_%' ORDER BY updated_at DESC LIMIT 6"

# 2b) Inspect 24h finance volume, high-score (>=88 breaking / >=68 scheduled) distribution by source:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT source, COUNT(*) AS cnt_24h, SUM(CASE WHEN COALESCE(quality_score,0)>=68 THEN 1 ELSE 0 END) AS s68, SUM(CASE WHEN COALESCE(quality_score,0)>=88 THEN 1 ELSE 0 END) AS s88 FROM articles WHERE category='finance' AND published_at >= datetime('now','-24 hours') GROUP BY source ORDER BY cnt_24h DESC;"

# 3) Inspect users (AI + Finance VIP expiry), checkins, orders, and reads:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT user_id, username, first_name, lang, vip_until, fin_vip_until FROM users LIMIT 10; SELECT * FROM daily_checkins ORDER BY checkin_date DESC LIMIT 10; SELECT * FROM daily_reads ORDER BY created_at DESC LIMIT 15"

# Reset accidental test quota rows for a user:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "DELETE FROM daily_reads WHERE user_id = <UID> AND article_id IN ('<ART_ID>')"

# 4) Audit remote D1 for syndication disclaimers, .cls- SVG nav leaks, or roundup headlines:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --json --command "SELECT id, category, source, title_en, summary_zh, body_en, body_zh FROM articles WHERE body_en LIKE '%.cls-%' OR body_zh LIKE '%.cls-%' OR body_zh LIKE '%TradersUnion%' OR body_zh LIKE '%Seeking Alpha%' OR title_en LIKE 'FirstFT:%'"
```

Note:
- When redirecting `wrangler d1 execute --json > out.json` in Windows PowerShell 5.1, files default to UTF-16LE—open with fallback `("utf-8-sig", "utf-16", "utf-8")` in Python scripts. Whenever updating or deleting polluted rows in `articles`, also run `DELETE FROM article_translations WHERE article_id IN (...)` so cached 13-language translations regenerate cleanly from purified source text.
- **Safe D1 `celebrity` promo/spam audit pattern**: Always query `SELECT id, source, title_en, body_en, author FROM articles WHERE category='celebrity'` and evaluate `crawlers.content_filters.is_low_value_or_promo_tweet()` against parsed `author` JSON (`handle`/`name`/`views`/`likes`/`retweets`) + `body_en`/`title_en`, deleting **only explicit filter hits** (`DELETE FROM article_translations WHERE article_id IN (...)` then `DELETE FROM articles WHERE id IN (...)`). Never delete historical Tier-1 D1 rows merely because they aged out of the rolling 24h `latest_news.json` window.

Note:
- `recent_pushed_public_news_meta` and `recent_pushed_vip_news_meta` MUST stay separate in `src/broadcaster.js` so VIP alerts never suppress public flashes.
- Finance breaking state uses `last_finance_channel_push_at` (shared 90m cooldown across scheduled & breaking pushes), `finance_breaking_daily_count` (`YYYY-MM-DD:count`, default cap 4), `recent_pushed_finance_ids`, and `recent_pushed_finance_meta`.
- After editing any broadcast card builder, verify `getVisibleHtmlLength(built.text) <= 995` against realistic long English headlines so `sendRichPhotoOrMessage` delivers via native `sendPhoto` (never bare `.jpg` `link_preview`).
- **Admin/VIP test perspective check**: `ADMIN_USER_IDS` never bypasses credit confirmation or VIP locks. When debugging "why didn't I see credit confirmation?", inspect `users.vip_until` and `users.fin_vip_until` in D1 first (toggle off with `/adminvip off` if testing non-VIP UX).

## 6. Secrets Checklist & Token Verification

- **Cloudflare Worker Secrets** (`wrangler secret put` — exact Worker names from `wrangler.toml`): `TG_BOT_TOKEN`, `TG_WEBHOOK_SECRET`, `SYNC_SECRET` (note: **not** `TG_SYNC_SECRET` on the Worker side), `TG_VIP_CHAT_ID`, `ADMIN_USER_IDS`, `WALLET_TRC20_ADDRESS`, `WALLET_BASE_ADDRESS`, `TELEGRAM_TRANSLATE_KEY` (dedicated comma-separated multi-key Gemini pool for 13-language translation), `GEMINI_API_KEY` (fallback), `TRONGRID_API_KEY`.
- **GitHub Repository Secrets** (for `Sync Latest AI News to Telegram Bot Worker` & `Sync Dedicated TELEGRAM_TRANSLATE_KEY to Cloudflare Worker` in `update_and_deploy.yml`): `TG_WORKER_URL`, `TG_SYNC_SECRET` (paired with Worker `SYNC_SECRET`), `TELEGRAM_TRANSLATE_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`.
- **Optional Worker Env Vars** (`src/config.js` `getQualityConfig`): `FINANCE_MIN_PUSH_SCORE` (default `68`), `NEWS_MIN_PUSH_SCORE` (default `65`), `FINANCE_BREAKING_MIN_SCORE` (default `88`), `FINANCE_BREAKING_COOLDOWN_MINS` (default `90`), `FINANCE_BREAKING_DAILY_CAP` (default `4`).
- **Cloudflare Token Scope & Secret Verification**:
  - Cloudflare **User API Tokens** (`dash.cloudflare.com/profile/api-tokens`) are separate from Account API Tokens (`CLOUDFLARE_API_TOKEN`); if CI's token lacks `Workers Scripts:Edit`, `Sync Dedicated TELEGRAM_TRANSLATE_KEY to Cloudflare Worker` falls through its `|| echo` guard softly without failing the workflow.
  - Always verify deployed Worker secret keys directly after changes:
    ```powershell
    cd "e:\AI\Antigravity\AI News\cloud_automation\telegram_bot_worker"
    .\node_modules\.bin\wrangler secret list
    ```
