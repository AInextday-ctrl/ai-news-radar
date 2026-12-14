#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/practical_hub_engine.py
100% Legal, Zero-Barrier Consumer AI Hub Engine & Bilingual Website Publisher.

Generates 3 high-appeal, everyday-user categories (complementing the existing 24h Surging Tools Radar):
1. `freebies`    — 100% Legal Free Open-Source Alternatives & Official Free AI Perks (Save $10-$50/mo)
2. `consumer_ai` — Zero-Code Browser-Ready Consumer AI Apps (strictly filters out dev/CLI repos!)
3. `playbooks`   — Ready-to-Copy AI Prompts & Side-Hustle Workflows (evergreen LLM tiers, zero micro-versions)

Outputs:
- Structured payloads for Telegram Bot Worker D1 sync (`scripts/telegram_sync.py`)
- Bilingual static showcase pages (`public/hub/index.html` [pure EN] & `public/zh/hub/index.html` [ZH])
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

DEV_JARGON_RE = re.compile(
    r"\b(sdk|cli|api\s+wrapper|kernel|cuda|compiler|linter|docker|kubernetes|k8s|"
    r"pentest|security\s+audit|code\s+review|pull\s+request|git\s+hook|mcp\s+server|"
    r"harness|devops|terraform|postgres|sql\s+engine|benchmark|evals?)\b",
    re.I,
)


