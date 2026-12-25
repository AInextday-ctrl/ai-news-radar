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
        self.assertEqual(celeb["title_en"], "Big day ahead for reasoning models")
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
            _score_celebrity_item({"author_handle": "@MonicaAnan59099", "title_en": "Somebody please help stop this torture", "author_role": "Cognitive warfare"})[0],
            -1,
        )
        self.assertGreaterEqual(
            _score_celebrity_item(
                {
                    "author_handle": "@ylecun",
                    "title_en": "New world model paper and benchmark architecture walkthrough for open weights",
                    "metrics": {"likes": "2.4k", "verified": True},
                }
            )[1],
            1.0,
        )
        # Visual video + AI demo from an open-source builder should score higher than text-only reply even from Tier-1
        vid_score = _score_celebrity_item(
            {
                "author_handle": "@builder_ai",
                "title_en": "Launched open-source Claude Code agent benchmark demo with live profiler",
                "video_url": "https://video.twimg.com/amplify_video/1/vid/demo.mp4",
                "image_url": "https://pbs.twimg.com/amplify_video_thumb/1/img/demo.jpg",
                "metrics": {"likes": "850", "views": "120k", "verified": True},
            }
        )[2]
        reply_score = _score_celebrity_item(
            {
                "author_handle": "@ylecun",
                "title_en": "@someone Totally agree with this framing on scaling laws.",
                "metrics": {"likes": "15", "verified": True},
            }
        )[2]
        self.assertGreater(vid_score, reply_score)

        # Verify media_urls album images + video + has_video are preserved & placeholder metrics stripped
        rich_celeb = transform_item_for_worker(
            {
                "id": "tw_rich_1",
                "category": "celebrity",
                "source": "𝕏 (Twitter) · @jonson_coder",
                "author": "Jonson",
                "author_handle": "@jonson_coder",
                "title_en": "10 GitHub agent harness repos visual breakdown",
                "full_text_en": "10 GitHub agent harness repos visual breakdown",
                "image_url": "https://pbs.twimg.com/media/img1.jpg",
                "media_urls": [
                    "https://pbs.twimg.com/media/img1.jpg",
                    "https://pbs.twimg.com/media/img2.png",
                    "https://pbs.twimg.com/media/img3.png",
                ],
                "video_url": "https://video.twimg.com/amplify_video/1/vid/demo.mp4",
                "has_video": True,
                "metrics": {"views": "186.5k", "likes": "45.8k", "verified": True},
                "url": "https://x.com/jonson_coder/status/123",
                "raw_published_at": "2026-12-17T09:00:00+00:00",
            }
        )
        assert rich_celeb is not None
        rich_meta = json.loads(rich_celeb["author"])
        self.assertTrue(rich_meta["has_video"])
        self.assertEqual(rich_meta["likes"], "")
        self.assertEqual(rich_celeb["cover_image"], "https://pbs.twimg.com/media/img1.jpg")
        self.assertEqual(
            rich_celeb["inline_images"],
            ["https://pbs.twimg.com/media/img2.png", "https://pbs.twimg.com/media/img3.png"],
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
        for cat in ("freebies", "consumer_ai"):
            last_meta = json.loads(recs[cat][-1]["author"])
            self.assertEqual(last_meta["rank"], last_meta["total"])
            for item in recs[cat]:
                # Ensure zero Chinese characters in EN fields
                self.assertEqual(re.findall(r"[\u4e00-\u9fff]", item["title_en"]), [])
                self.assertEqual(re.findall(r"[\u4e00-\u9fff]", item["body_en"]), [])

    def test_transform_and_collect_finance_items_stay_isolated(self) -> None:
        import json
        import tempfile
        from scripts.telegram_sync import (
            build_article_web_url,
            collect_finance_items_to_sync,
            transform_item_for_worker,
        )

        fin_raw = {
            "id": "fin999abc123",
            "category": "finance",
            "source": "Bloomberg",
            "title_en": "Fed Signals Slower Rate Cuts After Inflation Uptick",
            "title_zh": "美联储因通胀反弹暗示放缓降息步伐",
            "summary_en": "Treasury yields surged after the CPI print.",
            "summary_zh": "CPI 数据公布后美债收益率飙升。",
            "fact_bullets_en": ["Core CPI +3.3% YoY"],
            "fact_bullets_zh": ["核心 CPI 同比上涨 3.3%"],
            "paragraphs": ["Para one macro", "Para two yields"],
            "paragraphs_zh": ["第一段宏观", "第二段美债"],
            "cover_image": "https://assets.bwbx.io/img.jpg",
            "inline_images": ["https://assets.bwbx.io/img2.jpg"],
            "url": "https://bloomberg.com/news/fed-cpi",
            "raw_published_at": "2026-12-15T13:30:00+00:00",
            "trading_signals": {
                "sentiment": "bearish",
                "sentiment_score": -0.65,
                "impact_level": "high",
                "related_assets": ["BTC", "SPY", "DXY"],
            },
        }
        self.assertEqual(build_article_web_url(fin_raw), "")
        tx = transform_item_for_worker(fin_raw, default_category="finance")
        self.assertIsNotNone(tx)
        assert tx is not None
        self.assertEqual(tx["id"], "fn_fin999abc123")
        self.assertEqual(tx["category"], "finance")
        self.assertTrue(tx["is_paywalled"])
        self.assertEqual(tx["web_url"], "")
        self.assertEqual(tx["cover_image"], "https://assets.bwbx.io/img.jpg")
        self.assertEqual(tx["inline_images"], ["https://assets.bwbx.io/img2.jpg"])
        fin_og_only = transform_item_for_worker({**fin_raw, "cover_image": "/images/og-default.jpg", "inline_images": ["/images/og-default.jpg"]}, default_category="finance")
        assert fin_og_only is not None
        self.assertEqual(fin_og_only["cover_image"], "")
        self.assertEqual(fin_og_only["inline_images"], [])

        fin_bad_icon = transform_item_for_worker(
            {
                **fin_raw,
                "cover_image": "https://www.hindustantimes.com/static-content/1y/ht/e-paper@2x.png",
                "inline_images": ["https://cts.businesswire.com/ct/CT?id=bwnews&sty=123"],
            },
            default_category="finance",
        )
        assert fin_bad_icon is not None
        self.assertEqual(fin_bad_icon["cover_image"], "")
        self.assertEqual(fin_bad_icon["inline_images"], [])
        self.assertTrue(any("Core CPI" in b for b in tx["bullets_en"]))
        self.assertTrue(any("核心 CPI" in b for b in tx["bullets_zh"]))
        # Telegram articles stay purely journalistic (decoupled from trading signals)
        self.assertFalse(any("BEARISH" in b for b in tx["bullets_en"]))

        with tempfile.TemporaryDirectory() as td:
            fin_path = os.path.join(td, "fin.json")
            with open(fin_path, "w", encoding="utf-8") as f:
                json.dump({"items": [fin_raw]}, f)
            seeded = collect_finance_items_to_sync(fin_path, synced_ledger={"fn_fin999abc123": "2026-12-15"}, seed_mode=False)
            self.assertEqual(seeded, [])
            forced = collect_finance_items_to_sync(fin_path, synced_ledger={"fn_fin999abc123": "2026-12-15"}, seed_mode=True)
            self.assertEqual(len(forced), 1)
            self.assertEqual(forced[0]["id"], "fn_fin999abc123")

    def test_transform_rejects_roundups_and_scrubs_syndication_leaks(self) -> None:
        from scripts.telegram_sync import transform_item_for_worker

        roundup = {
            "id": "ft_roundup_1",
            "category": "finance",
            "source": "Financial Times",
            "title_en": "FirstFT: Trump vetoes bill to release more files",
            "summary_en": "Also in today's newsletter: Fed signals patience.",
            "paragraphs": ["Para 1", "Para 2", "Para 3"],
            "url": "https://www.ft.com/content/roundup-1",
        }
        self.assertIsNone(transform_item_for_worker(roundup, default_category="finance"))

        # Bloomberg /news/newsletters/YYYY-MM-DD/ Odd Lots newsletter must be dropped
        bb_newsletter = {
            "id": "bb_nl_1",
            "category": "news",
            "source": "Bloomberg",
            "title_en": "It's Hard to See Where Congress Is Going With AI Policy",
            "summary_en": "Policy outlook from the Odd Lots newsletter.",
            "paragraphs": ["Para 1", "Para 2", "Para 3"],
            "url": "https://www.bloomberg.com/news/newsletters/2026-12-22/it-s-hard-to-see-where-congress-is-going-with-ai-policy",
        }
        self.assertIsNone(transform_item_for_worker(bb_newsletter, default_category="news"))

        noisy_fin = {
            "id": "fin_noisy_1",
            "category": "finance",
            "source": "Bloomberg",
            "title_en": "ECB Officials Weigh Tightening",
            "title_zh": "欧洲央行官员权衡进一步紧缩政策",
            "summary_en": "Officials see inflation risks remaining elevated...",
            "summary_zh": "欧洲央行维持鹰派立场。免责声明：Seeking Alpha提供的内容仅供信息参考。",
            "paragraphs": [
                "BNPP SAN +0.80% Investing.com -- ECB officials see inflation risks.",
                "We respect your privacy. Unsubscribe anytime.",
                "Disclosure: This article was edited by Diego Almada Lopez. For more information on how we create and review content, see our Editorial Policy.",
            ],
            "paragraphs_zh": [
                "欧洲央行官员关注通胀风险。",
                "TradersUnion.com网站上的信息仅供参考，不构成投资动机或建议。",
            ],
            "url": "https://www.bloomberg.com/news/articles/2026-12-17/ecb-tightening",
        }
        cleaned = transform_item_for_worker(noisy_fin, default_category="finance")
        self.assertIsNotNone(cleaned)
        assert cleaned is not None
        self.assertNotIn("Investing.com --", cleaned["body_en"])
        self.assertNotIn("Unsubscribe anytime", cleaned["body_en"])
        self.assertNotIn("Disclosure:", cleaned["body_en"])
        self.assertNotIn("TradersUnion", cleaned["body_zh"])
        self.assertNotIn("Seeking Alpha", cleaned["summary_zh"])
        self.assertFalse(cleaned["summary_en"].endswith("..."))
        self.assertIn("ECB officials see inflation risks.", cleaned["body_en"])

    def test_celebrity_sync_and_scoring_blocks_saas_ads_and_low_ratio_promos(self) -> None:
        from scripts.telegram_sync import _score_celebrity_item, transform_item_for_worker

        rox_ad = {
            "id": "rox_promo_1",
            "category": "celebrity",
            "author": "@ishanmkh",
            "author_handle": "@ishanmkh",
            "title_en": "Today we're launching @rox_ai: Revenue Agent. Migrate off Salesforce. Get early access today: http://rox.com/contact",
            "full_text_en": "What happens if you give an AI agent a $1B quota? Today we're launching @rox_ai: Revenue Agent. Migrate off Salesforce. Get early access today: http://rox.com/contact",
            "url": "https://x.com/ishanmkh/status/2133640309267685546",
            "video_url": "https://video.twimg.com/demo.mp4",
            "metrics": {"views": "169.4k", "likes": "123", "retweets": "32", "verified": True},
            "raw_published_at": "2026-12-17T19:07:45+00:00",
        }
        self.assertIsNone(transform_item_for_worker(rox_ad, default_category="celebrity"))
        self.assertEqual(_score_celebrity_item(rox_ad)[0], -1)

        disclosed_ad = {
            "id": "ad_post_1",
            "category": "celebrity",
            "author_handle": "@some_dev",
            "title_en": "Ad: Testing a new AI coding workflow",
            "full_text_en": "Ad: I gave a model one prompt to generate a 3D game.",
            "url": "https://x.com/some_dev/status/123",
            "metrics": {"views": "20k", "likes": "150", "retweets": "10"},
        }
        self.assertIsNone(transform_item_for_worker(disclosed_ad, default_category="celebrity"))

        hashtag_thirst_trap = {
            "id": "thirst_1",
            "category": "celebrity",
            "author_handle": "@random_model",
            "title_en": "Such a beauty in some cute outfits, just stunning! #AI #LLM",
            "full_text_en": "Such a beauty in some cute outfits, just stunning! #AI #LLM",
            "url": "https://x.com/random_model/status/456",
            "image_url": "https://pbs.twimg.com/media/abc.jpg",
            "metrics": {"views": "12.5k", "likes": "358"},
        }
        self.assertIsNone(transform_item_for_worker(hashtag_thirst_trap, default_category="celebrity"))

        multiline_creatify_ad = {
            "id": "viral_1f8c2938f0f1e701",
            "category": "celebrity",
            "author_handle": "@Creatify_AI",
            "title_en": "Seedance 2.6 is live on Creatify.",
            "full_text_en": (
                "Seedance 2.6 is live on Creatify.\n\n"
                "Generate cinematic 4K videos with synchronized audio and camera controls "
                "directly from text or product images in seconds.\n\n"
                "Try it: https://creatify.ai/seedance"
            ),
            "url": "https://x.com/Creatify_AI/status/999",
            "metrics": {"views": "40k", "likes": "220", "retweets": "35"},
        }
        self.assertIsNone(transform_item_for_worker(multiline_creatify_ad, default_category="celebrity"))

        genuine_vip = {
            "id": "vip_1",
            "category": "celebrity",
            "author_handle": "@bfl_ai",
            "title_en": "FLUX 3.1 Image and Video via FLUX MCP",
            "full_text_en": "FLUX 3.1 Image and Video are now available via FLUX MCP. P.S. Request early access to FLUX Agent.",
            "url": "https://x.com/bfl_ai/status/789",
            "metrics": {"views": "95k", "likes": "920", "retweets": "140", "verified": True},
        }
        self.assertIsNotNone(transform_item_for_worker(genuine_vip, default_category="celebrity"))

    def test_schema_v11_finance_passthrough_and_p0_blocking(self) -> None:
        from scripts.telegram_sync import transform_item_for_worker

        blocked = transform_item_for_worker(
            {
                "id": "blk1",
                "category": "finance",
                "source": "Bloomberg",
                "title_en": "Seychelles Central Bank Holds Key Interest Rate at 1.75%",
                "summary_en": "",
                "paragraphs": ["State Bank of Pakistan left policy rate at 12%."] * 3,
                "summary_mismatch_blocked": True,
                "url": "https://www.bloomberg.com/news/articles/2026-12-23/seychelles",
            },
            default_category="finance",
        )
        self.assertIsNone(blocked)

        slug_bad = transform_item_for_worker(
            {
                "id": "blk2",
                "category": "finance",
                "source": "Reuters",
                "title_en": "Bank of Canada reached consensus to raise interest rate",
                "paragraphs": ["BoC raised rates."] * 3,
                "url_slug_conflict": True,
                "url": "https://www.reuters.com/cut-interest-rate-2026-12-23",
            },
            default_category="finance",
        )
        self.assertIsNone(slug_bad)

        price_stub = transform_item_for_worker(
            {
                "id": "blk3",
                "category": "finance",
                "source": "Fortune",
                "title_en": "Current price of Bitcoin for Dec. 23, 2026",
                "paragraphs": ["At 7 a.m. Eastern Time today, one Bitcoin is priced at $47,189."] * 3,
                "is_price_stub": True,
                "url": "https://fortune.com/article/price-of-bitcoin-12-23-2026",
            },
            default_category="finance",
        )
        self.assertIsNone(price_stub)

        valid_v11 = transform_item_for_worker(
            {
                "id": "okv11",
                "category": "finance",
                "source": "Financial Times",
                "title_en": "Bank of England to raise rates in February and then pause",
                "title_zh": "高盛资产管理：英国央行或于2月加息随后暂停",
                "summary_en": "Goldman Sachs Asset Management expects a hike in February.",
                "paragraphs": ["GSAM expects the BoE to hike.", "Inflation remains sticky.", "Pause follows."] ,
                "quality_score": 73.6,
                "quality_grade": "A",
                "event_cluster_id": "boe_feb_rate_call",
                "evidence_tier": "ANALYST_CALL",
                "issuer_entity": "Goldman Sachs Asset Management",
                "event_time_utc": "2026-12-23T00:00:00+00:00",
                "asset_sentiment": {"DXY": 0.2, "SPX": -0.1, "BTC": 0.0},
                "is_price_stub": False,
                "is_opinion_or_video": False,
                "url": "https://www.ft.com/content/test-v11",
                "raw_published_at": "2026-12-23T05:30:02+00:00",
            },
            default_category="finance",
        )
        self.assertIsNotNone(valid_v11)
        assert valid_v11 is not None
        self.assertEqual(valid_v11["event_cluster_id"], "boe_feb_rate_call")
        self.assertEqual(valid_v11["evidence_tier"], "ANALYST_CALL")
        self.assertEqual(valid_v11["issuer_entity"], "Goldman Sachs Asset Management")
        self.assertEqual(valid_v11["event_time_utc"], "2026-12-23T00:00:00+00:00")
        self.assertEqual(valid_v11["asset_sentiment"]["DXY"], 0.2)
        self.assertFalse(valid_v11["is_price_stub"])

    def test_24h_audit_promo_tool_video_and_language_filters(self) -> None:
        from crawlers.content_filters import is_low_value_or_promo_tweet
        from language_sentinel import fix_zh_brand_and_scale_errors
        from scripts.daily_tools_radar import is_banned_tool_repo
        from viral_video_engine import PROMO_AND_JUNK_PATTERNS
        import re

        # X promo & low-engagement spam filters
        self.assertTrue(is_low_value_or_promo_tweet("Save up to 60% on Viggle annual plans.", author_handle="@ViggleAI"))
        self.assertTrue(is_low_value_or_promo_tweet(
            "OpenArt x @Kling_ai Global Original Animation Challenge is now online. 16 prizes in total, up to US$28,000.",
            author_handle="@openart_ai",
        ))
        self.assertTrue(is_low_value_or_promo_tweet(
            "Claude Code workflow! Send it to Claude now, or delete it forever. qr = full skill",
            author_handle="@0xCodila",
        ))
        self.assertTrue(is_low_value_or_promo_tweet(
            "AI agent virtual wedding report released today.",
            author_handle="@anadoluagency",
            metrics={"views": "1.6k", "likes": 3},
        ))

        # Tool radar spam filters
        self.assertTrue(is_banned_tool_repo("gary23w/f-ck_data_brokers", "Python privacy opt-out script"))
        self.assertTrue(is_banned_tool_repo("xuliang2024/lowb", "AI API relay lowb.cc ChatGPT Plus/Pro Claude Gemini Grok"))
        self.assertTrue(is_banned_tool_repo("NVlabs/nanolize", "Start nano. Stay nano. https://discord.com/invite/dfVuTAB4GD"))

        # Video spam filter
        spam_title = "HUGE update on CLAUD AI 5-minute LONG video FREE | CLAUD AI TUTORIAL"
        self.assertTrue(any(re.search(p, spam_title, re.I) for p in PROMO_AND_JUNK_PATTERNS))

        # ZH brand & billion scale sentinel
        fixed_b, _ = fix_zh_brand_and_scale_errors(
            "数学家呼吁抵制人类研究人员，申请人类资助与克劳德资助，双子座表现出色",
            "Anthropic researcher Claude grant Gemini benchmark",
        )
        self.assertIn("Anthropic 研究人员", fixed_b)
        self.assertIn("Anthropic 资助", fixed_b)
        self.assertIn("Claude 资助", fixed_b)
        self.assertIn("Gemini", fixed_b)
        fixed_s, _ = fix_zh_brand_and_scale_errors(
            "软银500亿美元AI数据中心建设承压",
            "Masayoshi Son's $500 Billion Data Center Bet Tested",
        )
        self.assertIn("5000亿美元", fixed_s)
        fixed_ok, _ = fix_zh_brand_and_scale_errors(
            "软银5000亿美元AI数据中心建设承压",
            "Masayoshi Son's $500 Billion Data Center Bet Tested",
        )
        self.assertIn("5000亿美元", fixed_ok)


if __name__ == "__main__":
    unittest.main()
