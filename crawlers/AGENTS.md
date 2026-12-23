# Crawlers Directory Rules (信源爬虫隔离架构与固锁契约)

> 本文件为 `crawlers/` 目录作用域规则，与根目录 `AGENTS.md` 协同生效。
> 凡修改、排查或新增任何 `crawlers/*_crawler.py` 或 `crawlers/content_filters.py` 时必须严格遵守。

---

## 1. 全量独立信源通用契约 (Universal Isolated Crawler Contract)

1. **彻底隔离与统一导出**：
   - 每个权威媒体独占 `crawlers/<source>_crawler.py`，严禁在单个爬虫中耦合或污染其他信源逻辑。
   - 所有对外调度函数（`crawl_<source>`、`is_<source>_url`）必须在 `crawlers/__init__.py` 显式导入并加入 `__all__`。
   - 模块头部必须声明 `from __future__ import annotations`，所有类型标注显式从 `typing` 导入（兼容 CI Python 3.12）。
2. **标准返回字段与双轨兼容**：
   - 返回 `dict` 须包含清洗后的 `title`、`author`、`paragraphs`（实质报道段落 ≥ 3 段）、`paras_count`、`cover_image`（本地化 `/images/...` 或官方高清原图，禁止小尺寸头像/库存假图，无图回退 `/images/og-default.jpg`）。
   - 接收 `ArticleExtractor` 等第三方输出时必须双向兼容 `ext.get("cover_image") or ext.get("image_url")`。
3. **强制过滤、共享电讯黑名单与缓存防投毒**：
   - 必须接入 `crawlers/content_filters.py` 的段落清洗与共享电讯黑名单（`BLOCKED_SYNDICATION_DOMAINS` / `is_blocked_syndication_target()`）：零配图注释（Caption）、零摄影署名、零邮件推广尾巴、零评论引导语、零付费墙试读文本。
   - **禁止放行高噪经纪/摘要站**：所有带二级渗透能力的爬虫（`editorial_dom`、`bloomberg`、`ft`、`reuters`、`wsj`、`barrons`、`nikkei`、`economist`、`marketwatch`）必须在 RSS 候选及解码后目标域名双阶段拦截 `BLOCKED_SYNDICATION_DOMAINS`（含 `tradersunion.com`、`seekingalpha.com`、`investing.com`、`benzinga.com`、`fool.com`、`securities.io`、`livemint.com`、`insidermonkey.com`、`kitco.com`、`etmarkets.com`、`scroll.in`、`bgnes`、`investify.pk`、`kalkine*`、`fairobserver.com`、`newsquawk.com` 等，严禁加入白名单）。
   - 持久化缓存读写必须校验 `is_cached_article_valid` 并**统一调用 `editorial_dom.save_disk_cache()` 原子落盘（`.tmp` + `os.replace()`，严禁 `open(..., "w")` 直写 `*_cache.json`）**；离线批洗 `data/*_cache.json` 时须仅校验含非空 `paragraphs` 列表的正文缓存条目，严禁对 `arxiv_cache.json`、`chatbot_arena_cache.json` 等非正文缓存盲调 `is_cached_article_valid()`。
   - 提取 URL slug 必须先 `re.sub(r'^-+|-+$', '', slug)` 净化，严禁带前导 `-` 拼入搜索引擎查询。
   - 二级电讯穿透必须经 `content_filters.is_article_relevant_to_title()` 执行**≥ 50% 整词语义双校验**（校验标题+首段，`ft` 体内 ≥ 55%），严禁盲取首条；离线传入 `html_text` 时必须短路跳过网络渗透；`<figcaption>` 提取严禁误套用 `is_photo_caption_or_credit`。
4. **注册表同步与必跑验证**：
   - 新增或重命名爬虫后，必须同步更新 `crawlers/__init__.py`、`tools/audit_source_crawlers.py`（`crawler_specs` 须覆盖全量 44 个独立爬虫）、`tools/fast_index.py`（`SOURCE_REGISTRY`），并依次执行：
     ```bash
     python tools/audit_source_crawlers.py
     python tools/fast_index.py --sync
     python tools/verify_code_integrity.py
     ```

