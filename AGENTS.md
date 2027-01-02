# AI News Radar - 核心架构与质量工程守则 (Root Project Rules)

> 本文件为 Antigravity Agent 在本仓库的**网站主体与全局质量准则**（严格控制在 24 KB 规则上限内，确保零截断完整加载）。
> 按三大业务域拆分为子代理作用域规则：**网站前端与采集**（`public/AGENTS.md`、`crawlers/AGENTS.md`）、**电报推送**（`cloud_automation/telegram_bot_worker/AGENTS.md`）、**交易系统资讯池推送**（`scripts/AGENTS.md`），详见 §10 路由表。

---

## 1. 信源隔离与真品保真原则 (Source Integrity & Anti-Pollution)

1. **零异源通讯社污染**：严禁将第三方通讯社（如 Reuters）电讯稿摘要拼接到另一主流媒体（如 Bloomberg）正文中；跨信源兜底（`fetch_cross_grounding_facts`）必须正则切除 `By ... (Reuters) -`、`BEIJING (Reuters) -` 等署名前缀。
2. **零悬空截断与原厂实录忠实**：正文段落末尾严禁出现 `such as ...`、`including ...`、`and other ...` 或悬空省略号 `...`；段落须标点完整；主流特稿必须忠实保留第一现场原文字句，严禁用粗糙合成段落替代。
3. **真实原厂配图与零无关库存假图**：权威报道严禁误配具象库存假图（如 Unsplash `photo-1620712943543`）；`fetcher.get_smart_cover_url()` 始终返回 `None`，缺省仅回退 `/images/og-default.jpg` 或纯排版卡。付费墙信源须经二级穿透提取高清原图本地托管至 `/images/...`。
4. **零图片注释、推广杂质与译名/数量级自愈**：严禁将配图注释（Caption）、摄影机构署名（`Photo by ...`、`新华社发`、`视觉中国供图`）及邮件订阅尾巴（`Get the most important tech news...` 等）混入正文，须经 `clean_article_paragraphs` 净化；正文内联图片来源（`图片来源：`、`Image source:`、`[Image Credit: ...]` 等）严禁留在正文中：须经 `extract_and_strip_image_credits` **在 Telegram 端彻底去掉，在网站端迁至 `image_caption`/`<figcaption>` 展示**；中文化须经 `language_sentinel.fix_zh_brand_and_scale_errors()`（纠偏 `Anthropic`→`人类`、`Claude`→`克劳德`、`Gemini`→`双子座`、`$N billion`→`N*10亿美元`），财经译名/英文字段纯度细则见 `scripts/AGENTS.md` §3。
5. **URL/Slug 规范化与检索安全**：提取 URL slug 必须先 `re.sub(r'^-+|-+$', '', slug)` 剔除首尾连字符与特殊符号；严禁将带前导 `-` 的原始 slug 拼入搜索引擎查询（防触发负向排除符自锁）。
6. **零付费墙试读、汇总快报与缓存防投毒**：严禁入库试读/计次提示（`You've read X of Y`）、反序反爬乱码、汇总早报、付费软文、原生广告及 `/news/newsletters/`（细则见 `crawlers/AGENTS.md` §1.5，SSOT `crawlers/content_filters.py` + 断言 24）；严禁缺失容器时裸抽全页 `<p>`；缓存必经 `is_cached_article_valid` 复检，污染项经 `scrub_poisoned_news_item` 原子清洗（`.cls-` 与 `\U0001D54F` 清零）。
7. **电讯整词校验与禁徽标/头像**：二级穿透必经 `is_article_relevant_to_title`（≥50% 整词双校验，`ft` ≥55%）；禁收头像、`380px` 模糊图、白边 Logo 与单色横幅（`>=440×240`），无图回退 `/images/og-default.jpg`。
8. **社媒长推文无损补全**：X/Twitter 落入 110–295 字符或含断尾/`t.co/` 链接须经 FxTwitter（自动探测代理 `7897`/`7890`，并发 `≤6`）或 Apify `noteTweet` 补全并重算置顶；`language_sentinel.py` 严禁硬切片原文。
9. **社媒反广告、单号限流与 AI 实质红线**：非 VIP 推文经 `is_low_value_or_promo_tweet`（对齐 Worker `isLowValueCelebrityArticle`）剥离 `#标签`/`@提及`/URL 后检验整词 AI 相关性（用 `model\s+weights`，禁用裸词 `weights`），拦截赞助、折扣/有奖挑战/QR 诱导、抽奖、`$TICKER`、`hubs.li/`、跨空行 `Try it:`/`is now available on`/非 VIP SaaS CTA、隐性 Crypto 及低赞播比（`>=1500` 播 `<=3` 赞且赞播比 `<0.0025`）；`grouped.viral_posts` 须经 `main._cap_viral_by_author()` 单号上限 2 条。
10. **工具发现与真实时效轮换**：`daily_tools_radar.py` / `fetcher.py` / `tool_fusion.py` 统一走 `is_banned_tool_repo()`（拦书单/面试/路线图，放行 `>=500★` 可执行 Skills/Plugins/MCP/GameDev 包）并经 `_clean_english_desc()` 保纯英文；**严禁**在周榜爬虫中用 `datetime.now()` 冒充 `created_at`/`pushed_at`，必须存真实 `repo_created_at` 与 `first_seen_at`，`🚀 新晋黑马` 仅限建库 `<=30d`，由 `rank_radar_stream()` 的 `compute_tool_freshness_tier()`（`T2/T1/T0`）防老库长期霸屏。

