# Trading System Finance Signal Pool & Wire Rules (`scripts/AGENTS.md`)

> 本文件为**交易系统资讯池推送 / 独立财经内参管线**作用域规则（独立于网站主体 `AGENTS.md` / `public/AGENTS.md` 与电报推送 `cloud_automation/telegram_bot_worker/AGENTS.md`）。
> 适用范围：`scripts/finance_news_pipeline.py`、`scripts/finance_local_feed.py`、`scripts/news_quality_scorer.py`、`data/finance/*`、`public/fin-desk-9k4x7m/data/*` 及 `.github/workflows/finance_fast_wire.yml`。
> 网站前端展示（`public/fin-desk-9k4x7m/index.html`、`desk.js`）归 `public/AGENTS.md` §5；Telegram 频道/私信分发（含 `scripts/telegram_sync.py` 衔接层）归 `cloud_automation/telegram_bot_worker/AGENTS.md`；底层隔离爬虫与字节级封面门禁归 `crawlers/AGENTS.md`。

---

## 1. 密钥隔离、双轨存储与 `<=24h` 推送硬窗

1. **专属密钥绝对隔离**：`scripts/finance_news_pipeline.py` 仅使用专属 `FINANCE_API_KEY` 调用 Gemini（`GEMINI_MODEL=auto`，`v1 /interactions`），**严禁**借用主站 `GEMINI_API_KEY*` 密钥池。
2. **存储隔离与容器契约**：
   - 云端/网页导出：`data/finance/{latest_finance_news,finance_signals_feed}.json`、`data/finance/finance_signals.jsonl` 与 `public/fin-desk-9k4x7m/data/`；注意 `data/finance/archive_finance_news.json` 顶层为 JSON **`list`**（区别于 `data/archive_news.json` 的 `{"items": ...}`）。
   - 本地混合与降级状态：严格限定于 `.gitignore` 忽略的 `data/finance/local_*`（含 `local_okx_signals.json`），严禁写入 `public/` 或 `public/images/`。
3. **归档全保留 vs 交易信号 `<=24h` 硬窗**：
   - 合规历史财经稿件全量保留于 `latest_finance_news.json`、`archive_finance_news.json` 与 D1 供回溯查库（严禁按年龄删库）；
   - 所有下游交易推送流（`finance_signals_feed.json`、`.jsonl`、`local_okx_signals.json`）必须严格限定 **`<= 24h`**（`push_window_hours: 24`）并保持紧凑单行原子写盘（`.tmp` + `os.replace()`）。

---

## 2. Schema `1.1` 信号契约、评分与事件簇去重

1. **Schema `1.1` 字段与 `tradable_only` 导出门禁**：
   - 顶层保留字典型 `asset_sentiment_convention`（含 `US10Y` 的 `bond_price_direction` 说明）、`tradable_only: true` 与 `filtered_out_count`。
   - 单条保留 `primary_event_summary`、`macro_backdrop_note`、`bill_status`、`primary_country`、`is_forecast_or_scenario`、`is_retrospective_or_roundup`、`is_non_market_story`、`quality_breakdown`（`editorial_score`、`event_materiality`、`tradability_score`）、`asset_sentiment`（v2 子句级推理 + `converge_sentiment_to_assets` 标量收敛）、`validate_related_assets`、`evidence_tier`、`issuer_entity`、`event_time_utc`、`is_watch_stub`、`is_price_stub`、`is_opinion_or_video`、`url_slug_conflict`、`integrity_flags`。
   - `is_tradable_signal_export()` 默认排除 `deals`、`NOISE`、`is_opinion_or_video`、`is_retrospective_or_roundup`、`is_non_market_story`、`summary_mismatch_blocked` 与 `url_slug_conflict`，且强制 `NOISE`/不可交易条目情绪标量与 `asset_sentiment` 全 `0.0`。
2. **质量评分校准 (`scripts/news_quality_scorer.py`)**：
   - Stage 2 仅校验 `title + paragraphs[:4]`（防 `rss_summary` 词汇走私）；
   - 下调日报报价模板（`-38`）与观点随笔（`-24`），为权威官方政策新闻加分（`+14`）；
   - `_NON_ACTIONABLE_TITLE_RE` 拦截 `2027+` 年度展望/选股清单与盘点榜单。
3. **跨日事件簇与 `primary_country` 隔离聚类**：
   - `assign_event_clusters()` 移除日期尾缀，启用 `96h` 跨日同义词聚类与规范事件锚点（如 `us_pce_inflation_*`），并按 `primary_country` 隔离防止跨国误合并；
   - 观点随笔、报价模板与年度回顾强制孤立为 `singleton_*`；簇首优先选取含非空 `summary_en` 的最高权威条目。

---

## 3. 同源对齐、防跨电讯串稿与双语纯度铁律

