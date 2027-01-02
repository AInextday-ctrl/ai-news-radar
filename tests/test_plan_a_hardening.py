#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression unit tests for Plan A (P0 + P1) systemic quality hardening."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from crawlers.content_filters import (
    is_article_relevant_to_title,
    is_blocked_syndication_target,
    is_trusted_tier2_syndication_url,
    scrub_poisoned_news_item,
)
from crawlers.editorial_dom import load_disk_cache, save_disk_cache
from pipeline_gate import admit_item
from processor import _protect_mt_terms, _restore_mt_terms, _translate_single_chunk_zh


class TestPlanAHardening(unittest.TestCase):
    def test_tier2_allowlist_default_deny(self) -> None:
        # Trusted open-reporting & licensed syndication partners pass
        self.assertTrue(is_trusted_tier2_syndication_url("https://finance.yahoo.com/news/ai-chip-123.html"))
        self.assertTrue(is_trusted_tier2_syndication_url("https://www.marketscreener.com/quote/stock/foo-bar-123/"))
        self.assertTrue(is_trusted_tier2_syndication_url("https://www.cnbc.com/2026/12/31/fed-minutes.html"))
        self.assertTrue(is_trusted_tier2_syndication_url("https://www.theguardian.com/technology/2026/dec/31/ai"))

        # Random unknown blogs & previously leaked sites are DENIED by default
        self.assertFalse(is_trusted_tier2_syndication_url("https://random-unknown-blog-xyz.io/story"))
        self.assertFalse(is_trusted_tier2_syndication_url("https://www.theaustralian.com.au/news/x"))
        self.assertFalse(is_trusted_tier2_syndication_url("https://clb.org.hk/en/node/1"))
        self.assertFalse(is_trusted_tier2_syndication_url("https://www.bnamericas.com/en/news/x"))
        self.assertFalse(is_trusted_tier2_syndication_url("https://www.nbcnews.com/news/us-news/foo"))
        self.assertFalse(is_trusted_tier2_syndication_url("https://www.zdnet.com/article/ces-2027/"))
        self.assertFalse(is_trusted_tier2_syndication_url("https://tradersunion.com/news/foo"))
        self.assertTrue(is_blocked_syndication_target("https://www.theaustralian.com.au/news/x"))

    def test_body_only_relevance_prevents_self_match(self) -> None:
        headline = "After weeks of speculation, NSA identifies vulnerable cryptographic algorithms"
        nbc_homepage = [
            "The leading source of global news and info for more than 75 years.",
            "John Milan didn't know something was wrong with his military health benefits.",
            "Pulling an expensive steak out of the freezer only to find it is freezer burned.",
        ]
        self.assertFalse(
            is_article_relevant_to_title(headline, nbc_homepage, cand_title=headline, min_ratio=0.50, min_shared=3)
        )

    def test_mt_terminology_and_scale_placeholder_lock(self) -> None:
        src = "Anthropic updated Claude Code and Gemini with $3.2 billion from Hugging Face and £1.5 billion more."
        protected, mapping = _protect_mt_terms(src)
        self.assertNotIn("Anthropic", protected)
        self.assertNotIn("Claude Code", protected)
        self.assertNotIn("Gemini", protected)
        self.assertNotIn("Hugging Face", protected)
        self.assertNotIn("$3.2 billion", protected)
        self.assertNotIn("£1.5 billion", protected)

        # Simulate MT output lowercasing one token
        fake_mt = protected.replace("ZX", "zx", 1)
        restored = _restore_mt_terms(fake_mt, mapping)
        self.assertIn("Anthropic", restored)
        self.assertIn("Claude Code", restored)
        self.assertIn("Gemini", restored)
        self.assertIn("Hugging Face", restored)
        self.assertIn("32亿美元", restored)
        self.assertIn("15亿英镑", restored)

        # Mock Google Translate returning mangled sentence with preserved tokens
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [[["ZXBR2Q 更新了 ZXBR1Q，融资 ZXAM0Q。"]]]
        mock_client = MagicMock()
        mock_client.__enter__.return_value.get.return_value = mock_resp
        with patch("processor.httpx.Client", return_value=mock_client):
            short_src = "Anthropic updated Claude Code for $3.2 billion."
            out = _translate_single_chunk_zh(short_src)
        self.assertIn("Anthropic", out)
        self.assertIn("Claude Code", out)
        self.assertIn("32亿美元", out)
        self.assertNotIn("人类", out)
        self.assertNotIn("克劳德", out)

    def test_disk_cache_fail_closed_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cf = os.path.join(td, "test_cache.json")
            good = {
                "title": "OpenAI launches reasoning model for developers",
                "paragraphs": [
                    "OpenAI announced a new reasoning model for developers on Wednesday.",
                    "Developers using the reasoning model reported lower latency in benchmarks.",
                    "OpenAI plans broader API access for developers next month.",
                ],
            }
            bad_paywall = {
                "title": "What next for tech in 2027?",
                "paragraphs": [
                    "No lock-in contract $ 4 for the first month Then $47 charged monthly. Read the fine print.",
                    "The Australian Digital subscription costs $4 charged for a duration of 1 month.",
                    "View offer Your Selection: $0 Terms and Conditions.",
                ],
            }
            bad_mismatch = {
                "title": "After weeks of speculation, NSA identifies vulnerable cryptographic algorithms",
                "paragraphs": [
                    "John Milan military health benefits story about insurance letters.",
                    "Expensive steak pulled from freezer was freezer burned says chef.",
                ],
            }
            non_article = {"last_checked": "2026-12-31", "etag": "abc"}
            save_disk_cache(
                cf,
                {
                    "https://example.com/good": good,
                    "https://example.com/paywall": bad_paywall,
                    "https://example.com/mismatch": bad_mismatch,
                    "meta": non_article,
                },
            )
            loaded = load_disk_cache(cf)
            self.assertIn("https://example.com/good", loaded)
            self.assertIn("meta", loaded)
            self.assertNotIn("https://example.com/paywall", loaded)
            self.assertNotIn("https://example.com/mismatch", loaded)

            # Even if poisoned data is written directly to disk, load_disk_cache filters it out
            with open(cf, "w", encoding="utf-8") as f:
                json.dump({"https://example.com/good": good, "https://example.com/bad": bad_paywall}, f)
            reloaded = load_disk_cache(cf)
            self.assertIn("https://example.com/good", reloaded)
            self.assertNotIn("https://example.com/bad", reloaded)

    def test_pipeline_gate_admit_item(self) -> None:
        # Reject non-AI Bloomberg food delivery item
        ok, rsn = admit_item(
            {
                "title_en": "China Issues New Rules to Curb Food Delivery Subsidy Competition",
                "summary_en": "Regulators banned platforms from long-term food delivery subsidies.",
                "url": "https://www.bloomberg.com/news/articles/2026-12-30/china-food-delivery",
                "source": "Bloomberg",
            },
            track="ai",
            category="news",
        )
        self.assertFalse(ok)
        self.assertEqual(rsn, "non_ai_topic")

        # Reject Barron's ETF quote card in finance track
        ok, rsn = admit_item(
            {
                "title_en": "REX Nasdaq-100 Growth & Income ETF Overview (NDII)",
                "url": "https://www.barrons.com/market-data/funds/ndii",
                "source": "Barron's",
            },
            track="finance",
            category="finance",
        )
        self.assertFalse(ok)
        self.assertTrue(rsn.startswith("roundup_or_promo:"), rsn)

        # Reject mismatched body in AI track
        ok, rsn = admit_item(
            {
                "title_en": "OpenAI unveils new GPU inference chip for enterprise AI",
                "summary_en": "OpenAI announced a custom AI chip.",
                "url": "https://reuters.com/tech/openai-gpu-chip",
                "source": "Reuters",
                "paragraphs": [
                    "A chef explained how to store beef steaks without freezer burn.",
                    "Wrestling stars settled a viral TikTok rumor with attorneys.",
                ],
            },
            track="ai",
            category="news",
        )
        self.assertFalse(ok)
        self.assertEqual(rsn, "body_title_mismatch")

        # Reject discount coupon tweet ad
        ok, rsn = admit_item(
            {
                "full_text_en": "DeepSeek V4.1 Flash is now 60% OFF on MOAT API.",
                "author_handle": "@CommandCodeAI",
            },
            track="ai",
            category="celebrity",
            is_vip_tweet=False,
        )
        self.assertFalse(ok)
        self.assertTrue(rsn.startswith("tweet:"), rsn)

        # Deduplicate GNews redirect duplicate headlines
        seen: set[str] = set()
        vb_title = "78% of respondents with AI agents in production say at least one can take a sensitive action"
        ok1, _ = admit_item({"title_en": vb_title, "url": "https://venturebeat.com/a", "source": "VentureBeat"}, seen_norm_titles=seen)
        ok2, rsn2 = admit_item({"title_en": vb_title, "url": "https://news.google.com/rss/articles/CBMi", "source": "VentureBeat"}, seen_norm_titles=seen)
        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertEqual(rsn2, "dup_normalized_title")

        # Scrub BNamericas videos & CJK clb.org.hk bio cleanly
        dirty = {
            "paragraphs_zh": ["央行表示通胀压力有所缓解，将在下次会议评估利率路径。", "负责CLB.org.hk报道与编辑标准的总编辑。"],
            "video_url": "https://cdn-www.bnamericas.com/videos/en/business.mp4",
            "inline_videos": [{"url": "https://cdn-www.bnamericas.com/videos/en/business.mp4"}],
            "has_video": True,
        }
        self.assertTrue(scrub_poisoned_news_item(dirty))
        self.assertEqual(dirty["paragraphs_zh"], ["央行表示通胀压力有所缓解，将在下次会议评估利率路径。"])
        self.assertIsNone(dirty["video_url"])
        self.assertFalse(dirty["has_video"])

    def test_post_plan_a_live_audit_regressions(self) -> None:
        from language_sentinel import fix_zh_brand_and_scale_errors
        from processor import clean_news_text

        # 1. Preserve inline fractions (1/15) while stripping thread markers
        self.assertIn("1/15", clean_news_text("它以 1/15 的成本在 RoboDojo 上匹配 GPT-6 Astra"))
        self.assertNotIn("(1/7)", clean_news_text("Thread summary (1/7)"))
        self.assertNotIn("🧵", clean_news_text("Big release 🧵"))

        # 2. Protect LLMs / LLM / Sift (case-sensitive) before free MT
        prot, mp = _protect_mt_terms("How LLMs and an LLM inspect Claude Sift beacon and sift logs")
        self.assertNotIn("LLMs", prot)
        self.assertNotIn("LLM", prot)
        self.assertNotIn("Sift", prot)
        self.assertIn("sift", prot)
        rest = _restore_mt_terms(prot, mp)
        self.assertIn("LLMs", rest)
        self.assertIn("LLM", rest)
        self.assertIn("Sift", rest)

        # 3. Post-MT fixes: 人择 / 法学硕士 / 筛选信标 / 超百倍 with safe exemptions
        fixed_an, _ = fix_zh_brand_and_scale_errors("人择：糟糕的公司", "Anthropic: Bad Company")
        self.assertEqual(fixed_an, "Anthropic：糟糕的公司")
        fixed_phil, _ = fix_zh_brand_and_scale_errors("宇宙学中的人择原理", "Anthropic principle in cosmology")
        self.assertEqual(fixed_phil, "宇宙学中的人择原理")
        fixed_llm, _ = fix_zh_brand_and_scale_errors("法学硕士如何运作", "How LLMs work")
        self.assertEqual(fixed_llm, "LLM如何运作")
        fixed_law, _ = fix_zh_brand_and_scale_errors("他在法学院获得法学硕士学位", "He earned an LL.M. degree at law school")
        self.assertEqual(fixed_law, "他在法学院获得法学硕士学位")
        fixed_sift, _ = fix_zh_brand_and_scale_errors("Claude 筛选信标证据", "Claude Sift Beacon Evidence")
        self.assertEqual(fixed_sift, "Claude Sift 信标证据")
        fixed_pct, _ = fix_zh_brand_and_scale_errors("中国芯片商挂牌暴涨超百倍", "Chinese Chip Suppliers Pop More Than 100%")
        self.assertEqual(fixed_pct, "中国芯片商挂牌暴涨超100%")

        # 4. Block 1-para cross-article AI forgery, CapCut/BytePlus/demo/SEO tweets, quote & FAQ cards
        blocked_items = [
            ("ai", "news", {
                "title_en": "China Issues New Rules to Curb Food Delivery Subsidy Competition",
                "summary_en": "Tesla Stock Faces Rare Yearly Drop as AI, Deal Hopes Atrophy … Subscribe",
                "paragraphs": ["Tesla Stock Faces Rare Yearly Drop as AI, Deal Hopes Atrophy … Subscribe"],
                "url": "https://www.bloomberg.com/news/articles/2026-12-30/china-food",
                "source": "Bloomberg",
            }),
            ("ai", "celebrity", {
                "full_text_en": "With a few prompts, Seedance brings them all to life! Happy 2027 from BytePlus!",
                "author_handle": "@seedance",
            }),
            ("ai", "celebrity", {
                "full_text_en": "Find Kling 4.5 on CapCut Web with the first-month Ultra offer.",
                "author_handle": "@swapnakpanda",
            }),
            ("ai", "celebrity", {
                "full_text_en": "AI Penetration Testing Training Program | Book Your Free Demo. LLM security.",
                "author_handle": "@hackinarticles",
            }),
            ("ai", "celebrity", {
                "full_text_en": "Ladybird, the browser built from scratch to compete with Chrome, is now available for Windows.",
                "author_handle": "@sysxplore",
            }),
            ("ai", "celebrity", {
                "full_text_en": "This is the quickest SEO win you can do right now with MCP.",
                "author_handle": "@asaio87",
            }),
            ("finance", "finance", {
                "title_en": "EVRLW | Everli Global Holdings Inc. Wt Stock Overview (U.S.: Nasdaq)",
                "url": "https://www.barrons.com/market-data/stocks/evrlw",
                "source": "Barron's",
            }),
            ("finance", "finance", {
                "title_en": "Touchstone USDT on Ethereum Risk Rating: Grade A",
                "url": "https://www.theblock.co/risk/usdt",
                "source": "The Block",
            }),
            ("finance", "finance", {
                "title_en": "Is the stock market open on New Year’s Eve and New Year’s Day?",
                "url": "https://www.marketwatch.com/story/open-nye",
                "source": "MarketWatch",
            }),
        ]
        for track, cat, payload in blocked_items:
            ok, rsn = admit_item(dict(payload), track=track, category=cat)
            self.assertFalse(ok, f"Expected block for {payload} but allowed ({rsn})")

        # 5. Scrub BI newsletter opener & FT active-subscription notice
        bi_item = {
            "paragraphs": [
                "You’re reading the December 30 edition of Hedge Fund Insider. Sign up to get this newsletter in your inbox.",
                "Citadel posted double-digit gains across its flagship multi-strategy fund in 2026.",
                "Please Note: Only individuals with an active subscription will be able to access the full article.",
            ]
        }
        self.assertTrue(scrub_poisoned_news_item(bi_item))
        self.assertEqual(bi_item["paragraphs"], ["Citadel posted double-digit gains across its flagship multi-strategy fund in 2026."])

    def test_varun_mohan_antigravity_reset_pin_rules(self) -> None:
        import time
        from datetime import datetime, timezone
        from content_publisher import (
            format_tibo_pinned_card,
            is_antigravity_reset_tweet as pub_is_ag_reset,
            is_pinned_reset_tweet as pub_is_pinned,
        )
        from crawlers.content_filters import is_vip_x_handle
        from main import is_antigravity_reset_tweet, is_pinned_reset_tweet

        now_ts = time.time()
        fresh_iso = datetime.fromtimestamp(now_ts - 3600, tz=timezone.utc).isoformat()
        stale_iso = datetime.fromtimestamp(now_ts - 60 * 3600, tz=timezone.utc).isoformat()

        self.assertTrue(is_vip_x_handle("_mohansolo"))

        fresh_ag_reset = {
            "id": "ag_reset_1",
            "category": "celebrity",
            "author": "Varun Mohan",
            "author_handle": "@_mohansolo",
            "url": "https://x.com/_mohansolo/status/1234567890",
            "full_text_en": "Resetting Gemini quota again for all Antigravity users without changing weekly refresh time!",
            "full_text_zh": "再次为所有 Antigravity 用户重置 Gemini 配额，且不改变每周刷新时间！",
            "raw_published_at": fresh_iso,
        }
        non_reset_android = {
            "id": "ag_android_1",
            "category": "celebrity",
            "author": "Varun Mohan",
            "author_handle": "@_mohansolo",
            "url": "https://x.com/_mohansolo/status/1234567891",
            "full_text_en": "Mobile usage is growing very quickly on Antigravity. We already cleared a million installs on Android!",
            "raw_published_at": fresh_iso,
        }
        stale_ag_reset = dict(fresh_ag_reset, id="ag_reset_stale", raw_published_at=stale_iso)
        impostor_reset = dict(
            fresh_ag_reset,
            id="ag_impostor",
            author="Random User",
            author_handle="@someone_else",
            url="https://x.com/someone_else/status/999",
        )

        self.assertTrue(is_antigravity_reset_tweet(fresh_ag_reset, now_ts))
        self.assertTrue(is_pinned_reset_tweet(fresh_ag_reset, now_ts))
        self.assertTrue(pub_is_ag_reset(fresh_ag_reset, now_ts))
        self.assertTrue(pub_is_pinned(fresh_ag_reset, now_ts))
        self.assertFalse(is_antigravity_reset_tweet(non_reset_android, now_ts))
        self.assertFalse(is_antigravity_reset_tweet(stale_ag_reset, now_ts))
        self.assertFalse(is_antigravity_reset_tweet(impostor_reset, now_ts))

        card_zh = format_tibo_pinned_card(fresh_ag_reset, is_zh=True)
        card_en = format_tibo_pinned_card(fresh_ag_reset, is_zh=False)
        self.assertIn("Varun Mohan", card_zh)
        self.assertIn("@_mohansolo", card_zh)
        self.assertIn("Antigravity", card_zh)
        self.assertIn("https://x.com/_mohansolo/status/1234567890", card_en)
        self.assertNotIn("@thsottiaux", card_en)

    def test_20270102_accuracy_and_cleaning_regressions(self) -> None:
        from crawlers.content_filters import (
            has_semantic_summary_match,
            is_low_value_roundup_or_promo,
            scrub_poisoned_news_item,
        )
        from fetcher import evaluate_dynamic_pinned_status
        from language_sentinel import fix_zh_brand_and_scale_errors
        from processor import generate_smart_fallback_summary
        from datetime import datetime, timezone

        # 1. Cross-article Gemini shift: generic {"technology", "company"} overlap MUST FAIL
        verge_title = "Anthropic says it 'unintentionally' sent chat and location data to a third party"
        verge_body = "Anthropic said it unintentionally sent Claude chat titles and location data to fraud prevention platform Sift."
        shifted_target = (
            "Target SVP of Technology Siobhan Mc Feeney detailed the company's enterprise AI agent architecture "
            "and supply chain digital twin Proxima, which simulated inventory flow with 98% accuracy."
        )
        self.assertFalse(has_semantic_summary_match(verge_title, verge_body, shifted_target))

        # 2. "secular" MUST NOT hallucinate "美国证券交易委员会 (SEC)"
        from processor import generate_smart_ai_analysis
        mit_item = {
            "title": "Silicon Valley's Obsession with AI Looks a Lot Like Religion",
            "title_en": "Silicon Valley's Obsession with AI Looks a Lot Like Religion",
            "summary_en": "Studying toward ordination as secular humanist clergy two decades ago.",
            "source": "MIT Press Reader",
        }
        analysis = generate_smart_ai_analysis(mit_item, "硅谷对人工智能的痴迷看起来很像宗教")
        b_zh = analysis.get("fact_bullets_zh") or []
        self.assertNotIn("美国证券交易委员会", " ".join(str(x) for x in b_zh))
        self.assertNotIn("SEC", " ".join(str(x) for x in b_zh))

        # 3. MT locks & sentinel fixes: Antigravity, Mermaid, harnesses, Terminal-Bench, VentureBeat AI, Dan Wang
        prot, mp = _protect_mt_terms("Resetting Antigravity quota, Terminal-Bench 4.1, and Mermaid diagrams.")
        self.assertNotIn("Antigravity", prot)
        self.assertNotIn("Terminal-Bench", prot)
        self.assertNotIn("Mermaid", prot)
        rest = _restore_mt_terms(prot, mp)
        self.assertIn("Antigravity", rest)
        self.assertIn("Terminal-Bench", rest)
        self.assertIn("Mermaid", rest)
        self.assertIn("Antigravity", fix_zh_brand_and_scale_errors("我将重置所有 Gemini 反重力配额", "reset Gemini quota on Antigravity")[0])
        self.assertIn("Mermaid 图", fix_zh_brand_and_scale_errors("绘制您的美人鱼图", "draw your Mermaid diagrams")[0])
        self.assertIn("框架", fix_zh_brand_and_scale_errors("在其他安全带中使用 grok 订阅", "other harnesses grok subscription")[0])
        self.assertIn("Terminal-Bench", fix_zh_brand_and_scale_errors("终端长凳 4.1", "Terminal-Bench 4.1")[0])
        self.assertNotIn("王丹", fix_zh_brand_and_scale_errors("科技分析师王丹（王丹）", "Tech analyst Dan Wang")[0])

        # 4. Non-VIP tweet containing "resetting" MUST NOT get is_pinned=True
        notion_tw = {
            "author": "Notion",
            "author_handle": "@NotionHQ",
            "url": "https://x.com/NotionHQ/status/999999",
            "full_text_en": "Happy New Year! If you're resetting your business for 2027, here are seven Notion setups.",
            "raw_published_at": datetime.now(timezone.utc).isoformat(),
        }
        self.assertFalse(evaluate_dynamic_pinned_status(notion_tw))
        self.assertFalse(notion_tw["is_pinned"])

        # 5. Block throwback (2024) essays, paid investor conferences, promo X tweets
        self.assertTrue(is_low_value_roundup_or_promo(title="Silicon Valley's Obsession with AI Looks a Lot Like Religion (2024)"))
        self.assertTrue(is_low_value_roundup_or_promo(title="Public Microcap and Pre-IPO Companies Meet Investors at the 4th Annual DealFlow Discovery Conference"))
        for bad_tw in (
            {"author_handle": "@Blockworks", "full_text_en": "Q1 2027 catalyst calendar from hard forks to chain shutdowns. Try the Blockworks MCP for free: https://app.blockworks.com/claim"},
            {"author_handle": "@Kling_ai", "full_text_en": "Enjoy our limited-time New Year offer on Kling 4.5! New users can get started at just $0.043/sec. Promotion Period (UTC-8): Jan 1 - Jan 28."},
            {"author_handle": "@JasonPLowery", "full_text_en": "We are close now to people discovering Bitcoin's true value against AI swarms."},
            {"author_handle": "@SebbyCorp", "full_text_en": "Issue #16: ZAP! #kagent connects agents to MCP tools."},
        ):
            ok, rsn = admit_item(bad_tw, track="ai", category="celebrity", is_vip_tweet=False)
            self.assertFalse(ok, f"Expected block for {bad_tw} but allowed ({rsn})")

        # 6. Scrub AP template header, CNBC newsletter origin, WaPo curated signup, FT/Bloomberg slideshow captions
        dirty_news = {
            "paragraphs": [
                "By COLLIN BINKLEY Updated [hour]:[minute] [AMPM] [timezone], [monthFull] [day], [year] Leer en español --> Add AP News on Google",
                "A version of this article first appeared in the CNBC Property Play newsletter with Diana Olick. Sign up to receive future editions straight to your inbox.",
                "The day's top stories, curated by Washington Post editors. Sign up for free",
                "Japan PM retains economy minister 1 / 4 Japan PM retains economy minister REUTERS/Kim Kyung-Hoon By Leika Kihara September 17, 2026 4 min read",
                "Vessels in the strait of Hormuz. Photograph: Amirhosein Khorgooi/ISNA/Reuters Oil price jumps",
                "(ATTN: ADDS bond yields at bottom; CHANGES photo)",
                "SEOUL, Sept. 30 (Yonhap) -- South Korean shares retreated Wednesday.",
                "President Donald Trump signed a bill banning connected vehicles from China for 15 years.",
            ]
        }
        self.assertTrue(scrub_poisoned_news_item(dirty_news))
        self.assertEqual(dirty_news["paragraphs"], ["President Donald Trump signed a bill banning connected vehicles from China for 15 years."])


if __name__ == "__main__":
    unittest.main()
