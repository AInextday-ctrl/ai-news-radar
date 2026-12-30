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

1. **单轨内单消息合并、跨通路共享防重锁与静音镜像**：同一赛道每次主动推送严格仅发 **1 张合并卡片**；`dm_last_push_<track>_<uid>`（`_isUserDmCoolingDown` / `_markUserDmSent`）串联 VIP 速递、早安内参与 `broadcastChannelWaveMirror`，维持重点资讯节奏（`AI_VIP=45m`、`FIN_VIP=45m`、`AI_PUBLIC_FLASH=60m`、`FIN_BREAKING=90m` 日上限 `4`）且禁止叠发两三条；频道自动转译镜像一律设为 `disable_notification: true` 静音。公开与 VIP 仍独立读写 `recent_pushed_public_news_meta` / `recent_pushed_vip_news_meta`。
2. **低权威静默、VIP 质量门禁与 `<=24h` 硬窗**：48h 内已推送低权威跟进静默（权威高出 `>=12` 晋升）；`curateVipBriefingSlice` 强制 `minQualityScore`（默认 `65`）、`isLowValueCelebrityArticle()` 与 `interleaveBySource()`（防 `27.1` 低分残篇占位或单家连占 3 槽）。**所有推送与快讯补位查询一律锁定 `since24h`（`<=24h`）**；`lib:ai`/`lib:fin` 查库与 `/reader` 保留全量历史。
3. **财经分级混合推送与共享冷却 (`pushFinanceScheduledDigest` & `pushFinanceBreakingFlash`)**：
   - 财经（`category='finance'`）日产出与高分密度远高于 AI，严禁照搬 AI 波次无条件实时推流。采用 **5 档开盘定时**（`00:35 / 07:35 / 13:35 / 19:00 / 22:45 UTC`）为主，叠加**条件式高分突发**（可通过 `FINANCE_BREAKING_MIN_SCORE`、`FINANCE_BREAKING_COOLDOWN_MINS`、`FINANCE_BREAKING_DAILY_CAP` 调参）：
     - 仅限一线电讯（`Bloomberg` / `WSJ` / `Financial Times` / `Reuters`）、`quality_score >= 88`、且 `published_at <= 6h`（自动隔离集中补库历史旧稿）；
     - 距上一轮**定时或突发**财经频道推送须满 `90` 分钟冷却（共享 `system_state.last_finance_channel_push_at`），UTC 单日突发封顶 `4` 轮（`finance_breaking_daily_count`）。
   - **仅标记实际落卡条目**：无论是 `pushPublicRealtimeFlash` 还是 `pushFinanceScheduledDigest`，仅允许将**链接真实出现在最终 `built.text` 中**的条目置 `pushed_public = 1`，避免被 `fitDigestLinesForPhoto` 裁掉的条目被误标已推送。
4. **双轨独立资讯库全量保留**：AI 资讯库（`lib:ai` / `/search_ai`）与财经资讯库（`lib:fin` / `/search_fin`）严格隔离，保留全部已抓取稿件（含未推送的低分稿与同题多信源报道），仅将评分居首的高分报道推送至公开频道。

---

## 3. 频道架构、外链隔离与文案合规红线

