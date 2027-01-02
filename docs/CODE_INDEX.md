# AI News Radar 核心架构、数据契约与符号依赖索引 (Architecture & Data Contract Index)

> **版本**：v7.5  
> **适用范围**：AI News Radar 全栈系统（采集、44 隔离爬虫 + 3 平台、Gemini 5-Key 容灾研判、SSR/CSR 双轨渲染、Cloudflare Pages 主站 + 独立双轨 Telegram Bot Worker/隔离 Mini App 阅读大厅 + 独立财经内参/OKX 信号接口 + 24 项 CI 硬门禁）  
> **关联索引**：自动化符号与全量信源注册表见 [`tools/CODEBASE_INDEX.md`](../tools/CODEBASE_INDEX.md)；全局与三大业务域子代理守则见网站主体 [`AGENTS.md`](../AGENTS.md) / [`crawlers/AGENTS.md`](../crawlers/AGENTS.md) / [`public/AGENTS.md`](../public/AGENTS.md)、电报推送 [`cloud_automation/telegram_bot_worker/AGENTS.md`](../cloud_automation/telegram_bot_worker/AGENTS.md)、交易系统资讯池推送 [`scripts/AGENTS.md`](../scripts/AGENTS.md)

---

## 一、 系统架构分层与数据流向图

```mermaid
flowchart TD
    subgraph DataProducers ["1. 数据采集与隔离爬虫层 (Producers · 47 信源)"]
        A1["apify_crawler.py - X (Twitter) 增量抓取"]
        A2["viral_video_engine.py - YouTube / TikTok"]
        A3["fetcher.py + crawlers/*_crawler.py (44 个隔离信源爬虫 + editorial_dom.py)"]
        A4["daily_tools_radar.py + free_alternatives_crawler.py - 24h 工具与平替"]
    end

    subgraph DataProcessors ["2. 聚合研判与质检清洗层 (Processors & Sentinels)"]
        B1["main.py - 编排聚合与原子持久化"]
        B2["curator_engine.py / topic_cluster.py - 5-Key Gemini 容灾与头条研判"]
        B3["language_sentinel.py - 语言纯度与双语隔离哨兵"]
        B4["processor.py / article_extractor.py - 正文提取与机翻清洗"]
    end

    subgraph DataStorage ["3. 分级存储体系 (Data Stores)"]
        C1[("data/latest_news.json - 完整后端主库 (第一数据源)")]
        C2[("data/master_archive.json / archive_news.json - 全量归档")]
        C3[("public/data/latest_news.json (<=850KB) + archive/*/vol_N.json")]
    end

    subgraph DualRendering ["4. 多端分发与静态发布 (Cloudflare Pages + Telegram Worker)"]
        D1["content_publisher.py + tool_news_publisher.py + practical_hub_engine.py - SSR"]
        D2["public/js/app.js + public/m/js/mobile.js - CSR 动态交互 (Cloudflare Pages 主站)"]
        D3["scripts/telegram_sync.py -> cloud_automation/telegram_bot_worker/ (独立双轨 D1 + 阅读大厅 /reader)"]
    end

    subgraph FinanceSubsystem ["4b. 隔离财经内参与 OKX 本地信号 (Isolated Finance Wire)"]
        F1["scripts/finance_news_pipeline.py (独立 FINANCE_API_KEY 复用 11 路付费爬虫)"]
        F2["public/fin-desk-9k4x7m/ (noindex 纯英文 HTML 骨架 + desk.js)"]
        F3["scripts/finance_local_feed.py (A+B 混合 ETag 同步 + 无图本地降级 + 127.0.0.1:8788)"]
    end

    subgraph QualityGates ["5. 质量防护与防回退门禁 (Quality Gates)"]
        E1["tools/verify_code_integrity.py - 反模式/单测/内容指纹索引/规则预算"]
        E2["tools/audit_source_crawlers.py + tools/safe_sync.py - 爬虫审计与防旧数据回退"]
        E3["tests/test_data_quality_gate.py - 24 项 CI 生产数据硬性断言"]
        E4["tests/test_finance_news_pipeline.py + tools/verify_finance_feed_gate.py - 密钥隔离、Schema 1.1 v2 线上/本地门禁"]
    end

    DataProducers --> DataProcessors
    DataProcessors --> DataStorage
    DataStorage --> DualRendering
    DualRendering -.-> QualityGates
    DataStorage -.-> QualityGates
    A3 -.-> FinanceSubsystem
    FinanceSubsystem -.-> QualityGates
```

---

## 二、 核心数据模型契约 (Data Contracts)