---

## 2. 单页看板（SPA）交互与语义防伪 (SPA Navigation & Microdata)

1. **弹窗优先**：各分类页签（`#news`、`#celebrity`、`#tools`、`#videos`、`#prompts`）点击卡片须优先呼出站内 AI 分析弹窗（`openAiNewsModal` / `openToolDetailModal`），严禁强制硬跳转打断翻页与滚动上下文。
2. **三池历史穿透**：弹窗检索池必须同时覆盖 `cachedData`、`_volumeCache`（已加载分卷）与 `cachedArchiveData`，确保深层历史翻页 0ms 秒开、零 404。
3. **404 智能救赎与防循环**：`public/404.html` 将未静态化直链重定向至 `/#news?open={id}&from=404`（含 `/zh/`、`tools`）；`openAiNewsModal`/`openToolDetailModal` 内存未命中须经 `findArchiveItemAcrossVolumes()` 检索 `vol_*.json`，命中 `from=404` 或 `?open=<id>` 时严禁回跳原静态路径（详见 `public/AGENTS.md` §1.3）。
4. **Microdata 语义归位与防假正文**：`tool_news_publisher.py` / `content_publisher.py` 中 `itemprop="articleBody"` 仅能声明于正文容器 `<div class="article-body">`，严禁标在摘要或 `<ul>/<ol>` 列表上；`public/js/app.js` 降级提取器须拦截纯列表或无 `<p>` 容器，防止要点列表冒充深度正文。

---

## 3. 静态分卷架构、双轨同构与 SEO/GEO (Chunking, Sync & SEO)