1. **渠道分工、完全分离文案与彻底下线 Dual Bundle**：双频道分驻（AI `@AINewsRadarDaily` ← `@AINewsRadarxyBot`；财经 `@GlobalMacroRadar` ← `@MacroFinanceRadarBot`）且共享 D1 账本，但**文案、命令菜单（`getLocalizedCommandsForTrack`）、常驻键盘（AI 3×2 / Finance 2×2）、置顶导航卡、Bot 简介、私聊引导与推送定价全部严格单轨分离**（彻底移除 `AI & 财经雷达`、`Sister Channel`、跨频道互导按钮与 `bundle` 合购；历史旧链 `vip_bundle` / `vip:track:bundle` / `plan:bundle:*` / `pay:bundle:*` 安全重定向至当前 Bot 单轨套餐，仅保留 `payment.js` 对历史已建订单结算兼容）。公开频道标题、简介、正文、标签与置顶导航卡**全量采用纯英文机构简报**（严禁混入中文汉字），Row 1 通栏跨语言按钮（`🌐 EN ➔ 🤖`）首次点击后按波次快照（`saveChannelWaveSnapshot`）1:1 精确转译并**自动订阅该赛道频道自动转译镜像**（`users.ai_mirror_enabled` / `fin_mirror_enabled = 1`），后续每次频道快讯与定时早晚报经 `broadcastChannelWaveMirror` 自动将 1:1 译本推至已订阅非英语用户私信（跳过同波次已收 VIP DM 避免重复打扰，并尊重 DND 与 `mirror:toggle:` 一键暂停/恢复）。
2. **原始权威外链隔离**：卡片与正文阅读链接须指向原始权威信源或站内付费解锁视图，严禁在免费导流卡片中直接暴露无付费墙主站直链。
3. **合规内容与零夸大承诺**：
   - 严禁加入破解软件、盗版或灰色软件板块；工具生态聚焦合规的「24h 飙升榜」、「零门槛神器」、「免费平替（Free Alternatives）」、「实战模板」与「硅谷大V（X 图文/视频直呈）」。
   - 严禁虚假承诺（如「0 延迟」、不可持续的「每日必更 20+ 工具」等），表述须与真实同步频率一致。
4. **无遮罩统一积分确认解锁与推文/工具纯付费隔离 (`openArticleForUser` & `unlock:`)**：
   - **全资讯统一积分制（`category IN ('news', 'finance')`）**：频道实时快报（`rt_` / `finrt_`）、无遮罩扩展标题清单（`vip_` / `finvip_`）、私信精选（`art_` / `fin_`）、AI/财经资讯库及搜索全部取消 `░░░░` 标题遮罩，**一律开放每日签到积分解锁**（`10` 积分/日；`💎` 付费 AI / `🏦` 财经 `2` 积分/篇 · `⚡` 普通 AI `1` 积分/篇 · 同日复看 `0` 积分）。取消人为 `2+5` 篇数壁垒，以实时剩余积分（`pointsLeft >= cost`）作为唯一消费上限。
   - **显式二步确认闭环（防静默扣分）**：
     - 对应赛道有效 VIP（AI 认 `isUserAiVip`，财经认 `isUserFinVip`）**直接秒开，零确认弹窗、零积分扣减**；
     - 非对应赛道 VIP 首次打开未解锁文章时，严格按 **① 未签到写入 `pending_article_id` 并引导签到 → ② 已签到发送 `sendCreditUnlockConfirmDm` 展示消耗/前后余额及 `unlock:<id>` 按钮 → ③ 点击后原子写入 `daily_reads`、弹出扣分 Toast、原位 `editMessageText` 更新消费回执并下发正文与底注** 执行；`artpage:` 翻页校验禁止跳过解锁确认。
     - `isAdmin` **绝不**豁免 VIP 或积分校验。
   - **推文与工具严格纯付费（`celebrity` / `tools` / `freebies` / `consumer_ai` / `playbooks` / `prompts`）**：
     - 仅保留 **1 个免费样板**（`xfeed:0`、`tools` TOP 10、`freebies`/`consumer_ai` 末位样板；经频道 `vip_` 深链进入时因 `isVipLink: true` 同样不放行）；其余全部强锁为 AI VIP 专属，**即使账户满积分也无法兑换**，锁定卡片（`sendStrictVipFeatureNotice`）严禁附带签到领积分误导按钮。
   - **状态哨兵与深链单测注意**：`handleCheckinAction` 与 `lang:` 回调处理 `pending_article_id` 时须跳过 `__` 前缀非文章哨兵（如 `__search_ai__` / `__search_fin__`）；因 `rt_` 深链按 `payload.slice(3)` 解析，编写测试 mock ID 时勿重复加 `rt_` 前缀。
