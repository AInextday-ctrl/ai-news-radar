# AI News Radar - 代码库架构、规则与符号极速索引 (Codebase Fast Index v2.2)

> **生成时间**: `2027-01-02 12:51:23 UTC` | **代码文件**: `179` 个 | **索引符号**: `2536` 个 | **注册信源**: `47` 个 | **作用域规则**: `5` 个 | **本地技能**: `4` 个
> **更新机制**: 由 `tools/fast_index.py` 驱动，经 `tools/verify_code_integrity.py` 与 `.git/hooks/pre-commit` 自动增量同步刷新。

---

## 1. 项目作用域规则与技能预算表 (Scoped Rules & Skills)

| 规则文件 | 作用域 | 体积 / 上限 (24,000 B) | 预算占比 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
| [`AGENTS.md`](../AGENTS.md) | `.` | `19,928 B` | `83.0%` | `OK` |
| [`cloud_automation/telegram_bot_worker/AGENTS.md`](../cloud_automation/telegram_bot_worker/AGENTS.md) | `cloud_automation/telegram_bot_worker` | `17,985 B` | `74.9%` | `OK` |
| [`crawlers/AGENTS.md`](../crawlers/AGENTS.md) | `crawlers` | `20,273 B` | `84.5%` | `WARN` |
| [`public/AGENTS.md`](../public/AGENTS.md) | `public` | `9,353 B` | `39.0%` | `OK` |
| [`scripts/AGENTS.md`](../scripts/AGENTS.md) | `scripts` | `8,679 B` | `36.2%` | `OK` |

| 工作区技能 (Skill) | 路径 | 体积 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **`affiliate-ui-and-theming`** | [`.agents/skills/affiliate-ui-and-theming/SKILL.md`](../.agents/skills/affiliate-ui-and-theming/SKILL.md) | `4,840 B` | Guides Amazon Associates showcase visual engineering, optical mix-blend product staging, strict contextual rel... |
| **`codebase-fast-index`** | [`.agents/skills/codebase-fast-index/SKILL.md`](../.agents/skills/codebase-fast-index/SKILL.md) | `6,135 B` | Fast codebase, scoped-rules, and data store indexing for AI News Radar. Use when locating functions, classes, ... |
| **`firebase-deploy-and-cache`** | [`.agents/skills/firebase-deploy-and-cache/SKILL.md`](../.agents/skills/firebase-deploy-and-cache/SKILL.md) | `17,755 B` | Diagnoses GitHub Actions deployment failures, Cloudflare Pages (_headers) vs Firebase Hosting (firebase.json) ... |
| **`telegram-bot-ops`** | [`.agents/skills/telegram-bot-ops/SKILL.md`](../.agents/skills/telegram-bot-ops/SKILL.md) | `11,136 B` | Operates, tests, and deploys the AI News Radar Cloudflare Worker Telegram bot (@AINewsRadarxyBot), inspects Cl... |

---

## 2. 核心架构与功能分层 (Architectural Tiers)

### 信源抓取与解析层 (Dedicated Source Crawlers)
*44 个隔离权威信源爬虫、共享 DOM 纯化层（editorial_dom.py）、通用过滤器（content_filters.py）与统一路由导出（__init__.py）。*

