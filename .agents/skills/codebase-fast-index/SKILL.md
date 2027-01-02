---
name: codebase-fast-index
description: Fast codebase, scoped-rules, and data store indexing for AI News Radar. Use when locating functions, classes, source crawlers, frontend UI modals, project AGENTS.md rules, or querying items in massive data files without slow scans.
---

# Codebase Fast Index & Retrieval Guide

本技能指导 Agent 在 AI News Radar 仓库中使用 `tools/fast_index.py`（v2.2）实现毫秒级符号定位、47 信源路由查询、项目规则预算检查及数据仓直查。

## 常用极速检索指令

### 1. 查找函数、类、别名或核心 JS 定义 (Symbol Lookup, <10ms)
```bash
python tools/fast_index.py symbol <symbol_name>
```
- 示例：`python tools/fast_index.py symbol crawl_bloomberg`、`python tools/fast_index.py symbol rankAndDisperseNews` 或 `python tools/fast_index.py symbol openAiNewsModal`
- 特性：O(1) 精确匹配；未命中时自动降级大小写不敏感匹配并输出模糊候选；支持 Python 函数别名（如 `crawl_anthropic`、`crawl_ign`）、双端核心前端 JS（`public/js/*`、`public/zh/js/*`、`mobile.js`、`desk.js`）及 `cloud_automation/` Worker / 边缘脚本导出符号。

### 2. 查找信源爬虫路由与守则锚点 (Source Registry, <5ms)
```bash
python tools/fast_index.py source <domain_or_name>
python tools/fast_index.py source list   # 列出全部 47 个已注册信源及路由
```
- 覆盖全部 44 个 `crawlers/*_crawler.py` 隔离爬虫 + YouTube / X (Twitter) / arXiv（共 47 个信源）。
- 输出：爬虫路径、调度入口、验证单测、本地缓存文件状态、对应 `AGENTS.md` / `crawlers/AGENTS.md` 锚点及功能特性。

### 3. 全局模糊关键词检索 (Search, <20ms)
```bash
python tools/fast_index.py search <keyword>
```
- 跨项目规则（`AGENTS.md`）、本地技能（`.agents/skills/`）、信源注册表、工作流与配置清单、数据仓路径、文件路径与代码符号统一检索（Windows 本地未装 `rg` 时，优先用本命令或 `@' ... '@ | python -`，严禁 `Select-String`/`git grep` 扫描 `data/` 或 `public/data/`）。

### 4. 海量数据仓分级内存直查 (Tiered Data Lookup)
```bash
# 默认优先查热仓（curated_column_highlights / public & data latest_news / data/finance/ 财经信号仓），精确 ID 命中即停；未命中自动回退归档仓
python tools/fast_index.py data <id_or_keyword>

# 强制全量扫描含 archive_news.json 与 master_archive.json
python tools/fast_index.py data <id_or_keyword> --all
```

### 5. 查看项目作用域规则预算与架构分层
```bash
# 查看所有 AGENTS.md 规则体积（24,000 B 截断红线）与本地技能清单
python tools/fast_index.py rules

# 查看架构分层（crawlers / core / curation / publishing / videos / frontend / finance_wire / telegram_bot / edge_and_ci / tools / pipeline_scripts / quality_gates / diagnostics / data_stores）
python tools/fast_index.py tier [tier_name]
```

### 6. 校验与同步索引（内容指纹防 CI 误判）
```bash
# 校验规则 24 KB 预算、爬虫注册表完整度与内容指纹时效（CI / 门禁集成）
python tools/fast_index.py --check

# 增量同步（基于换行符归一化的 SHA-256 content_fingerprint，仅在源码/规则/技能内容真实变化时重建，CI 检出零误报）
python tools/fast_index.py --sync

# 全量重新构建 tools/codebase_index.json 与 tools/CODEBASE_INDEX.md
python tools/fast_index.py build
```

### 7. 优化修复后的自动同步闭环 (Post-Fix Checklist)
每次完成代码、爬虫、过滤器或门禁优化后，推送前按顺序自动执行：
1. `python tools/fast_index.py --sync`（刷新 `tools/codebase_index.json` 与 `tools/CODEBASE_INDEX.md`）。
2. 核对是否变更了契约/阈值/黑名单/符号依赖：
   - 变更则同步精炼更新对应作用域 `AGENTS.md`（优先压缩冗余，严守 `<= 24,000 B`）及 `docs/CODE_INDEX.md`；
   - 仅改数据或内部实现则无需强行改动规则文件。
3. 运行 `python tools/verify_code_integrity.py`（自动校验内容指纹索引、规则 24 KB 预算及 `test_video_pipeline.py`）。
4. 批量清洗 `data/*.json` / `*_cache.json` 时固定使用 `python -u` 输出进度 + 轻量关键词预筛，避免长时间静默；`tests/test_data_quality_gate.py` 须确认 **24/24 全部 `✅`**（不可忽略断言 10 `::warning` 软警报）。

### 8. 离线批洗、局部静态刷新与只读门禁速查
- **只读门禁排查（防 22m 误触发重编）**：诊断失败断言时优先只读调用 `run_quality_gate_assertions(payload)`，避免直接跑 `tests/test_data_quality_gate.py` 触发 `auto_heal_dataset()`（会跑 `language_sentinel` 覆盖手工 `title_zh` 并调用 22m 全量 `generate_all_landing_pages()`）；全部修复后再跑 CLI 确认 **24/24 `✅`**。
- **局部静态刷新（~8.6s 替代 22m 全量重建）**：仅清洗/删除少量新闻 ID 时，删除淘汰的 `public/{,zh/}news/<id>.html`，对自愈 ID 单独调 `tool_news_publisher.build_news_html()` + `build_news_hub_html()`，再跑 `content_publisher.{publish_deep_dive_articles,backfill_historical_daily_briefings,prerender_homepage,update_sitemap_with_all_pages}` 与 `seo_geo_engine`。
- **零网络批洗守则**：批量清洗 `data/*.json` 时禁用 `free_translate_zh` 遍历 9k 归档；兼容 `data/archive_news.json`（`dict["items"]`）与 `public/data/archive_news.json`（`list`）；解包 `fix_zh_brand_and_scale_errors()[0]`；重建 `public/data/latest_news.json` 时保留 `HEAD` 的 `grouped.viral_posts` 并剔除重复 `ai_analysis`/`article_content*`（严守 `<= 850 KB`）。

## 相关架构索引与作用域规则
- 全局守则：`AGENTS.md`（子代理域规则：网站 `crawlers/AGENTS.md`、`public/AGENTS.md`；电报推送 `cloud_automation/telegram_bot_worker/AGENTS.md`；交易系统资讯池推送 `scripts/AGENTS.md`）
- 自动化符号与信源清单：`tools/CODEBASE_INDEX.md`
- 系统数据流、实体契约与跨文件 SSR/CSR 符号矩阵：`docs/CODE_INDEX.md`