5. **推文 (`celebrity`) 每日动态择优、自适应卡片与图视频必呈铁律**：
   - `celebrity` 推文（含 `curator_engine.py`、`scripts/telegram_sync.py`、`broadcaster.js`、`bot.js` `sendXFeedCardDm`）**严禁固定白名单模板或无条件按时间盲排**：每日按 **视频/多图载体权重 + 真实互动量 + AI 核心技术干货 + 24h 新鲜度** 动态筛选最优条目，剔除政治/Meme 脑腐号及虚构占位指标（如 `186.5k`/`152.0k`），并完整透传 `media_urls` → `inline_images` 与 `video_url`；`src/broadcaster.js`（`isLowValueCelebrityArticle`、`scoreCelebrityArticle`）须与 Python 端保持规则对等：使用 `model\s+weights`（禁裸词 `weights` 误放 `"lifting weights"`），非 VIP 强制命中 `CELEB_STRICT_AI_RE`，拦截无效路由句柄、Elon 纯非 AI 帖、披露广告、跨空行 `[\s\S]{0,400}` `Try it:`、`is now available on <brand>!`、`take your ai ... creation further`、`right inside your ai workflow!`、`hubs.li/`/`amzn.to/`、`utm_source=x`、`lowest price in/on the market`、隐性 Crypto/Web3、订阅折扣（`save up to \d+% on ... plans`）、品牌有奖挑战赛（`global ... challenge is now online` / `prizes? up to` / `\d+ prizes? in total` / `\$X in cash prizes` / `grand prize` / `worth of creative credits`）、独立 `Try it: https://`、比价广告（`we compared standard prices at \d+ places`）、`#waitlist`、`$TAO`/`#Bitcoin`/`undervalued ai trade`、QR 诱导（`send it to claude/chatgpt/gpt now, or delete it forever` / `qr = full skill`）及低赞播比（`>=1500` 播 `<=3` 赞且赞播比 `<0.0025`）；改动后须通过 `node --test tests/core.test.mjs` 并同步执行 `wrangler deploy` 与 `wrangler deploy --env finance`；
   - Telegram 内走 `formatTweetCardHtml` 依据真实多媒体载体与内容动态生成头部徽章（`🎬 X 视频实测` / `🖼️ X 多图拆解` / `📸 X 现场图文` / `🚀 X 重磅实战` / `🧠 X 前沿洞察`），经 `deliverTweetMediaAndCard` 直出 MP4 原生视频（`sendVideo`）、高清图片（`sendPhoto`）与多图相册（`sendMediaGroup`），严禁套用长文模板输出 `▍深度正文` / `▍FULL REPORT` 或出现豆腐块 `𝕏`（`\uD835\uDD4F`）；
   - `scripts/telegram_sync.py` 在 `transform_item_for_worker()` 入库前须先调用 `sanitize_editorial_text_fields()`，结合 `is_low_value_roundup_or_promo()` 与 `is_blocked_syndication_target()` 拦截汇总快报（如 `FirstFT:`）及高噪渗透/付费墙语料；离线清洗 D1 `articles` 文本后须同步执行 `DELETE FROM article_translations` 失效旧译文缓存。
6. **正文零图片来源、逐段清洗与财经 `fn_` 前缀**：
   - 频道、私信卡片（`src/formatter.js` `stripInlineImageCreditsAndNoise`）与 Reading Hall（`src/reader_page.js` `renderParagraphsHtml`）必须彻底去掉中英文内联图片来源（`图片来源：`、`Image source:`、`[Image Credit: ...]` 等）、Motley Fool 内联软文（`Missed Nvidia in 2009?...`）与 `THE DECODER+` 付费尾巴；
   - **逐段清洗守则**：正则压缩多空格（`.replace(/\s{2,}/g, " ")`）只能在 `.split(/\n+/)` **之后逐段执行**，严禁对整篇多段文本先行压缩导致换行分段丢失；
   - 离线删除/清洗远端 D1 财经条目时必须带齐 **`fn_`** ID 前缀（如 `fn_13d4b1ec202789a8`）；就地 `UPDATE articles` 修正误译 `title_zh`/`summary_zh` 后亦须同步 `DELETE FROM article_translations WHERE article_id IN (...)` 失效旧多语缓存，并复核 `remaining_poisoned = 0`。