1. **按需分卷加载**：历史内容按分类切片 96 条/卷（`vol_{N}.json`），按页加载，严禁回退为单体大归档拉取；Page 1 须由 `cachedData.grouped[tab]` 0ms 直出。
2. **公共数据体积红线**：`public/data/latest_news.json` 必须严格 ≤ 850 KB（CI 断言 14 阻断），剔除与 `paragraphs` 重复的 `article_content_en` 等冗余字段。
3. **后端主库第一源与双轨兜底**：服务端静态编译（`tool_news_publisher.py`、`content_publisher.py`）必须以完整后端主库（`data/latest_news.json`、`data/master_archive.json`）为第一数据源，严禁倒挂读取前端精简版 `public/data/latest_news.json`；正文渲染须优先读完整长文，为空时无缝降级拼接 `paragraphs` / `paragraphs_zh`。
4. **全容器原子同步与精简库重建**：更新/回填条目后必须先按 `id` 与新闻规范化标题去重，同步刷新 `data/latest_news.json`、`master_archive.json`、`archive_news.json` 与 `vol_{N}.json`，再显式按前端白名单重建精简版 `public/data/latest_news.json`（≤ 850 KB，剔除 `items`/`celebrity`/`leader_opinions` 与重复 `ai_analysis`/`article_content*`，并保留 `HEAD` 的 `grouped.viral_posts`——常不存在于后端 `data/latest_news.json`），对齐正文字段后跑哨兵与发布器。**归档全保留 vs 推送 ≤24h 双轨隔离**：全量历史合规稿件必须保留于网页/归档与 D1 供查库（严禁按年龄删库），但所有系统推送流（`finance_signals_feed.json`/`.jsonl`/`local_okx_signals.json` 与 TG 快讯/补位）须严格限定 `<= 24h`。
5. **首页零割裂与双轨同构**：
   - **幂等 SSR 容器替换**：`content_publisher.py` 注入 `stream-news/videos/prompts/tools/arxiv` 严禁依赖一次性注释占位符，须使用基于边界锚点的无状态全覆盖替换。
   - **水合时间戳强校验**：`public/js/app.js` 复用 SSR DOM 前必须校验 `ssrUpdated && data.updated_at && ssrUpdated === data.updated_at`，版本变更立即强制 `renderUI()`。
   - **底部三列等高切片**：栅格定高容器须与卡片数量耦合——实战视频回溯 24–48h 取满 4 张、紧凑提示词取满 8 张、深度工作流取满 3 张，消除底部留白断崖。
6. **24h 时效优先与 SEO/GEO 闭环**：
   - 快讯流严格按 `raw_published_at` 倒序固化近 1–6h 突发资讯；每条快讯 `<article>` 声明 `itemscope itemtype="https://schema.org/NewsArticle"` 及 `headline`/`datePublished`/`dateModified`。
   - 首屏英雄图 `<head>` 动态注入 `preload` + `fetchpriority="high"`；媒体容器显式声明宽高比实现 `CLS = 0`；静态发布后同步推送 IndexNow。

---

## 4. 前端图片直连与破损自愈 (Direct CDN & Fallback)

1. **自托管直连，禁用海外反代 (Rule 4.1)**：站内图片统一经 Firebase CDN 自身路径（`/images/...`）或源站官方 CDN（如 `i.ytimg.com`）直连，严禁使用 `wsrv.nl` 等不稳定第三方代理。
2. **破损容器彻底隐藏**：所有 `<img>` 的 `onerror` 必须在加载失败时隐藏父容器（`this.closest('a')?.style.display='none'`），绝不留空置白框。

---

## 5. 质量门禁一票否决制 (CI Quality Gate)

- 所有变更须 100% 通过 `verify_code_integrity.py` 与 `test_data_quality_gate.py`（**24/24 `✅`**；若含断言 10 `::warning` 会跳过 11–24，须补齐截断源或经 FxTwitter/`vxtwitter` 确认标 `_fxtwitter_verified: True` 并对齐 `full_text_zh` 多段换行后重跑）。调试门禁失败时须先只读调用 `run_quality_gate_assertions(payload)`，禁盲跑 CLI 触发 `auto_heal_dataset()`（会跑 `language_sentinel` 覆盖手工 `title_zh` 并全量重编 4,500+ 页）；断言 9 使用行首锚定正则校验真实 Git 冲突标记（防单行 JSON 误报）；时效单测禁硬编码日期。

---

## 6. 防回退、类型安全与极速检索 (Zero Regression & Fast Index)