### 1.5 全量爬虫防污染 5 条铁律 (Systemic Anti-Pollution Redlines)

1. **严禁裸降级全页 `<p>` 抽取**：缺失正文容器（`.n-content-body` / `<article>` / `<main>`）时必须判定为付费墙或拦截页并转入二级穿透，严禁回退 `re.findall('<p>', html_text)`、`else html_text` 或 `soup.find("article") or soup`。
2. **全量 HTML 付费墙/拦截检测**：严禁仅截断 `html_text[:4000]` / `[:6000]` 检测拦截词，必须扫描全文 HTML 与订阅定价壁垒特征。
3. **统一收敛净化、正则安全边界与社媒/视频纯化**：
   - **统一收敛、正则预编译与社媒/标题纯化**：`crawlers/content_filters.py` 正则必须预编译并带子串卫语句（`_GLUED_PREFIX_SUBS` + `_NEWSLETTER_PROMO_UNION` / `_PAYWALL_LOGIN_UNION` / `_WATERMARK_CLI_UNION`）；非词标点（如 `:`、`.`、`！`）后严禁追加 `\b` 词边界；新增规则须同步更新断言 24（含 `article_content*`、Business Wire/PR Newswire、`Odd Lots`/`The Algorithm`/`Roundtables`/LBC/FT gift/`My Alerts`/U.S. News Staff/Moneywise/`UA.News`/Seeking Alpha/Future commission、Reuters widget、`AI-generated illustration Key Points ... View more`、`REUTERS/.../Illustration`、`Photograph: .../Getty Images`、`NATURALGAS1!` 等）及 Worker `CELEB_SAAS_PROMO_RE`（含 `amzn.to/`、`utm_source=x`、`lowest price in/on the market`、`try the workflow, link below`）。`reuters_crawler.py` 二级渗透须校验 `pubDate` 与原始 `(Reuters)` dateline（±1自然日/≈24h，防旧稿错配）；`venturebeat_crawler.py` 拦截 PR 通稿；`bloomberg_crawler.py` 校验 `target_date` 与 RSS `pubDate`/首段日期（±1自然日/≈24h）并剥离 `AI-generated illustration Key Points ... View more`；`editorial_dom.py` 禁裸扫 `<p>`；Techmeme/OpenAI/Reuters 标题与封面守恒。
   - **DOM/Ticker/SVG/字符边界与社媒/工具/视频 SSOT 铁律**：Nikkei 等分解 `nav`/`header`/`footer`/`svg`/`style`；道琼斯剥离禁加 `re.I`；`.cls-` 与行内摄影署名全局剥离；禁 `\U0001D54F`。社媒（`content_filters.py` / `fetcher.py` / `apify_crawler.py` / `broadcaster.js`）拦截无效路由句柄（`i`/`web`/`status` 等）、Elon 纯 SpaceX/Model Y/Neuralink 非 AI 帖与无 AI 实质的 VIP `@reply`。`viral_video_engine.py` 严禁注入伪造滚动时间戳的硬编码 TikTok 假视频，并拦截 `roblox`/`gbob`/`3d horror shorts`/`simplilearn` 低质视频。`daily_tools_radar.py` 与 `fetcher.py` 拦截空描述 HF Space、个人猎奇 Show HN、模型发布新闻冒充工具及独立词 `chat` 误放行。