严禁在任何模块中绕过字段契约，更严禁在抓取失败或缺失字段时使用“静默伪造默认值”（如 `datetime.now()` 冒充发布时间或 `diff_hours: 12.0`）。

### 1. 视频实体契约 (`category: "videos"`)

| 字段名 | 类型 | 严格约束与业务定义 |
| :--- | :--- | :--- |
| `id` | `str` | 视频唯一哈希（如 `yt_dQw4w9WgXcQ` 或 md5） |
| `published` | `str` | YouTube / Web 原始展示时间（如 `14h ago`, `1y ago`, `8 months ago`） |
| `raw_published_at` | `str (ISO 8601)` | **真实 UTC 发布时间**。须由 `parse_relative_time_info()` 严格解析，**严禁直接赋为当前抓取时间 `now()`** |
| `diff_hours` | `float` | 距当前时间的真实发布间隔小时数；历史视频必须 `> 48.0` |
| `is_recent_24h` | `bool` | 仅 `diff_hours <= 24.0` 且非历史标记时为 `True` |
| `is_recent_48h` | `bool` | 仅 `diff_hours <= 48.0` 且非历史标记时为 `True` |
| `surge_badge` | `str` | 历史视频严禁出现 `24h飙升`，必须降级为 `实战精讲` 或 `精选教学` |
| `title_zh` | `str` | 历史视频严禁出现 `【48h 极客实测】` 前缀，必须使用 `【实战精讲】` |
| `url` / `author` | `str` | 视频直达播放链接 / 频道创作者名称 |

### 2. 快讯实体契约 (`category: "news"`)

- 必含字段：`title_en`, `title_zh`, `summary_en`, `summary_zh`, `fact_bullets_en`, `fact_bullets_zh`, `paragraphs`, `paragraphs_zh`, `cover_image`
- 约束：`fact_bullets_zh` ≥ 3 条增量事实，零万金油套话；正文零配图注释/摄影署名/付费墙试读/异源通讯社前缀/品牌徽标图注（`official logo (public domain...) — ... brand treatment`）；英文页与 `_en` 字段零中文字符；配图优先本地 `/images/...`，严禁 `opengraph.githubassets.com` 或小尺寸 Logo，缺省仅回退 `/images/og-default.jpg`。非 Bloomberg URL 统一经 `canonicalize_news_url()` 剥追踪参数，`is_news_ai_relevant()` 仅作用于新采/近 14d 流（严禁误删历史归档），摘要须经 `has_semantic_summary_match()` 防跨文错配。
- 存储容器不对称：`data/archive_news.json` 顶层为 `{"items":[...]}`，`public/data/archive_news.json` 与 `data/finance/archive_finance_news.json` 顶层为 `list`；`language_sentinel.fix_zh_brand_and_scale_errors()` 返回 `(str, list)` 元组。

### 3. 大V发言实体契约 (`category: "celebrity"`)

- 必含字段：`full_text_en`, `full_text_zh`, `author`, `author_handle`, `url`
- 约束：长推文多段落无损保真（保留 `\n\n`，严禁抹平为单行，中英文段落数对齐；经 FxTwitter 核验标 `_fxtwitter_verified: True` 并对齐换行）；统一经 SSOT `crawlers/content_filters.is_low_value_or_promo_tweet()` + Apify `"Top"`/`minLikes`/`minRetweets` 上游过滤与去 `#标签` AI 实质校验、非 VIP 反 SaaS 获客 CTA/隐性 Crypto 与低点赞/曝光比门禁拦截推广软文。

### 4. 财经交易信号契约 (`category: "finance"` / `finance_signals_feed.json` Schema `1.1`)