- [`crawlers/__init__.py`](../crawlers/__init__.py) (5.5 KB): `No exported symbols`
- [`crawlers/anthropic_crawler.py`](../crawlers/anthropic_crawler.py) (29.1 KB): `is_anthropic_url, extract_anthropic_article, crawl_anthropic`
- [`crawlers/arstechnica_crawler.py`](../crawlers/arstechnica_crawler.py) (31.0 KB): `is_arstechnica_url, crawl_arstechnica`
- [`crawlers/axios_crawler.py`](../crawlers/axios_crawler.py) (6.3 KB): `is_axios_url, crawl_axios`
- [`crawlers/barrons_crawler.py`](../crawlers/barrons_crawler.py) (9.7 KB): `is_barrons_url, crawl_barrons`
- [`crawlers/bbc_crawler.py`](../crawlers/bbc_crawler.py) (29.6 KB): `is_bbc_url, crawl_bbc`
- [`crawlers/bloomberg_crawler.py`](../crawlers/bloomberg_crawler.py) (96.9 KB): `is_bloomberg_url, extract_bloomberg_slug, clean_title_to_slug_title, is_tail_boilerplate, resolve_bloomberg_broadcast_media...`
- [`crawlers/businessinsider_crawler.py`](../crawlers/businessinsider_crawler.py) (5.6 KB): `is_businessinsider_url, crawl_businessinsider`
- [`crawlers/cbsnews_crawler.py`](../crawlers/cbsnews_crawler.py) (31.1 KB): `is_cbsnews_url, crawl_cbsnews`
- [`crawlers/cnbc_crawler.py`](../crawlers/cnbc_crawler.py) (27.9 KB): `is_cnbc_url, crawl_cnbc`
- [`crawlers/coindesk_crawler.py`](../crawlers/coindesk_crawler.py) (34.7 KB): `is_coindesk_url, crawl_coindesk`
- [`crawlers/content_filters.py`](../crawlers/content_filters.py) (119.2 KB): `is_blocked_syndication_target, is_trusted_tier2_syndication_url, sanitize_editorial_text_fields, detect_low_value_roundup_or_promo, is_low_value_roundup_or_promo...`
- [`crawlers/decoder_crawler.py`](../crawlers/decoder_crawler.py) (38.8 KB): `is_decoder_url, crawl_decoder`
- [`crawlers/deepmind_crawler.py`](../crawlers/deepmind_crawler.py) (25.5 KB): `is_deepmind_url, extract_deepmind_slug, clean_deepmind_title, extract_deepmind_author_from_title, clean_deepmind_paragraphs...`
- [`crawlers/economist_crawler.py`](../crawlers/economist_crawler.py) (11.0 KB): `is_economist_url, crawl_economist`
- [`crawlers/editorial_dom.py`](../crawlers/editorial_dom.py) (68.7 KB): `extract_verified_html_date, extract_paragraphs_with_trafilatura, get_proxies, resolve_google_news_url, canonicalize_url...`
- [`crawlers/forbes_crawler.py`](../crawlers/forbes_crawler.py) (33.5 KB): `is_forbes_url, extract_forbes_slug, clean_forbes_title, resolve_forbes_author_from_url, resolve_forbes_image_and_metadata_from_feeds...`
- [`crawlers/fortune_crawler.py`](../crawlers/fortune_crawler.py) (22.9 KB): `is_fortune_url, fetch_fortune_html, download_and_host_image, crawl_fortune`
- [`crawlers/ft_crawler.py`](../crawlers/ft_crawler.py) (53.5 KB): `is_ft_url, crawl_ft`
- [`crawlers/googleblog_crawler.py`](../crawlers/googleblog_crawler.py) (5.4 KB): `is_googleblog_url, crawl_googleblog`
- [`crawlers/guardian_crawler.py`](../crawlers/guardian_crawler.py) (5.7 KB): `is_guardian_url, crawl_guardian`
- [`crawlers/hackernews_crawler.py`](../crawlers/hackernews_crawler.py) (21.6 KB): `is_hackernews_url, is_high_value_hn_story, is_low_value_hn_content, is_substantive_hn_external_article, crawl_hackernews...`
- [`crawlers/ifixit_crawler.py`](../crawlers/ifixit_crawler.py) (31.9 KB): `is_ifixit_url, crawl_ifixit`
- [`crawlers/ign_crawler.py`](../crawlers/ign_crawler.py) (45.5 KB): `is_ign_url, extract_ign_article, crawl_ign`
- [`crawlers/marketwatch_crawler.py`](../crawlers/marketwatch_crawler.py) (9.6 KB): `is_marketwatch_url, crawl_marketwatch`
- [`crawlers/mittr_crawler.py`](../crawlers/mittr_crawler.py) (35.7 KB): `is_mittr_url, crawl_mittr`
- [`crawlers/nikkei_crawler.py`](../crawlers/nikkei_crawler.py) (11.3 KB): `is_nikkei_url, crawl_nikkei`
- [`crawlers/nineto5mac_crawler.py`](../crawlers/nineto5mac_crawler.py) (39.7 KB): `is_nineto5mac_url, crawl_nineto5mac`
- [`crawlers/nypost_crawler.py`](../crawlers/nypost_crawler.py) (30.5 KB): `is_nypost_url, crawl_nypost`
- [`crawlers/nyt_crawler.py`](../crawlers/nyt_crawler.py) (35.5 KB): `is_nyt_url, crawl_nyt`
- [`crawlers/openai_crawler.py`](../crawlers/openai_crawler.py) (54.8 KB): `is_openai_url, crawl_openai`
- [`crawlers/politico_crawler.py`](../crawlers/politico_crawler.py) (5.3 KB): `is_politico_url, crawl_politico`
- [`crawlers/reuters_crawler.py`](../crawlers/reuters_crawler.py) (41.5 KB): `is_reuters_url, crawl_reuters`
- [`crawlers/semafor_crawler.py`](../crawlers/semafor_crawler.py) (27.5 KB): `is_semafor_url, crawl_semafor`
- [`crawlers/siliconangle_crawler.py`](../crawlers/siliconangle_crawler.py) (34.4 KB): `is_siliconangle_url, crawl_siliconangle`
- [`crawlers/techcrunch_crawler.py`](../crawlers/techcrunch_crawler.py) (32.8 KB): `is_techcrunch_url, crawl_techcrunch`
- [`crawlers/techeu_crawler.py`](../crawlers/techeu_crawler.py) (48.0 KB): `is_techeu_url, extract_techeu_slug, clean_techeu_title, extract_techeu_author_from_title, clean_techeu_paragraphs...`
- [`crawlers/techfundingnews_crawler.py`](../crawlers/techfundingnews_crawler.py) (30.1 KB): `is_techfundingnews_url, crawl_techfundingnews`
- [`crawlers/theblock_crawler.py`](../crawlers/theblock_crawler.py) (9.0 KB): `is_theblock_url, crawl_theblock`
- [`crawlers/theregister_crawler.py`](../crawlers/theregister_crawler.py) (5.2 KB): `is_theregister_url, crawl_theregister`
- [`crawlers/tomshardware_crawler.py`](../crawlers/tomshardware_crawler.py) (32.1 KB): `is_tomshardware_url, crawl_tomshardware`
- [`crawlers/venturebeat_crawler.py`](../crawlers/venturebeat_crawler.py) (6.4 KB): `is_venturebeat_url, crawl_venturebeat`
- [`crawlers/verge_crawler.py`](../crawlers/verge_crawler.py) (23.2 KB): `is_verge_url, fetch_verge_html, crawl_verge`
- [`crawlers/wapo_crawler.py`](../crawlers/wapo_crawler.py) (30.3 KB): `is_wapo_url, crawl_wapo`
- [`crawlers/washsun_crawler.py`](../crawlers/washsun_crawler.py) (15.8 KB): `is_washsun_url, crawl_washsun`
- [`crawlers/wired_crawler.py`](../crawlers/wired_crawler.py) (27.3 KB): `is_wired_url, crawl_wired`
- [`crawlers/wsj_crawler.py`](../crawlers/wsj_crawler.py) (34.9 KB): `is_wsj_url, crawl_wsj`

### 流水线核心调度层 (Core Pipeline & Orchestration)
*系统中央调度、信源分发、推文增量抓取、正文提取与去重清洗管道。*

- [`main.py`](../main.py) (273.3 KB): `generate_sitemap, inject_seo_static_content, generate_daily_briefing, parse_time_for_sort, is_tibo_reset_tweet...`
- [`processor.py`](../processor.py) (135.5 KB): `mark_gemini_model_unhealthy, get_gemini_model_chain, get_gemini_api_keys, make_gemini_client, extract_interaction_text...`
- [`fetcher.py`](../fetcher.py) (254.5 KB): `extract_tech_specs, make_id, is_primarily_english, parse_to_iso, get_smart_cover_url...`
- [`article_extractor.py`](../article_extractor.py) (67.2 KB): `ArticleExtractor, extract_article_substantive`
- [`apify_crawler.py`](../apify_crawler.py) (42.3 KB): `get_apify_tokens, get_apify_token, load_crawler_state, save_crawler_state, format_metric_count...`
- [`config.py`](../config.py) (112.5 KB): `constants: CATEGORIES, SCENARIO_TAGS, PRICING_TAGS, CELEBRITY_PROFILES, SOURCES...`
- [`knowledge_base.py`](../knowledge_base.py) (21.4 KB): `DynamicKnowledgeStore`
- [`translate_fast.py`](../translate_fast.py) (4.6 KB): `is_valid_chinese_content, translate_single_item, ensure_articles_translated, sync_all_json_files`

### 研判精选与头条矩阵 (Curator & Intelligence Highlights)
*Top 3 今日突破、大V思辨矩阵、5W1H 事实提炼、工具融合、公众号引擎与中英语言纯度哨兵。*

