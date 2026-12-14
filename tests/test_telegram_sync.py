#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for scripts/telegram_sync.py"""

from __future__ import annotations

import os
import sys
import unittest

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from scripts.telegram_sync import (
    is_premium_item,
    normalize_media_url,
    transform_item_for_worker,
)


class TestTelegramSync(unittest.TestCase):
    def test_is_premium_item_identifies_paywall_sources(self) -> None:
        self.assertTrue(is_premium_item({"source": "Bloomberg", "is_paywalled": False}))
        self.assertTrue(is_premium_item({"source": "Wall Street Journal", "is_paywalled": False}))
        self.assertTrue(is_premium_item({"source": "Financial Times", "is_paywalled": False}))
        self.assertFalse(is_premium_item({"source": "FOX40", "is_paywalled": True}))
        self.assertFalse(is_premium_item({"source": "Hacker News", "is_paywalled": False}))

    def test_normalize_media_url(self) -> None:
        self.assertEqual(
            normalize_media_url("/images/foo.jpg"),
            "https://ainewsradar.xyz/images/foo.jpg",
        )
        self.assertEqual(
            normalize_media_url("https://ainewsradar.xyz/images/bar.jpg"),
            "https://ainewsradar.xyz/images/bar.jpg",
        )
        self.assertEqual(normalize_media_url(""), "")

    def test_transform_news_and_celebrity_items(self) -> None:
        news = transform_item_for_worker(
            {
                "id": "abc123",
                "category": "news",
                "source": "Bloomberg",
                "is_paywalled": True,
                "title_en": "OpenAI Plans Enterprise Shift",
                "title_zh": "OpenAI 规划企业级转型",
                "summary_en": "Summary EN",
                "summary_zh": "中文摘要",
                "fact_bullets_en": ["Fact 1", "Fact 2"],
                "fact_bullets_zh": ["事实 1", "事实 2"],
                "paragraphs": ["Para 1", "Para 2"],
                "article_content_zh": "第一段\n\n第二段",
                "cover_image": "/images/test.jpg",
                "inline_images": ["/images/test.jpg", "/images/extra.jpg"],
                "url": "https://bloomberg.com/news/1",
                "raw_published_at": "2026-12-14T02:00:00+00:00",
            }
        )
        self.assertIsNotNone(news)
        assert news is not None
        self.assertTrue(news["is_paywalled"])
        self.assertEqual(news["cover_image"], "https://ainewsradar.xyz/images/test.jpg")
        self.assertEqual(news["inline_images"], ["https://ainewsradar.xyz/images/extra.jpg"])
        self.assertEqual(news["body_en"], "Para 1\n\nPara 2")
        self.assertEqual(news["body_zh"], "第一段\n\n第二段")
        self.assertEqual(news["source_url"], "https://bloomberg.com/news/1")
        self.assertEqual(news["web_url"], "")

        celeb = transform_item_for_worker(
            {
                "id": "tw999",
                "category": "celebrity",
                "source": "X · @sama",
                "author": "Sam Altman",
                "title_en": "Big day ahead for reasoning models\nSecond paragraph",
                "title_zh": "推理模型的重大一天\n第二段",
                "full_text_en": "Big day ahead for reasoning models\n\nSecond paragraph",
                "full_text_zh": "推理模型的重大一天\n\n第二段",
                "url": "https://x.com/sama/status/1",
                "raw_published_at": "2026-12-14T03:00:00+00:00",
            }
        )
        self.assertIsNotNone(celeb)
        assert celeb is not None
        self.assertTrue(celeb["title_en"].startswith("Sam Altman:"))
        self.assertIn("Second paragraph", celeb["body_en"])
        import json
        from scripts.telegram_sync import _score_celebrity_item

        celeb_meta = json.loads(celeb["author"])
        self.assertEqual(celeb_meta["name"], "Sam Altman")
        self.assertEqual(
            _score_celebrity_item({"author_handle": "@Aiden_Tech_Ai", "title_zh": "赢得 1 年 CLAUDE PRO! 🎁"})[0],
            -1,
        )
        self.assertEqual(
            _score_celebrity_item({"author_handle": "@ylecun", "title_en": "New world model paper", "metrics": {"likes": "2.4k", "verified": True}})[1],
            2,
        )

    def test_daily_tools_radar_balances_multiple_sources(self) -> None:
        from scripts.daily_tools_radar import _dedup_and_balance_top_tools, classify_tool_sector

        self.assertEqual(classify_tool_sector("Cekura", "Benchmarking emotional intelligence in voice AI"), ("AI Audio", "AI 语音音频"))
        self.assertEqual(classify_tool_sector("ponytail", "AI agent coding harness"), ("AI Agent", "AI 智能体"))

        mock_candidates = [
            {"id": "1", "platform": "GitHub", "name": "RepoA", "desc_en": "AI agent", "url": "https://github.com/a/a", "sector_en": "AI Agent", "sector_zh": "AI 智能体", "metric_en": "+1000 ★/24h", "metric_zh": "+1000 ★/24h", "surge_score": 99},
            {"id": "2", "platform": "GitHub", "name": "RepoB", "desc_en": "AI agent 2", "url": "https://github.com/a/b", "sector_en": "AI Agent", "sector_zh": "AI 智能体", "metric_en": "+900 ★/24h", "metric_zh": "+900 ★/24h", "surge_score": 95},
            {"id": "3", "platform": "Hugging Face", "name": "SpaceC", "desc_en": "Video AI", "url": "https://huggingface.co/spaces/c/c", "sector_en": "AI Video", "sector_zh": "AI 视频生成", "metric_en": "♥ 500", "metric_zh": "♥ 500 飙升", "surge_score": 90},
            {"id": "4", "platform": "Product Hunt", "name": "AppD", "desc_en": "AI coding", "url": "https://producthunt.com/posts/d", "sector_en": "AI Coding", "sector_zh": "AI 编程开发", "metric_en": "Launch Top", "metric_zh": "今日新品榜", "surge_score": 88},
            {"id": "5", "platform": "Show HN", "name": "ToolE", "desc_en": "Voice AI", "url": "https://news.ycombinator.com/item?id=1", "sector_en": "AI Audio", "sector_zh": "AI 语音音频", "metric_en": "▲ 120 pts", "metric_zh": "▲ 120 赞", "surge_score": 85},
        ]
        ranked = _dedup_and_balance_top_tools(mock_candidates, limit=5, translate=False)
        self.assertEqual(len(ranked), 5)
        # First 4 items must cover all 4 distinct platforms
        platforms_top4 = {r["source"] for r in ranked[:4]}
        self.assertEqual(len(platforms_top4), 4)

    def test_practical_hub_records_and_en_purity(self) -> None:
        import json
        import re
        from scripts.practical_hub_engine import build_practical_hub_records

        recs = build_practical_hub_records(live_tools=[])
        self.assertGreaterEqual(len(recs["freebies"]), 6)
        self.assertGreaterEqual(len(recs["consumer_ai"]), 6)
        self.assertGreaterEqual(len(recs["playbooks"]), 6)
        for cat in ("freebies", "consumer_ai", "playbooks"):
            last_meta = json.loads(recs[cat][-1]["author"])
            self.assertEqual(last_meta["rank"], last_meta["total"])
            for item in recs[cat]:
                # Ensure zero Chinese characters in EN fields
                self.assertEqual(re.findall(r"[\u4e00-\u9fff]", item["title_en"]), [])
                self.assertEqual(re.findall(r"[\u4e00-\u9fff]", item["body_en"]), [])


if __name__ == "__main__":
    unittest.main()
