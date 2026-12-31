# Public Frontend & Static Assets Rules (前端交互、渲染与静态资产守则)

> 本文件为 `public/` 目录作用域规则，与根目录 `AGENTS.md` 协同生效。
> 凡修改 `public/js/*.js`、`public/m/js/*.js`、`public/404.html`、静态 HTML 模板或 CSS/媒体资产时必须严格遵守。

---

## 1. SPA 弹窗导航与三池历史穿透

1. **弹窗优先不跳离上下文**：`#news`、`#celebrity`、`#tools`、`#videos`、`#prompts` 页签卡片点击须优先打开站内分析弹窗（`openAiNewsModal` / `openToolDetailModal`），严禁硬重定向打断分页与滚动位置。
2. **全量历史三池查找**：弹窗查找池必须同时覆盖 `cachedData`、`_volumeCache` 与 `cachedArchiveData`，确保深层历史分卷 0ms 秒开。
3. **按需分卷、404 救赎与防循环回跳**：翻页按需拉取 `vol_{N}.json`（96 条/卷），严禁拉取单体大归档；`public/404.html` 必须将未静态化单篇直链重定向至 `/#news?open={id}&from=404`（含 `/zh/` 与 `tools`）。`public/js/app.js` 与 `public/zh/js/app.js` 的 `openAiNewsModal` / `openToolDetailModal` 在内存池未命中时须经 `findArchiveItemAcrossVolumes()`（每批 6 卷并发）检索历史分卷；若仍未命中且存在 `from=404` 或 `open=<id>`，须用 `history.replaceState` 剥离 `open`/`from` 并 Toast 提示，**严禁**回跳 `/news/{id}` 或 `/tools/{id}.html` 形成 404 死循环。注意 `public/index.html` 与 `public/zh/index.html` 共用 `/js/app-v746.min.js?v=<N>`，改动 `app.js` 后须重编 EN/ZH 双端 `app-v746.min.js` 与 `app.min.js` 并同步递增 `?v=<N>`（当前 `v=9`）。

---

## 2. SSR / CSR 双轨渲染同构与防伪红线

1. **水合时间戳强校验**：`public/js/app.js` 复用首页静态 SSR DOM 前，必须校验 `ssrUpdated && data.updated_at && ssrUpdated === data.updated_at`；不一致时强制执行 `renderUI()` 重新渲染。
2. **视频时效双轨对齐**：
   - `public/js/app.js` 必须保留 `formatVideoTime` 及历史时间防伪拦截关键词（`year`、`month`、`week`、`年前`、`月前`），严禁给历史视频伪造 `TODAY` / `24h 飙升` 标签。
   - 凡改动卡片渲染规则，须同步检查 `content_publisher.py`（SSR）、`public/js/app.js`（桌面 CSR）与 `public/m/js/mobile.js`（移动 CSR）。
3. **DOM 降级正文提取卫语句**：弹窗降级解析正文时，若目标节点为纯列表（`UL`/`OL`）或内部缺少 `<p>` 段落，严禁渲染为“深度报道原文实录”，防止要点列表冒充正文。
4. **严禁语言泄漏与半截括号**：英文版（`/en/`）及 `_en` 渲染零中文字符；模型适配范围按 `AGENTS.md` §8 使用通用能力梯队，严禁硬编码过时微版本号。
5. **置顶推文双轨同构与关键词防裁剪**：
   - `public/js/app.js` 检索推文与置顶条目必须优先读取全局 `cachedData`（`cachedData.grouped?.celebrity`、`cachedData.items`），严禁仅依赖不存在的 `window.newsData` 或局部越域变量；前后端 `isTiboResetTweet` / `isAntigravityResetTweet` / `is_pinned_reset_tweet` 时效窗口统一保持 `48h`（`@thsottiaux` Codex 与 `@_mohansolo` Varun Mohan Antigravity 重置同规则置顶，多条自动轮播）。
   - `format_tibo_pinned_card` 与 `renderTiboPinnedCard` 严禁在提取 `reset` / `重置` 关键句前对多段正文做定长 `250` 字符硬截断；若核心重置声明位于后段，须自动组排“首句 + 重置核心句”并配合 `leading-snug line-clamp-4` 确保卡片首屏可见。
6. **双语入口与 `localStorage` 状态同构**：
   - `public/index.html` 与 `public/js/app.js` 须与移动端（`public/m/index.html`、`mobile.js`）及静态详情页（`page_language.js`）保持一致：当 `localStorage.ai_radar_user_site_lang` 为 `chinese_simplified` 或 `chinese_traditional` 且访问非 `/zh` 路径时，须立即跳转 `/zh`（保留 `search` 与 `hash`），严禁在英文 `/` 页面将 `#site-lang-select` 设为中文从而阻塞下拉框 `onchange` 并屏蔽语言建议气泡；`/zh` 路径下严禁让 `currentSiteLang` 回落为 `english`。
   - `initTranslateEngine()` 必须在 `typeof translate === 'undefined'` 早退之前完成 `#site-lang-select` 同步、`/zh` 语言基线矫正及 `chinese_traditional` 的 `ensureChineseConverter` 繁中转换，防止 SSR 命中跳过 `renderUI()` 时语言状态失效。
7. **首页工具多生态首屏同构**：`renderHomeTools()` 默认 `'new'` 页签排序后须执行 `github` / `web` / `huggingface` 三源首屏代表性抽样（各取最新 1 款，不足再按时间补齐 3 张），与后端 `tool_fusion.py` 保持一致，避免 GitHub `pushed_at` 单源时间戳挤压其他来源。

