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
4. **三层深链分区与服务端鉴权铁律 (`art_` / `rt_` / `vip_` + 实时 2+5 白名单)**：
   - **深链严格分区**：
     - `?start=art_<id>`（`buildArticleDeepLink`）：**仅限** `getTodayOrderedBriefing` 当前最新整理的 `2` 篇付费信源 + `5` 篇快速资讯及榜单免费样板；`sendPremiumListDm` 列表前 2 篇必须同源读取 `getTodayOrderedBriefing` 的 `freePremium`，严禁各自独立排序产生分叉。
     - `?start=rt_<id>`（`buildRealtimeDeepLink`）：公开频道 `LIVE AI FLASH` 全量条目，非 VIP 一律拦截。
     - `?start=vip_<id>`（`buildVipArticleDeepLink`）：全部 `🔒 VIP 情报预告` 遮挡条、付费第 3+ 篇与 `VIP 焦点快报`（防转发泄漏），严禁混用 `?start=art_<id>`。
   - **服务端校验顺序铁律（`openArticleForUser` & `artpage:`）**：对非 VIP 且非免费样板的 `news`，必须严格按 **① 实时 `2+5` 白名单 / 今日已合法解锁 `readIds` 校验 (`isArticleAllowedForFreeUser`) -> ② 签到检查与 `pending_article_id` -> ③ 额度校验与扣减 (`recordArticleRead`)** 顺序执行；点击遮挡区、历史遗留 `art_<id>` 或超出实时 `2+5` 的条目一律直接拦截弹出 `vipLockedArticleNotice`，严禁扣减额度或写入 `pending_article_id`。
5. **推文 (`celebrity`) 专属 X 卡片排版与零方块字铁律**：
   - `celebrity` 推文必须走 `formatTweetCardHtml` / `sendSingleXArticleDm` 专属轻量卡片，严禁套用长文模板输出 `▍深度正文` / `▍FULL REPORT` 或重复标题与正文；
   - 严禁使用易在部分端渲染为豆腐块 `▯` 的数学粗体符号 `𝕏`（`\uD835\uDD4F`），统一归一化为普通 `X` 并剥离重复的 `Author:` / `@handle:` 前缀；
   - `scripts/telegram_sync.py` 同步推送前须对 `news` 条目二次拦截含付费墙语料的数据。

---

## 4. 双轨视觉隔离、独立翻译池与商业定位边界

1. **频道内容定位与受众边界**：频道内容始终聚焦 **前沿 AI + 宏观经济财经（15 语种）**，免 KYC USDT（Base/TRC20）仅为跨境无门槛支付工具；严禁擅自将选题改写为币圈交易信号，或擅自缩减既定多语种与独立定价策略。
2. **汇总卡封面隔离与双轨成套横幅**：
   - 任何多条汇总卡片（`VIP Briefing` / `Channel Digest` / `Live Flash` / `/today` / `/finance`）**严禁**抽取第 1 篇新闻的 `cover_image` 充当封面（防止高管竖屏自拍等单篇配图误作频道头图）；仅单篇 1 对 1 DM 精读（`sendArticleDm`）可使用经清洗校验的 `article.cover_image`。
   - 汇总卡固定使用托管于 `/images/` 的双轨配套横幅（如 `tg-banner-ai-v3.jpg` 与 `tg-banner-finance-v3.jpg`），视觉迭代时必须保持双轨**画风、构图、文字框存在与否及版式对称**；文案层须在 `<blockquote>` 轨道头、`formatEditorialListItem` 轨道标记与独立分隔线中明确区隔 AI 科技与宏观财经双轨。
3. **`sendPhoto` 可见字长预算 (`getVisibleHtmlLength` & `fitDigestLinesForPhoto`)**：Telegram `1024` 字符 Caption 上限按**剥离 HTML 后可见字符数**计算，严禁裸切原始 HTML 字符串破坏 `<a href>` 标签；汇总摘要统一经 `fitDigestLinesForPhoto` 控制在 `<= 995` 可见字符内，保障全语种原生图文推送不退化为纯文本 `sendMessage`。
4. **独立翻译密钥池 (`TELEGRAM_TRANSLATE_KEY`)**：13 语按需翻译（`src/translator.js` 的 `getTranslateApiKeys(env)`）优先并轮换逗号分隔 `TELEGRAM_TRANSLATE_KEY` 池，仅在配额/限流/鉴权异常时切换下一 Key，严禁混用或耗尽主站 `GEMINI_API_KEY`。

---

## 5. 路由端到端单测、密钥对齐与独立部署契约

1. **核心 HTTP 路由端到端单测**：每次修改 `src/*.js` 后，**必须**在本目录执行 `node --test tests/core.test.mjs` 确认全绿，再运行 `npx wrangler deploy`（或 `.\node_modules\.bin\wrangler deploy`）。`tests/core.test.mjs` 除工具函数外，必须通过 `worker.fetch(new Request(...))` 覆盖核心 HTTP 路由（尤其 `/internal/sync` Bearer 鉴权与 `request.json()` 解析、Webhook 分发），严禁只测纯辅助函数放行 500 回归。
2. **密钥命名隔离与线上复核**：Worker 侧密钥名为 `SYNC_SECRET`（GitHub Repo Secret 为 `TG_SYNC_SECRET`），Cloudflare User API Token 与 Account `CLOUDFLARE_API_TOKEN` 权限分离；因 CI 同步带 `|| echo` 容错，变更 Secret 或推送后必须运行 `npx wrangler secret list` 与 D1 实查确认（详见 `.agents/skills/telegram-bot-ops/SKILL.md` §5–§6）。
3. **非自动部署边界**：根目录 `.github/workflows/update_and_deploy.yml` 对 `cloud_automation/**` 配置了 `paths-ignore` 且仅推送新闻数据，切勿以为 `git push` 会自动上线 Worker 代码。
