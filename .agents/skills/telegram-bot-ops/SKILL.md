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

## 5. Inspecting D1 State, Schema & Quota Reset

Exact core schema column names (from `schema.sql` — do **not** guess `last_checkin_date`, `is_premium`, or `read_at` on checkins/reads tables):
- `users(user_id, username, first_name, lang, vip_until, pending_article_id, dnd_enabled, dnd_start_hour, dnd_end_hour, tz_offset)`
- `daily_checkins(user_id, checkin_date, streak_days, created_at)`
- `daily_reads(user_id, read_date, article_id, tier, created_at)` (`tier IN ('premium', 'standard')`)

Use Wrangler D1 remote queries to inspect user quotas, VIP subscriptions, or isolated cross-wave anti-repetition state:

```powershell
cd "e:\AI\Antigravity\AI News\cloud_automation\telegram_bot_worker"
# Cross-wave state & digest slot:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT key, substr(value, 1, 180) AS preview, updated_at FROM system_state WHERE key IN ('recent_pushed_public_news_meta', 'recent_pushed_vip_news_meta', 'last_digest_slot')"

# Inspect users, checkins, and reads:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "SELECT user_id, username, first_name, lang, vip_until FROM users LIMIT 10; SELECT * FROM daily_checkins ORDER BY checkin_date DESC LIMIT 10; SELECT * FROM daily_reads ORDER BY created_at DESC LIMIT 15"

# Reset accidental test quota rows for a user:
.\node_modules\.bin\wrangler d1 execute ai_news_radar_tg --remote --command "DELETE FROM daily_reads WHERE user_id = <UID> AND article_id IN ('<ART_ID>')"
```

Note:
- `recent_pushed_public_news_meta` and `recent_pushed_vip_news_meta` MUST stay separate in `src/broadcaster.js` so VIP alerts never suppress public flashes.

## 6. Secrets Checklist

- **Cloudflare Worker Secrets** (`wrangler secret put`): `TG_BOT_TOKEN`, `TG_WEBHOOK_SECRET`, `TG_SYNC_SECRET`, `TG_VIP_CHAT_ID`, Gemini API keys, cold-wallet TRC20/Base/BSC addresses.
- **GitHub Repository Secrets** (for `scripts/telegram_sync.py` in CI Step 15): `TG_WORKER_URL`, `TG_SYNC_SECRET`.