4. **全衍生字段原子清除自愈（防残毒回流）**：发现污染条目自愈或推送同步前，必须经 `scrub_poisoned_news_item` 与 `sanitize_editorial_text_fields` 同步清空/重建 `content_snippet`、`lead_paragraph`、`summary_en/zh`、`paragraphs/paragraphs_zh`、`article_content/article_content_zh`、`fact_bullets_en/zh`、`ai_analysis`（字段级过滤仅检测 `PHOTO_CAPTION_INDICATORS` 正则而不应套用 `len<5` 短词阈值，摘要截断须经 `_trim_to_complete_sentence` 收敛并禁用悬空 `…`）；清洗前须先经 `extract_and_strip_image_credits()` / `extract_cover_credit_from_paragraphs()` 将内联图片来源迁至空的 `image_caption` / `image_caption_zh` 再剥离正文，并同步拦截 `Missed Nvidia in 2009?... Continue »`、`Keep reading with THE DECODER+` / `使用解码器+继续阅读` 与 `在X平台上关注...并在Instagram上关注`（与断言 24 `inline_image_credit`、`motley_fool_inline_nvidia`、`decoder_plus_upsell` 对等）。
5. **CI 静态红线固锁**：`tools/audit_source_crawlers.py` 静态校验全量爬虫禁止裸 `<p>` 降级、禁止半截 WAF 检测且必须接入 `content_filters`；`tests/test_data_quality_gate.py` 断言 19、21、24 同步巡检 `content_snippet`、`lead_paragraph`、`ai_analysis` 与 AI/财经全字段纯净度。

---

## 2. 福布斯信源固锁守则 (Forbes — Contract Frozen)

- **调度入口**：凡 `forbes.com` 统一经 `crawlers/forbes_crawler.py` 的 `crawl_forbes` 与 `is_forbes_url` 调度。
- **纯净标题与真实记者署名**：严禁 `Source: ... (Author/Forbes)` 等聚合前缀泄漏至标题，必须经 `clean_forbes_title` 剥离；记者署名优先从 `/sites/{author_slug}/` 或电讯网络解析，杜绝笼统标记为 `Forbes`。
- **真实配图与零版权锁盒**：官方配图（`imageio.forbes.com`）自动下载托管至 `/images/forbes_{slug}.jpg`，无图仅回退 `og-default.jpg`；落地页须具备 ≥ 3 段实质正文（`paragraphs` / `paragraphs_zh`），严禁出现 `Protected by source publisher copyright or login requirements...` 版权锁盒占位符。

---

## 3. 欧洲科技信源固锁守则 (Tech.eu — Contract Frozen)

- **调度入口**：凡 `tech.eu` 统一经 `crawlers/techeu_crawler.py` 的 `crawl_techeu` 与 `is_techeu_url` 调度。
- **纯净标题与真实记者署名**：严禁 `(John Reynolds/Tech.eu)`、` - Tech.eu` 等聚合后缀泄漏至标题，必须经 `clean_techeu_title` 剥离；记者署名优先从 JSON-LD `NewsArticle`（`author.name`）或标题后缀解析，杜绝笼统标记为 `Tech.eu`。
- **真实配图与零评论杂质**：官方高清配图（`cdn.tech.eu/uploads/`）自动下载托管至 `/images/techeu_{slug}.png/.jpg`，无图仅回退 `og-default.jpg`；正文须经 `clean_techeu_paragraphs` 过滤 `Would you like to write the first comment?` 等评论引导语及邮件订阅杂质，确保 ≥ 3 段实质正文。

---

## 4. 谷歌 DeepMind Institute 信源固锁守则 (DeepMind — Contract Frozen)

- **调度入口**：凡 `institute.deepmind.com` 与 `deepmind.google` 特稿/博文统一经 `crawlers/deepmind_crawler.py` 的 `crawl_deepmind` 与 `is_deepmind_url` 调度。
- **纯净标题与科学家署名**：严禁 Techmeme 等聚合前后缀泄漏，必须经 `clean_deepmind_title` 净化；署名优先从 JSON-LD `Article`（`author.name`、`author.jobTitle`）解析科学家姓名及官方研究职务（如 `Research Scientist at Google DeepMind`），杜绝笼统标记为 `DeepMind`。
- **真实配图与零版权锁盒**：官方高清大图（`lh3.googleusercontent.com`）自动下载托管至 `/images/deepmind_{slug}.jpg`，无图仅回退 `og-default.jpg`；须保留完整特稿正文，严禁版权锁盒占位符。
- **Sitemap 主动发现**：保留 `crawl_deepmind_sitemap` 巡检 `https://institute.deepmind.com/sitemap.xml` 的主动发现链路。