---

## 3. 图片直连、破损自愈与零 Monetag 资产锁

1. **CDN 直连 (AGENTS.md Rule 4.1)**：图片统一走自托管 `/images/...` 或官方直链（如 `i.ytimg.com`），严禁 `wsrv.nl` 代理；缺省仅回退 `/images/og-default.jpg`（且须保留 `public/images/thumbnails/og-default.webp`，因 `app.js` `optimizeImageUrl()` 会重写 `/images/og-default.jpg` 至缩略图路径）。
2. **加载失败隐藏父容器**：`<img>` 的 `onerror` 须隐藏整个父链接/媒体容器（`this.closest('a')?.style.display='none'`），绝不残留空白占位框。
3. **零 Monetag 与静态资产完整性**：严禁引入任何 Monetag 脚本、跳转或验证 meta；核心版本化 CSS/JS（如 `/css/style-v735.min.css`、`/js/app-v746.min.js`）必须完整存在且非空（受 `tests/test_data_quality_gate.py` 断言 22 硬校验）。
4. **联盟展示与静态主题同步**：修改 `public/js/monetization.js`、`public/js/page_theme.js` 或商品图时，必须遵循 `.agents/skills/affiliate-ui-and-theming/SKILL.md` 与 `.agents/skills/firebase-deploy-and-cache/SKILL.md`（同步更新 `PHOTO_VER` / `?v=<N>` 缓存破坏参数，并确保主站 Cloudflare Pages `public/_headers` 与备用 `firebase.json` 缓存规则同步）。
5. **封面图片来源仅入 `<figcaption>`，严禁滞留正文**：`tool_news_publisher.py` 静态落地页、桌面弹窗（`public/js/app.js`、`public/zh/js/app.js` + `#ai-modal-image-caption`）与独立财经内参弹窗（`public/fin-desk-9k4x7m/desk.js` + `#fin-modal-image-caption`）须将封面图包裹于 `<figure>` 内并仅在图片下方 `<figcaption>` 展示来源/署名；正文渲染器同步兜底剥离历史分卷中残留的内联署名与 `Missed Nvidia` / `THE DECODER+` 推广段。

---

## 4. 变更交付与双端复核

1. 修改 `src/input.css` 或 HTML 中的 Tailwind 类（含 `dark:bg-[#...]` 主题色）后，必须执行 Tailwind 构建并同步覆盖 HTML 与断言 22 引用的版本化 CSS（如 `public/css/style-v736.min.css` / `style-v735.min.css`），核验新样式已编入压缩包；修改 `public/js/app.js` 后，必须使用 `npx --no-install terser public/js/app.js -c -m -o public/js/app-v746.min.js`（并同步 `app.min.js` 与中文镜像 `public/zh/js/app.js`、`public/zh/m/js/mobile.js` 的通用交互逻辑），再重跑 `content_publisher.py` 与双门禁（`python tools/verify_code_integrity.py` + `python tests/test_data_quality_gate.py`）。因 `firebase.json` 与 `public/_headers` 对版本化静态资源配置了长缓存，调整任意 `Cache-Control` 规则必须双文件齐改，更新 `app-v746.min.js` 后保留原文件名满足断言 22 并递增 `public/index.html` 与 `public/zh/index.html` 中 `/js/app-v746.min.js?v=<N>` 版本号。
2. 通过 `python tools/safe_sync.py` 推送上线后，必须对主生产域名 `https://ainewsradar.xyz`（Cloudflare Pages，无限带宽）现场抓包确认 HTTP `200`、最新 `updated_at` 及静态资源生效；备用域名 `https://ai-radar-news.web.app` 受 Firebase Spark 配额限制可能返回 `HTTP 509 Quota Exceeded`，验收与分享以 `ainewsradar.xyz` 为准。全站需同步满足 `tests/test_data_quality_gate.py` 24 项门禁断言。

---

## 5. 不公开独立静态栏目规范 (Unlisted Static Subpaths & Assertion 8 Guard)

凡在 `public/` 下创建不加入公开主导航的独立栏目（如 `public/fin-desk-9k4x7m/`）：
1. **HTML 零中文硬红线（断言 8 兼容）**：`tests/test_data_quality_gate.py` 断言 8 会全量扫描 `public/zh/` 以外所有 `public/**/*.html` 的中文字符。此类页面的 `index.html` 必须保持纯英文/ASCII 骨架（零 `[\u4e00-\u9fff]`），中文界面文案与双语正文全部由独立脚本（如 `desk.js`）与数据 JSON 水合渲染。
2. **全链路反收录与零公开曝光**：HTML `<head>` 必须声明 `<meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex">`，并在 `public/_headers` 与 `firebase.json` 为该路径配置 `X-Robots-Tag: noindex, nofollow, noarchive`；**严禁**将其写入 `public/index.html`、`public/zh/index.html`、`robots.txt`、`sitemap.xml`、`news-sitemap.xml`、`feed.*`、`llms*.txt` 或 `indexnow_submitter.py`。
3. **数据与样式隔离复用**：样式复用 `/css/style-v736.min.css` 与 `/js/page_theme.js`（零 Monetag），数据存放在独立子目录（如 `public/fin-desk-9k4x7m/data/`），严禁混入 `public/data/latest_news.json`（守住 850 KB 体积红线）。