1. **Python 3.12 平权**：新建/修改 `.py` 头部必含 `from __future__ import annotations`，类型符号 100% 从 `typing` 显式导入。
2. **三级验证**：改公共模块后依次执行 `python -c "import <模块>"` → `python content_publisher.py`（内置 `tool_news_publisher`，禁串行双跑）→ `verify_code_integrity.py` & `test_data_quality_gate.py`。
3. **CI 护盾与原子写盘**：核心脚本 `__main__` 须有顶层自愈护盾；`data/*.json`、`public/data/*.json`、`vol_*.json`、`*_cache.json` 保持 `separators=(',',':')` 并先写 `.tmp` 再 `os.replace()`。
4. **100 MiB 红线与 72h 性能守恒**：`master_archive.json`/`archive_*.json` 剥除原始草稿并强制 `<=85 MB` 自动修剪；`save_news()` 对 `>72h` 归档复用译文，禁重复阻塞重译；已标 `_art_extracted` 禁单线程重爬。
5. **Gemini `v1 /interactions` 与密钥隔离**：`genai.Client`（`>=3.8.0`）必设 `HttpOptions(timeout=...)` 并调用 `v1 /interactions`（`store=False` + `Api-Revision: 2026-05-20`）；`generate_content_with_failover()` 强制 `max_total_s=55.0`；模型链由 `sync_gemini_models.py`（24h TTL）探活写 `data/gemini_models.json`（CI `GEMINI_MODEL=auto`，同步 Worker D1，`404` 熔断）。CI 保持 `timeout-minutes: 40`、`SKIP_CONTENT_PUBLISH=1` 与步级 `timeout 18m/3m/7m`。独立子系统（`finance_news_pipeline.py`）专属密钥（`FINANCE_API_KEY`）**严禁**借用主站池，新脚本须在 `.gitignore` 放行。
6. **检索安全与自动同步闭环**：禁 `Select-String`/`git grep` 扫 `data/` 或 `public/data/`（批洗用 `python -u`，多行 Python 用 `@' ... '@ | python -`；注意容器不对称：`data/archive_news.json` 顶层为 `{"items":...}`，`public/data/archive_news.json` 与 `data/finance/archive_finance_news.json` 为 `list`；`language_sentinel.fix_zh_brand_and_scale_errors()` 返回 `(str, list)` 元组；`_clean_public_item`/`_clean_archive_item` 嵌套于 `main.save_news()`；`master_archive.json` 保持紧凑单行 JSON）。**任何改动推送前自动执行**：`python tools/fast_index.py --sync` → 精炼更新相关 `AGENTS.md`（`<=24 KB`）与 `docs/CODE_INDEX.md` → `python tools/verify_code_integrity.py`。

---

## 7. 防御性归因与门禁固锁 (Defensive Accountability)

1. **拒绝甩锅外部信源**：付费墙、图注、署名、非标 URL 属公网常态；任何解析/排版泄漏一律归因为内部解析与卫语句缺失。
2. **缺陷代码化固锁**：每修复一类异常，须同步将防御逻辑固化进爬虫/前端解析器及 `tests/test_data_quality_gate.py` 或 `tools/verify_code_integrity.py`，杜绝回归。

---

## 8. 模型版本泛化与跨语言纯正性 (Evergreen Model Abstraction)

1. **零硬编码易碎微版本号**：工作流、提示词库、指南与通用标签中，非官方专属依赖严禁硬编码易过时微版本号（如 `Claude 3.7/3.5 Sonnet`、`GPT-4o`、`DeepSeek-V3`）。
2. **能力梯队通用映射**：
   - 编程/Agent：`主流编程大模型通用 (Claude / GPT / DeepSeek 系列)` / `Universal LLMs (Claude / GPT / DeepSeek)`
   - 协议/智能体：`Claude 系列 / 支持 MCP 协议的智能体` / `Agents with MCP Protocol Support`
   - 本地/开源推理：`DeepSeek 系列 / 本地开源推理模型` / `Open-Source Reasoning LLMs`
   - 复杂逻辑推导：`主流长思维链 / 复杂推理大模型` / `Frontier Reasoning LLMs`
   - 默认通用：`主流大语言模型通用` / `Universal SOTA LLMs`
