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
```

Verification:
- `node --test tests/core.test.mjs` prints 0 failures.
- `wrangler deploy` exits 0 and prints a new `Current Version ID` and active `schedule: */1 * * * *` cron trigger.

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
- `articles(id, category, source, is_premium, title_en, title_zh, summary_en, summary_zh, bullets_en, bullets_zh, body_en, body_zh, cover_image, inline_images, source_url, web_url, author, published_at, synced_at, pushed_public, pushed_vip)`
- `orders(order_id, user_id, plan_code, product_line, days, network, base_amount, pay_amount, pay_address, status, tx_hash, created_at, expires_at, paid_at)` (`product_line` separates AI / Finance / dual-track bundle)
- `daily_checkins(user_id, checkin_date, streak_days, created_at)`
- `daily_reads(user_id, read_date, article_id, tier, created_at)` (`tier IN ('premium', 'standard')`)

Use Wrangler D1 remote queries to verify live sync freshness, zero-bad-image health, dual-track schedules (`DIGEST_UTC_SLOTS`, `FINANCE_UTC_SLOTS`), VIP status, and isolated cross-wave anti-repetition state (never trust CI green or `/health` alone when `telegram_sync.py` wraps errors cleanly):

```powershell
cd "e:\AI\Antigravity\AI News\cloud_automation\telegram_bot_worker"
# 1) Verify article sync freshness by track & zero poisoned/ad cover images (target bad_cnt = 0):
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT category, COUNT(*) AS cnt, MAX(synced_at) AS latest_sync FROM articles GROUP BY category; SELECT COUNT(*) AS bad_cnt FROM articles WHERE cover_image LIKE '%static-content%' OR cover_image LIKE '%e-paper%' OR cover_image LIKE '%cts.businesswire.com%'"

# 2) Cross-wave anti-repetition state & digest slots:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT key, substr(value, 1, 180) AS preview, updated_at FROM system_state ORDER BY updated_at DESC LIMIT 12"

# 3) Inspect users (AI + Finance VIP expiry), checkins, orders, and reads:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT user_id, username, first_name, lang, vip_until, fin_vip_until FROM users LIMIT 10; SELECT * FROM daily_checkins ORDER BY checkin_date DESC LIMIT 10; SELECT * FROM daily_reads ORDER BY created_at DESC LIMIT 15"

# Reset accidental test quota rows for a user:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "DELETE FROM daily_reads WHERE user_id = <UID> AND article_id IN ('<ART_ID>')"
```

Note:
- `recent_pushed_public_news_meta` and `recent_pushed_vip_news_meta` MUST stay separate in `src/broadcaster.js` so VIP alerts never suppress public flashes.

## 6. Secrets Checklist & Token Verification

- **Cloudflare Worker Secrets** (`wrangler secret put` — exact Worker names from `wrangler.toml`): `TG_BOT_TOKEN`, `TG_WEBHOOK_SECRET`, `SYNC_SECRET` (note: **not** `TG_SYNC_SECRET` on the Worker side), `TG_VIP_CHAT_ID`, `ADMIN_USER_IDS`, `WALLET_TRC20_ADDRESS`, `WALLET_BASE_ADDRESS`, `TELEGRAM_TRANSLATE_KEY` (dedicated comma-separated multi-key Gemini pool for 13-language translation), `GEMINI_API_KEY` (fallback), `TRONGRID_API_KEY`.
- **GitHub Repository Secrets** (for `Sync Latest AI News to Telegram Bot Worker` & `Sync Dedicated TELEGRAM_TRANSLATE_KEY to Cloudflare Worker` in `update_and_deploy.yml`): `TG_WORKER_URL`, `TG_SYNC_SECRET` (paired with Worker `SYNC_SECRET`), `TELEGRAM_TRANSLATE_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`.
- **Cloudflare Token Scope & Secret Verification**:
  - Cloudflare **User API Tokens** (`dash.cloudflare.com/profile/api-tokens`) are separate from Account API Tokens (`CLOUDFLARE_API_TOKEN`); if CI's token lacks `Workers Scripts:Edit`, `Sync Dedicated TELEGRAM_TRANSLATE_KEY to Cloudflare Worker` falls through its `|| echo` guard softly without failing the workflow.
  - Always verify deployed Worker secret keys directly after changes:
    ```powershell
    cd "e:\AI\Antigravity\AI News\cloud_automation\telegram_bot_worker"
    .\node_modules\.bin\wrangler secret list
    ```
