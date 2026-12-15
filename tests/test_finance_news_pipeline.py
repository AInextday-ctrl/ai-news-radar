#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for isolated finance news pipeline, OKX local feed, and unlisted web desk."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from scripts.finance_local_feed import get_market_sentiment_snapshot, load_finance_signals
from scripts.finance_news_pipeline import (
    build_okx_signal_record,
    build_web_item,
    classify_finance_sector,
    extract_rule_based_signals,
    is_financial_economic_article,
    normalize_cover_image,
    route_and_crawl,
)


class TestFinanceNewsPipeline(unittest.TestCase):
    def test_route_and_crawl_dispatches_all_11_paid_sources(self) -> None:
        sample_cases = [
            ("https://www.bloomberg.com/news/articles/2026-12-15/fed-rates", "crawlers.bloomberg_crawler.crawl_bloomberg", "Bloomberg"),
            ("https://www.wsj.com/economy/central-banking/fed-outlook", "crawlers.wsj_crawler.crawl_wsj", "Wall Street Journal"),
            ("https://www.ft.com/content/12345678-1234-1234-1234-1234567890ab", "crawlers.ft_crawler.crawl_ft", "Financial Times"),
            ("https://www.reuters.com/markets/us/fed-decision-2026-12-15/", "crawlers.reuters_crawler.crawl_reuters", "Reuters"),
            ("https://www.nytimes.com/2026/12/15/business/economy/inflation.html", "crawlers.nyt_crawler.crawl_nyt", "The New York Times"),
            ("https://www.washingtonpost.com/business/2026/12/15/fed-rates/", "crawlers.wapo_crawler.crawl_wapo", "The Washington Post"),
            ("https://fortune.com/2026/12/15/bitcoin-etf-flows/", "crawlers.fortune_crawler.crawl_fortune", "Fortune"),
            ("https://www.forbes.com/sites/digital-assets/2026/12/15/btc/", "crawlers.forbes_crawler.crawl_forbes", "Forbes"),
            ("https://www.businessinsider.com/stock-market-today-fed-2026-12", "crawlers.businessinsider_crawler.crawl_businessinsider", "Business Insider"),
            ("https://www.cnbc.com/2026/12/15/treasury-yields-rise.html", "crawlers.cnbc_crawler.crawl_cnbc", "CNBC"),
            ("https://www.coindesk.com/markets/2026/12/15/bitcoin-etf-inflows/", "crawlers.coindesk_crawler.crawl_coindesk", "CoinDesk"),
        ]
        for url, _, expected_src in sample_cases:
            # Map expected function name in scripts.finance_news_pipeline
            fn_map = {
                "Bloomberg": "crawl_bloomberg",
                "Wall Street Journal": "crawl_wsj",
                "Financial Times": "crawl_ft",
                "Reuters": "crawl_reuters",
                "The New York Times": "crawl_nyt",
                "The Washington Post": "crawl_wapo",
                "Fortune": "crawl_fortune",
                "Forbes": "crawl_forbes",
                "Business Insider": "crawl_businessinsider",
                "CNBC": "crawl_cnbc",
                "CoinDesk": "crawl_coindesk",
            }
            target_fn = fn_map[expected_src]
            with patch(f"scripts.finance_news_pipeline.{target_fn}", return_value={"title": "Test", "paragraphs": ["a", "b", "c"]}) as mock_fn:
                src, res = route_and_crawl(url, title="Test")
                self.assertEqual(src, expected_src)
                self.assertIsNotNone(res)
                self.assertTrue(mock_fn.called, f"{target_fn} was not called for {url}")

    def test_financial_relevance_and_signal_extraction(self) -> None:
        self.assertTrue(is_financial_economic_article("Federal Reserve holds rates steady as Treasury yields surge", "", "https://www.wsj.com/economy"))
        self.assertFalse(is_financial_economic_article("NFL Sunday game recap and fantasy football rankings", "", "https://www.nytimes.com/sports"))

        sector = classify_finance_sector("Bitcoin spot ETF inflows hit record $1.2B", "CoinDesk")
        self.assertEqual(sector, "crypto")

        sig = extract_rule_based_signals(
            "Bitcoin surges past $105,000 as Fed signals rate cut and spot ETF inflows jump",
            "Bitcoin rallied sharply after Federal Reserve officials pointed to lower interest rates and record ETF inflows.",
            "CoinDesk",
        )
        self.assertEqual(sig["sentiment"], "bullish")
        self.assertGreater(sig["sentiment_score"], 0.0)
        self.assertEqual(sig["impact_level"], "high")
        self.assertGreaterEqual(sig["crypto_relevance"], 0.5)
        self.assertIn("BTC", sig["related_assets"])
        self.assertIn("FOMC", sig["macro_events"])

    def test_cover_image_normalization_and_web_trimming(self) -> None:
        self.assertEqual(normalize_cover_image("https://images.wsrv.nl/?url=foo"), "/images/og-default.jpg")
        self.assertEqual(normalize_cover_image("https://example.com/author-profile/avatar.jpg"), "/images/og-default.jpg")
        self.assertEqual(normalize_cover_image("https://cdn.cnbc.com/photo.jpg"), "https://cdn.cnbc.com/photo.jpg")

        sample_item = {
            "id": "abc123",
            "raw_published_at": datetime.now(timezone.utc).isoformat(),
            "source": "Bloomberg",
            "sector": "macro",
            "title_en": "Fed outlook",
            "title_zh": "美联储展望",
            "summary_en": "Summary EN",
            "summary_zh": "中文摘要",
            "url": "https://www.bloomberg.com/news/articles/1",
            "paragraphs": [f"Para {i}" for i in range(18)],
            "paragraphs_zh": [f"段落 {i}" for i in range(18)],
            "full_text": "very long text",
            "article_content": "very long text",
            "ai_analysis": {"market_impact_en": "DXY volatile", "market_impact_zh": "美元指数波动"},
            "trading_signals": {
                "sentiment": "mixed",
                "sentiment_score": 0.1,
                "impact_level": "high",
                "crypto_relevance": 0.6,
                "related_assets": ["DXY", "BTC"],
                "macro_events": ["FOMC"],
            },
        }
        sig_rec = build_okx_signal_record(sample_item)
        self.assertEqual(sig_rec["impact_level"], "high")
        self.assertNotIn("paragraphs", sig_rec)
        web_rec = build_web_item(sample_item)
        self.assertEqual(len(web_rec["paragraphs"]), 12)
        self.assertNotIn("full_text", web_rec)

    def test_local_feed_filtering_and_snapshot(self) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "schema_version": "1.0",
            "updated_at": now_iso,
            "signals": [
                {
                    "id": "s1",
                    "published_at": now_iso,
                    "source": "Bloomberg",
                    "sector": "crypto",
                    "title_en": "BTC breaks higher",
                    "title_zh": "比特币突破走高",
                    "sentiment": "bullish",
                    "sentiment_score": 0.75,
                    "impact_level": "high",
                    "crypto_relevance": 0.9,
                    "related_assets": ["BTC", "ETH"],
                    "macro_events": ["ETF_FLOW"],
                },
                {
                    "id": "s2",
                    "published_at": now_iso,
                    "source": "Forbes",
                    "sector": "deals",
                    "title_en": "Retail M&A update",
                    "title_zh": "零售并购动态",
                    "sentiment": "neutral",
                    "sentiment_score": 0.0,
                    "impact_level": "low",
                    "crypto_relevance": 0.0,
                    "related_assets": ["SPX"],
                    "macro_events": [],
                },
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(payload, tmp)
            tmp_path = tmp.name
        try:
            res = load_finance_signals(min_impact="high", assets=["BTC"], since_hours=24, signals_path=tmp_path)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0]["id"], "s1")

            snap = get_market_sentiment_snapshot(since_hours=12, asset="BTC", signals_path=tmp_path)
            self.assertFalse(snap["is_stale"])
            self.assertEqual(snap["matched_count"], 1)
            self.assertEqual(snap["sentiment_avg"], 0.75)
            self.assertEqual(len(snap["high_impact_alerts"]), 1)
        finally:
            os.remove(tmp_path)

    def test_unlisted_page_isolation_and_zero_cjk_in_html(self) -> None:
        html_path = os.path.join(WORKSPACE_DIR, "public", "fin-desk-9k4x7m", "index.html")
        self.assertTrue(os.path.exists(html_path))
        with open(html_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        self.assertEqual(re.findall(r"[\u4e00-\u9fff]", html_content), [])
        self.assertIn("noindex, nofollow", html_content)

        # Confirm unlisted path is never linked in public robots/sitemap/homepages
        for pub_rel in ["public/robots.txt", "public/sitemap.xml", "public/index.html", "public/zh/index.html"]:
            p = os.path.join(WORKSPACE_DIR, pub_rel)
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    self.assertNotIn("fin-desk-9k4x7m", f.read(), f"{pub_rel} must not expose unlisted path")


if __name__ == "__main__":
    unittest.main()