- [`curator_engine.py`](../curator_engine.py) (58.6 KB): `parse_item_pub_time, curate_news_column, curate_celebrity_column, is_blacklisted_tool, detect_tool_domain...`
- [`topic_cluster.py`](../topic_cluster.py) (69.1 KB): `get_gemini_client, generate_24h_topic_focus, build_topic_focus_html, load_latest_topic_focus`
- [`language_sentinel.py`](../language_sentinel.py) (47.7 KB): `has_cjk, count_chinese_chars, is_pure_chinese_paragraph, translate_and_purify_article, fix_zh_brand_and_scale_errors...`
- [`tweet_classifier.py`](../tweet_classifier.py) (14.3 KB): `load_tags_cache, save_tags_cache, detect_code_or_prompt, rule_based_classify, enrich_tweet_with_tag...`
- [`tool_fusion.py`](../tool_fusion.py) (27.2 KB): `clean_app_name, normalize_name_fingerprint, extract_repo_fingerprint, extract_apex_domain_fingerprint, extract_tool_fingerprints...`
- [`wechat_engine.py`](../wechat_engine.py) (253.8 KB): `SOTAModelRegistry, ProcessedNewsLedger, get_gemini_client, sync_processed_marks_to_datasets, scan_wechat_sensitive_words...`

### 静态发布与 SEO/GEO 引擎 (Static Publishing & Distribution)
*单篇静态落地页编译、旗舰专栏/工具精选数据、首页 SSR 注入、分卷切片、Sitemap 生成与 IndexNow 秒级收录推送。*

- [`content_publisher.py`](../content_publisher.py) (273.7 KB): `format_static_tool_card, format_static_video_card, format_static_prompt_card, format_static_arxiv_card, parse_tweet_time...`
- [`tool_news_publisher.py`](../tool_news_publisher.py) (161.0 KB): `parse_iso_date, sanitize_for_en, escape, build_theme_toggle_html, build_ainr_tags_meta...`
- [`build_flagship_articles.py`](../build_flagship_articles.py) (30.1 KB): `generate_article_page, generate_articles_index, build_all_flagship_pages, main`
- [`articles_data.py`](../articles_data.py) (117.6 KB): `constants: ARTICLES_DATA`
- [`curated_tools_data.py`](../curated_tools_data.py) (72.0 KB): `constants: CURATED_AI_TOOLS`
- [`seo_geo_engine.py`](../seo_geo_engine.py) (41.1 KB): `atomic_write_text, atomic_write_bytes, sanitize_for_en, xml_escape, parse_iso_or_rfc...`
- [`indexnow_submitter.py`](../indexnow_submitter.py) (7.4 KB): `load_sitemap_urls, load_ledger, save_ledger, submit_urls_to_indexnow, auto_submit_recent_or_all`
- [`fix_seo_titles.py`](../fix_seo_titles.py) (4.0 KB): `clean_title_for_seo, batch_clean_html_files`
- [`generate_bilingual_compliance.py`](../generate_bilingual_compliance.py) (46.1 KB): `build_english_about, build_english_editorial_policy, build_english_contact, build_english_privacy, build_english_terms...`

### 短视频与多模态实战层 (Video & Multimodal Engine)
*YouTube / Bilibili / TikTok 实战视频发现、24-48h 时效切片与提示词库。*

- [`viral_video_engine.py`](../viral_video_engine.py) (131.0 KB): `VideoTimeTuple, get_dynamic_news_hotspots, parse_youtube_views, is_promotional_or_junk, calculate_video_momentum...`
- [`prompts_and_videos.py`](../prompts_and_videos.py) (131.5 KB): `get_curated_actionable_prompts, get_curated_tutorials`

### 前端客户端与单页交互 (Frontend SPA, Theme & Monetization)
*极速弹窗阅读、分卷按需加载、联盟好物光学混合展示、主题/多语言切换与移动端自适应。*

- [`public/js/app.js`](../public/js/app.js) (783.0 KB): `flipPinnedSlide, scheduleNextPinnedFlip, initPinnedSlider, optimizeImageUrl, optimizeAvatarUrl...`
- [`public/js/monetization.js`](../public/js/monetization.js) (38.2 KB): `amzDp, amzSearch, isZhPage, isDarkPage, esc...`
- [`public/js/page_language.js`](../public/js/page_language.js) (23.8 KB): `showToast, updateButtonLabel, ensureChineseConverter, loadTranslateEngine, exec...`
- [`public/js/page_theme.js`](../public/js/page_theme.js) (3.0 KB): `getStoredTheme, resolveIsDark, updateToggleButtons, applyPageTheme, setPageTheme...`
- [`public/js/chinese_converter.js`](../public/js/chinese_converter.js) (30.6 KB): `initMap, toTraditional, toSimplified, convertDomToTraditional, revertDomToSimplified...`
- [`public/m/js/mobile.js`](../public/m/js/mobile.js) (103.6 KB): `updateLanguageState, initTheme, toggleTheme, updateThemeIcon, ensureChineseConverter...`
- [`public/zh/js/app.js`](../public/zh/js/app.js) (759.4 KB): `flipPinnedSlide, scheduleNextPinnedFlip, initPinnedSlider, optimizeImageUrl, optimizeAvatarUrl...`
- [`public/zh/js/chinese_converter.js`](../public/zh/js/chinese_converter.js) (30.6 KB): `initMap, toTraditional, toSimplified, convertDomToTraditional, revertDomToSimplified...`
- [`public/zh/m/js/mobile.js`](../public/zh/m/js/mobile.js) (101.1 KB): `updateLanguageState, initTheme, toggleTheme, updateThemeIcon, ensureChineseConverter...`
- [`public/data/wechat_articles.js`](../public/data/wechat_articles.js) (52.8 KB): `WECHAT_ARTICLES_DATA`

### 独立财经内参与 OKX 交易信号子系统 (Isolated Finance Wire & OKX Feed)
*11 路付费财经信源隔离抓取、零接口费新闻质量评分（news_quality_scorer）、FINANCE_API_KEY 独立研判、A+B 混合去重本地 OKX 信号接口与不公开独立网页。*

- [`scripts/finance_news_pipeline.py`](../scripts/finance_news_pipeline.py) (283.4 KB): `load_env_file, atomic_write_json, atomic_write_jsonl, load_json_safe, make_finance_id...`
- [`scripts/finance_local_feed.py`](../scripts/finance_local_feed.py) (36.9 KB): `sync_finance_signals, load_finance_signals, get_market_sentiment_snapshot, main`
- [`scripts/news_quality_scorer.py`](../scripts/news_quality_scorer.py) (36.5 KB): `is_section_index_or_hub_page, is_strictly_economic_finance_article, score_news_article`
- [`public/fin-desk-9k4x7m/desk.js`](../public/fin-desk-9k4x7m/desk.js) (40.1 KB): `escapeHtml, formatTime, isValidImage, applyStaticLabels, setTxt...`

