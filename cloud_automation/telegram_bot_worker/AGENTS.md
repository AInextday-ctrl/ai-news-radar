# Telegram Bot Worker Rules (权威排序、去重隔离与频道合规守则)

> 本文件为 `cloud_automation/telegram_bot_worker/` 目录作用域规则，与根目录 `AGENTS.md` 协同生效。
> 凡修改本目录 `src/*.js`、`tests/*.mjs` 或调整 Telegram 推送策略时必须严格遵守。

---

## 1. 媒体权威度分级与同事件分散重排契约 (`src/config.js` & `src/ranker.js`)

1. **四档媒体权威度打分**：`SOURCE_AUTHORITY_SCORES` 与 `getSourceAuthorityScore(source, isPremium)` 定义权威权重（Tier 1 95–100：`Bloomberg`/`WSJ`/`FT`/`Reuters`/`The New York Times`/`The Economist`/`The Information`；Tier 2 85–94；Tier 3 70–84；Tier 4 50–69）。
2. **同事件聚类与「高权威居中 + 同题倒序放尾」**：
   - 凡公开快讯、VIP 速递、今日清单及管理员 `/pushflash`，必须经 `rankAndDisperseNews`（基于 `extractStorySignals` 与 `areSameStory` 在 48 小时窗口内结合核心实体 + 动作家族 / 标题重合度 / 中文双字语法聚类）完成重排。
   - **主榜不扎堆**：同一突发事件仅推选权威分最高的一家媒体占前排主位（例如 DeepSeek 突发事件由 `Bloomberg` 占位，禁止同题媒体连刷占据 `01` / `02`），前排顺位优先展示互不重复的核心事件。
   - **次级视角倒序放尾**：同事件的二、三线报道按事件簇倒序 + 权威分升序排在列表尾部（`[Bloomberg(A), FT(B), Verge(C), THE DECODER(A), Reuters(A)]`），方便对比多方报道而不挤占前排密度。
   - 同一主体不同事件（如 `OpenAI launches GPT-6.3` vs `OpenAI faces EU antitrust probe`）严禁误合并。

---

## 2. 跨波次防重复与通道状态隔离 (`src/broadcaster.js`)

1. **公开与 VIP 状态严格隔离**：公开频道快讯必须读写 D1 `system_state` 独立键 `recent_pushed_public_news_meta`，VIP 推送独立读写 `recent_pushed_vip_news_meta`。严禁共用同一状态键导致 `pushVipRealtimeAlerts` 误抑制 `pushPublicRealtimeFlash`。
2. **低权威静默与高权威晋升**：48 小时内已推送事件的低权威或同级跟进报道不再重复推送；若后续出现显著更高权威媒体（权威分高出 `>= 12`），允许晋升补推。

---

## 3. 频道架构、外链隔离与文案合规红线

1. **渠道分工**：公开内容发布至公开频道 `@AINewsRadarDaily`（支持 ZH / JA / RU / EN / ES 5 语 UTC 时段轮播及 5 语置顶卡），VIP 优先速递推至 `TG_VIP_CHAT_ID` 与开通用户私信（尊重用户可配置的免打扰时段，默认 `23:00–07:00`）。
2. **原始权威外链隔离**：卡片与正文阅读链接须指向原始权威信源或站内付费解锁视图，严禁在免费导流卡片中直接暴露无付费墙主站直链。
3. **合规内容与零夸大承诺**：
   - 严禁加入破解软件、盗版或灰色软件板块；工具生态聚焦合规的「24h 飙升榜」、「零门槛神器」、「免费平替（Free Alternatives）」、「实战模板」与「硅谷大V（X 图文/视频直呈）」。
   - 严禁虚假承诺（如「0 延迟」、不可持续的「每日必更 20+ 工具」等），表述须与真实同步频率一致。
4. **遮挡区与免费签到严格鉴权 (`vip_` 深链 + 服务端实时 2+5 白名单)**：
   - 凡 `🔒 VIP 情报预告` 遮挡条、付费第 3+ 篇扩展报道及 VIP 焦点快报，必须使用 `buildVipArticleDeepLink`（`?start=vip_<id>`），严禁混用 `?start=art_<id>`；
   - `openArticleForUser` 与 `artpage:` 必须在服务端校验实时 `2+5` 白名单（`isArticleAllowedForFreeUser`）——普通会员仅能开启「每日 2+5 最新简报」当前条目及今日已合法解锁条目（`readIds`），点击其他条目或伪造 `art_<id>` 一律直接拦截并弹出 VIP 锁卡，严禁扣减免费额度或写入 `pending_article_id`。

---

## 4. 单元测试与独立部署契约

1. 每次修改 `src/*.js` 后，**必须**在本目录执行 `node --test tests/core.test.mjs` 确认全部单测通过，并通过 `npx wrangler deploy`（或 `.\node_modules\.bin\wrangler deploy`）部署生效。
2. 根目录 GitHub Actions 工作流 `.github/workflows/update_and_deploy.yml` 对 `cloud_automation/**` 配置了 `paths-ignore` 且仅同步数据而不部署 Cloudflare Worker，切勿以为 `git push` 会自动上线 Worker 代码。