3. **英文镜像纯正性**：英文静态页与客户端须采用原生英文能力描述，严禁截断中文导致破损半截括号。

---

## 9. 线上即时交付、纯现金变现与资产防回退 (Deployment, Cash & Asset Guard)

1. **即时推送交付铁律**：凡修改前端、模板、`monetization.js`、配置或外链，本地门禁通过后严禁滞留工作区，须立即推送 `origin main` 并以“生产环境已生效”为完成标准。
   - **云端优先与最小化本地构建**：全网抓包与 Gemini 总结优先由 `.github/workflows/update_and_deploy.yml`（`[crawl]`）在无代理云端完成；改爬取/渲染源码须走导包 + 发布器 + 双门禁后再 `tools/safe_sync.py` 上线；若仅改 CI、规则/技能、索引或 `cloud_automation/**`，**严禁**本地重编译 2,300+ HTML（`tool_news_publisher.py`），改用精准单测 + `verify_code_integrity.py` 并以 `[skip ci]` 推送；`public/` 或 `data/` 变更若需即时生效至 `ainewsradar.xyz`（由 `update_and_deploy.yml` 调 Wrangler 部署），须**不带** `[skip ci]` 推送并核查 Actions Run 状态（Windows 参数/CI 排障细则见 `.agents/skills/firebase-deploy-and-cache/SKILL.md`）。
   - **禁以 CI 容错绿灯替代验收**：凡含 `|| echo` 或顶层 `sys.exit(0)` 的云端同步步骤（如 `telegram_sync.py`、`wrangler secret put`），严禁仅凭 CI 通过或 `/health` 宣告生效，必须实查线上 D1/Secret/域名产物；清理 D1 污染行且恰逢旧 CI 并发同步时，须在推送后复查 `remaining_poisoned = 0` 防旧快照回流。
   - **Cloudflare Pages 20,000 文件上限**：`tool_news_publisher.py` 固定上限 `MAX_STATIC_NEWS_PAGES=800`（仅裁剪静态 HTML，严禁删 `master_archive.json`/`vol_*.json`/D1），`tools/generate_thumbnails.py` 跳过 `fin_` 与 TG/系统前缀缩略图（保留 `og-default.webp`）；双部署流前置 `CF_FILE_COUNT` 校验（≥18,500 告警，>20,000 阻断）。排障细则见 `firebase-deploy-and-cache/SKILL.md` §5。
   - **异步任务与 CI 自跟进闭环**：凡发起推送部署、CI 运行或长耗时后台任务，严禁“发出等待提示即停止”或等用户追问“是否已完成”；须借助 `schedule` 单次唤醒或后台任务完成通知持续跟进（未完成则继续续订提醒，失败则立即排查修复），直至拿到 `completed/success` 与线上 `https://ainewsradar.xyz` HTTP `200` 实测结果后一次性闭环汇报。
