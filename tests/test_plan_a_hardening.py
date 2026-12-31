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


if __name__ == "__main__":
    unittest.main()