---

## 5. 彭博社信源固锁与电讯穿透守则 (Bloomberg — Contract Frozen)

- **调度入口**：凡 `bloomberg.com` 统一经 `crawlers/bloomberg_crawler.py` 的 `crawl_bloomberg` 与 `is_bloomberg_url` 调度。
- **双轨图片字段兼容**：接收 `ArticleExtractor` 结果时必须兼容 `ext.get("cover_image") or ext.get("image_url")`，严禁因字段名差异静默丢弃合法配图。
- **电讯加权评分与屏蔽金融垃圾爬虫**：
  - 二级电讯检索（Bing News RSS / open syndication）必须屏蔽无图、机翻、截断严重的金融评级爬虫：`marketscreener.com`、`zonebourse.com`、`streetinsider.com`、`investing.com`、`finviz.com` 等。
  - 遍历候选结果时严禁遇到首个 ≥ 3 段文本就盲目提前 `return`，必须执行多候选综合质量加权评分（高清原图 +100、权威电讯伙伴 +30、真实记者署名 +20），优先收录图文俱全报道。
  - 高清大图（1200×800 / 1200×628）经 `localize_bloomberg_image` 下载托管至 `/images/bloomberg_{slug}.jpg`，严禁无关库存假图或泛型头像。
- **零图注与社媒分享杂质**：正文须经 `_clean_paragraph` 熔断剥离前置图注（`... | Bloomberg`）与社媒分享栏（`SHARE/SAVE X Facebook LinkedIn ...`）；优先提取现场撰稿记者真名（如 `Saritha Rai`），杜绝笼统标记为 `Bloomberg News`。
- **头条链路字段透传**：`curator_engine.py` 组装 `data/curated_column_highlights.json` 时必须保留并透传 `cover_image`、`image_url` 与 `author`，严禁丢失导致前台回退品牌卡。

---

## 6. 金融时报信源独立穿透守则 (Financial Times — Contract Frozen)

`crawlers/ft_crawler.py` 已实现三层独立穿透闭环：
- **信源身份强制归位**：凡指向 `ft.com/content/...` 的条目无论经 Hacker News、Google News 还是官方 AI RSS 传入，统一归属 `source = "Financial Times"` 并剥离 `?syn-...` 追踪参数防重复建档。
- **官方 RSS + 双源公开新闻穿透**：直连 `403`/付费墙时，优先通过 FT 官方公开 RSS（`artificial-intelligence?format=rss` / `technology?format=rss`）按 UUID 还原原厂标题与时间戳，再经 Google News + Bing News 双轨穿透权威公开报道；**严格执行标题关键词重合度 `>= 35%` 与多候选综合打分**（屏蔽 `luxtimes.lu`、`marketscreener.com`、`zonebourse.com`、`streetinsider.com`、`investing.com`、`finviz.com` 等拦截/垃圾站点，过滤 Cloudflare/Anubis 验证拦截词）。
- **高清配图本地化与缓存防投毒**：合法新闻配图本地化托管至 `public/images/ft_{hash}.jpg`（映射 `https://ainewsradar.xyz/images/ft_{hash}.jpg`），读取 `data/ft_cache.json` 时必须经 `has_paywall_or_truncation_noise` 与本地图片存在性双重复检，严禁脏缓存回流。
- **全站广告图熔断 (`is_ad_or_promo_image`)**：封面与正文图片抓取必须先剥离 `<aside>` / `<ins>` / `<iframe>` / 广告容器，拦截广告联盟域名（DoubleClick/GoogleSyndication/Outbrain/Taboola 等）、`/ads/` 路径、赞助/推广语义属性及 IAB 标准广告横幅尺寸（`728×90`、`300×250`、`970×90`、`160×600` 等），误伤合法 AI 广告产业报道时不得误封 `-ad-` 连字符slug。

---

## 7. Hacker News 高信噪比发现与站内讨论抽取守则 (Hacker News — Contract Frozen)

