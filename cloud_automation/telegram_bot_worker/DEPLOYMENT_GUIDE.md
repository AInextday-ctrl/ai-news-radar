# AI News Radar — Telegram Bot & Paid Subscription Deployment Guide

> **Zero VPS · \$0/Month Infrastructure · Zero KYC USDT (TRC20 + Base) · 15 Global Languages · Telegram Multi-Language SEO**

---

## 1. 创建 Telegram Bot 与群组（含多语言电报搜索引擎 SEO 优化）

### 1.1 创建 Bot (`@BotFather`)
1. 在 Telegram 搜索 `@BotFather`，发送 `/newbot`。
2. 建议名称：`AI News Radar`，Username：`AINewsRadarBot`（或你的自定义后缀）。
3. 复制生成的 `TG_BOT_TOKEN`。
4. 在 `@BotFather` 执行以下两项关键设置：
   - `/setprivacy` → 选择你的 Bot → **`Disable`**（允许 Bot 感知群内指令与新成员入群）。
   - `/setjoingroups` → **`Enable`**。

### 1.2 创建公开大群（电报搜索引擎可搜到、多语种均可搜）
**核心前提：群组必须设为 Public（公开）且分配 `@username`，否则 Telegram 全局搜索和所有第三方电报搜索引擎（TGStat、Telemetr、极搜、超级索引、Telegago）都无法收录！**

按以下清单配置公开群，即可实现全球多语言搜索高排名：
1. **群类型**：创建 Group → 升级为 **Public Group（公开群）**，设置全局易记 Handle，例如 `@AINewsRadarGlobal`。
2. **群名称（Group Title，搜索权重最高）**：在 128 字符内覆盖英文 + 中文 + 高频核心词：
   - 推荐：`AI News Radar | Global AI News · Bloomberg/WSJ/FT · AI资讯情报`
3. **群简介（Description，255 字符内，多语关键词矩阵）**：
   ```text
   Real-time AI News (Bloomberg, WSJ, FT, OpenAI, Claude, DeepSeek). Free Daily 2+5 Check-in!
   AI实时资讯/彭博社/华尔街日报 | Новости ИИ | Noticias IA | AIニュース | AI뉴스
   🌐 15 Languages · 🤖 @AINewsRadarxyBot
   ```
4. **开启新成员可见历史消息（极关键！）**：
   - 群设置 → `Chat History for New Members` → **`Visible`（可见）**。关闭历史可见会严重影响电报搜索引擎爬虫抓取历史关键词。
5. **拉 Bot 进群并设为管理员**：
   - 权限勾选：`Post Messages`、`Pin Messages`、`Delete Messages`、`Invite Users via Link`。
6. **（可选）创建 VIP 专属实时私密群**：
   - 设为 **Private Group**，开启 **`Protect Content`（禁止转发/保存媒体）**。
   - 把 Bot 设为管理员，勾选 `Ban Users`、`Invite Users via Link`（允许审批入群 `chat_join_request` 与到期自动移除）。
7. **提交到全球与中文电报搜索引擎加速收录**：
   - **全球/俄语/欧美**：[TGStat](https://tgstat.com)（免费添加 `@你的公开群`）、[Telemetr](https://telemetr.io)、[Telegago](https://telegago.com)
   - **中文电报搜群**：在 Telegram 内向「极搜」「超级索引」「SOSO」等索引机器人提交你的公开群 `@username`
   - **官网反链导流**：在 `https://ainewsradar.xyz` 页眉/页脚放上 `https://t.me/你的公开群` 直链，Google 与 Telegram 搜索双向加权！

### 1.3 获取群组数字 `chat_id`
把 Bot 拉进群并在群里发一条任意消息后，访问：
`https://api.telegram.org/bot<你的TG_BOT_TOKEN>/getUpdates`
找到 `"chat":{"id":-100xxxxxxxxxx}` 即可。

---

## 2. 一键部署 Cloudflare Worker + D1（\$0/月）

```bash
cd cloud_automation/telegram_bot_worker

# 1. 创建免费 D1 数据库（将输出的 database_id 填入 wrangler.toml）
npx wrangler d1 create ai_news_radar_tg

# 2. 初始化数据库表结构
npx wrangler d1 execute ai_news_radar_tg --remote --file=./schema.sql

# 3. 写入敏感环境变量 Secrets（全冷钱包零私钥！）
npx wrangler secret put TG_BOT_TOKEN
npx wrangler secret put TG_WEBHOOK_SECRET       # 随机生成 32 位字符串
npx wrangler secret put SYNC_SECRET             # 随机生成 32 位字符串（同时配到 GitHub Secrets）
npx wrangler secret put TG_PUBLIC_CHAT_ID       # 公开大群 ID，如 -100xxxxxxxxxx
npx wrangler secret put TG_VIP_CHAT_ID          # (可选) VIP 私密群 ID；不建双群可留空
npx wrangler secret put ADMIN_USER_IDS          # 你的个人 Telegram 数字 ID
npx wrangler secret put WALLET_TRC20_ADDRESS    # 你的 TRON TRC20 冷钱包地址 (T...)
npx wrangler secret put WALLET_BASE_ADDRESS     # 你的 Base EVM 冷钱包地址 (0x..., 同时收 USDC & USDT)
npx wrangler secret put GEMINI_API_KEY          # (可选) 用于其余 13 种语言的按需懒翻译

# 4. 部署上线
npx wrangler deploy
```

### 2.1 一键注册 Webhook + 多语言菜单 + 置顶防忘口令导航面板
部署完成后获得 Worker URL（如 `https://ai-news-radar-telegram-bot.<你的子域>.workers.dev`），执行一次：

```bash
curl -X POST "https://你的Worker地址/admin/setup?pin=1" \
  -H "Authorization: Bearer 你的SYNC_SECRET"
```

这一步会自动完成三件事：
1. 绑定 Telegram Webhook；
2. 向 Telegram 注册 **6 大主流语种的原生 `☰ 菜单`**（用户再也不用记命令！）；
3. 在公开大群发布并置顶 **零口令快捷导航 & 多语 SEO 群公告卡片**。

---

## 3. 接入 GitHub Actions 自动化同步

1. 在 GitHub 仓库 `Settings -> Secrets and variables -> Actions` 新增 2 个 Secret：
   - `TG_WORKER_URL`：`https://你的Worker地址`
   - `TG_SYNC_SECRET`：与 Worker 中一致的 `SYNC_SECRET`
2. 首次本地或云端全量导入历史文章（跳过 VIP 实时推送，避免刷屏）：
   ```bash
   TG_WORKER_URL="https://你的Worker地址" TG_SYNC_SECRET="你的密钥" \
     python scripts/telegram_sync.py --seed --push-digest
   ```
3. 之后每次 `.github/workflows/update_and_deploy.yml` 采集并上线新文章后，会自动：
   - 增量同步最新文章/大 V/工具/Prompt 到 D1；
   - **VIP 会员 0 延迟收到自己母语的实时 AI 突发提醒**；
   - 公开大群按 `DIGEST_UTC_SLOTS`（默认 UTC `00:30, 05:30, 12:30, 17:30`）定时推送 **「前 2 篇付费源 + 5 篇 AI 快讯（标题直点）+ 其余付费源硬遮蔽预告（信源 + 前 3~5 字 + `██████`）+ 今日动态解锁计数 + 多语 SEO 标签」**。
