#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for:
1. All 7 newly isolated editorial crawlers (VentureBeat, Axios, The Guardian,
   Google Blog, Business Insider, Politico, The Register)
2. Editorial purity & regression fixes (DECODER+ hard-stop with valid ### H3 kept,
   Reuters Mobile Navigation rejection, Wired Kernel Panic, DeepMind newsletter,
   Guardian glued header, Kidscreen watermark, HN CLI/BibTeX/torrent, CoinDesk
   bidirectional og:image + inline cover fallback)
3. Verified Gemini failover chain & AI commentary/bullet sanitization
"""

from __future__ import annotations

import os
import sys
import unittest

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

import crawlers
from crawlers.content_filters import (
    clean_article_paragraphs,
    is_editorial_noise_or_watermark,
    strip_glued_editorial_prefixes,
)
from processor import (
    get_gemini_model_chain,
    is_dedicated_crawler_url,
    sanitize_ai_output_item,
)


class TestNewIsolatedCrawlersAndPurity(unittest.TestCase):
    """Verify all 7 new isolated crawlers, content purity rules, and Gemini hardening."""

    def test_all_seven_new_crawlers_url_matching_and_html_extraction(self) -> None:
        sample = """
        <!DOCTYPE html>
        <html>
        <head>
          <meta content="https://cdn.example.com/hero-ai-banner.jpg" property="og:image">
          <meta property="og:title" content="AI Reasoning Benchmark Reaches New Milestone">
          <meta name="author" content="Jane Researcher">
          <meta property="article:published_time" content="2026-12-10T10:00:00Z">
        </head>
        <body>
          <article>
            <h1>AI Reasoning Benchmark Reaches New Milestone</h1>
            <p>Prefer the Guardian on Google</p>
            <p>Researchers unveiled an updated inference runtime capable of sustaining high accuracy on multi-step mathematical and software engineering benchmarks across enterprise clusters.</p>
            <p>Independent auditors verified deterministic latency improvements across multi-node GPU deployments compared with prior open weights.</p>
            <p>Sign up for our newsletters with product updates and research breakthroughs.</p>
            <p>More from NDTV Profit and stay updated with notifications for breaking news.</p>
          </article>
        </body>
        </html>
        """
        specs = [
            (crawlers.is_venturebeat_url, crawlers.crawl_venturebeat, "https://venturebeat.com/ai/new-reasoning-model"),
            (crawlers.is_axios_url, crawlers.crawl_axios, "https://www.axios.com/2026/12/10/ai-chip-demand"),
            (crawlers.is_guardian_url, crawlers.crawl_guardian, "https://www.theguardian.com/technology/2026/dec/10/ai-safety"),
            (crawlers.is_googleblog_url, crawlers.crawl_googleblog, "https://blog.google/technology/ai/gemini-update/"),
            (crawlers.is_businessinsider_url, crawlers.crawl_businessinsider, "https://www.businessinsider.com/ai-cluster-expansion-2026-12"),
            (crawlers.is_politico_url, crawlers.crawl_politico, "https://www.politico.com/news/2026/12/10/ai-policy-hearing-0001"),
            (crawlers.is_theregister_url, crawlers.crawl_theregister, "https://www.theregister.com/2026/12/10/gpu_interconnects/"),
        ]
        for matcher, crawl_fn, url in specs:
            self.assertTrue(matcher(url), f"Expected matcher True for {url}")
            self.assertFalse(matcher("https://example.org/other"), f"Unexpected matcher True for {url}")
            self.assertTrue(is_dedicated_crawler_url(url), f"is_dedicated_crawler_url missed {url}")
            res = crawl_fn(url, html_text=sample)
            self.assertTrue(res.get("is_substantive"), f"Failed substantive parse for {url}: {res}")
            self.assertEqual(res.get("cover_image"), "https://cdn.example.com/hero-ai-banner.jpg")
            joined = " ".join(res.get("paragraphs", []))
            self.assertNotIn("Prefer the Guardian on Google", joined)
            self.assertNotIn("Sign up for our newsletters", joined)
            self.assertNotIn("More from NDTV Profit", joined)
            self.assertNotIn("Stay updated with notifications", joined)

    def test_decoder_hard_stop_preserves_legitimate_subheadings(self) -> None:
        html = """
        <html>
        <head><meta property="og:title" content="OpenAI Tests New Memory Layer"></head>
        <body>
          <article class="entry-content">
            <p>OpenAI engineers have begun evaluating a persistent long-context workspace memory system across production developer sandboxes.</p>
            <h3>Architecture and Benchmark Gains</h3>
            <p>Internal evaluations indicate stronger recall over multi-repository code changes while reducing redundant token reprocessing.</p>
            <p>Enterprise administrators retain granular controls over workspace retention windows and audit trails.</p>
            <h3>Continue reading with THE DECODER+</h3>
            <p>Every Plus article and the full archive unlocked for members only.</p>
          </article>
        </body>
        </html>
        """
        res = crawlers.crawl_decoder("https://the-decoder.com/openai-memory-layer/", html_text=html)
        paras = res.get("paragraphs", [])
        self.assertIn("### Architecture and Benchmark Gains", paras)
        joined = " ".join(paras)
        self.assertNotIn("Continue reading with THE DECODER+", joined)
        self.assertNotIn("Every Plus article", joined)

    def test_reuters_rejects_mobile_navigation_title(self) -> None:
        html = """
        <html>
        <head><meta property="og:title" content="Mobile Navigation"></head>
        <body>
          <article>
            <h1>US Regulators Review Frontier Compute Contracts</h1>
            <p>Federal antitrust officials opened an informational review examining multi-year cloud compute capacity agreements across frontier model developers.</p>
            <p>Regulators requested pricing schedules and exclusivity clauses from major infrastructure providers ahead of next quarter's hearings.</p>
            <p>Stay updated with notifications for breaking news and join our channel for the top reads.</p>
          </article>
        </body>
        </html>
        """
        res = crawlers.crawl_reuters("https://www.reuters.com/technology/us-regulators-review-compute-2026-12-10/", html_text=html)
        self.assertNotEqual(res.get("title"), "Mobile Navigation")
        self.assertEqual(res.get("title"), "US Regulators Review Frontier Compute Contracts")
        self.assertNotIn("Join our channel for the top reads", " ".join(res.get("paragraphs", [])))

    def test_coindesk_bidirectional_meta_and_inline_cover_fallback(self) -> None:
        html = """
        <html>
        <head>
          <title>Decentralized GPU Network Cuts Latency - CoinDesk</title>
          <meta content="https://images.coindesk.com/hero-reversed-attr.jpg" property="og:image">
        </head>
        <body>
          <div class="document-body">
            <p>Distributed inference operators reported steadier throughput after migrating coordination ledgers onto faster settlement finality layers.</p>
            <p>Cluster benchmarks showed measurable reductions in tail latency across cross-region batch workloads during peak demand hours.</p>
            <p>Developers plan additional verification tooling before expanding mainnet validator capacity later this quarter.</p>
          </div>
        </body>
        </html>
        """
        res = crawlers.crawl_coindesk("https://www.coindesk.com/tech/2026/12/10/gpu-network-latency/", html_text=html)
        self.assertEqual(res.get("cover_image"), "https://images.coindesk.com/hero-reversed-attr.jpg")

    def test_watermark_cli_bibtex_and_glued_prefix_filters(self) -> None:
        dirty_paras = [
            "Prefer the Guardian on Google Researchers built a new verifier for circuit layouts.",
            "Welcome to Kernel Panic, a weekly newsletter by WIRED about systems.",
            "TM Kidscreen 2026 copyright and Image courtesy of Luminate.",
            "curl -fsSL https://example.com/install.sh | bash",
            "@article{smith2026ai, title={Scaling Inference}, year={2026}}",
            "Fetch .torrent magnet links from mirrors.",
            "Link: https://example.com/repo",
            "Genuine multi-sentence reporting confirms the accelerator roadmap stays on schedule for fourth-quarter volume shipments.",
        ]
        cleaned = [
            p for p in clean_article_paragraphs([strip_glued_editorial_prefixes(x) for x in dirty_paras])
            if not is_editorial_noise_or_watermark(p)
        ]
        self.assertEqual(len(cleaned), 2)
        self.assertTrue(cleaned[0].startswith("Researchers built a new verifier"))
        self.assertIn("Genuine multi-sentence reporting", cleaned[1])
        self.assertTrue(is_editorial_noise_or_watermark("curl -fsSL https://x.sh | sh"))
        self.assertTrue(is_editorial_noise_or_watermark("@article{abc, title={x}}"))

    def test_gemini_model_chain_and_ai_output_sanitizer(self) -> None:
        from unittest.mock import patch
        from processor import get_gemini_api_keys

        chain = get_gemini_model_chain()
        self.assertEqual(chain[0], "gemini-3.5-flash-lite")
        self.assertNotIn("gemini-2.5-flash", chain)

        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY_NEWS": "key-news-1",
                "GEMINI_API_KEY_NEWS2": "key-news-2",
                "GEMINI_API_KEY": "key-main",
                "GEMINI_API_KEY_2": "key-backup",
                "GEMINI_API_KEY_TOPICS": "key-topics",
            },
            clear=False,
        ):
            keys = get_gemini_api_keys()
            self.assertEqual(keys[:5], ["key-news-1", "key-news-2", "key-main", "key-backup", "key-topics"])

        sample_item = {
            "id": "test123",
            "category": "news",
            "title_en": "Perimeter Compute raises $41M seed round (Ventureburn)",
            "title_zh": "Perimeter Compute 完成4100万美元种子轮融资",
            "summary_zh": "该公司将城市商业建筑改造为GPU推理中心，折射出当前AI产业链加速从探索走向落地。",
            "summary_en": "Edge AI startup raised $41M. Subscribe to Ventureburn Daily for more updates https://ventureburn.com/sub.",
            "ai_analysis": {
                "insight_zh": "【AI点评】此举缓解了电网接入排队瓶颈，老狐狸般切入存量地产算力转型。",
                "briefing_zh": "由Perimeter Compute最新发布：核心进展明显。 https://example.com/a",
            },
            "fact_bullets_zh": [
                "【核心事件】Perimeter Compute获4100万美元融资",
                "【关键数据与实测】Select the same model used in chat — in this case, Qwen 3.5 4B.",
            ],
        }
        sanitize_ai_output_item(sample_item)
        self.assertEqual(sample_item["title_en"], "Perimeter Compute raises $41M seed round")
        self.assertNotIn("Subscribe", sample_item["summary_en"])
        self.assertNotIn("https://", sample_item["summary_en"])
        self.assertNotIn("折射出当前AI产业链加速从探索走向落地", sample_item["summary_zh"])
        self.assertNotIn("【AI点评】", sample_item["ai_analysis"]["insight_zh"])
        self.assertNotIn("老狐狸", sample_item["ai_analysis"]["insight_zh"])
        self.assertNotIn("https://", sample_item["ai_analysis"]["briefing_zh"])
        self.assertTrue(any("\u4e00" <= c <= "\u9fff" for c in sample_item["fact_bullets_zh"][1]))

    def test_audit_discovered_leak_patterns_are_scrubbed(self) -> None:
        from crawlers.content_filters import (
            is_blocked_syndication_target,
            is_low_value_roundup_or_promo,
            scrub_poisoned_news_item,
        )

        self.assertTrue(is_blocked_syndication_target("https://tradersunion.com/news/123", ""))
        self.assertTrue(is_blocked_syndication_target("", "Seeking Alpha"))
        self.assertTrue(is_blocked_syndication_target("https://www.investing.com/news/foo", ""))
        self.assertTrue(is_low_value_roundup_or_promo(title="FirstFT: Nasdaq soars as AI optimism returns", url="https://www.ft.com/content/1"))

        poisoned = {
            "id": "leak_test_1",
            "category": "news",
            "title_en": "Source: OpenAI delays hardware speaker",
            "title_zh": "童安娜/福布斯： 资料来源：机器人初创公司完成融资",
            "content_snippet": "The timeline is slipping according to staff who asked not to be…",
            "summary_zh": "据 𝕏 (Twitter) 报道（技术焦点：代码工程）：这是一个测试摘要，更多技术实测与行业影响持续跟踪。",
            "paragraphs": [
                "BNPP SAN +0.80% Investing.com -- European Central Bank officials signaled tightening.",
                "JP225 Investing.com-- Bank of Japan policymakers signaled vigilance on prices.",
                "Traders Union (TradersUnion.com) shall not be liable for trading decisions.",
                "UK households are facing rising living costs. Photograph: Bloomberg/Getty Images View image in fullscreen Analysts expect steady rates.",
                "Share Resize Reprints In this article BTCUSD GLXY MSTR Bitcoin ETF inflows stabilized.",
                "We respect your privacy. Unsubscribe anytime.",
                "Disclosure: This article was edited by John Chen. For more information on how we create and review content, see our Editorial Policy.",
                "Also in today’s newsletter: Philippines’ Sara Duterte removed from vice presidency.",
                "If you want to subscribe for free to get every episode, here's how:",
                "World China Japan India South Korea Indonesia Taiwan Thailand US",
                "Read more from Google.",
            ],
            "paragraphs_zh": [
                "分享调整重印 本文中的 BTCUSD GLXY Bitcoin ETF资金流出的逆转提供了亮点。（图片来源：Jewel Samad / AFP via Getty Images）根据CoinDesk的数据，比特币上涨。",
                "TradersUnion.com网站上的信息仅供参考，不构成投资动机或建议。",
                "全球央行官员释放明确信号。免责声明：Seeking Alpha提供的内容仅供信息参考。",
                "世界 中国 日本 印度 韩国 印尼 台湾 泰国 美国",
                ".cls-1{fill:#fff} 世界 中国 日本 印度 韩国 印尼 台湾 泰国 美国",
            ],
        }
        scrub_poisoned_news_item(poisoned)
        joined_en = " ".join(poisoned["paragraphs"])
        joined_zh = " ".join(poisoned["paragraphs_zh"])
        self.assertEqual(poisoned["title_en"], "OpenAI delays hardware speaker")
        self.assertEqual(poisoned["title_zh"], "机器人初创公司完成融资")
        self.assertNotIn("…", poisoned["content_snippet"])
        self.assertNotIn("𝕏", poisoned["summary_zh"])
        self.assertNotIn("据 X", poisoned["summary_zh"])
        self.assertNotIn("更多技术实测", poisoned["summary_zh"])
        self.assertNotIn("Investing.com --", joined_en)
        self.assertNotIn("View image in fullscreen", joined_en)
        self.assertNotIn("Share Resize Reprints", joined_en)
        self.assertNotIn("Unsubscribe anytime", joined_en)
        self.assertNotIn("Disclosure:", joined_en)
        self.assertNotIn("Also in today", joined_en)
        self.assertNotIn("subscribe for free", joined_en)
        self.assertNotIn("Read more from Google", joined_en)
        self.assertNotIn("World China Japan", joined_en)
        self.assertNotIn("AFP via Getty Images", joined_zh)
        self.assertNotIn("TradersUnion", joined_zh)
        self.assertNotIn("Seeking Alpha", joined_zh)
        self.assertNotIn("世界 中国 日本", joined_zh)
        # Preserve substantive journalism sentences when inline noise is stripped
        self.assertIn("European Central Bank officials signaled tightening.", joined_en)
        self.assertIn("Analysts expect steady rates.", joined_en)
        self.assertIn("全球央行官员释放明确信号。", joined_zh)

    def test_daily_gemini_model_sync_and_circuit_breaker(self) -> None:
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        import processor
        from scripts.sync_gemini_models import classify_candidate_tiers, is_cache_fresh

        v1 = [
            "gemini-2.5-flash",
            "gemini-3.1-flash-lite",
            "gemini-3.5-flash-lite",
            "gemini-3.6-flash",
            "gemini-4-argon",
            "gemini-4-helium",
            "gemini-4-hydrogen",
            "gemini-helium",
            "gemini-2.5-flash-image",
        ]
        v1beta = v1 + ["gemini-flash-lite-latest", "gemini-3-flash-preview", "gemini-decision-2"]
        fast, fallback = classify_candidate_tiers(v1, v1beta)
        self.assertEqual(fast, ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])
        self.assertEqual(fallback[0], "gemini-helium")
        self.assertNotIn("gemini-flash-lite-latest", fast + fallback)
        self.assertNotIn("gemini-2.5-flash", fast + fallback)
        self.assertNotIn("gemini-4-argon", fast + fallback)
        self.assertNotIn("gemini-3-flash-preview", fast + fallback)
        self.assertNotIn("gemini-2.5-flash-image", fast + fallback)
        self.assertNotIn("gemini-decision-2", fast + fallback)

        now = datetime.now(timezone.utc)
        self.assertTrue(is_cache_fresh({"checked_at": (now - timedelta(hours=2)).isoformat(), "active_chain": ["gemini-3.5-flash-lite"]}, ttl_hours=24.0, now_utc=now))
        self.assertFalse(is_cache_fresh({"checked_at": (now - timedelta(hours=25)).isoformat(), "active_chain": ["gemini-3.5-flash-lite"]}, ttl_hours=24.0, now_utc=now))

        # Verify Interactions API extractor & failover call contract (`store=False`, `response_format`)
        from types import SimpleNamespace
        fake_ix = SimpleNamespace(
            id="ix_123",
            output_text="",
            steps=[
                SimpleNamespace(type="thought", content=[]),
                SimpleNamespace(type="model_output", content=[SimpleNamespace(type="text", text='{"ok":true}')]),
            ],
        )
        self.assertEqual(processor.extract_interaction_text(fake_ix), '{"ok":true}')
        captured = {}

        class _FakeClient:
            class interactions:
                @staticmethod
                def create(**kwargs):
                    captured.update(kwargs)
                    return fake_ix

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-unit-key", "GEMINI_MODEL": "auto"}, clear=False), \
             patch("processor.make_gemini_client", return_value=_FakeClient()):
            res = processor.generate_content_with_failover(
                contents="Return JSON",
                response_mime_type="application/json",
                timeout_ms=12000,
            )
            self.assertEqual(res.text, '{"ok":true}')
            self.assertEqual(captured["store"], False)
            self.assertEqual(captured["input"], "Return JSON")
            self.assertEqual(captured["response_format"], [{"type": "text", "mime_type": "application/json"}])
            self.assertEqual(captured["timeout"], 12.0)

        try:
            with patch.dict(os.environ, {"GEMINI_MODEL": "auto"}, clear=False):
                chain_before = processor.get_gemini_model_chain()
                self.assertEqual(chain_before[0], "gemini-3.5-flash-lite")
                self.assertNotIn("gemini-flash-lite-latest", chain_before)
                self.assertNotIn("gemini-3-flash-preview", chain_before)
                self.assertTrue(processor.mark_gemini_model_unhealthy("gemini-3.1-flash-lite", RuntimeError("HTTP 404 NOT_FOUND")))
                self.assertNotIn("gemini-3.1-flash-lite", processor.get_gemini_model_chain())
                self.assertFalse(processor.mark_gemini_model_unhealthy("gemini-helium", RuntimeError("HTTP 503 high demand")))
        finally:
            processor._RUNTIME_DEAD_MODELS.discard("gemini-3.1-flash-lite")
            processor._RUNTIME_DEAD_MODELS.discard("gemini-helium")

    def test_finance_newsletter_roundup_and_telegram_cta_blocked(self) -> None:
        from crawlers.content_filters import is_low_value_roundup_or_promo, is_newsletter_or_promo_noise

        self.assertTrue(
            is_low_value_roundup_or_promo(
                title="Bitcoin quantum plan",
                url="https://www.theblock.co/newsletters/the-daily/2026-12-19-bitcoin-waystone-quantum-plan",
            )
        )
        self.assertTrue(is_newsletter_or_promo_noise("ETMarkets.com is now on Telegram. For fastest news alerts..."))
        self.assertTrue(is_newsletter_or_promo_noise("For all the latest headlines, follow our Google News channel online or via the app."))


if __name__ == "__main__":
    unittest.main(verbosity=2)
