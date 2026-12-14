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


if __name__ == "__main__":
    unittest.main(verbosity=2)