- 存储隔离：云端/网页数据存 `data/finance/{latest_finance_news,finance_signals_feed}.json` 与 `public/fin-desk-9k4x7m/data/`（注意 `data/finance/archive_finance_news.json` 顶层为 JSON `list`，非 `{"items":...}`）；本地混合与降级状态存 `.gitignore` 忽略的 `data/finance/local_okx_signals.json`。
- 信号字段（`1.1` 向后兼容 `1.0`）：保留全部 `1.0` 字段，新增 `primary_event_summary` / `macro_backdrop_note`、`bill_status`、`primary_country`、`is_forecast_or_scenario`、`is_retrospective_or_roundup`（年度盘点/回顾榜单强置 `NOISE`、`0.0` 情绪、`singleton_*`）、`is_non_market_story`（收紧人物逸闻/地域榜单/代际趋势）、`quality_breakdown`（含 `editorial_score`、`event_materiality`、`tradability_score`）、顶层 `tradable_only: true` + `filtered_out_count`（导出端默认排除 `deals`/`NOISE`/`opinion`/回顾/非市场稿，全量保留于 `latest_finance_news.json`）、`asset_sentiment`（v2 子句级推理 + `converge_sentiment_to_assets` 标量收敛）、`validate_related_assets`（阻断无依据资产标签）、`evidence_tier`（确定性优先：回顾→`NOISE`、周报前瞻→`PRICE_RECAP`、央行/财政部前瞻→`POLICY_GUIDANCE`、磋商未落槌→`DEVELOPING_REPORT`）、`issuer_entity`、`event_time_utc`、`is_watch_stub`、`is_price_stub`、`is_opinion_or_video`、`url_slug_conflict`、`integrity_flags`；顶层保留字典型 `asset_sentiment_convention`。
- 安全、同源与质量分校准：独立密钥 `FINANCE_API_KEY` 严格隔离；`verify_title_body_alignment` 在 `scrub_poisoned_news_item()` 之前执行（电头 `±1d`，首段同年显式日/月序及日序 `7d`，非电头叙事 `28d`，并拦截 `The Morning Bull`/AI-widget 垃圾模板、国家/央行错配、货币/利率数字错配与发言人姓氏错配）；`detect_url_slug_action_conflict` 拦截 `cut` vs `raise`；`reconcile_sentiment_label_and_score` 强校验枚举与符号一致性；`sanitize_title_zh_rate_hallucination` 清除无英文依据的“降息/加息”；`news_quality_scorer.py` 下调日报报价模板（`-38`）与观点随笔（`-24`），为权威官方政策新闻提供 `+14` 显著性加成；`assign_event_clusters` 启用 `us_pce_inflation_*` 等规范事件锚点并将观点/报价孤立为 `singleton_*`；`public/fin-desk-9k4x7m/index.html` 零中文且 `noindex, nofollow`。

---

## 三、 跨文件关键符号与调用索引表 (Symbol Cross-Reference)

修改任意模块前，先通过 `python tools/fast_index.py symbol <name>` 定位精确行号，并核查下表中的所有上下游消费端：