2. **纯现金变现与多品类聚合**：仅接入支持直接现金提现（银行卡、Wise ACH、支付宝、PayPal 等）的返佣/广告联盟，**绝对严禁**代金券/积分/站内 Token；优先依托聚合联盟或自动展示网络覆盖多品类，严禁推荐对新站/`.xyz` 域名存在黑盒机器秒拒的平台（如 Impact）。
3. **零 Monetag 与核心静态资产固锁**：全站彻底下线并阻断 Monetag 广告/跳转/弹窗；`content_publisher.py` 与 `tool_news_publisher.py` 严禁输出任何 Monetag 标签；确保版本化核心样式/脚本（如 `/css/style-v735.min.css`、`/js/app-v746.min.js`）完整存在并受 `tests/test_data_quality_gate.py` **断言 22** 强校验。
4. **免锁防回退置顶同步 (`tools/safe_sync.py`)**：严禁手动执行易死锁 git 拉推，统一由 `python tools/safe_sync.py "<commit msg>"`（可选 `--allow-stale-data`，支持 `-h`/`--help`）自动清锁、探测代理、校验 `updated_at` 并变基推流；若本地代理 `127.0.0.1:7897` 致 `git` 报 `curl 28`/`bad pack header`，改用 `git -c http.proxy= -c https.proxy= fetch|push origin main`；若慢速审计/构建期间远端 `[crawl]` CI 已推进 `origin/main`，**严禁**用 `--allow-stale-data` 覆盖新数据，须先 `git checkout HEAD -- data/ public/` 并 `git pull --rebase --autostash origin main` 接管最新快照后再重洗，推送后以 `git show HEAD:public/data/latest_news.json` 复核。
5. **生产域名现场抓包复核**：前端或关键数据交付后须实测访问主站 `https://ainewsradar.xyz`（Cloudflare Pages 无限流量，验收唯一准绳；`ai-radar-news.web.app` 仅作 Firebase 备用），确认 HTTP `200`、最新 `updated_at` 与新资产可读（具体探活与 Cloudflare 缓存细节见 `public/AGENTS.md` §4 与 `firebase-deploy-and-cache/SKILL.md`）。

---

## 10. 作用域规则、技能与索引路由表 (Scoped Rules, Skills & Index Map)

| 作用范围 | 文件路径 | 用途与触发场景 |
| :--- | :--- | :--- |
| **网站 · 信源爬虫作用域规则** | `crawlers/AGENTS.md` | 44 个隔离爬虫契约（`editorial_dom.py` 图片字节门禁与各权威信源固锁） |
| **网站 · 前端与静态页规则** | `public/AGENTS.md` | SPA/移动端双轨同构、弹窗三池穿透、不公开独立栏目规范、CDN 直连与变现/主题防回退 |
| **电报推送作用域规则** | `cloud_automation/telegram_bot_worker/AGENTS.md` | 双轨视觉隔离、统一横幅与可见字长、翻译密钥池、路由单测、媒体分散与 `wrangler deploy` |
| **交易系统资讯池推送规则** | `scripts/AGENTS.md` | Schema `1.1`、`FINANCE_API_KEY` 隔离、A+B `--local-lite` 零图降级、同源对齐、`<=24h` 信号窗与 `finance_fast_wire.yml` |
| **极速索引技能** | `.agents/skills/codebase-fast-index/SKILL.md` | `tools/fast_index.py` CLI 检索指南（符号/信源/模糊/数据/规则/层级查询） |
| **联盟展示与主题技能** | `.agents/skills/affiliate-ui-and-theming/SKILL.md` | `monetization.js`、`page_theme.js`、光学混合商品卡与 Light/Dark/Auto 同步规范 |
| **部署与缓存排障技能** | `.agents/skills/firebase-deploy-and-cache/SKILL.md` | Cloudflare Pages / Firebase 配额清理、CDN 缓存分层与旧数据回退排查 |
| **Telegram Worker 运维技能** | `.agents/skills/telegram-bot-ops/SKILL.md` | Cloudflare Worker + D1 部署、单测、频道初始化与 `telegram_sync.py` 操作手册 |
| **自动化符号与文件索引** | `tools/CODEBASE_INDEX.md` + `tools/codebase_index.json` | AST/ESM 全量符号、47 信源（44 爬虫+3 平台）、Telegram Bot 与脚本索引 |
| **架构与数据契约索引** | `docs/CODE_INDEX.md` | 系统数据流图、实体字段契约、跨文件 SSR/CSR 符号依赖矩阵 |