### Telegram Bot Worker 与冷钱包会员系统 (Cloudflare Workers + D1)
*Cloudflare Workers + D1 15 语电报机器人、媒体权威度分散排重（ranker.js）、5 语频道轮播与链上 USDT 会员自动化。*

- [`cloud_automation/telegram_bot_worker/src/bot.js`](../cloud_automation/telegram_bot_worker/src/bot.js) (125.8 KB): `resolvePendingTranslationMeta, parseTranslateStartPayload, sendCheckinPointsGateDm, sendTodayBriefingDm, aiTitleOf...`
- [`cloud_automation/telegram_bot_worker/src/broadcaster.js`](../cloud_automation/telegram_bot_worker/src/broadcaster.js) (110.0 KB): `getTrackBannerUrls, pickLeadTrackPhoto, pickLeadAiPhoto, build, capDigestHeadline...`
- [`cloud_automation/telegram_bot_worker/src/config.js`](../cloud_automation/telegram_bot_worker/src/config.js) (15.4 KB): `getSourceAuthorityScore, isPremiumSource, getQuotas, getArticlePointCost, getQualityConfig...`
- [`cloud_automation/telegram_bot_worker/src/cron.js`](../cloud_automation/telegram_bot_worker/src/cron.js) (11.7 KB): `processVipExpirations, pickDigestLangForSlot, pickFinanceProfileForSlot, maybePushScheduledDigest, maybePushFinanceDigest...`
- [`cloud_automation/telegram_bot_worker/src/db.js`](../cloud_automation/telegram_bot_worker/src/db.js) (29.0 KB): `ensureDualTrackSchema, inferDefaultTzOffset, getUserDndConfig, getUserLocalClock, isUserInDndWindow...`
- [`cloud_automation/telegram_bot_worker/src/formatter.js`](../cloud_automation/telegram_bot_worker/src/formatter.js) (22.2 KB): `applyCjkSpacing, stripInlineImageCreditsAndNoise, splitIntoAiryParagraphs, formatSingleBulletHtml, formatEvidenceTierTag...`
- [`cloud_automation/telegram_bot_worker/src/i18n.js`](../cloud_automation/telegram_bot_worker/src/i18n.js) (92.9 KB): `detectLanguage, isCjkLang, extractTeaserPrefix, maskTitleForTeaser, localizeSource...`
- [`cloud_automation/telegram_bot_worker/src/index.js`](../cloud_automation/telegram_bot_worker/src/index.js) (18.8 KB): `jsonResp, checkBearerSecret, handleArticleSync, snapshotPushed, handleFinanceTrigger...`
- [`cloud_automation/telegram_bot_worker/src/payment.js`](../cloud_automation/telegram_bot_worker/src/payment.js) (17.9 KB): `toMicroUnits, getWalletAddress, padEvmAddressTopic, generateUniquePayAmount, createVipOrder...`
- [`cloud_automation/telegram_bot_worker/src/ranker.js`](../cloud_automation/telegram_bot_worker/src/ranker.js) (18.5 KB): `tokenizeEn, extractZhBigrams, countOverlap, extractStorySignals, areSameStory...`
- [`cloud_automation/telegram_bot_worker/src/reader_page.js`](../cloud_automation/telegram_bot_worker/src/reader_page.js) (66.5 KB): `getStr, escapeHtml, safeHttpUrl, detectClientLang, applyVisualPrefs...`
- [`cloud_automation/telegram_bot_worker/src/telegram.js`](../cloud_automation/telegram_bot_worker/src/telegram.js) (12.9 KB): `escapeHtml, tgCall, sendMessage, editMessageText, editMessageReplyMarkup...`
- [`cloud_automation/telegram_bot_worker/src/translator.js`](../cloud_automation/telegram_bot_worker/src/translator.js) (16.4 KB): `getGeminiModelChain, resetGeminiModelCacheForTests, parseJsonArray, getTranslateApiKeys, localizeArticlesBatch...`
- [`cloud_automation/telegram_bot_worker/src/webapp.js`](../cloud_automation/telegram_bot_worker/src/webapp.js) (32.9 KB): `buildWebAppCorsHeaders, webAppJson, toHex, timingSafeHexEqual, hmacSha256Raw...`
- [`cloud_automation/telegram_bot_worker/tests/core.test.mjs`](../cloud_automation/telegram_bot_worker/tests/core.test.mjs) (232.8 KB): `fetch, makeDb, signMiniAppInitData`

### 边缘网关、CI/CD 工作流与主机配置 (Edge Workers, Workflows & Cache Configs)
*Cloudflare 反爬/路由 Worker、GitHub Actions 全自动更新与选品维护流水线、Firebase 与 Cloudflare Pages 缓存策略配置。*

- [`cloud_automation/cloudflare_worker.js`](../cloud_automation/cloudflare_worker.js) (2.5 KB): `triggerGitHubSync`
- [`cloud_automation/cloudflare_anti_scraper_edge.js`](../cloud_automation/cloudflare_anti_scraper_edge.js) (4.2 KB): `No exported symbols`
- [`.github/workflows/update_and_deploy.yml`](../.github/workflows/update_and_deploy.yml) (17.2 KB): `No exported symbols`
- [`.github/workflows/affiliate_pool_maintenance.yml`](../.github/workflows/affiliate_pool_maintenance.yml) (3.9 KB): `No exported symbols`
- [`firebase.json`](../firebase.json) (15.7 KB): `No exported symbols`
- [`public/_headers`](../public/_headers) (4.5 KB): `No exported symbols`
- [`tailwind.config.js`](../tailwind.config.js) (266 B): `No exported symbols`

### 工程运维与自动化工具链 (DevOps, Index & Catalog Tools)
*极速索引同步、免锁防回退推送（safe_sync）、Firebase 版本清理与亚马逊选品池自动化清洗目录工具。*