---

## 4. 双轨视觉隔离、独立翻译池与商业定位边界

1. **频道内容定位与受众边界**：频道内容始终聚焦 **前沿 AI + 宏观经济财经（15 语种）**，免 KYC USDT（Base/TRC20）仅为跨境无门槛支付工具；严禁擅自将选题改写为币圈交易信号，或擅自缩减既定多语种与独立定价策略。
2. **汇总卡封面隔离与双轨成套横幅**：
   - 任何多条汇总卡片（`VIP Briefing` / `Channel Digest` / `Live Flash` / `/today` / `/finance`）**严禁**抽取第 1 篇新闻的 `cover_image` 充当封面（防止高管竖屏自拍等单篇配图误作频道头图）；仅单篇 1 对 1 DM 精读（`sendArticleDm`）可使用经清洗校验的 `article.cover_image`。
   - 汇总卡固定使用托管于 `/images/` 的单轨独立配套横幅（`tg-banner-ai-v4.jpg` 底部仅标 `AI TECH RADAR`；`tg-banner-finance-v4.jpg` 底部仅标 `MACRO & FINANCE RADAR`），严禁复用混标页脚横幅；视觉迭代时必须保持双轨**画风、构图与版式对称**；文案层须在 `<blockquote>` 轨道头、`formatEditorialListItem` 轨道标记与独立分隔线中明确区隔 AI 科技与宏观财经。
3. **`sendPhoto` 可见字长预算与渐进控长 (`getVisibleHtmlLength` & `fitTitledDigestForPhoto`)**：Telegram `1024` 字符 Caption 上限按**剥离 HTML 后可见字符数**计算，严禁裸切原始 HTML 标签。由于纯裁减扩展条目仍可能因 5 条英文长标题超出上限（退化为纯文本且裸 `.jpg` `link_preview` 经常不渲染），多条汇总卡（`buildPublicDigestMessage`、`buildFinanceScheduledMessage`、`buildFinanceBreakingFlashMessage`）统一经 `fitTitledDigestForPhoto` 在必要时按词边界逐级收紧可见标题上限，确保 `<= 995` 可见字符走原生 `sendPhoto` 必现头图。
4. **独立翻译密钥池 (`TELEGRAM_TRANSLATE_KEY`) 与 `v1 /interactions` 自动同步**：13 语按需翻译（`src/translator.js` 的 `getTranslateApiKeys(env)`）优先并轮换逗号分隔 `TELEGRAM_TRANSLATE_KEY` 池，仅在配额/限流/鉴权异常时切换下一 Key，严禁混用主站 `GEMINI_API_KEY`；统一调用 `POST /v1/interactions`（`x-goog-api-key` + `Api-Revision: 2026-05-20` + `store: false` + `response_format`），模型链经 `getGeminiModelChain(env)` 从共享 D1 `system_state.gemini_model_config` 读取（`/internal/sync` 自动下发、5 分钟隔离缓存、遇 `404` 运行期熔断），`wrangler.toml` 设 `GEMINI_MODEL = "auto"`。

---

## 5. 路由端到端单测、密钥对齐与独立部署契约