1. **对齐检查前置（防剥离漏检）**：必须在 `scrub_poisoned_news_item()` **之前**执行 `verify_title_body_alignment` / `verify_three_way_alignment`：
   - 媒体电头允许 `±1 自然日`（安全处理 `29–31` 日）；首段显式日/月序及裸序数日 `on the \d+(?:st|nd|rd|th)` 允许 `7d`；非电头叙事放宽 `28d` 并豁免跨年及 `takes effect` / `due to be` 生效日。
   - 严防 3 个月以上历史电讯混入（如 `SEOUL, Sept. 30 (Yonhap) --`、`REUTERS/... September 17, 2026`、6 月 Fed 纪要误配 12 月标题），并拦截 `(ATTN: ADDS/UPDATES/CHANGES/CORRECTS/RECASTS)` 编辑注记、`The Morning Bull`/AI-widget 垃圾模板、B2i 付费路演 PR、国家/央行错配、货币/利率数字错配、`Xi`（大小写敏感 `\bXi(?:'s)?\b`）及发言人姓氏错配。
   - `_detect_bond_vs_tax_mismatch()` 与 `headline_oil_not_in_body` 防撞词；`detect_url_slug_action_conflict` 拦截 `cut` vs `raise`；`reconcile_sentiment_label_and_score` 强校验枚举与符号一致性；`sanitize_title_zh_rate_hallucination` 清除无英文依据的“降息/加息”。
   - `_UNRELATED_REPORTS_RE` 使用 `.*$`（`re.I|re.S`）；标题复读行剥离后允许 `paras >= 2` 且字符 `>= 260`。
2. **双语纯度与数量级自愈**：
   - `sanitize_zh_translation()` 标题分支必须传入 `en_ref_it`（覆盖 `£/€` 缺 `亿`）；
   - `_sanitize_en_cjk_leak()` 强制清理英文 `summary_en` / `content_snippet` / `lead_paragraph` 中混入的中文片段（如 `second季度` → `second quarter`），受 `tests/test_data_quality_gate.py` 断言 24 强校验。

---

## 4. A+B 双层混合同步、零图边界与 5 路付费财经爬虫

1. **A+B 双层混合 (`scripts/finance_local_feed.py`)**：
   - Layer A 优先通过 `If-None-Match (ETag)` 拉取云端 `finance_signals_feed.json`（`HTTP 304` 零流量复用）；
   - 仅当云端不可达或超期时切入 Layer B `--local-lite`，且启用 `localize_cover=False` 与 `_suppress_crawler_image_downloads()`（`finally` 还原）杜绝磁盘图片 I/O。
2. **云端图文保留边界**：仅本地量化 `--local-lite` 启用零图降负；云端发布链路（`run_finance_pipeline()`）与 `scripts/telegram_sync.py` **必须**保留真实 `cover_image` 与 `inline_images`。
3. **四重去重与预解码跳过**：RSS 启用 `ETag`/`If-Modified-Since` 304；在调用慢速 `resolve_google_news_url()` **之前**先跑 `is_duplicate_story()`（URL/ID/标题指纹/Jaccard ≥ 0.72），解码后复跑 `is_financial_economic_article()`（拦 `/convert/`、`/news-release/` 与公卫 PR）；缓存命中且 `paras >= 3` 时禁重爬原站；跨层合并经 `merge_deduplicated_signals()` 优先保留中文研判富条目。
4. **5 路付费财经隔离爬虫（复用自 `crawlers/`，支持 `localize_cover=False` 与 `strict_local=True`）**：
   - `crawlers/barrons_crawler.py` (`is_barrons_url`, `crawl_barrons`)：Barron's（道琼斯付费），DOM + Wayback + 电讯三层穿透。
   - `crawlers/nikkei_crawler.py` (`is_nikkei_url`, `crawl_nikkei`)：Nikkei Asia（亚盘宏观付费），`__NEXT_DATA__` + DOM + 电讯提取。
   - `crawlers/economist_crawler.py` (`is_economist_url`, `crawl_economist`)：The Economist（全球宏观付费），`__NEXT_DATA__` + Wayback + 电讯穿透。
   - `crawlers/marketwatch_crawler.py` (`is_marketwatch_url`, `crawl_marketwatch`)：MarketWatch（道琼斯高频数据），剥离行情噪音。
   - `crawlers/theblock_crawler.py` (`is_theblock_url`, `crawl_theblock`)：The Block（机构级加密/ETF），剔除免责声明。
   - 同步复用 `bloomberg`、`wsj`、`ft`、`reuters`、`cnbc`、`coindesk`、`politico`、`semafor`、`axios` 爬虫（底层 DOM 与字节级封面门禁见 `crawlers/AGENTS.md` §1/§8）。

---

## 5. 低延迟 CI 与门禁验证

- **高频工作流**：`.github/workflows/finance_fast_wire.yml`（美欧高峰 `*/10`、亚盘 `*/20`，`--fast-cloud --total-limit 32`，独立 `concurrency: finance-fast-wire`）；提交及部署 Cloudflare Pages 前必须通过零网络财经门禁（Schema `1.1`、`tradable_only`、英文零中文、零推广/电讯注记泄漏）。
- **回归校验**：改动本域代码后须按范围执行：
  ```bash
  python -m unittest tests/test_finance_news_pipeline.py tests/test_telegram_sync.py
  python tools/verify_finance_feed_gate.py   # 需联网与本地 local_okx_signals.json
  python tools/verify_code_integrity.py
  ```
- **跨轨并发防护**：当与 `update_and_deploy.yml` 并发推送时，rebase 后须复检财经数据纯净度，严禁旧快照回流覆盖已清洗库。