- [`tools/build_affiliate_catalog.py`](../tools/build_affiliate_catalog.py) (8.0 KB): `validate_catalog, sync_into_monetization_js`
- [`tools/check_seo_descriptions.py`](../tools/check_seo_descriptions.py) (2.6 KB): `check`
- [`tools/fast_index.py`](../tools/fast_index.py) (77.8 KB): `discover_unregistered_crawlers, discover_rules_and_skills, discover_data_stores, extract_python_symbols, extract_js_symbols...`
- [`tools/fetch_affiliate_images.py`](../tools/fetch_affiliate_images.py) (21.1 KB): `detect_proxies, compute_dhash, hamming_distance, validate_studio_image, fetch_one_product_image...`
- [`tools/generate_thumbnails.py`](../tools/generate_thumbnails.py) (8.1 KB): `optimize_oversized_images, prune_redundant_thumbnails, ensure_thumbnails`
- [`tools/maintain_affiliate_pool.py`](../tools/maintain_affiliate_pool.py) (33.0 KB): `load_json, save_json, load_latest_news, audit_pool, clean_pool...`
- [`tools/prune_firebase_versions.py`](../tools/prune_firebase_versions.py) (6.7 KB): `prune_old_versions`
- [`tools/safe_sync.py`](../tools/safe_sync.py) (9.7 KB): `clean_git_locks, setup_proxy, run_sync`
- [`tools/sync_forbes_data.py`](../tools/sync_forbes_data.py) (4.3 KB): `patch_item, sync_file`
- [`tools/test_fetch_pillars.py`](../tools/test_fetch_pillars.py) (5.8 KB): `test_pillars`
- [`tools/trigger_workflow.py`](../tools/trigger_workflow.py) (1.9 KB): `trigger_dispatch`
- [`tools/update_bloomberg_data.py`](../tools/update_bloomberg_data.py) (1.5 KB): `update_item, update_container`
- [`tools/update_videos_feed.py`](../tools/update_videos_feed.py) (4.3 KB): `main`
- [`tools/verify_finance_feed_gate.py`](../tools/verify_finance_feed_gate.py) (10.3 KB): `main`
- [`tools/verify_seo_fixes.py`](../tools/verify_seo_fixes.py) (2.9 KB): `verify`

### 流水线核心辅助脚本 (Active Pipeline Scripts)
*CI/CD 与日常数据同步调用的榜单更新、Telegram 同步、Practical Hub、工具雷达与平替抓取脚本。*

- [`scripts/update_arena_leaderboard.py`](../scripts/update_arena_leaderboard.py) (14.5 KB): `sync_arena_leaderboard, run_daily_scheduler`
- [`scripts/localize_tool_images.py`](../scripts/localize_tool_images.py) (19.5 KB): `clean_url, is_bad_placeholder, fetch_url_bytes, extract_github_readme_images, make_smart_16_9...`
- [`scripts/export_archive_volumes.py`](../scripts/export_archive_volumes.py) (8.6 KB): `parse_time_for_sort, clean_item_for_volume, export_all_archive_volumes`
- [`scripts/telegram_sync.py`](../scripts/telegram_sync.py) (38.7 KB): `load_gemini_models_payload, normalize_media_url, is_premium_item, build_article_web_url, extract_body_en...`
- [`scripts/practical_hub_engine.py`](../scripts/practical_hub_engine.py) (60.6 KB): `build_practical_hub_records, build_practical_hub_pages`
- [`scripts/daily_tools_radar.py`](../scripts/daily_tools_radar.py) (31.4 KB): `is_banned_tool_repo, extract_github_repos_from_tweets, fetch_github_repos_from_tweets, classify_tool_sector, fetch_github_daily_trending...`
- [`scripts/free_alternatives_crawler.py`](../scripts/free_alternatives_crawler.py) (40.6 KB): `is_option_a_true_zero_cost, extract_replaces_info, classify_scenario, fetch_github_open_source_alternatives, fetch_hn_alternatives...`

### 工程规范与数据质量门禁 (Quality Gates & Verification)
*24 项数据质量硬性门禁、44 路隔离爬虫契约审计、视频与联盟选品单元测试及全工程防回退静态校验。*