`crawlers/hackernews_crawler.py` 已确立独立的双轨发现与严格准入契约：
- **双轨发现 + 高赞硬门槛 (`is_high_value_hn_story`)**：放弃 `points >= 5` 低质时间流，改为 `search_by_date (points >= 30)` + `tags=front_page` AI 专题双轨发现：
  - 站内 `Ask HN` / 讨论帖强制 **`points >= 50` 且 `comments >= 15`**；
  - 外链工程/论文/博客强制 **`points >= 30`**（`Show HN` 须 **`points >= 30` 且 `comments >= 8`**），且必须具备 **`>= 800` 字符与 `>= 3` 段纯叙述正文**（`is_substantive_hn_external_article`），坚决剔除以 `// ` 代码注释、`README.md` 与 CLI 安装命令为主的单页小工具展示页。
- **负向语义与招聘噪声屏蔽 (`HN_ANTI_OR_OFFTOPIC_RE`)**：坚决拦截 `"without AI"`、`"no AI"` 逆向闲聊水帖、职业焦虑吐槽与 YC 招聘链接（`jobs.ashbyhq.com` / `greenhouse.io` / `lever.co`）。
- **杜绝空壳复读与真实内容抽取 (`crawl_hackernews`)**：
  - 外链文章强制经 `resolve_canonical_source_from_url` 归位至原发媒体/实验室（如 `Wall Street Journal`、`Financial Times`、`OpenAI`），不再错标为 `Hacker News`；
  - 站内讨论贴强制通过 Algolia Items API (`/api/v1/items/{id}`) 抓取主楼发问与最高赞工程评论（正文 `< 250` 字或少于 2 段直接丢弃，严禁写入 `"Hacker News discussion: X points, Y comments."` 空壳占位符）。

---

## 8. 新增 7 路独立信源与共享 DOM 纯化层 (`crawlers/editorial_dom.py`)

为消除高频英文科技/政经信源缺失封面图与页眉/订阅条粘连缺陷，新增共享纯化与本土化图床引擎 `crawlers/editorial_dom.py`（双向 `og:image`/`twitter:image`、`JSON-LD`、`Google News` 跳转解码、`/images/<src>_<hash>.jpg` 本地化及 `clean_article_paragraphs` 硬过滤），并新增 7 个隔离爬虫模块使注册爬虫总数扩展至 39 个：
- `crawlers/venturebeat_crawler.py` (`is_venturebeat_url`, `crawl_venturebeat`)：自动解码 `news.google.com` 跳转并抓取 `wp-content` 高清封面。
- `crawlers/axios_crawler.py` (`is_axios_url`, `crawl_axios`)：兼容 DOM 与 Next.js `__NEXT_DATA__` 块并剔除订阅条。
- `crawlers/guardian_crawler.py` (`is_guardian_url`, `crawl_guardian`)：剥离 `Prefer the Guardian on Google`、`view image in fullscreen` 与捐赠呼吁块。
- `crawlers/googleblog_crawler.py` (`is_googleblog_url`, `crawl_googleblog`)：覆盖 `blog.google`、`ai.google`、`research.google` 官方博客。
- `crawlers/businessinsider_crawler.py` (`is_businessinsider_url`, `crawl_businessinsider`)：JSON-LD 与 Wayback 穿透并过滤 Insider 推广块。
- `crawlers/politico_crawler.py` (`is_politico_url`, `crawl_politico`)：双向元数据图床提取并剥离 Playbook 订阅广告。
- `crawlers/theregister_crawler.py` (`is_theregister_url`, `crawl_theregister`)：剥离赞助白皮书推广与评论区并本地化 `regmedia` 配图。

---

## 9. 复用爬虫的混合同步、无图降级与跨层去重守则 (Hybrid Finance / OKX Pipeline)