1. **核心 HTTP 路由端到端单测**：每次修改 `src/*.js` 后，**必须**在本目录执行 `node --test tests/core.test.mjs` 确认全绿，再运行 `npx wrangler deploy`（或 `.\node_modules\.bin\wrangler deploy`）。`tests/core.test.mjs` 除工具函数外，必须通过 `worker.fetch(new Request(...))` 覆盖核心 HTTP 路由（尤其 `/internal/sync` Bearer 鉴权与 `request.json()` 解析、Webhook 分发），严禁只测纯辅助函数放行 500 回归。
2. **密钥命名隔离与跨 Worker D1 协同**：AI 主 Worker (`SYNC_SECRET` ↔ GitHub `TG_SYNC_SECRET`) 与财经 Worker (`macro-finance-radar-bot`) 密钥彼此独立；主 Worker `/internal/sync` 落库后向共享 D1 写入 `pending_finance_trigger` 队列并由财经 Worker `*/1 * * * *` Cron 60s 内自主消费触发，同时借版本化的 `AUTO_BRANDING_TAG` 在 Cron 内单次自愈刷新频道标题/头像与置顶导航。变更 Secret 或推送后须实查 `npx wrangler secret list [--env finance]` 与 D1 状态（详见 `.agents/skills/telegram-bot-ops/SKILL.md` §5–§6）。
3. **非自动部署边界**：根目录 `.github/workflows/update_and_deploy.yml` 对 `cloud_automation/**` 配置了 `paths-ignore` 且仅推送新闻数据，切勿以为 `git push` 会自动上线 Worker 代码。
4. **Wrangler 临时目录卫生**：严禁将 `.wrangler/tmp/` 等构建临时产物提交入库，统一由根 `.gitignore` 的 `.wrangler/` 规则拦截。

---

## 6. Mini App 阅读大厅物理隔离、零弹窗与 HMAC 鉴权契约 (`src/reader_page.js` & `src/webapp.js`)

1. **物理隔离官网（零外跳）**：阅读大厅（`src/reader_page.js` + `src/webapp.js`）必须由双 Worker 原生直出（`/reader`、`/reader.js`、`/api/webapp/*`），**严禁**托管于公开官网 `public/` 目录或在阅读器内保留官网/原文外跳按钮；本地图片一律经 `/api/webapp/img?p=images/...` 代理（阻断 `..` 路径穿越并回退 `cdn.jsdelivr.net` → `raw.githubusercontent.com`）。
2. **零重复 ToS 弹窗与单轨阅读器严格分离**：因 Telegram 对内联 `web_app` 按钮与频道 Direct Link 强制反复弹出条款确认框，**保持 `TG_WEBAPP_SHORT_NAME = ""`**，频道与私聊单篇走 **0 弹窗原生直读**（`paginateArticleBody` 单页上限提高至 `3100` CJK / `3300` EN，最多 `28` 段）；阅读大厅仅绑定各自 Bot 左下角常驻菜单按钮（`registerBotMenuButton` / `setChatMenuButton`），且**按 Bot 严格分离**（AI Bot 仅设 3 页签：`AI 资讯 / 硅谷大V / 24h 工具`，严禁混入财经；Finance Bot 仅直出财经流并隐藏页签栏；跨轨 `/api/webapp/article` 与 `/api/webapp/unlock` 一律返回 HTTP `403`）。
3. **严格 `initData` HMAC-SHA256 鉴权、VIP 角标与发布时间戳 (`reader.js?v=5`)**：所有 `/api/webapp/*` 路由（含 `/feed`、`/article`、`/checkin`、`/unlock`、`/lang`）按当前 Worker 自身的 `TG_BOT_TOKEN` 验签，未鉴权或跨 Bot 伪造统一返回 `401`；未解锁严禁泄露正文，大 V 与工具榜维持单样板脱敏与 VIP 硬锁（feed 透传 `vipUnlocked`，前端明确区分 `👑 VIP` / `🎁 样板` / `🔒 VIP`）。阅读器列表卡片与正文头部统一经 `formatCardTime` + `.hall-card-time` 显示用户本地时区 `MM-DD HH:mm` 及相对时间（3h 内高亮，`/reader.js?v=5` 强刷缓存）。