- [`tests/test_affiliate_pool.py`](../tests/test_affiliate_pool.py) (5.4 KB): `TestAffiliatePoolMaintenance`
- [`tests/test_anthropic_crawler.py`](../tests/test_anthropic_crawler.py) (5.2 KB): `TestAnthropicCrawler`
- [`tests/test_arstechnica_crawler.py`](../tests/test_arstechnica_crawler.py) (4.1 KB): `TestArsTechnicaCrawler`
- [`tests/test_bbc_crawler.py`](../tests/test_bbc_crawler.py) (4.2 KB): `TestBBCCrawler`
- [`tests/test_bloomberg_crawler.py`](../tests/test_bloomberg_crawler.py) (9.1 KB): `TestBloombergCrawler`
- [`tests/test_cbsnews_crawler.py`](../tests/test_cbsnews_crawler.py) (4.4 KB): `TestCBSNewsCrawler`
- [`tests/test_cnbc_crawler.py`](../tests/test_cnbc_crawler.py) (4.3 KB): `TestCnbcCrawler`
- [`tests/test_coindesk_crawler.py`](../tests/test_coindesk_crawler.py) (5.3 KB): `TestCoinDeskCrawler`
- [`tests/test_crawler_purity.py`](../tests/test_crawler_purity.py) (11.3 KB): `TestCrawlerPurity`
- [`tests/test_crawler_purity_and_new_sources.py`](../tests/test_crawler_purity_and_new_sources.py) (21.1 KB): `TestNewIsolatedCrawlersAndPurity`
- [`tests/test_daily_tools_radar.py`](../tests/test_daily_tools_radar.py) (5.9 KB): `TestDailyToolsRadarDiscovery`
- [`tests/test_data_quality_gate.py`](../tests/test_data_quality_gate.py) (75.2 KB): `run_quality_gate_assertions, auto_heal_dataset`
- [`tests/test_decoder_crawler.py`](../tests/test_decoder_crawler.py) (8.2 KB): `TestDecoderCrawler`
- [`tests/test_finance_news_pipeline.py`](../tests/test_finance_news_pipeline.py) (160.4 KB): `TestFinanceNewsPipeline`
- [`tests/test_fortune_crawler.py`](../tests/test_fortune_crawler.py) (6.5 KB): `TestFortuneCrawler`
- [`tests/test_free_alternatives_crawler.py`](../tests/test_free_alternatives_crawler.py) (5.0 KB): `TestFreeAlternativesCrawler`
- [`tests/test_ft_crawler.py`](../tests/test_ft_crawler.py) (10.7 KB): `TestFtCrawler`
- [`tests/test_hackernews_crawler.py`](../tests/test_hackernews_crawler.py) (6.8 KB): `TestHackerNewsCrawler`
- [`tests/test_ifixit_crawler.py`](../tests/test_ifixit_crawler.py) (4.8 KB): `TestIFixitCrawler`
- [`tests/test_ign_crawler.py`](../tests/test_ign_crawler.py) (9.8 KB): `TestIGNCrawler`
- [`tests/test_mittr_crawler.py`](../tests/test_mittr_crawler.py) (8.5 KB): `TestMittrCrawler`
- [`tests/test_nineto5mac_crawler.py`](../tests/test_nineto5mac_crawler.py) (4.7 KB): `TestNineTo5MacCrawler`
- [`tests/test_nypost_crawler.py`](../tests/test_nypost_crawler.py) (3.1 KB): `TestNYPostCrawler`
- [`tests/test_nyt_crawler.py`](../tests/test_nyt_crawler.py) (9.2 KB): `TestNytCrawler`
- [`tests/test_openai_crawler.py`](../tests/test_openai_crawler.py) (6.5 KB): `TestOpenAICrawler`
- [`tests/test_plan_a_hardening.py`](../tests/test_plan_a_hardening.py) (24.9 KB): `TestPlanAHardening`
- [`tests/test_reuters_crawler.py`](../tests/test_reuters_crawler.py) (5.4 KB): `TestReutersCrawler`
- [`tests/test_semafor_crawler.py`](../tests/test_semafor_crawler.py) (2.9 KB): `TestSemaforCrawler`
- [`tests/test_siliconangle_crawler.py`](../tests/test_siliconangle_crawler.py) (2.9 KB): `TestSiliconAngleCrawler`
- [`tests/test_techcrunch_crawler.py`](../tests/test_techcrunch_crawler.py) (4.4 KB): `TestTechCrunchCrawler`
- [`tests/test_techfundingnews_crawler.py`](../tests/test_techfundingnews_crawler.py) (2.7 KB): `TestTechFundingNewsCrawler`
- [`tests/test_telegram_sync.py`](../tests/test_telegram_sync.py) (27.1 KB): `TestTelegramSync`
- [`tests/test_tomshardware_crawler.py`](../tests/test_tomshardware_crawler.py) (3.8 KB): `TestTomsHardwareCrawler`
- [`tests/test_tool_fusion.py`](../tests/test_tool_fusion.py) (3.9 KB): `TestToolFusionDedup`
- [`tests/test_verge_crawler.py`](../tests/test_verge_crawler.py) (5.0 KB): `TestVergeCrawler`
- [`tests/test_video_pipeline.py`](../tests/test_video_pipeline.py) (4.9 KB): `TestVideoPipeline`
- [`tests/test_wapo_crawler.py`](../tests/test_wapo_crawler.py) (5.9 KB): `TestWashingtonCrawlers`
- [`tests/test_wired_crawler.py`](../tests/test_wired_crawler.py) (4.8 KB): `TestWiredCrawler`
- [`tests/test_wsj_crawler.py`](../tests/test_wsj_crawler.py) (4.7 KB): `TestWsjCrawler`
- [`tools/audit_source_crawlers.py`](../tools/audit_source_crawlers.py) (11.0 KB): `audit_all_crawlers`
- [`tools/verify_code_integrity.py`](../tools/verify_code_integrity.py) (5.9 KB): `scan_anti_patterns, run_unit_tests, main`
- [`tests/test_stage3_ui.js`](../tests/test_stage3_ui.js) (2.7 KB): `No exported symbols`

### 历史诊断与独立探测脚本 (Root Diagnostics & Ad-hoc Probes)
*根目录保留的历史连通性与抽取诊断辅助脚本。*

- [`diagnose.py`](../diagnose.py) (1.5 KB): `No exported symbols`
- [`diagnose_adsense.py`](../diagnose_adsense.py) (3.4 KB): `get_html_lang`
- [`test_alt_feeds.py`](../test_alt_feeds.py) (1.1 KB): `No exported symbols`
- [`test_extract_all_images.py`](../test_extract_all_images.py) (1.4 KB): `No exported symbols`
- [`test_gemini.py`](../test_gemini.py) (2.3 KB): `test_gemini`
- [`test_sources.py`](../test_sources.py) (1.4 KB): `test_all`

### 底层数据存储仓 (Data Stores & Cache Registries)
*后端主库（latest_news.json）、全量归档（master_archive.json）、精选库与信源持久化缓存（仅索引元数据）。*

**核心数据仓与公共分发：**
- **`data/affiliate_lifecycle.json`** (`5.5 KB`)
- **`data/affiliate_products.json`** (`331.7 KB`)
- **`data/apify_crawler_state.json`** (`460.7 KB`)
- **`data/archive_celebrity.json`** (`19.59 MB`)
- **`data/archive_news.json`** (`73.80 MB`)
- **`data/curated_column_highlights.json`** (`38.7 KB`)
- **`data/curated_prompts_library.json`** (`42.2 KB`)
- **`data/curated_tool_collections.json`** (`9.5 KB`)
- **`data/curated_workflows_library.json`** (`13.6 KB`)
- **`data/gemini_models.json`** (`1.3 KB`)
- **`data/github_stars_history.json`** (`185.9 KB`)
- **`data/indexnow_ledger.json`** (`494.6 KB`)
- **`data/knowledge_graph.json`** (`108.3 KB`)
- **`data/latest_news.json`** (`26.10 MB`)
- **`data/latest_wechat.json`** (`52.8 KB`)
- **`data/master_archive.json`** (`78.59 MB`)
- **`data/processed_news_ledger.json`** (`17.48 MB`)
- **`data/sota_model_registry.json`** (`9.7 KB`)
- **`data/telegram_pushed_ledger.json`** (`9.9 KB`)
- **`data/topic_focus.json`** (`21.4 KB`)
- **`public/data/latest_news.json`** (`755.6 KB`)

**财经/OKX 隔离数据仓 (`data/finance/` & 不公开路径)：**
- **`data/finance/archive_finance_news.json`** (`12.30 MB`)
- **`data/finance/finance_ledger.json`** (`12.95 MB`)
- **`data/finance/finance_signals.jsonl`** (`13.7 KB`)
- **`data/finance/finance_signals_feed.json`** (`19.3 KB`)
- **`data/finance/latest_finance_news.json`** (`3.16 MB`)
- **`public/fin-desk-9k4x7m/data/finance_signals_feed.json`** (`15.4 KB`)
- **`public/fin-desk-9k4x7m/data/latest_finance_news.json`** (`1.49 MB`)
- **信源独立缓存 (`data/*_cache.json`)**: 共 `46` 个文件，合计 `53.94 MB`（anthropic, arstechnica, arxiv, axios, barrons, bbc, bloomberg, businessinsider, cbsnews, chatbot_arena, cnbc, coindesk, decoder, deepmind, economist, forbes, fortune, ft, googleblog, guardian, hackernews, live_prompts, marketwatch, mittr, nikkei, nineto5mac, nypost, nyt, openai, politico, reuters, semafor, siliconangle, techcrunch, techeu, techfundingnews, theblock, theregister, tomshardware, tweet_tags, venturebeat, verge, wapo, washsun, wired, wsj）

