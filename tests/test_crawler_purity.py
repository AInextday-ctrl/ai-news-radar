#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from article_extractor import ArticleExtractor
from crawlers.content_filters import (
    clean_article_paragraphs,
    detect_low_value_roundup_or_promo,
    is_ad_or_promo_image,
    is_cached_article_valid,
    scrub_poisoned_news_item,
)
from crawlers.forbes_crawler import crawl_forbes
from crawlers.fortune_crawler import crawl_fortune
from crawlers.ft_crawler import _extract_generic_article_fields
from crawlers.verge_crawler import crawl_verge
from crawlers.wsj_crawler import crawl_wsj


class TestCrawlerPurity(unittest.TestCase):
    def test_blocks_paid_press_release_and_pricing_pages(self) -> None:
        flagged, reason = detect_low_value_roundup_or_promo(
            title="Wall Street AI Tool",
            url="https://example.com/news/post",
            body="This is a paid press release. Contact the press release distributor directly with any inquiries.\n\nGrafana O11y-1 Flash runs on your own infrastructure.",
        )
        self.assertTrue(flagged, f"Expected paid PR to be flagged, got {reason}")

        flagged_pr, _ = detect_low_value_roundup_or_promo(
            title="Claude Plans",
            url="https://claude.com/pricing",
            body="All Claude features, plus more usage than Pro.",
        )
        self.assertTrue(flagged_pr)

    def test_cleans_yahoo_finance_disclosure_and_promo(self) -> None:
        paras = [
            "Apple bets on Siri AI AnnaMarie Houlis October 17, 2026 5 min read AAPL -0.15% Trading disclosure The above button links to Coinbase. Yahoo Finance is not a broker-dealer or investment adviser. Apple says it is expanding on-device inference.",
            "Coinbase pays us for certain activity generated through this link. Prices displayed are informational.",
            "2 min read ANT +2.57% MS -0.83% Wall Street banks raised their outlook on enterprise AI deployment in Q4.",
            "Stop chasing stocks after they've already rallied. Find your next investment opportunity with AI stock picks. Yahoo! Finance readers get an extra 15% off today.",
            "Our AI stock portfolio is beating the S&P 500 by 118% so far this year. Exclusive for Yahoo Finance subscribers.",
        ]
        cleaned = clean_article_paragraphs(paras)
        joined = "\n".join(cleaned).lower()
        self.assertNotIn("coinbase", joined)
        self.assertNotIn("broker-dealer", joined)
        self.assertNotIn("beating the s&p 500", joined)
        self.assertNotIn("stop chasing stocks", joined)
        self.assertIn("apple says it is expanding on-device inference", joined)
        self.assertIn("wall street banks raised their outlook", joined)

    def test_blocks_tg_share_icons(self) -> None:
        self.assertTrue(
            is_ad_or_promo_image("https://chaincatcher.com/_nuxt/img/tg-share-small.b2e7986.png")
        )
        self.assertTrue(
            is_ad_or_promo_image("https://www.hindustantimes.com/static-content/1y/ht/e-paper@2x.png")
        )
        self.assertTrue(
            is_ad_or_promo_image("https://cts.businesswire.com/ct/CT?id=bwnews&sty=20261215371433r1")
        )

    def test_validates_editorial_image_bytes(self) -> None:
        from io import BytesIO
        from PIL import Image, ImageDraw
        from crawlers.editorial_dom import is_valid_editorial_image_bytes

        # 1. Tiny 177x48 header logo must be rejected
        buf_small = BytesIO()
        Image.new("RGB", (177, 48), (255, 255, 255)).save(buf_small, format="PNG")
        self.assertFalse(is_valid_editorial_image_bytes(buf_small.getvalue(), "https://ex.com/logo.png"))

        # 2. Large white-background minimal corporate logo (<13KB, near-white >=72%) must be rejected
        buf_logo = BytesIO()
        im_logo = Image.new("RGB", (1200, 630), (255, 255, 255))
        ImageDraw.Draw(im_logo).rectangle([500, 260, 700, 360], fill=(10, 40, 80))
        im_logo.save(buf_logo, format="PNG")
        self.assertFalse(is_valid_editorial_image_bytes(buf_logo.getvalue(), "https://ex.com/reuters_tpe.jpg"))

        # 3. Genuine noisy/detailed photographic frame (>=8KB, 800x450) must be accepted
        import random
        buf_photo = BytesIO()
        rng = random.Random(42)
        im_photo = Image.new("RGB", (800, 450))
        im_photo.putdata([(rng.randint(10, 230), rng.randint(10, 230), rng.randint(10, 230)) for _ in range(800 * 450)])
        im_photo.save(buf_photo, format="JPEG", quality=85)
        self.assertTrue(is_valid_editorial_image_bytes(buf_photo.getvalue(), "https://ex.com/photo.jpg"))

    def test_disk_cache_validator_rejects_poison_and_accepts_clean(self) -> None:
        self.assertFalse(
            is_cached_article_valid(
                {
                    "title": "AI Chips Debt Boom",
                    "paragraphs": [
                        "Then $75 per month. Complete digital access to quality FT journalism on any device.",
                    ],
                },
                url="https://www.ft.com/content/123",
            )
        )
        self.assertFalse(
            is_cached_article_valid(
                {
                    "title": "Anthropic Valuation",
                    "paragraphs": [
                        "2 min read ANT +2.57% MS -0.83% Trading disclosure The above button links to Coinbase. Yahoo Finance is not a broker-dealer or investment adviser."
                    ],
                },
                url="https://www.bloomberg.com/news/articles/2026-12-01/demo",
            )
        )
        self.assertFalse(
            is_cached_article_valid(
                {
                    "title": "Claude Pricing",
                    "paragraphs": ["All Claude features, plus more usage than Pro."],
                },
                url="https://claude.com/pricing",
            )
        )
        self.assertTrue(
            is_cached_article_valid(
                {
                    "title": "AI Chip Supply Chain Expands",
                    "paragraphs": [
                        "Major cloud providers committed $40 billion to next-generation interconnect hardware in 2026.",
                        "Engineers confirmed deployment timelines across three European data center campuses.",
                        "Independent benchmarks demonstrated lower latency across distributed training workloads.",
                    ],
                },
                url="https://www.ft.com/content/clean-story",
            )
        )

    def test_scrub_poisoned_news_item_clears_residual_derived_fields(self) -> None:
        item = {
            "id": "5de196b7e4a318f2",
            "paragraphs": [
                "Chips-backed AI debt transactions have topped $200 billion this year as cloud builders expand capacity.",
                "Credit investors are structuring dedicated special-purpose vehicles to finance GPU clusters.",
            ],
            "article_content": "Chips-backed AI debt transactions have topped $200 billion this year.",
            "content_snippet": "Then $75 per month. Complete digital access to quality FT journalism.",
            "summary_zh": "然后每月 75 美元。在任何设备上以数字方式完整访问高质量的《金融时报》新闻。",
            "summary_en": "Then $75 per month. Complete digital access to quality FT journalism.",
            "fact_bullets_zh": [
                "【核心事件】芯片支持的人工智能债务交易超过 2000 亿美元。",
                "【行业研判】检查您是否已经可以通过您的大学或组织免费访问。",
            ],
            "ai_analysis": {
                "briefing_zh": "然后每月 75 美元。检查您是否已经可以通过您的大学或组织免费访问。",
                "briefing_en": "Then $75 per month. Check whether you already have access via your university or organisation.",
                "insight_zh": "组织的数字访问。包括独家功能和内容。",
            },
        }
        changed = scrub_poisoned_news_item(item)
        self.assertTrue(changed)
        self.assertNotIn("75", item["content_snippet"])
        self.assertEqual(item["summary_zh"], "")
        self.assertNotIn("75", item["summary_en"])
        self.assertEqual(len(item["fact_bullets_zh"]), 1)
        self.assertEqual(item["ai_analysis"]["briefing_zh"], "")
        self.assertNotIn("75", item["ai_analysis"]["briefing_en"])
        self.assertEqual(item["ai_analysis"]["insight_zh"], "")

    def test_no_raw_full_html_p_fallback_on_paywall_pages(self) -> None:
        paywall_html = """
        <!DOCTYPE html>
        <html>
        <head><title>Subscribe to Read</title></head>
        <body>
          <div class="paywall-modal">
            <p>Then $75 per month. Complete digital access to quality journalism across devices.</p>
            <p>Subscribe now to keep reading this article and unlock unlimited archives worldwide.</p>
            <p>Check whether you already have access via your university or organisation account today.</p>
          </div>
          <footer>
            <p>Terms and Conditions apply. Copyright 2026 All Rights Reserved Worldwide.</p>
          </footer>
        </body>
        </html>
        """
        for fn, url in (
            (crawl_wsj, "https://www.wsj.com/tech/ai/paywall-check"),
            (crawl_fortune, "https://fortune.com/2026/12/14/paywall-check/"),
            (crawl_verge, "https://www.theverge.com/2026/12/14/paywall-check"),
            (crawl_forbes, "https://www.forbes.com/sites/tester/2026/12/14/paywall-check/"),
        ):
            res = fn(url, html_text=paywall_html)
            self.assertEqual(res.get("paragraphs") or [], [], f"{fn.__name__} leaked paragraphs without <article>/<main>")

        ft_generic = _extract_generic_article_fields("https://example.org/paywall-check", paywall_html)
        self.assertEqual(ft_generic.get("paragraphs") or [], [])

    def test_article_extractor_central_purity_gate(self) -> None:
        paid_pr_html = """
        <!DOCTYPE html>
        <html>
        <head>
          <title>Partner Announcement</title>
          <meta property="og:image" content="https://chaincatcher.com/_nuxt/img/tg-share-small.b2e7986.png">
        </head>
        <body>
          <article>
            <h1>Partner Announcement</h1>
            <p>This is a paid press release. Contact the press release distributor directly with any inquiries.</p>
            <p>Grafana O11y-1 Flash runs on your own infrastructure with full enterprise telemetry tooling.</p>
            <p>Deploying custom agents inside monitoring pipelines cuts manual alert triage overhead significantly.</p>
          </article>
        </body>
        </html>
        """
        res = ArticleExtractor.extract_article("https://example.org/news/grafana-pr", html_text=paid_pr_html)
        self.assertFalse(res.get("is_substantive"))
        self.assertEqual(res.get("paragraphs") or [], [])
        self.assertEqual(res.get("status"), "filtered_promo")
        self.assertIsNone(res.get("cover_image"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