| 核心功能 / 业务域 | 生产 / 计算端 (Producer) | 服务端静态渲染 (SSR) | 客户端动态渲染 (CSR) | 门禁与测试 (CI Gate) |
| :--- | :--- | :--- | :--- | :--- |
| **44 权威信源定向抓取** | `crawlers/*_crawler.py` + `editorial_dom.py` (`crawl_*`, `is_*_url`，`selectolax` 禁 `bs4`) | `content_publisher.py` -> `tool_news_publisher.py` | `public/js/app.js` (`openAiNewsModal`) | `tools/audit_source_crawlers.py` (硬校验 `paras>=3` 与标题)<br>`tests/test_data_quality_gate.py` (断言 19, 20, 21) |
| **Practical Hub / 24h 工具 / 垂类专题与轮换** | `scripts/daily_tools_radar.py` (`is_banned_tool_repo`, `SPAM_OR_RELAY_DESC_RE`, `_clean_english_desc`, `extract_github_repos_from_tweets`) + `fetcher.py` (7 路垂类搜索 + C#/C++ 周榜 + 真实 `repo_created_at`/`first_seen_at`) + `free_alternatives_crawler.py` + `tool_fusion.py` (`compute_tool_freshness_tier`, `rank_radar_stream`) + `data/curated_tool_collections.json` (`gamedev_ai_studio`, 15 仓) | `scripts/practical_hub_engine.py` + `tool_news_publisher.py` + `scripts/export_archive_volumes.py` | `public/js/app.js` (`renderHomeTools`) | `tests/test_daily_tools_radar.py` (5/5)<br>`tests/test_data_quality_gate.py` (断言 8, 23) |
| **Telegram Bot 独立单轨与阅读大厅** | `scripts/telegram_sync.py` (透传 Schema `1.1` 并硬拦 `summary_mismatch_blocked`/`url_slug_conflict`/`is_price_stub`) + `scripts/news_quality_scorer.py`（Dual Bundle 已下线） | `cloud_automation/telegram_bot_worker/src/{config,ranker,broadcaster,i18n,db,telegram,index}.js`（自动迁移 Schema `1.1` 列、按 `event_cluster_id` 合并去重、`dm_last_push_<track>_<uid>` 共享防重锁 + 静音镜像 + `curateVipBriefingSlice`）+ `formatter.js` (`formatEvidenceTierTag`) + `reader_page.js` (`/reader.js?v=5`) + `webapp.js` | `@AINewsRadarxyBot` / `@AINewsRadarDaily` & `@MacroFinanceRadarBot` / `@GlobalMacroRadar` | `node --test tests/core.test.mjs` (59/59)<br>`wrangler deploy [--env finance]` |
| **Gemini 5-Key 轮换与 `v1 /interactions`** | `scripts/sync_gemini_models.py` (24h TTL) -> `data/gemini_models.json` + `processor.py` (`extract_interaction_text` / `mark_gemini_model_unhealthy` / `max_total_s=55.0` 单调时钟熔断) + `topic_cluster.py` + `tweet_classifier.py` + `wechat_engine.py` | `.github/workflows/update_and_deploy.yml` (`GEMINI_MODEL=auto` + `SKIP_CONTENT_PUBLISH=1` + `timeout-minutes: 40` / 步级 `timeout 18m/3m/7m`) + `main.py` (`SKIP_CONTENT_PUBLISH` 门控) + `scripts/telegram_sync.py` | `cloud_automation/telegram_bot_worker/src/translator.js` (`POST /v1/interactions` + 读 D1 `gemini_model_config`) | `tests/test_crawler_purity_and_new_sources.py`<br>`node --test tests/core.test.mjs`<br>`tests/test_data_quality_gate.py` (断言 1, 8) |
| **视频时间解析与防伪** | `viral_video_engine.py`: `parse_relative_time_info()`, `PROMO_AND_JUNK_PATTERNS` | `content_publisher.py`: `format_static_video_card()` | `public/js/app.js`: `formatVideoTime()` | `tests/test_video_pipeline.py`<br>`tests/test_data_quality_gate.py` (断言 4, 18) |
| **中英文纯度与语言隔离** | `language_sentinel.py`: `sanitize_item_language()`, `fix_zh_brand_and_scale_errors()` | `content_publisher.py` + `tool_news_publisher.py` | `public/js/app.js` + `page_language.js` | `tests/test_data_quality_gate.py` (断言 1, 8) |
| **后端主库与前端分卷** | `main.py` (`_cap_viral_by_author`, 嵌套 `_clean_public_item`) + `scripts/export_archive_volumes.py` | **必须读取 `data/latest_news.json` 与 `data/master_archive.json`** | `public/js/app.js` 读取 `public/data/latest_news.json` (保留 `HEAD` 的 `grouped.viral_posts`，剔重复 `ai_analysis`/`article_content*`) + `vol_N.json` | `tests/test_data_quality_gate.py` (断言 14, 20) |
| **内容清洗、反广告与推文保真** | `apify_crawler.py` + `knowledge_base.py` + `crawlers/content_filters.py`（SSOT：预编译正则、`canonicalize_news_url`、`is_news_ai_relevant`、`has_semantic_summary_match`、`clean_techmeme_title`、`/convert/`、`/news-release/`、`/news/newsletters/`、`is_reversed_antiscrape_text`、Pro 计次提示、跨空行 `Try it:`、`model\s+weights`、低赞播比、Title-Case 侧栏剥离与 Logo/GitHub OG/品牌图注拦截）+ `fetcher.py` (`resolve_canonical_source_from_url`) + `crawlers/editorial_dom.py` (`save_disk_cache`) + `crawlers/reuters_crawler.py` (`_is_cached_reuters_fresh`) | `main.py` + `content_publisher.py` + `tool_news_publisher.py` (`<figcaption>`) + `scripts/telegram_sync.py` + `scripts/finance_news_pipeline.py` | `public/js/app.js` / `desk.js` + `formatter.js` + `reader_page.js` + `broadcaster.js` (`CELEB_SAAS_PROMO_RE`) | `tests/test_telegram_sync.py` (10/10)<br>`node --test tests/core.test.mjs` (59/59)<br>`tests/test_data_quality_gate.py` (断言 9 行首锚定冲突正则, 10, 24) |
| **联盟好物与明暗主题** | `tools/maintain_affiliate_pool.py` + `build_affiliate_catalog.py` + `fetch_affiliate_images.py` | `tool_news_publisher.py` (`build_theme_toggle_html`) + `.github/workflows/affiliate_pool_maintenance.yml` | `public/js/monetization.js` + `page_theme.js` + `data/affiliate_lifecycle.json` | `tests/test_affiliate_pool.py` + `tests/test_data_quality_gate.py` (断言 17, 22) |
| **上线同步与配额治理** | `tools/safe_sync.py` (含 `updated_at` 护盾、`-h`/`--help` 与代理探测；`bad pack header` 时直连回退) + `prune_firebase_versions.py` | `.github/workflows/update_and_deploy.yml` (`paths-ignore` + Step 11 重试；非 `[skip ci]` 触发 Wrangler Pages 部署) | **Cloudflare Pages 主站 (`ainewsradar.xyz`)** + Firebase 备站 | `tests/test_data_quality_gate.py` (断言 15, 22, 23) |
| **独立财经内参与 OKX 接口** | `scripts/finance_news_pipeline.py` (Schema `1.1` + `is_retrospective_or_roundup_article` + `is_non_market_anecdote_or_trend` + `validate_related_assets` + `converge_sentiment_to_assets` + `is_tradable_signal_export` + `_CLUSTER_SLUG_STOP_TOKENS` + `verify_three_way_alignment` + `_detect_bond_vs_tax_mismatch` + `_strip_verbatim_title_paras` + `_UNRELATED_REPORTS_RE` + `primary_country` 隔离聚类 + v2 `asset_sentiment` + `sanitize_zh_translation` + `model2vec` + 独立 `FINANCE_API_KEY`) + `scripts/news_quality_scorer.py` (`event_materiality`, `tradability_score`) + `crawlers/editorial_dom.py` (`trafilatura` + `htmldate`) | `.github/workflows/finance_fast_wire.yml` (`--total-limit 32`) + `.github/workflows/update_and_deploy.yml` (隔离 Step) + `public/_headers` + `firebase.json` | `public/fin-desk-9k4x7m/desk.js?v=3` + `scripts/finance_local_feed.py` (`tradable_only` + ETag 镜像同步 `--max-cloud-age-hours 2.5`) | `tests/test_finance_news_pipeline.py` (21/21)<br>`tests/test_telegram_sync.py` (10/10)<br>`tools/verify_finance_feed_gate.py` + `public/AGENTS.md §5` |

---

## 四、 双轨渲染同构与零割裂守则 (SSR vs CSR)

1. **后端主库第一数据源**：`content_publisher.py` 与 `tool_news_publisher.py` 必须以 `data/latest_news.json` / `data/master_archive.json` 为第一数据源，严禁读取前端裁剪版 `public/data/latest_news.json`。
2. **渲染规则与水合时间戳同步**：修改卡片/时间渲染逻辑须同步对齐 `content_publisher.py`、`public/js/app.js`（含 `public/zh/js/app.js`）与 `public/m/js/mobile.js`（含 `public/zh/m/js/mobile.js`）；前端复用 SSR DOM 前必须强校验 `updated_at` 时间戳。
3. **发布必重编译与双门禁**（`content_publisher.py` 已内部调用 `tool_news_publisher.generate_all_landing_pages()`，无需串行双跑）：
   ```bash
   python content_publisher.py
   python tools/verify_code_integrity.py
   python tests/test_data_quality_gate.py
   ```

---

## 五、 代码修改与防回退操作规范 (Engineering Change Protocol)

1. **极速检索定位**：优先运行 `python tools/fast_index.py symbol/source/search/data/rules`，禁止对 `data/*.json` 执行慢扫描。
2. **目录作用域合规**：改动 `crawlers/` 时核对 `crawlers/AGENTS.md`，改动 `public/` 时核对 `public/AGENTS.md`，改动电报 Worker 时核对 `cloud_automation/telegram_bot_worker/AGENTS.md`，改动财经/交易信号管线时核对 `scripts/AGENTS.md`。
3. **三级防回退验证**：干净子进程导包 -> 下游发布器实跑 -> `verify_code_integrity.py`（含跨平台内容指纹索引校验 + 规则 24 KB 预算校验）+ `test_data_quality_gate.py`（24 项断言）。
4. **安全推送与线上实测**：使用 `python tools/safe_sync.py "<commit msg>"` 同步推送（内置防旧数据回退护盾与 `-h`/`--help` 保护），并在主生产域名 `https://ainewsradar.xyz`（Cloudflare Pages）现场抓包验证 HTTP `200` 与最新 `updated_at`。
5. **修复后自动同步规则与代码索引**：每次完成优化或修复后，自动依次执行 `python tools/fast_index.py --sync` → 按变更范围同步更新 `AGENTS.md` / 目录 `AGENTS.md`（严守 `<= 24,000 B`）与 `docs/CODE_INDEX.md` → `python tools/verify_code_integrity.py`；批量清洗脚本使用 `python -u` 输出进度，门禁复核须确认 **24/24 断言全部 `✅`**（不可忽略断言 10 软警报）。