---

## 3. 全量权威信源与爬虫路由注册表 (Source Registry — 47 Sources)

| 信源 / 域名 | 解析模块 | 调度入口 | 校验 / 单测 | 守则锚点 |
| :--- | :--- | :--- | :--- | :--- |
| **`bloomberg.com`** (Bloomberg) | [`crawlers/bloomberg_crawler.py`](../crawlers/bloomberg_crawler.py) | `crawl_bloomberg` | `tests/test_bloomberg_crawler.py` | `crawlers/AGENTS.md §5` |
| **`forbes.com`** (Forbes) | [`crawlers/forbes_crawler.py`](../crawlers/forbes_crawler.py) | `crawl_forbes` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §2` |
| **`tech.eu`** (Tech.eu) | [`crawlers/techeu_crawler.py`](../crawlers/techeu_crawler.py) | `crawl_techeu` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §3` |
| **`deepmind.google`** (Google DeepMind / Institute) | [`crawlers/deepmind_crawler.py`](../crawlers/deepmind_crawler.py) | `crawl_deepmind` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §4` |
| **`anthropic.com`** (Anthropic) | [`crawlers/anthropic_crawler.py`](../crawlers/anthropic_crawler.py) | `crawl_anthropic` | `tests/test_anthropic_crawler.py` | `crawlers/AGENTS.md §1` |
| **`openai.com`** (OpenAI) | [`crawlers/openai_crawler.py`](../crawlers/openai_crawler.py) | `crawl_openai` | `tests/test_openai_crawler.py` | `crawlers/AGENTS.md §1` |
| **`reuters.com`** (Reuters) | [`crawlers/reuters_crawler.py`](../crawlers/reuters_crawler.py) | `crawl_reuters` | `tests/test_reuters_crawler.py` | `AGENTS.md §1.1 & crawlers/AGENTS.md §1` |
| **`wsj.com`** (Wall Street Journal) | [`crawlers/wsj_crawler.py`](../crawlers/wsj_crawler.py) | `crawl_wsj` | `tests/test_wsj_crawler.py` | `crawlers/AGENTS.md §1` |
| **`ft.com`** (Financial Times) | [`crawlers/ft_crawler.py`](../crawlers/ft_crawler.py) | `crawl_ft` | `tests/test_ft_crawler.py` | `crawlers/AGENTS.md §1` |
| **`nytimes.com`** (The New York Times) | [`crawlers/nyt_crawler.py`](../crawlers/nyt_crawler.py) | `crawl_nyt` | `tests/test_nyt_crawler.py` | `crawlers/AGENTS.md §1` |
| **`washingtonpost.com`** (The Washington Post) | [`crawlers/wapo_crawler.py`](../crawlers/wapo_crawler.py) | `crawl_wapo` | `tests/test_wapo_crawler.py` | `crawlers/AGENTS.md §1` |
| **`washingtonsun.com`** (The Washington Sun) | [`crawlers/washsun_crawler.py`](../crawlers/washsun_crawler.py) | `crawl_washsun` | `tests/test_wapo_crawler.py` | `crawlers/AGENTS.md §1` |
| **`fortune.com`** (Fortune) | [`crawlers/fortune_crawler.py`](../crawlers/fortune_crawler.py) | `crawl_fortune` | `tests/test_fortune_crawler.py` | `crawlers/AGENTS.md §1` |
| **`cnbc.com`** (CNBC) | [`crawlers/cnbc_crawler.py`](../crawlers/cnbc_crawler.py) | `crawl_cnbc` | `tests/test_cnbc_crawler.py` | `crawlers/AGENTS.md §1` |
| **`bbc.com`** (BBC News) | [`crawlers/bbc_crawler.py`](../crawlers/bbc_crawler.py) | `crawl_bbc` | `tests/test_bbc_crawler.py` | `crawlers/AGENTS.md §1` |
| **`cbsnews.com`** (CBS News) | [`crawlers/cbsnews_crawler.py`](../crawlers/cbsnews_crawler.py) | `crawl_cbsnews` | `tests/test_cbsnews_crawler.py` | `crawlers/AGENTS.md §1` |
| **`nypost.com`** (New York Post) | [`crawlers/nypost_crawler.py`](../crawlers/nypost_crawler.py) | `crawl_nypost` | `tests/test_nypost_crawler.py` | `crawlers/AGENTS.md §1` |
| **`semafor.com`** (Semafor) | [`crawlers/semafor_crawler.py`](../crawlers/semafor_crawler.py) | `crawl_semafor` | `tests/test_semafor_crawler.py` | `crawlers/AGENTS.md §1` |
| **`techcrunch.com`** (TechCrunch) | [`crawlers/techcrunch_crawler.py`](../crawlers/techcrunch_crawler.py) | `crawl_techcrunch` | `tests/test_techcrunch_crawler.py` | `crawlers/AGENTS.md §1` |
| **`theverge.com`** (The Verge) | [`crawlers/verge_crawler.py`](../crawlers/verge_crawler.py) | `crawl_verge` | `tests/test_verge_crawler.py` | `crawlers/AGENTS.md §1` |
| **`wired.com`** (WIRED) | [`crawlers/wired_crawler.py`](../crawlers/wired_crawler.py) | `crawl_wired` | `tests/test_wired_crawler.py` | `crawlers/AGENTS.md §1` |
| **`technologyreview.com`** (MIT Technology Review) | [`crawlers/mittr_crawler.py`](../crawlers/mittr_crawler.py) | `crawl_mittr` | `tests/test_mittr_crawler.py` | `crawlers/AGENTS.md §1` |
| **`the-decoder.com`** (The Decoder) | [`crawlers/decoder_crawler.py`](../crawlers/decoder_crawler.py) | `crawl_decoder` | `tests/test_decoder_crawler.py` | `crawlers/AGENTS.md §1` |
| **`arstechnica.com`** (Ars Technica) | [`crawlers/arstechnica_crawler.py`](../crawlers/arstechnica_crawler.py) | `crawl_arstechnica` | `tests/test_arstechnica_crawler.py` | `crawlers/AGENTS.md §1` |
| **`siliconangle.com`** (SiliconANGLE) | [`crawlers/siliconangle_crawler.py`](../crawlers/siliconangle_crawler.py) | `crawl_siliconangle` | `tests/test_siliconangle_crawler.py` | `crawlers/AGENTS.md §1` |
| **`techfundingnews.com`** (Tech Funding News) | [`crawlers/techfundingnews_crawler.py`](../crawlers/techfundingnews_crawler.py) | `crawl_techfundingnews` | `tests/test_techfundingnews_crawler.py` | `crawlers/AGENTS.md §1` |
| **`coindesk.com`** (CoinDesk) | [`crawlers/coindesk_crawler.py`](../crawlers/coindesk_crawler.py) | `crawl_coindesk` | `tests/test_coindesk_crawler.py` | `crawlers/AGENTS.md §1` |
| **`9to5mac.com`** (9to5Mac) | [`crawlers/nineto5mac_crawler.py`](../crawlers/nineto5mac_crawler.py) | `crawl_nineto5mac` | `tests/test_nineto5mac_crawler.py` | `crawlers/AGENTS.md §1` |
| **`tomshardware.com`** (Tom's Hardware) | [`crawlers/tomshardware_crawler.py`](../crawlers/tomshardware_crawler.py) | `crawl_tomshardware` | `tests/test_tomshardware_crawler.py` | `crawlers/AGENTS.md §1` |
| **`ifixit.com`** (iFixit) | [`crawlers/ifixit_crawler.py`](../crawlers/ifixit_crawler.py) | `crawl_ifixit` | `tests/test_ifixit_crawler.py` | `crawlers/AGENTS.md §1` |
| **`ign.com`** (IGN) | [`crawlers/ign_crawler.py`](../crawlers/ign_crawler.py) | `crawl_ign` | `tests/test_ign_crawler.py` | `crawlers/AGENTS.md §1` |
| **`news.ycombinator.com`** (Hacker News) | [`crawlers/hackernews_crawler.py`](../crawlers/hackernews_crawler.py) | `crawl_hackernews` | `tests/test_hackernews_crawler.py` | `crawlers/AGENTS.md §7` |
| **`venturebeat.com`** (VentureBeat) | [`crawlers/venturebeat_crawler.py`](../crawlers/venturebeat_crawler.py) | `crawl_venturebeat` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`axios.com`** (Axios) | [`crawlers/axios_crawler.py`](../crawlers/axios_crawler.py) | `crawl_axios` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`theguardian.com`** (The Guardian) | [`crawlers/guardian_crawler.py`](../crawlers/guardian_crawler.py) | `crawl_guardian` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`blog.google`** (Google Blog) | [`crawlers/googleblog_crawler.py`](../crawlers/googleblog_crawler.py) | `crawl_googleblog` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`businessinsider.com`** (Business Insider) | [`crawlers/businessinsider_crawler.py`](../crawlers/businessinsider_crawler.py) | `crawl_businessinsider` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`politico.com`** (Politico) | [`crawlers/politico_crawler.py`](../crawlers/politico_crawler.py) | `crawl_politico` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`theregister.com`** (The Register) | [`crawlers/theregister_crawler.py`](../crawlers/theregister_crawler.py) | `crawl_theregister` | `tests/test_crawler_purity_and_new_sources.py` | `crawlers/AGENTS.md §1` |
| **`barrons.com`** (Barron's) | [`crawlers/barrons_crawler.py`](../crawlers/barrons_crawler.py) | `crawl_barrons` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §1 & scripts/AGENTS.md §4` |
| **`asia.nikkei.com`** (Nikkei Asia) | [`crawlers/nikkei_crawler.py`](../crawlers/nikkei_crawler.py) | `crawl_nikkei` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §1 & scripts/AGENTS.md §4` |
| **`economist.com`** (The Economist) | [`crawlers/economist_crawler.py`](../crawlers/economist_crawler.py) | `crawl_economist` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §1 & scripts/AGENTS.md §4` |
| **`marketwatch.com`** (MarketWatch) | [`crawlers/marketwatch_crawler.py`](../crawlers/marketwatch_crawler.py) | `crawl_marketwatch` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §1 & scripts/AGENTS.md §4` |
| **`theblock.co`** (The Block) | [`crawlers/theblock_crawler.py`](../crawlers/theblock_crawler.py) | `crawl_theblock` | `tools/audit_source_crawlers.py` | `crawlers/AGENTS.md §1 & scripts/AGENTS.md §4` |
| **`youtube.com`** (YouTube) | [`viral_video_engine.py`](../viral_video_engine.py) | `fetch_trending_ai_videos` | `tests/test_video_pipeline.py` | `AGENTS.md §3.5 & docs/CODE_INDEX.md (断言 4, 18)` |
| **`x.com`** (X (Twitter)) | [`apify_crawler.py`](../apify_crawler.py) | `fetch_incremental_tweets` | `tools/audit_source_crawlers.py` | `AGENTS.md §1.8-1.9, crawlers/AGENTS.md §1.5 & docs/CODE_INDEX.md (断言 5, 10, 11, 12)` |
| **`arxiv.org`** (arXiv) | [`fetcher.py`](../fetcher.py) | `fetch_arxiv_papers` | `tests/test_data_quality_gate.py` | `AGENTS.md §3.5` |

---

## 4. 极速索引检索指令 (Instant CLI Lookup Cheat-Sheet)

```bash
# 1. 符号定位（精确 O(1) + 大小写不敏感与模糊建议，支持函数别名与核心 JS）
python tools/fast_index.py symbol crawl_bloomberg

# 2. 信源路由查询（支持全部 47 注册信源：隔离爬虫 + YouTube/X/arXiv）
python tools/fast_index.py source bloomberg

# 3. 全局模糊检索（跨规则、技能、信源、文件与符号）
python tools/fast_index.py search modal

# 4. 数据仓分级内存直查（默认优先查轻量热仓，精确 ID 命中即停；加 --all 扫归档仓）
python tools/fast_index.py data b86591fb2c47a91d

# 5. 查看项目作用域规则预算（24 KB 红线）与本地技能
python tools/fast_index.py rules

# 6. 查看架构分层文件与导出符号
python tools/fast_index.py tier frontend

# 7. 校验索引时效、规则预算与爬虫注册表完整性
python tools/fast_index.py --check

# 8. 增量同步 / 全量重建索引
python tools/fast_index.py --sync
python tools/fast_index.py build
```