def _make_id(prefix: str, slug: str) -> str:
    return f"{prefix}_" + hashlib.sha1(f"{prefix}:{slug}".encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Category 1: 100% Legal Free Open-Source Alternatives & Official AI Perks
# ---------------------------------------------------------------------------
CURATED_FREEBIES: List[Dict[str, Any]] = [
    {
        "slug": "photopea-ps-alt",
        "name": "Photopea",
        "url": "https://www.photopea.com/",
        "replaces_en": "Adobe Photoshop",
        "replaces_zh": "Adobe Photoshop",
        "savings_en": "Save $22.99/mo",
        "savings_zh": "省 $22.99/月",
        "tag_en": "Browser Free Alt",
        "tag_zh": "网页免装平替",
        "sector_en": "Image Editing",
        "sector_zh": "修图设计",
        "summary_en": "Full-featured browser image editor supporting PSD, AI, Sketch, and Figma files with zero installation.",
        "summary_zh": "打开浏览器直接用的全能 PS 平替，原生支持 PSD / Figma / Sketch 分层文件，零安装免费使用。",
        "tips_en": "Open directly in any desktop browser; supports layers, masks, smart objects, and AI background removal.",
        "tips_zh": "电脑浏览器直开即用，完整支持图层、蒙版、智能对象、钢笔工具与一键抠图，日常修图完全无需装 PS。",
    },
    {
        "slug": "davinci-resolve-pr-alt",
        "name": "DaVinci Resolve (Free)",
        "url": "https://www.blackmagicdesign.com/products/davinciresolve",
        "replaces_en": "Premiere Pro & After Effects",
        "replaces_zh": "Premiere Pro / AE",
        "savings_en": "Save $22.99/mo",
        "savings_zh": "省 $22.99/月",
        "tag_en": "Official Free Edition",
        "tag_zh": "官方永久免费版",
        "sector_en": "Video Editing",
        "sector_zh": "视频剪辑调色",
        "summary_en": "Hollywood-grade video editing, Fusion VFX, Fairlight audio, and industry-leading color grading — free forever.",
        "summary_zh": "好莱坞级视频剪辑 + 行业第一调色 + 音频后期全套，官方免费版无水印、不限导出时长。",
        "tips_en": "Supports up to 4K 60fps export with zero watermarks on Windows, macOS, and Linux.",
        "tips_zh": "免费版即支持最高 4K 60 帧无水印导出，支持 Windows / macOS / Linux，剪辑自媒体与商业片绰绰有余。",
    },
    {
        "slug": "google-ai-studio-free",
        "name": "Google AI Studio",
        "url": "https://aistudio.google.com/",
        "replaces_en": "Paid AI Chat & API Credits",
        "replaces_zh": "付费大模型对话与 API",
        "savings_en": "Save $20+/mo",
        "savings_zh": "省 $20+/月",
        "tag_en": "Official Free Tier",
        "tag_zh": "官方免费羊毛",
        "sector_en": "Frontier AI & API",
        "sector_zh": "大模型与免费额度",
        "summary_en": "Official Google workbench offering generous free access to multimodal frontier models, huge context windows, and free API keys.",
        "summary_zh": "谷歌官方免费大模型工作台，支持超长上下文阅读 PDF/视频/音频，并可免费申领开发者 API 额度。",
        "tips_en": "Upload entire 1-hour videos, large PDFs, or audio recordings to summarize and extract structured notes for free.",
        "tips_zh": "支持直接上传长达 1 小时的视频、整本电子书 PDF 或录音文件免费总结分析，普通人最值得薅的官方大模型羊毛。",
    },
    {
        "slug": "stirling-pdf-acrobat-alt",
        "name": "Stirling-PDF",
        "url": "https://github.com/Stirling-Tools/Stirling-PDF",
        "replaces_en": "Adobe Acrobat Pro",
        "replaces_zh": "Adobe Acrobat / 付费 PDF 会员",
        "savings_en": "Save $19.99/mo",
        "savings_zh": "省 $19.99/月",
        "tag_en": "Open-Source Free",
        "tag_zh": "开源免费平替",
        "sector_en": "PDF & Documents",
        "sector_zh": "PDF 万能处理",
        "summary_en": "All-in-one open-source PDF toolkit: merge, split, OCR, compress, sign, convert to Word/images with 100% local privacy.",
        "summary_zh": "全能开源 PDF 工具箱：合并拆分、OCR 文字识别、压缩、去水印、转 Word/图片一站搞定，免交 PDF 会员费。",
        "tips_en": "Runs locally or via free hosted web instances without uploading private contracts to sketchy converters.",
        "tips_zh": "既可本机离线运行保护合同隐私，也可使用官方演示站，彻底告别网上各种限页数/要充值的 PDF 网站。",
    },
    {
        "slug": "obsidian-notion-alt",
        "name": "Obsidian",
        "url": "https://obsidian.md/",
        "replaces_en": "Paid Note & Knowledge SaaS",
        "replaces_zh": "付费云笔记与知识库",
        "savings_en": "Save $10/mo",
        "savings_zh": "省 $10/月",
        "tag_en": "Free Local-First",
        "tag_zh": "个人永久免费",
        "sector_en": "Notes & Knowledge",
        "sector_zh": "个人知识库",
        "summary_en": "Lightning-fast local Markdown knowledge base with bi-directional links, canvas whiteboards, and 1,500+ community plugins.",
        "summary_zh": "本地优先的双链知识库神器，免费支持无限笔记、白板导图与上千款社区插件，数据 100% 掌握在自己硬盘里。",
        "tips_en": "Pair with iCloud, OneDrive, or Git for zero-cost multi-device sync across desktop and mobile.",
        "tips_zh": "搭配 iCloud / OneDrive 或 Git 即可零成本实现电脑与手机多端同步，再也不用担心云笔记厂商跑路或涨价。",
    },
    {
        "slug": "onlyoffice-ms365-alt",
        "name": "ONLYOFFICE Desktop",
        "url": "https://www.onlyoffice.com/desktop.aspx",
        "replaces_en": "Microsoft 365 / WPS VIP",
        "replaces_zh": "Microsoft 365 / WPS 会员",
        "savings_en": "Save $9.99/mo",
        "savings_zh": "省 $9.99/月",
        "tag_en": "Open-Source Free",
        "tag_zh": "开源无广告平替",
        "sector_en": "Office Suite",
        "sector_zh": "办公三件套",
        "summary_en": "Clean, ad-free open-source Docs, Sheets, and Slides with native DOCX/XLSX/PPTX compatibility and built-in PDF editing.",
        "summary_zh": "无弹窗广告、原生高兼容 Word/Excel/PPT 格式的开源免费办公三件套，还内置免费 PDF 表单与注释编辑。",
        "tips_en": "Supports AI assistant plugins and preserves complex Word/Excel formatting far better than legacy free suites.",
        "tips_zh": "界面接近新版 Office，复杂表格与排版兼容性远胜老牌免费套件，并支持直接挂接 AI 写作助手插件。",
    },
    {
        "slug": "openrouter-groq-free-api",
        "name": "Groq & OpenRouter Free Tier",
        "url": "https://openrouter.ai/models?q=free",
        "replaces_en": "Paid LLM API Subscriptions",
        "replaces_zh": "高价 AI API 账单",
        "savings_en": "Save $15+/mo",
        "savings_zh": "省 $15+/月",
        "tag_en": "Official Free Quota",
        "tag_zh": "官方免费算力羊毛",
        "sector_en": "Free AI Models",
        "sector_zh": "免费模型聚合",
        "summary_en": "Unified OpenAI-compatible gateways offering official `:free` tiers across leading open-source reasoning and chat models.",
        "summary_zh": "聚合多家主流开源推理与对话大模型的官方免费通道（带 `:free` 标签），注册即可免费调用与接入各类客户端。",
        "tips_en": "Filter models by ':free' on OpenRouter or claim free daily fast-inference tokens on GroqCloud.",
        "tips_zh": "在 OpenRouter 搜索 `:free` 即可零成本体验多款顶级开源大模型，填进 Cherry Studio / ChatBox 即刻免费用。",
    },
    {
        "slug": "upscayl-topaz-alt",
        "name": "Upscayl",
        "url": "https://upscayl.org/",
        "replaces_en": "Topaz Photo AI / Paid Upscalers",
        "replaces_zh": "Topaz / 付费 AI 无损放大",
        "savings_en": "Save $199",
        "savings_zh": "省 $199 买断费",
        "tag_en": "Open-Source Free",
        "tag_zh": "免费本地 AI 神器",
        "sector_en": "AI Image Upscale",
        "sector_zh": "AI 模糊图变高清",
        "summary_en": "Free open-source desktop AI image upscaler that turns blurry low-res photos and logos into crisp 4K assets offline.",
        "summary_zh": "完全免费开源的本地 AI 图片无损放大神器，一键把模糊老照片、电商小图和 Logo 修复成 4K 超清大图。",
        "tips_en": "Batch-process dozens of e-commerce product images offline with zero per-image credit fees.",
        "tips_zh": "支持离线批量高清放大几十张商品图，不限次数、不收点数费，做电商和自媒体配图必备。",
    },
]

# ---------------------------------------------------------------------------
# Category 2: Zero-Code Browser-Ready Consumer AI Apps (NO coding required!)
# ---------------------------------------------------------------------------
CURATED_CONSUMER_AI: List[Dict[str, Any]] = [
    {
        "slug": "notebooklm-audio-study",
        "name": "Google NotebookLM",
        "url": "https://notebooklm.google.com/",
        "sector_en": "AI Research & Podcast",
        "sector_zh": "AI 资料消化 & 播客",
        "badge_en": "Browser Ready · Free",
        "badge_zh": "网页直开 · 免费",
        "summary_en": "Upload PDFs, YouTube links, or web articles to generate grounded Q&A, mind maps, and natural 2-host audio podcasts.",
        "summary_zh": "扔进 PDF、网页或 YouTube 链接，30 秒自动生成思维导图、精准溯源问答和双人中文播客，读书/看研报神级提效。",
    },
    {
        "slug": "gamma-ai-slides",
        "name": "Gamma",
        "url": "https://gamma.app/",
        "sector_en": "AI Presentations & Docs",
        "sector_zh": "AI 一键做 PPT",
        "badge_en": "Browser Ready · Freemium",
        "badge_zh": "网页直开 · 免费额度",
        "summary_en": "Paste an outline or document and watch AI generate polished, modern slide decks and web pages in 60 seconds.",
        "summary_zh": "输入一段大纲或粘贴文档，60 秒自动排好高颜值现代风 PPT 与网页卡片，支持一键导出 PowerPoint。",
    },
    {
        "slug": "napkin-ai-visuals",
        "name": "Napkin AI",
        "url": "https://www.napkin.ai/",
        "sector_en": "Text-to-Infographic",
        "sector_zh": "文字一键变配图",
        "badge_en": "Browser Ready · Free Tier",
        "badge_zh": "网页直开 · 免费版",
        "summary_en": "Highlight any paragraph of text and instantly turn it into clean business diagrams, flowcharts, and slide infographics.",
        "summary_zh": "把枯燥的文字段落直接变成专业流程图、商业架构图和公众号/PPT 配图，完全不懂设计也能 10 秒出图。",
    },
    {
        "slug": "perplexity-ai-search",
        "name": "Perplexity",
        "url": "https://www.perplexity.ai/",
        "sector_en": "AI Answer Engine",
        "sector_zh": "AI 联网深搜引擎",
        "badge_en": "Web & App · Free Tier",
        "badge_zh": "网页/App 直用",
        "summary_en": "Skip 10 blue links and ads — ask any question and get a concise, cited research answer directly from live web sources.",
        "summary_zh": "告别广告满屏的传统搜索，提问直接给出带权威来源引用的结构化深度结论，查资料效率提升 5 倍。",
    },
    {
        "slug": "suno-ai-music",
        "name": "Suno",
        "url": "https://suno.com/",
        "sector_en": "AI Music & BGM",
        "sector_zh": "AI 一键写歌配乐",
        "badge_en": "Browser Ready · Daily Free",
        "badge_zh": "网页直开 · 每日免费",
        "summary_en": "Type a mood, lyrics, or topic to create studio-quality songs and background music for videos in seconds.",
        "summary_zh": "输入几句歌词或画面情绪，30 秒生成唱片级人声歌曲或短视频无版权 BGM，每天送免费生成点数。",
    },
    {
        "slug": "canva-magic-studio",
        "name": "Canva Magic Studio",
        "url": "https://www.canva.com/magic/",
        "sector_en": "AI Design & Social Media",
        "sector_zh": "AI 海报与封面设计",
        "badge_en": "Browser Ready · Freemium",
        "badge_zh": "网页直开 · 零基础",
        "summary_en": "All-in-one visual design studio with AI background removal, magic resize, and instant social media thumbnail templates.",
        "summary_zh": "普通人做小红书封面、YouTube 缩略图和商业海报的一站式平台，集成 AI 扩图、消除路人与一键换尺寸。",
    },
    {
        "slug": "elevenlabs-voice-studio",
        "name": "ElevenLabs",
        "url": "https://elevenlabs.io/",
        "sector_en": "AI Voice & Dubbing",
        "sector_zh": "AI 真人级配音/译制",
        "badge_en": "Browser Ready · Free Tier",
        "badge_zh": "网页直开 · 免费额度",
        "summary_en": "Ultra-realistic multilingual voiceover, instant video dubbing, and sound effect generation for creators.",
        "summary_zh": "接近真人呼吸与情感的多语种 AI 配音与视频一键译制神器，做口播解说和出海视频配音极具质感。",
    },
]

# ---------------------------------------------------------------------------
# Category 3: Ready-to-Copy AI Playbooks & Side-Hustle Prompt Workflows
# (Strictly evergreen model tiers per AGENTS.md §8 — ZERO micro-versions!)
# ---------------------------------------------------------------------------
CURATED_PLAYBOOKS: List[Dict[str, Any]] = [
    {
        "slug": "viral-short-video-script",
        "sector_en": "Content & Traffic",
        "sector_zh": "自媒体爆款流量",
        "title_en": "3-Second Hook & Viral Short-Video Script Factory",
        "title_zh": "短视频 3 秒完播钩子与爆款口播脚本工厂",
        "summary_en": "Turn any topic into 3 high-retention opening hooks, a tight 60-second script, and visual shot cues for Reels/Shorts/TikTok.",
        "summary_zh": "输入任意主题，一键产出 3 组强留存前 3 秒钩子、60 秒高密度口播稿与镜头提示，适配抖音/小红书/YouTube Shorts。",
        "model_en": "Universal SOTA LLMs",
        "model_zh": "主流大语言模型通用",
        "prompt_en": (
            "Act as a top short-form video strategist (10M+ views).\n"
            "Topic: [INSERT TOPIC]\n"
            "Target Audience: [INSERT AUDIENCE]\n\n"
            "Deliver:\n"
            "1. Three 3-second opening hooks using curiosity gap, contrarian truth, or concrete numbers.\n"
            "2. One tight 60-second spoken script (~140 words) with zero fluff and short punchy sentences.\n"
            "3. Visual B-roll / on-screen text cues for every 5-second beat.\n"
            "4. One natural comment-triggering CTA at the end."
        ),
        "prompt_zh": (
            "你是一位操盘过千万播放的短视频内容总监。\n"
            "选题：[填写你的选题]\n"
            "目标受众：[填写目标人群，如职场人/宝妈/创业者]\n\n"
            "请直接输出：\n"
            "1. 3 个黄金前 3 秒开头钩子（分别用反常识、痛点提问、具体数字切入）。\n"
            "2. 一版 60 秒高节奏口播逐字稿（约 260 字，禁止空话套话，多用短句）。\n"
            "3. 每 5 秒对应的画面/字幕高亮提示。\n"
            "4. 结尾 1 句自然引导评论或收藏的互动话术。"
        ),
    },
    {
        "slug": "ecommerce-conversion-listing",
        "sector_en": "E-Commerce & Sales",
        "sector_zh": "跨境/电商高转化",
        "title_en": "High-Conversion Product Page & Review Pain-Point Miner",
        "title_zh": "电商爆款详情页重构与竞品差评痛点挖掘机",
        "summary_en": "Convert raw product specs and competitor negative reviews into persuasive Amazon/Shopify bullet points and FAQs.",
        "summary_zh": "把枯燥的商品参数和竞品 1 星差评，直接转化为高转化五点卖点、首屏核心标题与打消顾虑的 FAQ。",
        "model_en": "Universal SOTA LLMs",
        "model_zh": "主流大语言模型通用",
        "prompt_en": (
            "Act as a senior e-commerce conversion copywriter.\n"
            "Product & Specs: [PASTE PRODUCT INFO]\n"
            "Competitor 1-3 Star Reviews: [PASTE REVIEWS]\n\n"
            "Output:\n"
            "1. Top 5 buyer pain points extracted from competitor reviews.\n"
            "2. 3 SEO-friendly high-CTR product titles.\n"
            "3. 5 benefit-first bullet points (Feature -> Emotional Benefit -> Proof).\n"
            "4. 3 objection-handling FAQ pairs for the product page."
        ),
        "prompt_zh": (
            "你是资深跨境与电商转化文案专家。\n"
            "商品与卖点：[粘贴商品参数]\n"
            "竞品差评摘录：[粘贴竞品 1-3 星评价]\n\n"
            "请输出：\n"
            "1. 提炼竞品最致命的 5 个买家差评痛点。\n"
            "2. 3 个兼顾搜索词与高点击率的商品标题。\n"
            "3. 5 条「场景痛点 → 核心卖点 → 信任证据」结构的详情页卖点文案。\n"
            "4. 3 组打消下单犹豫的高转化问答（FAQ）。"
        ),
    },
    {
        "slug": "wall-street-earnings-brief",
        "sector_en": "Investing & Finance",
        "sector_zh": "投研财报速读",
        "title_en": "10-Minute Wall Street Earnings & Research Report Analyst",
        "title_zh": "10 分钟华尔街级财报与研报深度速读模板",
        "summary_en": "Distill dense 50-page earnings releases or analyst reports into growth drivers, hidden risks, and bull/bear cases.",
        "summary_zh": "把几十页英文财报、电话会纪要或行业研报，一键压缩为增长引擎、隐性风险红旗与多空核心分歧。",
        "model_en": "Frontier Reasoning LLMs",
        "model_zh": "主流长思维链 / 复杂推理大模型",
        "prompt_en": (
            "Act as a buy-side equity research analyst. Analyze the attached earnings release / report:\n"
            "[PASTE TEXT OR ATTACH PDF]\n\n"
            "Provide a structured 1-page memo:\n"
            "1. Beat/Miss Snapshot: Revenue, EPS, Margin, and Guidance vs. expectations.\n"
            "2. Top 3 Growth Engines (with exact numbers).\n"
            "3. Top 3 Red Flags / Hidden Risks management downplayed.\n"
            "4. Bull Case vs. Bear Case for the next 12 months.\n"
            "Do not invent any figures not present in the source."
        ),
        "prompt_zh": (
            "你是资深买方股票研究分析师，请分析以下财报/研报原文：\n"
            "[粘贴财报文本或上传 PDF]\n\n"
            "请严格基于原文输出一页纸投研备忘录（严禁编造原文没有的数字）：\n"
            "1. 核心业绩快照：营收、利润率、指引与预期对比。\n"
            "2. 最核心的 3 个增长引擎（附带原文精确数字）。\n"
            "3. 管理层轻描淡写但值得警惕的 3 个风险红旗。\n"
            "4. 未来 12 个月多头核心逻辑 vs 空头核心逻辑。"
        ),
    },
    {
        "slug": "resume-star-interview-coach",
        "sector_en": "Career & Income",
        "sector_zh": "职场升职加薪",
        "title_en": "JD-Aligned Resume Quantifier & STAR Interview Coach",
        "title_zh": "高薪简历量化重构与 STAR 模拟面试官",
        "summary_en": "Rewrite vague job duties into measurable ATS-ready achievements and simulate tough interviewer follow-ups.",
        "summary_zh": "把流水账简历改写成带量化成果的 HR 眼亮版本，并逐条匹配目标岗位 JD 演练高压追问。",
        "model_en": "Universal SOTA LLMs",
        "model_zh": "主流大语言模型通用",
        "prompt_en": (
            "Act as a Fortune 500 hiring manager.\n"
            "Target JD: [PASTE JD]\n"
            "My Resume: [PASTE RESUME]\n\n"
            "Tasks:\n"
            "1. Score ATS keyword match (0-100) and list top missing high-impact keywords.\n"
            "2. Rewrite my 5 weakest bullet points using Action Verb + Quantified Impact + Context.\n"
            "3. Ask me 5 tough behavioral interview questions tailored to my gaps, one at a time, and critique each answer using STAR."
        ),
        "prompt_zh": (
            "你是大厂资深招聘总监。\n"
            "目标岗位 JD：[粘贴岗位描述]\n"
            "我的当前简历：[粘贴简历内容]\n\n"
            "请分三步帮我优化：\n"
            "1. 给出简历与 JD 的匹配度评分，并列出最关键的缺失高频词。\n"
            "2. 把我最像流水账的 5 条经历，改写成「强动词 + 量化结果 + 业务背景」句式。\n"
            "3. 针对我的薄弱项，模拟 5 道高压面试官追问并给出 STAR 高分回答框架。"
        ),
    },
    {
        "slug": "landing-page-copy-architect",
        "sector_en": "Indie & SaaS",
        "sector_zh": "独立产品 / 落地页",
        "title_en": "High-Converting SaaS & Side-Project Landing Page Blueprint",
        "title_zh": "零代码独立产品 / 服务高转化落地页文案架构师",
        "summary_en": "Generate hero headline, social proof structure, objection-busting pricing table, and CTA copy for any product or service.",
        "summary_zh": "输入你的产品或服务点子，一键输出首屏痛点标题、信任背书布局、阶梯定价锚点与高转化转化按钮文案。",
        "model_en": "Universal SOTA LLMs",
        "model_zh": "主流大语言模型通用",
        "prompt_en": (
            "Act as a SaaS conversion architect.\n"
            "Product/Service: [DESCRIBE OFFER]\n"
            "Ideal Buyer: [DESCRIBE BUYER]\n\n"
            "Write complete landing page copy:\n"
            "1. Hero Headline (clear outcome in <10 words) + Subheadline + Primary CTA.\n"
            "2. 'Before vs. After' pain-to-relief section (3 contrasts).\n"
            "3. 3-tier pricing table with clear anchor pricing & 'Most Popular' framing.\n"
            "4. 4 high-trust FAQs that remove purchase friction."
        ),
        "prompt_zh": (
            "你是资深独立产品与转化率架构师。\n"
            "产品/服务介绍：[填写你的产品或服务]\n"
            "目标付费人群：[填写核心客户]\n\n"
            "请输出整页高转化落地页文案：\n"
            "1. 首屏主标题（15 字内直击核心收益）+ 副标题 + 主转化按钮文案。\n"
            "2. 3 组「使用前痛点 vs 使用后效果」强对比文案。\n"
            "3. 3 档阶梯定价设计（含价格锚点与主推款推荐理由）。\n"
            "4. 4 组消除陌生人信任顾虑的核心 FAQ。"
        ),
    },
    {
        "slug": "meeting-podcast-action-extractor",
        "sector_en": "Daily Productivity",
        "sector_zh": "日常效率翻倍",
        "title_en": "Meeting / Podcast Transcript to Action Plan Extractor",
        "title_zh": "会议录音 / 长播客一键提炼决策与行动清单",
        "summary_en": "Turn messy transcripts into crisp decisions, owner-assigned action items, deadlines, and unresolved open questions.",
        "summary_zh": "把冗长杂乱的会议文字稿或 1 小时播客字幕，一键提炼成明确结论、责任人待办表与待拍板分歧。",
        "model_en": "Universal SOTA LLMs",
        "model_zh": "主流大语言模型通用",
        "prompt_en": (
            "Convert this raw transcript into an executive action summary:\n"
            "[PASTE TRANSCRIPT]\n\n"
            "Format strictly as:\n"
            "• TL;DR (3 sentences max)\n"
            "• Confirmed Decisions (bullet list)\n"
            "• Action Items Table: Task | Owner | Deadline | Priority\n"
            "• Unresolved Questions needing follow-up"
        ),
        "prompt_zh": (
            "请将以下杂乱的会议/播客文字稿整理成高管级行动纪要：\n"
            "[粘贴文字稿]\n\n"
            "严格按以下 4 块输出：\n"
            "• 一句话核心结论（不超过 3 句）\n"
            "• 已拍板决策清单\n"
            "• 待办行动表：事项 ｜ 负责人 ｜ 截止时间 ｜ 优先级\n"
            "• 尚未达成一致、需下次跟进的悬留问题"
        ),
    },
    {
        "slug": "business-email-diplomat",
        "sector_en": "Global Trade & Work",
        "sector_zh": "外贸与高情商沟通",
        "title_en": "Executive Multilingual Email & Negotiation Polisher",
        "title_zh": "外贸与职场高情商多语商务邮件改写器",
        "summary_en": "Turn blunt drafts into native-sounding English/Chinese emails for follow-ups, price negotiation, or polite pushback.",
        "summary_zh": "把生硬直译的草稿一键润色为地道得体的中/英文商务邮件，涵盖温和催单、涨价谈判、委婉拒绝与客户挽回。",
        "model_en": "Universal SOTA LLMs",
        "model_zh": "主流大语言模型通用",
        "prompt_en": (
            "Rewrite my rough message into native, persuasive business English (and keep a concise Chinese back-translation).\n"
            "Goal: [e.g., polite payment reminder / decline scope creep / negotiate better rate]\n"
            "Rough Draft: [PASTE DRAFT]\n\n"
            "Provide 2 versions:\n"
            "1. Warm & Collaborative\n"
            "2. Firm & Direct (still polite)\n"
            "Include a crisp email subject line for each."
        ),
        "prompt_zh": (
            "请把我的草稿改写成地道、有分寸的商务邮件（中英双版输出）：\n"
            "沟通目标：[例如：委婉催款 / 拒绝无理加需求 / 报价谈判]\n"
            "我的大白话草稿：[粘贴原话]\n\n"
            "请提供 2 个版本并各自配 1 行高打开率邮件标题：\n"
            "1. 温和合作版（维护长期关系）\n"
            "2. 坚定清晰版（不卑不亢守住底线）"
        ),
    },
    {
        "slug": "side-hustle-opportunity-canvas",
        "sector_en": "Side-Hustle & Business",
        "sector_zh": "副业与商业机会",
        "title_en": "5-Minute AI Side-Hustle & Niche Opportunity Validator",
        "title_zh": "5 分钟 AI 副业与细分商业机会快速拆解画布",
        "summary_en": "Stress-test any micro-business idea: real willingness to pay, fastest 7-day MVP validation, pricing anchor, and traffic channels.",
        "summary_zh": "输入你的技能或副业想法，5 分钟测算真实付费意愿、最小 7 天验证路径、合理定价区间与免费冷启动流量渠道。",
        "model_en": "Frontier Reasoning LLMs",
        "model_zh": "主流长思维链 / 复杂推理大模型",
        "prompt_en": (
            "Act as a brutally honest indie business mentor.\n"
            "My Skills / Assets: [LIST SKILLS]\n"
            "Idea to Validate: [DESCRIBE IDEA]\n\n"
            "Deliver a realistic 1-page validation plan:\n"
            "1. Who pays & what painful problem makes them pull out their wallet today?\n"
            "2. Top 3 reasons this idea could fail (don't sugarcoat).\n"
            "3. 7-day zero-cost MVP test to get the first 5 paying customers.\n"
            "4. Recommended pricing tiers and top 2 organic acquisition channels."
        ),
        "prompt_zh": (
            "你是一位极其务实、不灌鸡汤的独立商业顾问。\n"
            "我现有的技能/资源：[填写你的专长]\n"
            "想验证的副业/变现想法：[填写你的点子]\n\n"
            "请输出一份冷静务实的 1 页纸可行性拆解：\n"
            "1. 谁会立刻掏钱？具体帮他们省了什么钱/时间或赚了什么钱？\n"
            "2. 这个想法最容易死掉的 3 个坑（请说大实话）。\n"
            "3. 7 天零成本跑出前 5 个真实付费客户的最小验证步骤。\n"
            "4. 合理定价建议与 2 个最适合的免费获客渠道。"
        ),
    },
]


def _merge_live_consumer_apps(
    live_tools: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Merges live zero-code browser apps (Hugging Face interactive Spaces & non-dev Product Hunt launches)
    with curated everyday consumer AI apps, strictly filtering out programmer CLI/SDK tools.
    """
    merged: List[Dict[str, Any]] = []
    seen_names: set[str] = set()

    # 1. Include up to 3 freshest zero-code live consumer apps from today's 24h radar
    if live_tools:
        live_added = 0
        for item in live_tools:
            src = str(item.get("source") or "")
            if "Hugging Face" not in src and "Product Hunt" not in src:
                continue
            text = f"{item.get('title_en', '')} {item.get('summary_en', '')}"
            if DEV_JARGON_RE.search(text):
                continue
            m = re.match(r"^\[([^\]]+)\]\s*(.*)$", str(item.get("title_en") or ""))
            app_name = m.group(1).strip() if m else str(item.get("title_en") or "")[:36]
            norm = re.sub(r"[^a-z0-9]", "", app_name.lower())
            if not norm or norm in seen_names:
                continue
            seen_names.add(norm)
            try:
                meta = json.loads(item.get("author") or "{}")
            except Exception:
                meta = {}
            is_hf = "Hugging Face" in src
            merged.append(
                {
                    "slug": f"live-{norm[:24]}",
                    "name": app_name,
                    "url": str(item.get("source_url") or ""),
                    "cover_image": str(item.get("cover_image") or ""),
                    "sector_en": str(meta.get("sector_en") or "Interactive AI App"),
                    "sector_zh": str(meta.get("sector_zh") or "在线 AI 互动神器"),
                    "badge_en": "Live Today · Browser Ready" if is_hf else "Live Launch · Web App",
                    "badge_zh": "今日热榜 · 网页直开" if is_hf else "今日新品 · 网页直开",
                    "summary_en": (m.group(2).strip() if m and m.group(2).strip() else str(item.get("summary_en") or ""))[:220],
                    "summary_zh": re.sub(r"^【[^】]+】\s*", "", str(item.get("title_zh") or ""))[:200],
                    "is_live": True,
                }
            )
            live_added += 1
            if live_added >= 3:
                break

    # 2. Fill with high-trust curated everyday zero-code apps
    for c in CURATED_CONSUMER_AI:
        norm = re.sub(r"[^a-z0-9]", "", c["name"].lower())
        if norm in seen_names:
            continue
        seen_names.add(norm)
        merged.append({**c, "cover_image": "", "is_live": False})

    return merged[:9]


def _merge_option_a_freebies(
    live_freebies: Optional[List[Dict[str, Any]]] = None,
    max_total: int = 8,
) -> List[Dict[str, Any]]:
    """
    Option A High-Signal Curation (Strict Top 8, Zero Filler):
    Blends up to 3 freshest Option-A-audited live discoveries (e.g. Notion/Opus Clip/Granola true free alts)
    with gold-standard evergreen zero-cost hall-of-fame alternatives (Photopea, DaVinci, Google AI Studio,
    Stirling-PDF, Upscayl) — never overwhelming users with dozens of low-signal tools.
    """
    merged: List[Dict[str, Any]] = []
    seen_names: set[str] = set()
    seen_replaces: set[str] = set()

    if live_freebies:
        live_added = 0
        for item in live_freebies:
            replaces_en = str(item.get("replaces_en") or "").strip()
            # Only admit live items that replace a recognizable named commercial tool
            if not replaces_en or replaces_en == "Paid Commercial SaaS" or len(replaces_en) > 26:
                continue
            rep_key = replaces_en.lower()
            if rep_key in seen_replaces:
                continue
            name = str(item.get("app_name") or "").strip()
            norm = re.sub(r"[^a-z0-9]", "", name.lower())
            if not norm or norm in seen_names:
                continue
            seen_names.add(norm)
            seen_replaces.add(rep_key)
            merged.append(
                {
                    "slug": f"live-{norm[:22]}",
                    "name": name,
                    "url": str(item.get("official_url") or item.get("url") or ""),
                    "replaces_en": replaces_en,
                    "replaces_zh": str(item.get("replaces_zh") or replaces_en),
                    "savings_en": str(item.get("savings_en") or "100% Free & Open-Source"),
                    "savings_zh": str(item.get("savings_zh") or "开源免费平替"),
                    "tag_en": "Live Verified Alt",
                    "tag_zh": "实抓核验平替",
                    "sector_en": str(item.get("scenario_key") or "Productivity").title(),
                    "sector_zh": re.sub(r"^[^\w\u4e00-\u9fff]+\s*", "", str(item.get("scenario_tag") or "实用工具")),
                    "summary_en": str(item.get("app_hook_en") or item.get("summary_en") or "")[:200],
                    "summary_zh": str(item.get("app_hook") or item.get("summary_zh") or "")[:180],
                    "tips_en": f"Verified via {item.get('source', 'Open-Source Radar')}: {item.get('growth_badge_en', '')}",
                    "tips_zh": f"信源实测（{item.get('source', '开源雷达')}）：{item.get('growth_badge_zh', '')}",
                }
            )
            live_added += 1
            if live_added >= 3:
                break

    for c in CURATED_FREEBIES:
        if len(merged) >= max_total:
            break
        norm = re.sub(r"[^a-z0-9]", "", c["name"].lower())
        if norm in seen_names:
            continue
        seen_names.add(norm)
        merged.append(c)

    return merged[:max_total]


def build_practical_hub_records(
    live_tools: Optional[List[Dict[str, Any]]] = None,
    live_freebies: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Returns Worker-ready article records for all 3 practical consumer categories:
    - `freebies`    (Option A strict Top 8: zero BYOK shells, zero filler)
    - `consumer_ai` (Browser-ready zero-code apps)
    - `playbooks`   (Ready-to-copy practical prompts)
    """
    base_now = datetime.now(timezone.utc)
    freebies_out: List[Dict[str, Any]] = []
    consumer_out: List[Dict[str, Any]] = []
    playbooks_out: List[Dict[str, Any]] = []

    # 1. Freebies (Option A Strict Top 8: Live Audited Zero-Cost Alts + Evergreen Hall-of-Fame)
    freebie_list = _merge_option_a_freebies(live_freebies, max_total=8)
    total_f = len(freebie_list)
    for idx, f in enumerate(freebie_list, start=1):
        meta = {
            "rank": idx,
            "total": total_f,
            "replaces_en": f["replaces_en"],
            "replaces_zh": f["replaces_zh"],
            "savings_en": f["savings_en"],
            "savings_zh": f["savings_zh"],
            "tag_en": f["tag_en"],
            "tag_zh": f["tag_zh"],
            "sector_en": f["sector_en"],
            "sector_zh": f["sector_zh"],
        }
        freebies_out.append(
            {
                "id": _make_id("free", f["slug"]),
                "category": "freebies",
                "source": f["tag_en"],
                "is_paywalled": False,
                "title_en": f"[{f['name']}] Free Alternative to {f['replaces_en']} ({f['savings_en']})",
                "title_zh": f"【{f['name']}】免费平替 {f['replaces_zh']}（{f['savings_zh']}）",
                "summary_en": f["summary_en"],
                "summary_zh": f["summary_zh"],
                "bullets_en": [
                    f"Replaces: {f['replaces_en']} ({f['savings_en']})",
                    f"License: 100% Legal {f['tag_en']}",
                    f["tips_en"],
                ],
                "bullets_zh": [
                    f"【替代对象】{f['replaces_zh']}（{f['savings_zh']}）",
                    f"【合规属性】100% 正版合法 · {f['tag_zh']}",
                    f"【上手建议】{f['tips_zh']}",
                ],
                "body_en": (
                    f"{f['name']} is a 100% legal, zero-cost alternative to {f['replaces_en']} ({f['savings_en']}).\n\n"
                    f"{f['summary_en']}\n\n"
                    f"How to get started:\n{f['tips_en']}\n\n"
                    f"Tap Original Source below to access the official website safely."
                ),
                "body_zh": (
                    f"{f['name']} 是 {f['replaces_zh']} 的 100% 合法免费平替方案（可省 {f['savings_zh']}）。\n\n"
                    f"{f['summary_zh']}\n\n"
                    f"上手建议：\n{f['tips_zh']}\n\n"
                    f"点击下方「查看信源原文」按钮即可安全直达官网。"
                ),
                "cover_image": "",
                "inline_images": [],
                "source_url": f["url"],
                "web_url": "",
                "author": json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                "published_at": (base_now - timedelta(seconds=idx)).isoformat(),
            }
        )

    # 2. Zero-Code Consumer AI Apps
    consumer_list = _merge_live_consumer_apps(live_tools)
    total_c = len(consumer_list)
    for idx, c in enumerate(consumer_list, start=1):
        meta = {
            "rank": idx,
            "total": total_c,
            "sector_en": c["sector_en"],
            "sector_zh": c["sector_zh"],
            "badge_en": c["badge_en"],
            "badge_zh": c["badge_zh"],
        }
        consumer_out.append(
            {
                "id": _make_id("app", c["slug"]),
                "category": "consumer_ai",
                "source": c["badge_en"],
                "is_paywalled": False,
                "title_en": f"[{c['name']}] {c['summary_en'][:140]}",
                "title_zh": f"【{c['name']}】{c['summary_zh'][:130]}",
                "summary_en": c["summary_en"],
                "summary_zh": c["summary_zh"],
                "bullets_en": [
                    f"Category: {c['sector_en']}",
                    f"Access: {c['badge_en']} (No coding or install required)",
                    c["summary_en"],
                ],
                "bullets_zh": [
                    f"【适用场景】{c['sector_zh']}",
                    f"【使用门槛】{c['badge_zh']}（无需写代码/无需配置环境）",
                    f"【核心亮点】{c['summary_zh']}",
                ],
                "body_en": (
                    f"{c['name']} — {c['sector_en']} ({c['badge_en']})\n\n"
                    f"{c['summary_en']}\n\n"
                    f"Designed for everyday users with zero technical setup. Tap Original Source below to try it directly in your browser."
                ),
                "body_zh": (
                    f"{c['name']} — {c['sector_zh']}（{c['badge_zh']}）\n\n"
                    f"{c['summary_zh']}\n\n"
                    f"面向普通用户的零门槛消费级 AI 工具，无需安装配置。点击下方「查看信源原文」按钮直接打开使用。"
                ),
                "cover_image": c.get("cover_image") or "",
                "inline_images": [],
                "source_url": c["url"],
                "web_url": "",
                "author": json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                "published_at": (base_now - timedelta(seconds=idx)).isoformat(),
            }
        )

    # 3. Practical AI Playbooks & Side-Hustle Prompt Workflows
    total_p = len(CURATED_PLAYBOOKS)
    for idx, p in enumerate(CURATED_PLAYBOOKS, start=1):
        meta = {
            "rank": idx,
            "total": total_p,
            "sector_en": p["sector_en"],
            "sector_zh": p["sector_zh"],
            "model_en": p["model_en"],
            "model_zh": p["model_zh"],
        }
        playbooks_out.append(
            {
                "id": _make_id("play", p["slug"]),
                "category": "playbooks",
                "source": p["sector_en"],
                "is_paywalled": False,
                "title_en": p["title_en"],
                "title_zh": p["title_zh"],
                "summary_en": p["summary_en"],
                "summary_zh": p["summary_zh"],
                "bullets_en": [
                    f"Scenario: {p['sector_en']}",
                    f"Recommended Model: {p['model_en']}",
                    p["summary_en"],
                ],
                "bullets_zh": [
                    f"【应用场景】{p['sector_zh']}",
                    f"【适配模型】{p['model_zh']}",
                    f"【实战价值】{p['summary_zh']}",
                ],
                "body_en": (
                    f"{p['summary_en']}\n\n"
                    f"Recommended Models: {p['model_en']}\n\n"
                    f"Ready-to-Copy Prompt Template:\n\n{p['prompt_en']}"
                ),
                "body_zh": (
                    f"{p['summary_zh']}\n\n"
                    f"适配模型：{p['model_zh']}\n\n"
                    f"可直接复制粘贴的完整指令模板：\n\n{p['prompt_zh']}"
                ),
                "cover_image": "",
                "inline_images": [],
                "source_url": "",
                "web_url": "",
                "author": json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                "published_at": (base_now - timedelta(seconds=idx)).isoformat(),
            }
        )

    return {
        "freebies": freebies_out,
        "consumer_ai": consumer_out,
        "playbooks": playbooks_out,
    }


# ---------------------------------------------------------------------------
# Bilingual Static Website Hub Publisher (public/hub/index.html & public/zh/hub/index.html)
# Pure EN on /hub (ZERO Chinese chars -> CI Assertion 8 clean!), Pure ZH on /zh/hub
# ---------------------------------------------------------------------------
def _render_hub_html(
    lang: str,
    consumer_apps: List[Dict[str, Any]],
    freebie_list: Optional[List[Dict[str, Any]]] = None,
) -> str:
    is_zh = lang == "zh"
    active_freebies = freebie_list if freebie_list is not None else CURATED_FREEBIES
    page_title = (
        "AI 实用神器、免费正版平替与实战模板库 | AI News Radar"
        if is_zh
        else "Zero-Code AI Apps, Legal Free Alternatives & Practical Playbooks | AI News Radar"
    )
    page_desc = (
        "精选 100% 合法的昂贵软件免费开源平替、普通人打开即用的零门槛 AI 神器，以及可直接复制的 AI 实战与提效模板。"
        if is_zh
        else "Curated 100% legal free open-source software alternatives, browser-ready zero-code AI apps, and copy-paste AI playbooks."
    )
    canonical = "https://ainewsradar.xyz/zh/hub" if is_zh else "https://ainewsradar.xyz/hub"
    alt_en = "https://ainewsradar.xyz/hub"
    alt_zh = "https://ainewsradar.xyz/zh/hub"
    home_href = "/zh" if is_zh else "/"
    switch_href = "/hub" if is_zh else "/zh/hub"
    switch_label = "🇺🇸 English" if is_zh else "🇨🇳 Chinese"
    updated_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Build cards for each section
    freebie_cards = []
    for f in active_freebies:
        replaces = f["replaces_zh"] if is_zh else f["replaces_en"]
        savings = f["savings_zh"] if is_zh else f["savings_en"]
        tag = f["tag_zh"] if is_zh else f["tag_en"]
        sector = f["sector_zh"] if is_zh else f["sector_en"]
        summary = f["summary_zh"] if is_zh else f["summary_en"]
        tips = f["tips_zh"] if is_zh else f["tips_en"]
        btn_txt = "访问官网 ↗" if is_zh else "Visit Official Site ↗"
        rep_label = "替代" if is_zh else "Replaces"
        freebie_cards.append(
            f"""<article class="hub-card" data-cat="freebies">
  <div class="card-top">
    <span class="pill pill-emerald">{html.escape(savings)}</span>
    <span class="pill pill-slate">{html.escape(tag)}</span>
  </div>
  <h3 class="card-title">{html.escape(f['name'])}</h3>
  <p class="card-sub">{rep_label}: <strong>{html.escape(replaces)}</strong> · {html.escape(sector)}</p>
  <p class="card-desc">{html.escape(summary)}</p>
  <p class="card-tip">{html.escape(tips)}</p>
  <div class="card-footer">
    <a href="{html.escape(f['url'])}" target="_blank" rel="noopener noreferrer" class="btn-primary">{btn_txt}</a>
  </div>
</article>"""
        )

    consumer_cards = []
    for c in consumer_apps:
        sector = c["sector_zh"] if is_zh else c["sector_en"]
        badge = c["badge_zh"] if is_zh else c["badge_en"]
        summary = c["summary_zh"] if is_zh else c["summary_en"]
        btn_txt = "网页直开体验 ↗" if is_zh else "Open Web App ↗"
        consumer_cards.append(
            f"""<article class="hub-card" data-cat="consumer_ai">
  <div class="card-top">
    <span class="pill pill-indigo">{html.escape(sector)}</span>
    <span class="pill pill-amber">{html.escape(badge)}</span>
  </div>
  <h3 class="card-title">{html.escape(c['name'])}</h3>
  <p class="card-desc">{html.escape(summary)}</p>
  <div class="card-footer">
    <a href="{html.escape(c['url'])}" target="_blank" rel="noopener noreferrer" class="btn-primary">{btn_txt}</a>
  </div>
</article>"""
        )

    playbook_cards = []
    for idx, p in enumerate(CURATED_PLAYBOOKS):
        sector = p["sector_zh"] if is_zh else p["sector_en"]
        title = p["title_zh"] if is_zh else p["title_en"]
        summary = p["summary_zh"] if is_zh else p["summary_en"]
        model = p["model_zh"] if is_zh else p["model_en"]
        prompt_text = p["prompt_zh"] if is_zh else p["prompt_en"]
        copy_txt = "复制完整模板" if is_zh else "Copy Full Prompt"
        copied_txt = "已复制" if is_zh else "Copied"
        pid = f"pb-prompt-{idx}"
        playbook_cards.append(
            f"""<article class="hub-card playbook-card" data-cat="playbooks">
  <div class="card-top">
    <span class="pill pill-purple">{html.escape(sector)}</span>
    <span class="pill pill-slate">{html.escape(model)}</span>
  </div>
  <h3 class="card-title">{html.escape(title)}</h3>
  <p class="card-desc">{html.escape(summary)}</p>
  <pre class="prompt-box" id="{pid}">{html.escape(prompt_text)}</pre>
  <div class="card-footer">
    <button type="button" class="btn-copy" onclick="copyPrompt('{pid}', this, '{copied_txt}', '{copy_txt}')">{copy_txt}</button>
  </div>
</article>"""
        )

    hero_badge = "100% 合法正版 · 零门槛实用精选" if is_zh else "100% LEGAL · ZERO-CODE CURATED HUB"
    hero_h1 = (
        "普通人的 AI 实用百宝箱：免费平替、零门槛神器与实战模板"
        if is_zh
        else "Everyday AI Toolkit: Free Alternatives, Zero-Code Apps & Playbooks"
    )
    hero_lead = (
        "远离晦涩代码与高风险破解包——这里只收录 100% 合法的昂贵软件免费平替、打开浏览器就能用的消费级 AI 神器，以及复制即用的高价值实战指令。"
        if is_zh
        else "Skip complex developer repos and risky pirated tools — explore 100% legal free software alternatives, instant browser AI apps, and copy-paste productivity playbooks."
    )
    tab_all = "全部精选" if is_zh else "All Curated"
    tab_free = "🆓 免费平替与羊毛" if is_zh else "🆓 Free Alternatives & Perks"
    tab_app = "✨ 零门槛 AI 神器" if is_zh else "✨ Zero-Code AI Apps"
    tab_play = "💰 实战与提效模板" if is_zh else "💰 Practical Playbooks"
    sec1_title = "🆓 昂贵软件 100% 合法免费平替 & 官方羊毛" if is_zh else "🆓 100% Legal Free Software Alternatives & Official AI Perks"
    sec2_title = "✨ 零门槛消费级 AI 神器（网页直开免安装）" if is_zh else "✨ Zero-Code Browser AI Apps (No Install Required)"
    sec3_title = "💰 开箱即用 AI 实战与搞钱 Prompt 模板" if is_zh else "💰 Ready-to-Copy AI Playbooks & Prompt Workflows"
    tg_title = (
        "加入 Telegram 实时情报群 · 每日免费领 2+5 AI 深度资讯与 24h 飙升榜"
        if is_zh
        else "Join Our Telegram AI Radar · Free Daily 2+5 Briefings & 24h Surging Tools"
    )
    tg_desc = (
        "在 @AINewsRadarGlobal 每日签到免费看彭博社 / 华尔街日报 / 金融时报精选 AI 报道，支持全球 15 种语言实时切换。"
        if is_zh
        else "Daily check-in unlocks free Bloomberg, WSJ & Financial Times AI briefings plus our 24h global surging AI tools radar across 15 languages."
    )
    tg_btn = "加入 @AINewsRadarGlobal ↗" if is_zh else "Join @AINewsRadarGlobal ↗"
    back_home = "← 返回 AI News Radar 首页" if is_zh else "← Back to AI News Radar"
    html_lang = "zh-CN" if is_zh else "en"

    return f"""<!DOCTYPE html>
<html lang="{html_lang}" class="scroll-smooth">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(page_title)}</title>
  <meta name="description" content="{html.escape(page_desc)}">
  <link rel="canonical" href="{canonical}">
  <link rel="alternate" hreflang="en" href="{alt_en}">
  <link rel="alternate" hreflang="zh-CN" href="{alt_zh}">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🤖</text></svg>">
  <script src="/js/page_theme.js?v=1"></script>
  <style>
    :root {{
      --bg: #f8fafc; --surface: #ffffff; --surface-alt: #f1f5f9;
      --text: #0f172a; --muted: #475569; --border: #e2e8f0;
      --accent: #4f46e5; --accent-soft: #eef2ff; --code-bg: #f8fafc;
    }}
    html.dark {{
      --bg: #070b14; --surface: #0f172a; --surface-alt: #1e293b;
      --text: #f1f5f9; --muted: #94a3b8; --border: #1e293b;
      --accent: #818cf8; --accent-soft: rgba(99,102,241,0.16); --code-bg: #020617;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.65;
    }}
    a {{ color: inherit; text-decoration: none; }}
    .topbar {{
      position: sticky; top: 0; z-index: 40;
      background: var(--surface); border-bottom: 1px solid var(--border);
      padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px;
    }}
    .brand {{ font-weight: 800; font-size: 16px; display: flex; align-items: center; gap: 8px; }}
    .nav-actions {{ display: flex; align-items: center; gap: 10px; font-size: 13px; }}
    .nav-btn {{
      padding: 6px 12px; border-radius: 10px; border: 1px solid var(--border);
      background: var(--surface-alt); font-weight: 600; cursor: pointer; color: var(--text);
    }}
    .wrap {{ max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; }}
    .hero {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 20px;
      padding: 32px 28px; margin-bottom: 24px;
    }}
    .hero-badge {{
      display: inline-block; font-size: 12px; font-weight: 700; letter-spacing: 0.04em;
      padding: 4px 12px; border-radius: 999px; background: var(--accent-soft); color: var(--accent);
      margin-bottom: 12px;
    }}
    .hero h1 {{ margin: 0 0 12px; font-size: clamp(24px, 3.2vw, 34px); line-height: 1.25; }}
    .hero p {{ margin: 0; color: var(--muted); max-width: 820px; font-size: 15px; }}
    .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 22px 0 28px; }}
    .tab-btn {{
      padding: 9px 16px; border-radius: 12px; border: 1px solid var(--border);
      background: var(--surface); color: var(--text); font-weight: 700; font-size: 13px; cursor: pointer;
    }}
    .tab-btn.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
    .section-block {{ margin-bottom: 36px; }}
    .section-title {{ font-size: 20px; font-weight: 800; margin: 0 0 16px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 16px; }}
    .hub-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
      padding: 18px; display: flex; flex-direction: column; gap: 10px;
    }}
    .card-top {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .pill {{ font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px; }}
    .pill-emerald {{ background: rgba(16,185,129,0.14); color: #059669; }}
    html.dark .pill-emerald {{ color: #34d399; }}
    .pill-indigo {{ background: rgba(79,70,229,0.14); color: #4f46e5; }}
    html.dark .pill-indigo {{ color: #a5b4fc; }}
    .pill-amber {{ background: rgba(245,158,11,0.15); color: #b45309; }}
    html.dark .pill-amber {{ color: #fbbf24; }}
    .pill-purple {{ background: rgba(147,51,234,0.14); color: #7e22ce; }}
    html.dark .pill-purple {{ color: #d8b4fe; }}
    .pill-slate {{ background: var(--surface-alt); color: var(--muted); }}
    .card-title {{ margin: 2px 0 0; font-size: 17px; font-weight: 800; line-height: 1.35; }}
    .card-sub {{ margin: 0; font-size: 12.5px; color: var(--muted); }}
    .card-desc {{ margin: 0; font-size: 14px; color: var(--text); }}
    .card-tip {{ margin: 0; font-size: 12.5px; color: var(--muted); background: var(--surface-alt); padding: 9px 11px; border-radius: 10px; }}
    .prompt-box {{
      margin: 4px 0 0; padding: 12px; border-radius: 10px; background: var(--code-bg);
      border: 1px solid var(--border); font-size: 12.5px; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; max-height: 220px; overflow-y: auto;
    }}
    .card-footer {{ margin-top: auto; padding-top: 8px; display: flex; justify-content: flex-end; }}
    .btn-primary, .btn-copy {{
      display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border-radius: 10px;
      background: var(--accent); color: #fff; font-size: 13px; font-weight: 700; border: none; cursor: pointer;
    }}
    .tg-banner {{
      margin-top: 32px; background: var(--surface); border: 1px solid var(--accent);
      border-radius: 18px; padding: 24px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px;
    }}
    .tg-banner h2 {{ margin: 0 0 6px; font-size: 19px; }}
    .tg-banner p {{ margin: 0; color: var(--muted); font-size: 14px; max-width: 680px; }}
    .meta-foot {{ margin-top: 28px; text-align: center; font-size: 12px; color: var(--muted); }}
    .hidden {{ display: none !important; }}
  </style>
</head>
<body>
  <header class="topbar">
    <a href="{home_href}" class="brand">🤖 AI News Radar</a>
    <div class="nav-actions">
      <a href="{home_href}" class="nav-btn">{back_home}</a>
      <a href="{switch_href}" class="nav-btn">{switch_label}</a>
      <button type="button" class="nav-btn" onclick="if(window.cyclePageTheme){{window.cyclePageTheme();}}else{{document.documentElement.classList.toggle('dark');}}">🌓</button>
    </div>
  </header>

  <main class="wrap">
    <section class="hero">
      <div class="hero-badge">{hero_badge}</div>
      <h1>{hero_h1}</h1>
      <p>{hero_lead}</p>
    </section>

    <div class="tabs" role="tablist">
      <button type="button" class="tab-btn active" onclick="filterHub('all', this)">{tab_all}</button>
      <button type="button" class="tab-btn" onclick="filterHub('freebies', this)">{tab_free}</button>
      <button type="button" class="tab-btn" onclick="filterHub('consumer_ai', this)">{tab_app}</button>
      <button type="button" class="tab-btn" onclick="filterHub('playbooks', this)">{tab_play}</button>
    </div>

    <section class="section-block" data-section="freebies">
      <h2 class="section-title">{sec1_title}</h2>
      <div class="grid">{''.join(freebie_cards)}</div>
    </section>

    <section class="section-block" data-section="consumer_ai">
      <h2 class="section-title">{sec2_title}</h2>
      <div class="grid">{''.join(consumer_cards)}</div>
    </section>

    <section class="section-block" data-section="playbooks">
      <h2 class="section-title">{sec3_title}</h2>
      <div class="grid">{''.join(playbook_cards)}</div>
    </section>

    <section class="tg-banner">
      <div>
        <h2>📡 {tg_title}</h2>
        <p>{tg_desc}</p>
      </div>
      <a href="https://t.me/AINewsRadarGlobal" target="_blank" rel="noopener noreferrer" class="btn-primary">{tg_btn}</a>
    </section>

    <footer class="meta-foot">AI News Radar · Updated {updated_str} UTC</footer>
  </main>

  <script>
    function filterHub(cat, btn) {{
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      if (btn) btn.classList.add('active');
      document.querySelectorAll('[data-section]').forEach(sec => {{
        sec.classList.toggle('hidden', cat !== 'all' && sec.getAttribute('data-section') !== cat);
      }});
    }}
    function copyPrompt(id, btn, copiedLabel, defaultLabel) {{
      var el = document.getElementById(id);
      if (!el) return;
      navigator.clipboard.writeText(el.innerText).then(function() {{
        btn.textContent = '✅ ' + copiedLabel;
        setTimeout(function() {{ btn.textContent = defaultLabel; }}, 1800);
      }});
    }}
  </script>
</body>
</html>
"""


def build_practical_hub_pages(
    live_tools: Optional[List[Dict[str, Any]]] = None,
    live_freebies: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    """Builds bilingual `/hub/index.html` (pure EN) and `/zh/hub/index.html` (ZH) showcase pages."""
    consumer_apps = _merge_live_consumer_apps(live_tools)
    freebie_list = _merge_option_a_freebies(live_freebies, max_total=8)
    outputs = [
        ("en", os.path.join(WORKSPACE_DIR, "public", "hub", "index.html")),
        ("zh", os.path.join(WORKSPACE_DIR, "public", "zh", "hub", "index.html")),
    ]
    written: List[str] = []
    for lang, out_path in outputs:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        html_doc = _render_hub_html(lang, consumer_apps, freebie_list=freebie_list)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html_doc)
        written.append(out_path)
        print(f"✅ [Practical Hub] Generated {out_path} ({len(html_doc):,} bytes)")
    return written


if __name__ == "__main__":
    live: List[Dict[str, Any]] = []
    live_alts: List[Dict[str, Any]] = []
    try:
        from scripts.daily_tools_radar import fetch_daily_surging_ai_tools

        live = fetch_daily_surging_ai_tools(limit=10)
    except Exception as exc:
        print(f"⚠️ [Practical Hub] Live tools merge skipped: {exc}")
    try:
        from scripts.free_alternatives_crawler import run_independent_crawl

        crawl_report = run_independent_crawl()
        if crawl_report.get("audit_passed"):
            live_alts = crawl_report.get("items") or []
    except Exception as exc:
        print(f"⚠️ [Practical Hub] Live Option A freebies merge skipped: {exc}")
    recs = build_practical_hub_records(live_tools=live, live_freebies=live_alts)
    print(
        f"📦 [Practical Hub] Records ready: freebies={len(recs['freebies'])}, "
        f"consumer_ai={len(recs['consumer_ai'])}, playbooks={len(recs['playbooks'])}"
    )
    build_practical_hub_pages(live_tools=live, live_freebies=live_alts)