当非视觉/量化下游（如 `scripts/finance_news_pipeline.py` 与 `scripts/finance_local_feed.py`）复用 `bloomberg`、`wsj`、`ft`、`reuters`、`cnbc`、`coindesk` 等隔离爬虫时：
1. **A+B 双层混合与本地隔离**：Layer A 优先通过 `If-None-Match (ETag)` 拉取云端信号流（`HTTP 304` 零流量复用）；仅当云端不可达或超期时自动切入 Layer B `--local-lite`，且本地输出严格限定于 `data/finance/local_*`，严禁写入 `public/` 或 `public/images/`。
2. **零图片下载抑制 (`--local-lite`)**：本地交易降级模式必须透传 `localize_cover=False` 并启用 `_suppress_crawler_image_downloads()` 临时屏蔽锁死爬虫的图片本地化函数（`finally` 保证还原），杜绝无用磁盘图片 I/O。
3. **四重去重与预解码跳过**：
   - RSS 抓取启用 `ETag`/`If-Modified-Since` 304 跳过；
   - **解码前标题预去重**：在调用慢速 `resolve_google_news_url()` 之前先执行 `is_duplicate_story()`（URL/ID/标题指纹/Jaccard ≥ 0.72），命中即跳过 Google News 跳转请求；
   - 缓存命中且有 ≥ 3 段正文时严禁重爬原站网页（缺译文仅补调 AI 研判）；
   - 跨层合并经 `merge_deduplicated_signals()` 优先保留含中文研判的富条目。
4. **云端图文保留与 `--local-lite` 严格边界**：仅本地量化 `--local-lite` 启用零图降负；云端发布链路（`run_finance_pipeline()`）与 `scripts/telegram_sync.py` **必须**保留真实 `cover_image` 与 `inline_images`，严禁将本地无图优化误传播至线上 Web 与 Telegram。
5. **URL 黑名单 + 字节级防伪 + 零外链回退**：
   - `content_filters.py`（`is_ad_or_promo_image`）、`bloomberg_crawler.py` 与 `reuters_crawler.py` 须拦截 `e-paper@2x.png`、`/static-content/`、`cts.businesswire.com/ct/` 等页眉/追踪链接；全库批处理调用 `is_ad_or_promo_image` 时须显式放行合法 `/assets/tool-previews/...` 工具预览图。
   - `crawlers/editorial_dom.py`（`is_valid_editorial_image_bytes`）强校验 `>= 440×240`，按宽高比、白底占比与边缘白度拦截极窄页眉、细长横幅、方形白边 Logo（`0.85<=r<=1.18 && white>=0.65 && border_white>=0.90`）及纯白底单色媒体横幅（`white>=0.88 && border_white>=0.95 && sat<0.008`）；调用 `is_ad_or_promo_image(img_url, ...)` 前须确认 `img_url` 含 `http(s)://` 或 `/images/` 前缀（禁传裸文件名导致全量误杀）；下载或校验失败严禁回退未校验外链。
6. **新增 5 路独立付费财经爬虫（全库扩展至 44 个隔离爬虫）**：
   - `crawlers/barrons_crawler.py` (`is_barrons_url`, `crawl_barrons`)：Barron's（道琼斯付费），DOM + Wayback + 电讯三层穿透，剥离道琼斯行情三角噪音。
   - `crawlers/nikkei_crawler.py` (`is_nikkei_url`, `crawl_nikkei`)：Nikkei Asia（亚盘宏观付费），`__NEXT_DATA__` + DOM + 电讯三层提取。
   - `crawlers/economist_crawler.py` (`is_economist_url`, `crawl_economist`)：The Economist（全球宏观付费），`__NEXT_DATA__` + Wayback + 电讯穿透。
   - `crawlers/marketwatch_crawler.py` (`is_marketwatch_url`, `crawl_marketwatch`)：MarketWatch（道琼斯高频数据），剥离行情噪音 + 三层穿透。
   - `crawlers/theblock_crawler.py` (`is_theblock_url`, `crawl_theblock`)：The Block（机构级加密金融/ETF），JSON-LD/DOM 全文 + 剔除免责声明。
   - 以上 5 个模块均支持 `localize_cover=False`（`--local-lite` 零图兼容）与 `strict_local=True` 字节级本地封面门禁，并同步复用 `politico_crawler`、`semafor_crawler`、`axios_crawler` 接入财经管线。


