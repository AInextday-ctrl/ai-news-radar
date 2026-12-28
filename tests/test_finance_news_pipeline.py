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

from scripts.finance_local_feed import (
    get_market_sentiment_snapshot,
    load_finance_signals,
    sync_finance_signals,
)
from scripts.finance_news_pipeline import (
    _suppress_crawler_image_downloads,
    build_known_dedup_index,
    build_okx_signal_record,
    build_web_item,
    classify_finance_sector,
    discover_finance_candidates,
    enrich_with_gemini_or_fallback,
    extract_rule_based_signals,
    get_finance_api_key,
    is_duplicate_story,
    is_financial_economic_article,
    merge_deduplicated_signals,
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

    def test_finance_api_key_strict_isolation(self) -> None:
        fake_env = {"GEMINI_API_KEY": "AIzaShouldNotBeUsedForFinance", "GEMINI_API_KEY_NEWS": "AIzaAlsoIgnored"}
        with patch.dict(os.environ, fake_env, clear=True):
            self.assertIsNone(get_finance_api_key())
            item = {
                "id": "iso1",
                "source": "Bloomberg",
                "title_en": "Fed holds rates steady",
                "paragraphs": ["Federal Reserve officials held interest rates steady on Wednesday.", "Yields fell slightly.", "Market awaited guidance."],
                "full_text": "Federal Reserve officials held interest rates steady on Wednesday. Yields fell slightly. Market awaited guidance.",
            }
            with patch("scripts.finance_news_pipeline._call_finance_gemini") as mock_gem:
                enriched = enrich_with_gemini_or_fallback(item, skip_gemini=False)
                self.assertFalse(mock_gem.called)
                self.assertFalse(enriched["ai_enriched"])

        with patch.dict(os.environ, {"FINANCE_API_KEY": "AIzaDedicatedFinanceKey"}, clear=True):
            self.assertEqual(get_finance_api_key(), "AIzaDedicatedFinanceKey")

    def test_cross_layer_deduplication_and_merge(self) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        cloud_records = [
            {
                "id": "c1",
                "published_at": now_iso,
                "url": "https://www.bloomberg.com/news/articles/2026-12-15/fed-rate-cut-outlook",
                "title_en": "Federal Reserve Signals Measured Rate Cuts Amid Cooling Inflation",
                "title_zh": "美联储在通胀降温之际释放审慎降息信号",
                "summary_en": "Full cloud summary.",
                "market_impact_zh": "利好风险资产。",
            }
        ]
        idx = build_known_dedup_index(cloud_records)
        # Exact URL match
        self.assertTrue(is_duplicate_story("https://www.bloomberg.com/news/articles/2026-12-15/fed-rate-cut-outlook", "Other title", idx["ids"], idx["urls"], idx["title_fps"], idx["title_tokens"]))
        # Near-duplicate headline across different wire / URL
        self.assertTrue(is_duplicate_story("https://www.reuters.com/markets/fed-signals-rate-cuts-inflation", "Federal Reserve Signals Measured Rate Cuts Amid Cooling Inflation Report", idx["ids"], idx["urls"], idx["title_fps"], idx["title_tokens"]))
        # Distinct story
        self.assertFalse(is_duplicate_story("https://www.coindesk.com/markets/btc-etf", "Bitcoin Spot ETF Sees Record $900M Daily Inflow", idx["ids"], idx["urls"], idx["title_fps"], idx["title_tokens"]))

        local_records = [
            {
                "id": "l_dup",
                "published_at": now_iso,
                "url": "https://www.bloomberg.com/news/articles/2026-12-15/fed-rate-cut-outlook",
                "title_en": "Federal Reserve Signals Measured Rate Cuts Amid Cooling Inflation",
                "summary_en": "Short rule summary",
            },
            {
                "id": "l_new",
                "published_at": now_iso,
                "url": "https://www.coindesk.com/markets/btc-etf",
                "title_en": "Bitcoin Spot ETF Sees Record $900M Daily Inflow",
                "summary_en": "BTC ETF inflow surge.",
            },
        ]
        merged = merge_deduplicated_signals(cloud_records, local_records, max_items=50)
        self.assertEqual(len(merged), 2)
        ids = {m["id"] for m in merged}
        self.assertIn("c1", ids)
        self.assertIn("l_new", ids)

    def test_pre_decode_title_dedup_skips_google_news_resolution(self) -> None:
        from datetime import timedelta
        from email.utils import format_datetime
        now_utc = datetime.now(timezone.utc)
        pub_1 = format_datetime(now_utc - timedelta(minutes=20), usegmt=True)
        pub_2 = format_datetime(now_utc - timedelta(minutes=10), usegmt=True)
        rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>Reuters</title>
        <item>
          <title>Bitcoin surges past $105,000 on spot ETF inflows</title>
          <link>https://news.google.com/rss/articles/CBMiDummyEncodedUrl</link>
          <pubDate>{pub_1}</pubDate>
        </item>
        <item>
          <title>Federal Reserve Cuts Benchmark Rate by 25 Basis Points</title>
          <link>https://news.google.com/rss/articles/CBMiNewStoryEncodedUrl</link>
          <pubDate>{pub_2}</pubDate>
        </item>
        </channel></rss>""".encode("utf-8")
        known = build_known_dedup_index([{"id": "k1", "url": "https://www.reuters.com/btc", "title_en": "Bitcoin surges past $105,000 on spot ETF inflows"}])
        with patch("scripts.finance_news_pipeline._fetch_rss_bytes", return_value=(rss_xml, False, None)), \
             patch("scripts.finance_news_pipeline.resolve_google_news_url", return_value="https://www.reuters.com/markets/fed-cuts-25bps") as mock_resolve:
            cands = discover_finance_candidates(
                max_per_source=2,
                allowed_sources={"Reuters"},
                known_index=known,
                max_workers=1,
            )
            self.assertEqual(len(cands), 1)
            self.assertEqual(mock_resolve.call_count, 1)
            self.assertEqual(cands[0]["url"], "https://www.reuters.com/markets/fed-cuts-25bps")

    def test_zero_image_suppression_restores_crawlers(self) -> None:
        import crawlers.bloomberg_crawler as bb
        import crawlers.wsj_crawler as wsj
        orig_bb = bb.localize_bloomberg_image
        orig_wsj = wsj._localize_wsj_image
        with _suppress_crawler_image_downloads():
            self.assertIsNone(bb.localize_bloomberg_image("https://example.com/a.jpg", "slug"))
            self.assertIsNone(wsj._localize_wsj_image("https://example.com/b.jpg", "slug"))
        self.assertIs(bb.localize_bloomberg_image, orig_bb)
        self.assertIs(wsj._localize_wsj_image, orig_wsj)

    def test_hybrid_sync_failover_to_local_lite(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            sig_p = os.path.join(tmpdir, "local_okx_signals.json")
            st_p = os.path.join(tmpdir, "local_okx_state.json")
            fake_lite = {"updated_at": datetime.now(timezone.utc).isoformat(), "signals": [{"id": "f1"}]}
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", st_p), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(0, None, "", "timeout")), \
                 patch("scripts.finance_local_feed.run_local_lite_finance_crawl", return_value=fake_lite) as mock_lite:
                res = sync_finance_signals(max_cloud_age_hours=2.5)
                self.assertEqual(res["mode"], "local_lite_failover")
                self.assertEqual(res["failover_reason"], "timeout")
                self.assertTrue(mock_lite.called)

    def test_okx_signal_quality_projection_and_strict_noise_gates(self) -> None:
        from scripts.finance_news_pipeline import build_okx_signal_record
        from scripts.finance_local_feed import load_finance_signals
        from scripts.news_quality_scorer import is_strictly_economic_finance_article

        # Hard off-topic lifestyle / gossip / celebrity PR / Motley Fool must be rejected even with dollar figures
        for bad_title in (
            "Sports trends to watch in 2027",
            "‘You’re fired as a service’: $17.3 billion HR company apologizes for party",
            "Idris Elba’s Akuna launches creator economy digital platform",
            "Should you buy stock in Nvidia right now? Motley Fool Stock Advisor",
            "Watch Can Trump Sustain His Embrace of Xi?",
            "Republicans rebuke Trump’s Russia overtures at G20",
        ):
            ok, _reason = is_strictly_economic_finance_article(bad_title, "Market summary.")
            self.assertFalse(ok, f"Expected OKX noise gate to reject: {bad_title}")

        # Real macro/rates/crypto news must pass
        ok_good, _ = is_strictly_economic_finance_article(
            "Federal Reserve Signals Caution as Core Inflation Stays Above 2% Target",
            "FOMC officials cited sticky services inflation and elevated Treasury yields.",
        )
        self.assertTrue(ok_good)

        # Stage-2 post-crawl must NOT let a metaphorical word ("export") in rss_summary
        # smuggle a zero-economics FT lifestyle/snow-tubing body through.
        ok_ft_fluff, reason_ft_fluff = is_strictly_economic_finance_article(
            title="Winter Wonderland is lost in translation",
            summary="The Christmas funfair faces growing pains as operators try to export the concept",
            url="https://www.ft.com/content/f014305f-e293-4045-ba1f-5061503c42b1",
            paragraphs=[
                "PRINCETON, Iowa — A new snow tubing hill in Princeton is giving families a place to enjoy winter.",
                "At Lost Oasis, the snow is made on-site, and getting enough ready has taken late nights.",
                "The couple has been working toward opening the attraction for years.",
            ],
        )
        self.assertFalse(ok_ft_fluff, f"Expected FT snow-tubing fluff to fail Stage 2, got {reason_ft_fluff}")

        # Quality fields projected into lightweight signal record
        rec_hi = build_okx_signal_record({
            "id": "sig_hi",
            "raw_published_at": datetime.now(timezone.utc).isoformat(),
            "source": "Bloomberg",
            "sector": "rates_fx",
            "title_en": "Fed Signals Higher-for-Longer Interest Rates as CPI Rises 3.1%",
            "summary_en": "Fed officials flagged persistent CPI inflation risk after the 3.1% reading, pressuring bond yields.",
            "quality_score": 84.5,
            "quality_grade": "S",
            "is_major_breaking": True,
            "quality_breakdown": {"metrics": {"is_watch_stub": False}},
            "trading_signals": {
                "sentiment": "bearish",
                "sentiment_score": -0.45,
                "impact_level": "high",
                "crypto_relevance": 0.7,
                "related_assets": ["BTC", "DXY", "US10Y"],
                "macro_events": ["FOMC", "CPI"],
            },
        })
        self.assertEqual(rec_hi["quality_score"], 84.5)
        self.assertEqual(rec_hi["quality_grade"], "S")
        self.assertTrue(rec_hi["is_major_breaking"])
        self.assertFalse(rec_hi["is_watch_stub"])

        rec_watch = build_okx_signal_record({
            "id": "sig_watch",
            "raw_published_at": datetime.now(timezone.utc).isoformat(),
            "source": "Bloomberg",
            "sector": "macro",
            "title_en": "Watch Goldman Analysts Expect Lower Inflation in 2027",
            "summary_en": "Economists discuss CPI trends and Federal Reserve policy.",
            "quality_score": 54.0,
            "quality_grade": "B",
            "quality_breakdown": {"metrics": {"is_watch_stub": True}},
            "trading_signals": {
                "sentiment": "bullish",
                "sentiment_score": 0.2,
                "impact_level": "medium",
                "crypto_relevance": 0.3,
                "related_assets": ["BTC", "SPX"],
            },
        })
        rec_noise = {
            "id": "sig_noise",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "source": "Financial Times",
            "title_en": "Sports trends to watch in 2027",
            "summary_en": "Women's sports infrastructure.",
            "quality_score": 90.0,
            "impact_level": "high",
            "crypto_relevance": 0.9,
            "related_assets": ["BTC"],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            fp = os.path.join(tmpdir, "signals.json")
            with open(fp, "w", encoding="utf-8") as f:
                json.dump({"updated_at": datetime.now(timezone.utc).isoformat(), "signals": [rec_hi, rec_watch, rec_noise]}, f)
            filtered = load_finance_signals(
                min_quality_score=60.0,
                exclude_watch_stubs=True,
                since_hours=24.0,
                signals_path=fp,
            )
            self.assertEqual([x["id"] for x in filtered], ["sig_hi"])

    def test_mandatory_gemini_provenance_and_fast_wire_rules(self) -> None:
        from scripts.finance_news_pipeline import (
            _record_richness_score,
            _rewrite_feed_url_for_fast_mode,
            build_okx_signal_record,
            enrich_with_gemini_or_fallback,
        )
        from scripts.finance_local_feed import load_finance_signals, sync_finance_signals

        # 1. Google News lookback window tightens to 12h in fast mode
        gn_url = "https://news.google.com/rss/search?q=site%3Areuters.com+when%3A3d&hl=en-US"
        self.assertIn("when%3A12h", _rewrite_feed_url_for_fast_mode(gn_url))
        plain_gn = "https://news.google.com/rss/search?q=site:reuters.com when:4d"
        self.assertIn("when:12h", _rewrite_feed_url_for_fast_mode(plain_gn))
        direct_url = "https://feeds.bloomberg.com/markets/news.rss"
        self.assertEqual(_rewrite_feed_url_for_fast_mode(direct_url), direct_url)

        # 2. signals_only=True MUST still call Gemini even when rule impact is low & crypto_relevance == 0
        low_rule_item = {
            "id": "low_rule_1",
            "source": "Bloomberg",
            "title_en": "Regional treasury auction sees steady demand",
            "paragraphs": [
                "Treasury officials sold $12 billion in notes on Tuesday with steady demand.",
                "Dealers said pricing came in near expectations ahead of next week's policy meeting.",
                "Analysts are watching yields closely for signs of broader liquidity shifts.",
            ],
        }
        fake_resp = json.dumps({
            "title_zh": "地区国债拍卖需求平稳",
            "summary_zh": "财政部周二顺利标售120亿美元国债。",
            "summary_en": "Treasury sold $12B in notes with steady demand.",
            "market_impact_zh": "短端流动性平稳，关注后续美债收益率走势。",
            "market_impact_en": "Steady liquidity; watch upcoming Treasury yield moves.",
            "sector": "rates_fx",
            "sentiment": "neutral",
            "sentiment_score": 0.05,
            "impact_level": "medium",
            "crypto_relevance": 0.25,
            "related_assets": ["US10Y", "DXY"],
            "macro_events": ["LIQUIDITY"],
        })
        with patch("scripts.finance_news_pipeline.get_finance_api_key", return_value="fake-fin-key"), \
             patch("scripts.finance_news_pipeline._call_finance_gemini", return_value=fake_resp) as mock_gem:
            enriched = enrich_with_gemini_or_fallback(low_rule_item, skip_gemini=False, signals_only=True)
            self.assertEqual(mock_gem.call_count, 1, "signals_only must NOT skip Gemini on low-rule items")
            self.assertTrue(enriched["ai_enriched"])
            rec = build_okx_signal_record(enriched)
            self.assertTrue(rec["ai_enriched"])
            self.assertEqual(rec["signal_source"], "gemini")

        # 3. Gemini failure gracefully falls back to rule_fallback and ranks BELOW gemini in richness merge
        with patch("scripts.finance_news_pipeline.get_finance_api_key", return_value="fake-fin-key"), \
             patch("scripts.finance_news_pipeline._call_finance_gemini", return_value=None):
            fallback_item = enrich_with_gemini_or_fallback(low_rule_item, skip_gemini=False, signals_only=True)
            self.assertFalse(fallback_item["ai_enriched"])
            rec_fb = build_okx_signal_record(fallback_item)
            self.assertEqual(rec_fb["signal_source"], "rule_fallback")
        self.assertGreater(_record_richness_score(rec), _record_richness_score(rec_fb))

        # 4. require_gemini=True strictly filters out rule_fallback signals
        with tempfile.TemporaryDirectory() as tmpdir:
            fp = os.path.join(tmpdir, "signals.json")
            now_iso = datetime.now(timezone.utc).isoformat()
            rec["published_at"] = now_iso
            rec_fb["published_at"] = now_iso
            rec_fb["id"] = "fb_1"
            with open(fp, "w", encoding="utf-8") as f:
                json.dump({"updated_at": now_iso, "signals": [rec, rec_fb]}, f)
            only_ai = load_finance_signals(require_gemini=True, since_hours=24.0, signals_path=fp)
            self.assertEqual([x["id"] for x in only_ai], ["low_rule_1"])

        # 5. fast_local=True skips un-enriched local crawl when local FINANCE_API_KEY is absent & cloud is fresh
        from scripts.finance_news_pipeline import ASSET_SENTIMENT_CONVENTION, SCHEMA_VERSION
        with tempfile.TemporaryDirectory() as tmpdir:
            sig_p = os.path.join(tmpdir, "local_okx_signals.json")
            shared_p = os.path.join(tmpdir, "finance_signals_feed.json")
            st_p = os.path.join(tmpdir, "local_okx_state.json")
            now_iso = datetime.now(timezone.utc).isoformat()
            fresh_doc = {
                "schema_version": SCHEMA_VERSION,
                "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
                "updated_at": now_iso,
                "signals": [rec],
            }
            with open(sig_p, "w", encoding="utf-8") as f:
                json.dump(fresh_doc, f)
            with open(shared_p, "w", encoding="utf-8") as f:
                json.dump(fresh_doc, f)
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
                 patch("scripts.finance_local_feed.FINANCE_SIGNALS_PATH", shared_p), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", st_p), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(304, None, "e1", "")), \
                 patch("scripts.finance_local_feed.get_finance_api_key", return_value=None), \
                 patch("scripts.finance_local_feed.run_local_lite_finance_crawl") as mock_lite:
                r_skip = sync_finance_signals(fast_local=True, max_cloud_age_hours=1.0)
                self.assertEqual(r_skip.get("local_fast_skipped"), "missing_local_finance_api_key")
                self.assertFalse(mock_lite.called)

            # When local FINANCE_API_KEY IS set, fast_local polls direct RSS + throttled secondary
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
                 patch("scripts.finance_local_feed.FINANCE_SIGNALS_PATH", shared_p), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", st_p), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(304, None, "e1", "")), \
                 patch("scripts.finance_local_feed.get_finance_api_key", return_value="fake-fin-key"), \
                 patch("scripts.finance_local_feed.run_local_lite_finance_crawl", return_value={"updated_at": now_iso, "signals": [rec]}) as mock_lite2:
                r_fast = sync_finance_signals(fast_local=True, max_cloud_age_hours=1.0, google_news_interval_minutes=10.0)
                self.assertEqual(r_fast["mode"], "hybrid_fast")
                self.assertTrue(r_fast["polled_secondary"])
                self.assertTrue(mock_lite2.called)
                # Immediate second run throttles secondary Google News wires
                r_fast2 = sync_finance_signals(fast_local=True, max_cloud_age_hours=1.0, google_news_interval_minutes=10.0)
                self.assertFalse(r_fast2["polled_secondary"])
                self.assertNotIn("Reuters", r_fast2["sources_polled"])
                self.assertIn("Bloomberg", r_fast2["sources_polled"])

    def test_title_body_alignment_and_zero_overlap_summary_block(self) -> None:
        from scripts.finance_news_pipeline import (
            verify_title_body_alignment,
            verify_title_summary_alignment,
        )

        # Quantum headline vs Jensen Huang Nvidia body must be blocked!
        ok_q, reason_q = verify_title_body_alignment(
            "Bitcoin Rallies After Anthropic Research on Quantum Threat",
            ["Wall Street welcomed Jensen Huang back to Nvidia with lots of green confetti today, sending shares up 35%."],
            pub_iso="2026-12-22T21:05:37+00:00",
        )
        self.assertFalse(ok_q, f"Expected mismatch block, got {reason_q}")

        # Goldman Dec 22 rebound headline vs Sep 29 warning body must be blocked by stale-date guard!
        ok_g, reason_g = verify_title_body_alignment(
            "Goldman Traders See Pension Funds, CTAs Supporting S&P Rebound",
            ["Goldman Sachs equities head Rich Privorotsky issued a warning on September 29 that real interest rates are climbing."],
            pub_iso="2026-12-22T17:23:53+00:00",
        )
        self.assertFalse(ok_g)
        self.assertIn("stale_body_date", reason_g)

        # SpaceX Dec 22 landing vs June 12 IPO must be blocked!
        ok_sp, _ = verify_title_body_alignment(
            "SpaceX achieves its holy grail and Wall Street should pay attention",
            ["SpaceX is set to debut on the Nasdaq on Friday, June 12, aiming to raise $75 billion."],
            pub_iso="2026-12-22T18:00:00+00:00",
        )
        self.assertFalse(ok_sp)

        # Even a 2-day-old wire dateline must be blocked under strict ±1 calendar day (≈24h) guard!
        ok_2d, reason_2d = verify_title_body_alignment(
            "Bitcoin falls on Treasury yields ahead of Federal Reserve decision",
            ["NEW YORK, Dec 20 (Reuters) - Bitcoin fell on Treasury yields ahead of the Federal Reserve decision."],
            pub_iso="2026-12-22T18:00:00+00:00",
        )
        self.assertFalse(ok_2d)
        self.assertIn("stale_body_date", reason_2d)

        # Overnight timezone/reprint shift (1 calendar day) must still be allowed!
        ok_1d, reason_1d = verify_title_body_alignment(
            "Bitcoin falls on Treasury yields ahead of Federal Reserve decision",
            ["TOKYO, Dec 23 (Reuters) - Bitcoin fell on Treasury yields ahead of the Federal Reserve decision."],
            pub_iso="2026-12-22T23:30:00+00:00",
        )
        self.assertTrue(ok_1d, f"Overnight 1-day shift should pass, got {reason_1d}")

        # SpaceX MarketWatch: June 12 in paragraph 2 (not paragraph 1) AND in summary_en must both be caught!
        ok_mw, reason_mw = verify_title_body_alignment(
            "SpaceX achieves its holy grail and Wall Street should pay attention",
            [
                "SpaceX's $1.77 trillion IPO is set to become the largest in history this week.",
                "The IPO aims to raise $75 billion and starts trading on Friday, June 12, on Nasdaq under SPCX.",
                "Analysts say AI enthusiasm is driving investor appetite.",
            ],
            pub_iso="2026-12-22T21:00:00+00:00",
        )
        self.assertFalse(ok_mw)
        self.assertIn("stale_body_date", reason_mw)
        ok_mws, reason_mws = verify_title_summary_alignment(
            "SpaceX achieves its holy grail and Wall Street should pay attention",
            "SpaceX is set to debut on the NASDAQ under SPCX on Friday, June 12, aiming to raise $75 billion.",
            pub_iso="2026-12-22T21:00:00+00:00",
        )
        self.assertFalse(ok_mws)
        self.assertIn("summary_stale_body_date", reason_mws)

        # Raw stale Reuters wire datelines (>1 day) must be blocked; days 29-31 must NOT falsely fail
        ok_r_jan, reason_r_jan = verify_title_body_alignment(
            "Gold climbs as weaker dollar boosts safe-haven demand",
            ["LONDON, Jan 13 (Reuters) - Gold climbed as a weaker dollar boosted safe-haven demand."],
            pub_iso="2026-12-22T18:00:00+00:00",
        )
        self.assertFalse(ok_r_jan)
        self.assertIn("stale_body_date", reason_r_jan)

        ok_r_oct, reason_r_oct = verify_title_body_alignment(
            "Dollar holds steady ahead of inflation data and central bank talks",
            ["NEW YORK, Oct 12 (Reuters) - The dollar held steady ahead of inflation data."],
            pub_iso="2026-12-22T18:00:00+00:00",
        )
        self.assertFalse(ok_r_oct)
        self.assertIn("stale_body_date", reason_r_oct)

        ok_dec30, reason_dec30 = verify_title_body_alignment(
            "Treasury yields edge higher ahead of year-end auction",
            ["NEW YORK, Dec 30 (Reuters) - Treasury yields edged higher ahead of the year-end auction."],
            pub_iso="2026-12-30T14:00:00+00:00",
        )
        self.assertTrue(ok_dec30, f"Exact Dec 30 dateline must pass, got {reason_dec30}")

        # Legitimate background dates (<=28d) & future-effective dates must PASS (zero false positives)
        legit_cases = [
            (
                "US tariff adjustment takes effect on shipping imports",
                ["The tariff adjustment takes effect at 12:01 a.m. Eastern Time on January 11, 2027, officials said."],
                "2026-12-22T15:00:00+00:00",
            ),
            (
                "China export rules tighten on critical mineral shipments",
                ["China export rules on critical mineral shipments are due to be tightened on January 1."],
                "2026-12-21T12:00:00+00:00",
            ),
            (
                "Bank merger talks advance after regulatory filing",
                ["Bloomberg News reported on Dec. 15 that the bank merger talks were advancing."],
                "2026-12-21T16:00:00+00:00",
            ),
            (
                "AI chip startup expands funding after product launch",
                ["The AI chip startup expanded funding after its platform launched Dec. 16."],
                "2026-12-21T18:00:00+00:00",
            ),
            (
                "Customs authorities blocked shipments of industrial parts",
                ["Customs authorities blocked shipments of industrial parts on December 10 pending review."],
                "2026-12-22T10:00:00+00:00",
            ),
        ]
        for l_title, l_paras, l_pub in legit_cases:
            ok_l, reason_l = verify_title_body_alignment(l_title, l_paras, pub_iso=l_pub)
            self.assertTrue(ok_l, f"Expected legitimate date to pass for '{l_title}', got {reason_l}")

        # Fortune S&P futures vs Disney Marvel loophole must be blocked!
        ok_d, _ = verify_title_summary_alignment(
            "In stocks, average is the new fantastic: S&P 500 futures rise thanks to buyers of the dip",
            "Disney has utilized a loophole in British company law to withhold the production costs of its upcoming Marvel film.",
        )
        self.assertFalse(ok_d)

        # Zero-overlap Gemini output must blank summary and fail closed to neutral/0.0
        item_ok_body = {
            "id": "sum_guard_1",
            "source": "Bloomberg",
            "raw_published_at": "2026-12-22T21:00:00+00:00",
            "title_en": "Anthropic Publishes Post-Quantum Cryptography Research Notes on Bitcoin",
            "paragraphs": [
                "Anthropic published post-quantum cryptography research notes covering Bitcoin and Zcash on Tuesday.",
                "Bitcoin edged higher after researchers evaluated signature security tradeoffs.",
                "Developers debated optional upgrade timelines for elliptic curve wallets.",
            ],
            "full_text": "Anthropic published post-quantum cryptography research notes covering Bitcoin and Zcash on Tuesday.",
        }
        bad_gem = json.dumps({
            "title_zh": "黄仁勋回任英伟达大涨",
            "summary_en": "Wall Street cheered Jensen Huang returning to Nvidia as shares surged 35%.",
            "summary_zh": "华尔街欢迎黄仁勋回任英伟达，股价飙升35%。",
            "sentiment": "bullish",
            "sentiment_score": 0.9,
            "impact_level": "high",
            "crypto_relevance": 0.8,
            "related_assets": ["NVDA"],
            "macro_events": [],
        })
        with patch("scripts.finance_news_pipeline.get_finance_api_key", return_value="fake-key"), \
             patch("scripts.finance_news_pipeline._call_finance_gemini", return_value=bad_gem):
            res = enrich_with_gemini_or_fallback(item_ok_body, skip_gemini=False, signals_only=True)
            self.assertTrue(res["summary_mismatch_blocked"])
            self.assertFalse(res["ai_enriched"])
            self.assertEqual(res["summary_en"], "")
            self.assertEqual(res["summary_zh"], "")
            self.assertEqual(res["trading_signals"]["sentiment"], "neutral")
            self.assertEqual(res["trading_signals"]["sentiment_score"], 0.0)

    def test_event_clustering_stage_update_and_actionability(self) -> None:
        from scripts.finance_news_pipeline import assign_event_clusters, build_okx_signal_record

        items = [
            {
                "id": "cl_1",
                "source": "Wall Street Journal",
                "raw_published_at": "2026-12-22T10:00:00+00:00",
                "title_en": "US Senate Passes AI Chip Export Controls Bill",
                "quality_score": 88.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "high", "crypto_relevance": 0.3, "related_assets": ["NDX"]},
            },
            {
                "id": "cl_2",
                "source": "Reuters",
                "raw_published_at": "2026-12-22T14:00:00+00:00",
                "title_en": "US Senate Passes Tighter AI Chip Export Controls Bill",
                "quality_score": 82.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "high", "crypto_relevance": 0.3, "related_assets": ["NDX"]},
            },
            {
                "id": "cl_3",
                "source": "The New York Times",
                "raw_published_at": "2026-12-22T18:00:00+00:00",
                "title_en": "US House Passes 331-0 AI Chip Export Controls Bill",
                "quality_score": 85.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.5, "impact_level": "high", "crypto_relevance": 0.3, "related_assets": ["NDX"]},
            },
            {
                "id": "non_act_1",
                "source": "The New York Times",
                "raw_published_at": "2026-12-22T19:00:00+00:00",
                "title_en": "From Falling Wages to Mega-IPOs, 9 Charts That Explain 2026",
                "quality_score": 70.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "markets",
                "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "crypto_relevance": 0.0, "related_assets": ["SPX"]},
            },
        ]
        assign_event_clusters(items)
        self.assertEqual(items[0]["event_cluster_id"], items[1]["event_cluster_id"])
        self.assertEqual(items[0]["event_cluster_id"], items[2]["event_cluster_id"])
        self.assertEqual(items[0]["source_count"], 3)
        self.assertEqual(items[0]["tier1_sources"], ["WSJ", "Reuters", "NYT"])
        self.assertTrue(items[0]["is_cluster_lead"])
        self.assertFalse(items[1]["is_cluster_lead"])
        self.assertFalse(items[1]["is_stage_update"])  # pure paraphrase
        self.assertTrue(items[2]["is_stage_update"])  # new milestone "House passes" + "331"
        self.assertFalse(items[3]["is_market_actionable"])

        sig_lead = build_okx_signal_record(items[0])
        self.assertEqual(sig_lead["source_count"], 3)
        self.assertEqual(sig_lead["tier1_sources"], ["WSJ", "Reuters", "NYT"])
        self.assertTrue(sig_lead["is_market_actionable"])
        self.assertIsNone(re.search(r"_20\d{6}$", sig_lead["event_cluster_id"]), "event_cluster_id must omit date suffix")

        # Cross-day topic clustering (2026-12-20 vs 2026-12-22) with synonym normalization & 2027+ outlook gating
        from crawlers.content_filters import is_paywall_or_login_noise, is_reversed_antiscrape_text, scrub_poisoned_news_item
        from scripts.finance_news_pipeline import detect_market_actionable

        cross_day = [
            {
                "id": "cd_1",
                "source": "Financial Times",
                "raw_published_at": "2026-12-20T09:00:00+00:00",
                "title_en": "Chip stocks fall on US export curbs",
                "quality_score": 80.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "markets",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "high", "crypto_relevance": 0.2, "related_assets": ["NDX"]},
            },
            {
                "id": "cd_2",
                "source": "Wall Street Journal",
                "raw_published_at": "2026-12-22T15:00:00+00:00",
                "title_en": "Nasdaq Futures Fall as Congress Moves to Restrict Chip Exports",
                "quality_score": 88.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "markets",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "high", "crypto_relevance": 0.2, "related_assets": ["NDX"]},
            },
            {
                "id": "cd_3",
                "source": "Business Insider",
                "raw_published_at": "2026-12-22T16:00:00+00:00",
                "title_en": "Chip stocks tumble after Congress passes bill curbing exports",
                "quality_score": 76.0,
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "markets",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.35, "impact_level": "medium", "crypto_relevance": 0.1, "related_assets": ["NDX"]},
            },
        ]
        assign_event_clusters(cross_day)
        self.assertEqual(cross_day[0]["event_cluster_id"], cross_day[1]["event_cluster_id"])
        self.assertEqual(cross_day[1]["event_cluster_id"], cross_day[2]["event_cluster_id"])
        self.assertEqual(cross_day[1]["source_count"], 3)
        self.assertIn("FT", cross_day[1]["tier1_sources"])
        self.assertIn("WSJ", cross_day[1]["tier1_sources"])
        self.assertIsNone(re.search(r"_20\d{6}$", cross_day[1]["event_cluster_id"]))

        self.assertFalse(detect_market_actionable({"title_en": "Insurers' 2027 outlook faces rising catastrophe costs", "sector": "markets", "trading_signals": {"impact_level": "medium", "sentiment_score": -0.2}}))
        self.assertFalse(detect_market_actionable({"title_en": "Our Best Energy Ideas for 2027", "sector": "commodities", "trading_signals": {"impact_level": "medium", "sentiment_score": 0.2}}))
        self.assertFalse(detect_market_actionable({"title_en": "3 stock market wishes for 2027 ahead of Santa rally", "sector": "markets", "trading_signals": {"impact_level": "low", "sentiment_score": 0.1}}))
        self.assertTrue(detect_market_actionable({"title_en": "South Korea Raises Growth, Inflation Forecasts for 2026, 2027", "sector": "macro", "trading_signals": {"impact_level": "high", "sentiment_score": 0.3}}))

        # Reversed anti-scrape obfuscation + Bloomberg Pro meter prompt must be stripped
        self.assertTrue(is_reversed_antiscrape_text(".raey eht fo elddim eht yb dne dluow raw narI eht taht tnemssessa sti deniatniam sah knab lartnec eht"))
        self.assertFalse(is_reversed_antiscrape_text("The Bank of Thailand held its benchmark policy rate unchanged at 1% on Wednesday."))
        self.assertTrue(is_paywall_or_login_noise("You've read 0 of 1 free Pro articles."))
        self.assertTrue(is_paywall_or_login_noise("Unlimited reading Access every story."))
        dirty_item = {
            "category": "news",
            "paragraphs": [
                "The Conference Board index fell 10.2 points to 92.2 in December.",
                "You've read 0 of 1 free Pro articles.",
                ".raey eht fo elddim eht yb dne dluow raw narI eht taht tnemssessa sti deniatniam sah knab lartnec eht",
                "Unlimited reading Access every story.",
                "Expectations fell sharply alongside weaker job views.",
            ],
        }
        scrub_poisoned_news_item(dirty_item)
        self.assertEqual(len(dirty_item["paragraphs"]), 2)

    def test_schema_v11_integrity_scoring_clustering_and_crypto_quota(self) -> None:
        from scripts.finance_news_pipeline import (
            CANONICAL_ASSET_SENTIMENT_KEYS,
            SCHEMA_VERSION,
            _select_candidates_with_crypto_quota,
            assign_event_clusters,
            build_okx_signal_record,
            compute_asset_sentiment,
            detect_url_slug_action_conflict,
            extract_event_time_utc,
            infer_evidence_tier,
            reconcile_sentiment_label_and_score,
            sanitize_title_zh_rate_hallucination,
            verify_title_body_alignment,
            verify_title_summary_alignment,
        )
        from scripts.news_quality_scorer import score_news_article

        self.assertEqual(SCHEMA_VERSION, "1.1")

        # 1. P0: Stale day-first & explicit-year leading dates + newsletter + AI widget
        self.assertFalse(verify_title_body_alignment(
            "US Stock Futures Steady as Traders Await Key PCE Inflation Print",
            ["The Morning Bull - UK Market Morning Update Thursday, 5 Nov 2026 UK markets await BoE."],
            pub_iso="2026-12-23T13:22:28+00:00",
        )[0])
        self.assertFalse(verify_title_body_alignment(
            "ECB Will Probably Have to Raise Rates Further, Simkus Says",
            ["ECB May Need to Raise Interest Rates Again in December Fiona Craig 7 December 2026 1 min read Bank of France Governor Moulin said eurozone inflation is 3.7%."],
            pub_iso="2026-12-23T08:56:20+00:00",
        )[0])
        self.assertFalse(verify_title_body_alignment(
            "Japan’s Debt-Servicing Costs Said to Hit Record ¥34.7 Trillion",
            ["Aug 26, 2026 The Finance Ministry will seek a record ¥36.6 trillion for debt-servicing costs."],
            pub_iso="2026-12-23T07:33:15+00:00",
        )[0])
        self.assertFalse(verify_title_body_alignment(
            "Singapore Core Inflation Beats Estimates, Quickens Anew to 1.9%",
            ["This score is generated through AI-driven analysis of the article's content."],
            pub_iso="2026-12-23T05:00:13+00:00",
        )[0])

        # 2. P0: Country/CB mismatch, monetary/rate % mismatch, speaker mismatch & URL slug conflict
        ok_cb, r_cb = verify_title_summary_alignment(
            "Seychelles Central Bank Holds Key Interest Rate at 1.75% for 1Q",
            "The State Bank of Pakistan (SBP) left its policy rate unchanged at 12% on December 14.",
        )
        self.assertFalse(ok_cb)
        self.assertIn("country_cb_mismatch", r_cb)

        ok_num, r_num = verify_title_summary_alignment(
            "Japan’s Debt-Servicing Costs Said to Hit Record ¥34.7 Trillion",
            "Japan's Finance Ministry will seek a record ¥36.6 trillion for debt-servicing costs.",
        )
        self.assertFalse(ok_num)
        self.assertIn("number_mismatch", r_num)

        ok_spk, r_spk = verify_title_summary_alignment(
            "ECB Will Probably Have to Raise Rates Further, Simkus Says",
            "Bank of France Governor Emmanuel Moulin stated that the ECB will probably raise rates.",
        )
        self.assertFalse(ok_spk)
        self.assertIn("speaker_mismatch", r_spk)

        slug_bad, slug_reason = detect_url_slug_action_conflict(
            "https://www.reuters.com/world/americas/bank-canada-reached-clear-consensus-cut-interest-rate-reduce-inflation-risk-2026-12-23",
            "Bank of Canada reached a clear consensus to raise interest rate to reduce inflation risk",
        )
        self.assertTrue(slug_bad)
        self.assertEqual(slug_reason, "url_slug_action_conflict:cut_vs_raise")

        # 3. P0: Sentiment sign reconciliation & Chinese '降息' hallucination guard
        lbl1, sc1, fl1 = reconcile_sentiment_label_and_score("bearish", 0.2)
        self.assertEqual((lbl1, sc1), ("mixed", 0.0))
        self.assertIn("sentiment_sign_conflict", fl1)

        lbl2, sc2, fl2 = reconcile_sentiment_label_and_score("neutral", -0.4)
        self.assertEqual((lbl2, sc2), ("bearish", -0.4))
        self.assertIn("sentiment_label_aligned", fl2)

        zh_fixed, zh_fl = sanitize_title_zh_rate_hallucination(
            "美国清算机制改革：美联储降息预期下保证金成本有望大幅下降",
            "Margin Costs to Tumble on Fed-Rate Bets in US Clearing Revamp",
            "Cross-margining cuts costs for traders betting on interest rates.",
            ["The program cuts collateral costs by up to 80%."],
        )
        self.assertNotIn("降息", zh_fixed)
        self.assertIn("利率预期", zh_fixed)
        self.assertIn("title_zh_cut_hallucination_fixed", zh_fl)

        # 4. P1: Quality score de-inversion (price stub & essays down; official policy news up)
        q_price = score_news_article({
            "source": "Fortune",
            "url": "https://fortune.com/article/price-of-bitcoin-12-23-2026",
            "title_en": "Current price of Bitcoin for Dec. 23, 2026",
            "paragraphs": ["At 7 a.m. Eastern Time today, one Bitcoin (BTC) is priced at $47,189.33."] * 6,
        })
        self.assertLess(q_price["quality_score"], 50.0)
        self.assertTrue(q_price["quality_breakdown"]["metrics"]["is_price_stub"])

        q_essay = score_news_article({
            "source": "Barron's",
            "url": "https://www.barrons.com/articles/buy-bonds-2027-treasury-yields-stock-hedge-0d66a8c0",
            "title_en": "Why 2027 Is the Year to Buy Bonds Again: 5% Treasury Yields and Portfolio Protection",
            "paragraphs": ["The 10-year Treasury yield closed September north of 5.2%. I think it’s the most interesting opportunity."] * 6,
        })
        self.assertLess(q_essay["quality_score"], 60.0)
        self.assertTrue(q_essay["quality_breakdown"]["metrics"]["is_opinion_or_video"])

        q_ft_truce = score_news_article({
            "source": "Financial Times",
            "url": "https://www.ft.com/content/07d20f82-4e8e-45da-98a8-cd3a722f23c5",
            "title_en": "US and China agree 6-month extension to trade truce",
            "paragraphs": [
                "U.S. Treasury Secretary Scott Bessent said on the 23rd that the United States and China agreed to extend their trade truce by six months, from its expiration on Jan. 10 next year to July 10.",
                "Minister Bessent stated accordingly in a joint statement with U.S. Trade Representative Jamieson Greer posted on X, saying the extension would allow both countries to avoid unnecessary economic disruption.",
                "Bessent emphasized that officials held four meetings this year to stabilize supply chains and address longstanding commercial disputes over critical minerals and advanced technology exports.",
                'Bessent added, "America\'s security and supply chain resilience remain top priorities for our negotiators."',
                'Trade Representative Greer said in a statement, "This six-month framework protects U.S. manufacturers while enforcement talks continue."',
                'Beijing\'s commerce ministry spokesperson said, "Both sides agreed to keep working-level channels open through next year."',
                "The temporary truce keeps existing tariff rates unchanged at roughly $300 billion in covered goods while technical teams negotiate enforcement mechanisms covering agricultural purchases and industrial policy commitments.",
                "Market strategists noted the announcement reduces immediate tail risk for multinational manufacturers, though structural tensions surrounding semiconductors remain unresolved heading into next year.",
            ],
        })
        self.assertGreaterEqual(q_ft_truce["quality_score"], 68.0)

        # 5. P1: Cross-asset directional sentiment & ANALYST_CALL tier + event_time_utc
        as_oil = compute_asset_sentiment(
            "How the U.S. Blockade Has Crushed Iran’s Oil Exports",
            "Iran crude exports fell from 1.7 million barrels per day to near zero.",
            [], "bearish", -0.6, ["OIL", "GOLD", "DXY"],
        )
        self.assertEqual(set(as_oil.keys()), set(CANONICAL_ASSET_SENTIMENT_KEYS))
        self.assertGreater(as_oil["OIL"], 0.5)
        self.assertLess(as_oil["SPX"], 0.0)

        as_rare = compute_asset_sentiment(
            "U.S. Firms Fear Renewed Restrictions on Rare Earths From China",
            "Concerns grew as a fragile U.S.-China trade truce is tested by chip legislation.",
            [], "bearish", -0.6, ["GOLD", "SPX", "NDX"],
        )
        self.assertLess(as_rare["SPX"], 0.0)

        tier_gsam = infer_evidence_tier({
            "source": "Financial Times",
            "title_en": "Bank of England to raise rates in February and then pause in a central scenario",
            "summary_en": "Goldman Sachs Asset Management indicates the Bank of England could resume hikes.",
            "paragraphs": ["Goldman Sachs Asset Management (GSAM) says the bank could raise rates again."],
        })
        self.assertEqual(tier_gsam, "ANALYST_CALL")

        evt_truce = extract_event_time_utc(
            "US and China agree 6-month extension to trade truce",
            ["U.S. Treasury Secretary Scott Bessent said on the 23rd that the truce extends from its expiration on Jan. 10 next year."],
            "2026-12-23T21:28:25+00:00",
        )
        self.assertTrue(evt_truce.startswith("2026-12-23"))

        # 6. P1: Canonical US PCE clustering + opinion isolation + rare-earth country guard
        cl_items = [
            {"id": "p1", "source": "Reuters", "raw_published_at": "2026-12-23T14:24:01+00:00", "title_en": "Fed's favored inflation gauge remained elevated in November", "summary_en": "PCE rose 0.2%.", "paragraphs": ["a","b","c"], "quality_score": 82.0},
            {"id": "p2", "source": "Barron's", "raw_published_at": "2026-12-23T14:13:00+00:00", "title_en": "US Fed's Preferred Inflation Gauge Remains Near Three-year High", "summary_en": "Core PCE elevated.", "paragraphs": ["a","b","c"], "quality_score": 80.0},
            {"id": "p3", "source": "Bloomberg", "raw_published_at": "2026-12-23T13:32:15+00:00", "title_en": "US Consumer Spending Picks Up, Core PCE Inflation Rises 0.2%", "summary_en": "Core PCE up 0.2%.", "paragraphs": ["a","b","c"], "quality_score": 88.0},
            {"id": "hs1", "source": "Financial Times", "raw_published_at": "2026-12-23T17:53:36+00:00", "title_en": "US new home sales fall to four-year low", "summary_en": "Separate release; traders also watched PCE.", "paragraphs": ["a","b","c"], "quality_score": 76.0},
            {"id": "re1", "source": "The New York Times", "raw_published_at": "2026-12-23T18:30:48+00:00", "title_en": "U.S. Firms Fear Renewed Restrictions on Rare Earths From China", "summary_en": "US manufacturers fear supply cuts.", "paragraphs": ["a","b","c"], "quality_score": 85.0},
            {"id": "re2", "source": "Nikkei Asia", "raw_published_at": "2026-12-23T11:00:00+00:00", "title_en": "China fines Japanese rare-earth companies over export violations", "summary_en": "Japan firms fined.", "paragraphs": ["a","b","c"], "quality_score": 78.0},
            {"id": "op1", "source": "Barron's", "url": "https://www.barrons.com/articles/buy-bonds-2027-treasury-yields", "raw_published_at": "2026-12-23T16:48:00+00:00", "title_en": "Why 2027 Is the Year to Buy Bonds Again: 5% Treasury Yields", "summary_en": "Bond opinion.", "paragraphs": ["a","b","c"], "quality_score": 53.0},
            {"id": "bd1", "source": "Wall Street Journal", "raw_published_at": "2026-12-23T15:00:00+00:00", "title_en": "Treasurys Steady, European Bond Yields Mostly Higher Ahead of U.S. Data", "summary_en": "Market move.", "paragraphs": ["a","b","c"], "quality_score": 74.0},
        ]
        assign_event_clusters(cl_items)
        self.assertEqual(cl_items[0]["event_cluster_id"], "us_pce_inflation_202611")
        self.assertEqual(cl_items[1]["event_cluster_id"], "us_pce_inflation_202611")
        self.assertEqual(cl_items[2]["event_cluster_id"], "us_pce_inflation_202611")
        self.assertNotEqual(cl_items[3]["event_cluster_id"], "us_pce_inflation_202611")
        self.assertNotEqual(cl_items[4]["event_cluster_id"], cl_items[5]["event_cluster_id"])
        self.assertTrue(cl_items[6]["event_cluster_id"].startswith("singleton_"))
        self.assertFalse(cl_items[6]["is_stage_update"])
        self.assertNotEqual(cl_items[6]["event_cluster_id"], cl_items[7]["event_cluster_id"])

        # 7. P2: Reserved crypto quota prevents macro bursts starving BTC/ETH coverage
        macro_flood = [
            {"source_hint": "Bloomberg", "title": f"US Macro Update {i}", "rss_summary": "Treasury yields", "published_at": f"2026-12-24T0{9-i%9}:00:00+00:00"}
            for i in range(20)
        ]
        crypto_pool = [
            {"source_hint": "CoinDesk", "title": f"Bitcoin ETF inflow milestone {j}", "rss_summary": "BTC liquidations", "published_at": f"2026-12-24T01:0{j}:00+00:00"}
            for j in range(6)
        ]
        picked = _select_candidates_with_crypto_quota(macro_flood + crypto_pool, total_limit=16)
        crypto_picked = [c for c in picked if c["source_hint"] == "CoinDesk"]
        self.assertEqual(len(picked), 16)
        self.assertGreaterEqual(len(crypto_picked), 5)

        # Verify v1.1 fields are present on emitted OKX record
        rec = build_okx_signal_record(cl_items[0])
        for key in (
            "asset_sentiment", "evidence_tier", "issuer_entity", "event_time_utc",
            "is_price_stub", "is_opinion_or_video", "url_slug_conflict", "integrity_flags",
        ):
            self.assertIn(key, rec)

    def test_trafilatura_htmldate_and_editorial_dom_drift_gate(self) -> None:
        from crawlers.editorial_dom import (
            extract_paragraphs_with_trafilatura,
            extract_structured_article,
            extract_verified_html_date,
            fetch_syndication_corroboration,
        )

        # 1. htmldate parses tricky EU/US syndicated lead dates accurately
        self.assertEqual(
            extract_verified_html_date("<html><body><p>ECB Update Fiona Craig 7 December 2026 1 min read</p></body></html>"),
            "2026-12-07",
        )
        self.assertEqual(
            extract_verified_html_date("<html><body><p>The Morning Bull - Thursday, 5 Nov 2026 UK markets open.</p></body></html>"),
            "2026-11-05",
        )

        # 2. trafilatura extracts clean body when non-standard HTML skips classic containers
        dirty_html = (
            "<html><head><title>Fed Holds Rates</title></head><body>"
            "<nav>Home Markets Crypto Sign in</nav>"
            "<div>"
            "<p>The Federal Reserve held its benchmark interest rate steady at 4.25% to 4.50% on Wednesday, citing sticky inflation.</p>"
            "<p>Chair Jerome Powell told reporters that policymakers need greater confidence before adjusting policy.</p>"
            "<p>Two-year Treasury yields climbed 6 basis points after the release while the dollar firmed.</p>"
            "</div>"
            "<aside>Sign up for our newsletter! Missed Nvidia in 2009?</aside>"
            "</body></html>"
        )
        traf_paras = extract_paragraphs_with_trafilatura(dirty_html, url="https://example.com/fed")
        self.assertGreaterEqual(len(traf_paras), 2)
        self.assertFalse(any("Missed Nvidia" in p for p in traf_paras))

        # 3. extract_structured_article fills missing date via htmldate
        parsed = extract_structured_article(
            html_text=dirty_html.replace("</head>", "</head>").replace("<body>", "<body><p>Published 22 December 2026</p>"),
            url="https://example.com/fed",
            source_name="Example",
            domain="example.com",
            body_selectors=(".nonexistent-body-cls",),
        )
        self.assertIsNotNone(parsed["published_at"])
        self.assertTrue(str(parsed["published_at"]).startswith("2026-12-22"))

        # 4. fetch_syndication_corroboration drops stale reprints via htmldate drift gate
        rss_xml = (
            "<rss><channel><item>"
            "<title>Japan Debt Servicing Costs Hit Record Trillion</title>"
            "<link>https://openwire.example.com/japan-debt</link>"
            "<source>OpenWire</source>"
            "</item></channel></rss>"
        )
        stale_page_html = (
            "<html><head><meta property='article:published_time' content='2026-08-26T00:00:00Z'></head>"
            "<body><article>"
            "<p>Japan debt servicing costs hit a record ¥36.6 trillion on Aug 26, 2026 in the initial budget request.</p>"
            "<p>Interest payments rose sharply to ¥16.6 trillion amid elevated global bond yields.</p>"
            "<p>Redemptions accounted for ¥20 trillion of the total request according to documents.</p>"
            "</article></body></html>"
        )

        class _FakeResp:
            status_code = 200
            text = rss_xml

        with patch("crawlers.editorial_dom.cffi_requests") as mock_cffi, \
             patch("crawlers.editorial_dom.fetch_html_multi_tier", return_value=(stale_page_html, "direct")):
            mock_cffi.get.return_value = _FakeResp()
            res = fetch_syndication_corroboration(
                url="https://www.bloomberg.com/news/articles/2026-12-23/japan-debt-servicing-costs-hit-record",
                title="Japan Debt Servicing Costs Hit Record Trillion",
                source_domain="bloomberg.com",
                expected_pub_date="2026-12-23",
                max_date_drift_days=7,
            )
            self.assertEqual(res["paragraphs"], [])

    def test_model2vec_event_clustering_unifies_paraphrases_and_isolates_foreign(self) -> None:
        from scripts.finance_news_pipeline import assign_event_clusters

        items = [
            {
                "id": "m1",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-24T01:00:00+00:00",
                "title_en": "Bitcoin spot ETFs draw $1.4 billion in largest weekly inflow since launch",
                "paragraphs": ["p1", "p2", "p3"],
                "quality_score": 88.0,
            },
            {
                "id": "m2",
                "source": "The Block",
                "raw_published_at": "2026-12-24T03:00:00+00:00",
                "title_en": "US spot bitcoin funds post record $1.4B weekly net inflows",
                "paragraphs": ["p1", "p2", "p3"],
                "quality_score": 81.0,
            },
            {
                "id": "m3",
                "source": "Reuters",
                "raw_published_at": "2026-12-24T04:00:00+00:00",
                "title_en": "Japan's central bank signals gradual tightening path in October minutes",
                "paragraphs": ["p1", "p2", "p3"],
                "quality_score": 80.0,
            },
            {
                "id": "m4",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-24T05:00:00+00:00",
                "title_en": "Bank of Canada deliberations show consensus to raise rates further",
                "paragraphs": ["p1", "p2", "p3"],
                "quality_score": 82.0,
            },
        ]
        assign_event_clusters(items)
        self.assertEqual(items[0]["event_cluster_id"], items[1]["event_cluster_id"])
        self.assertNotEqual(items[2]["event_cluster_id"], items[3]["event_cluster_id"])

    def test_live_batch_p0_p1_boundary_samples_and_global_invariants(self) -> None:
        from scripts.finance_news_pipeline import (
            ASSET_SENTIMENT_CONVENTION,
            assign_event_clusters,
            build_okx_signal_record,
            detect_summary_number_warnings,
            extract_issuer_entity,
            extract_primary_country,
            infer_evidence_tier,
            sanitize_zh_translation,
            verify_three_way_alignment,
        )
        from scripts.news_quality_scorer import score_news_article

        # Top-level convention must be a structured dict declaring US10Y bond price direction
        self.assertIsInstance(ASSET_SENTIMENT_CONVENTION, dict)
        self.assertIn("bond_price_direction", ASSET_SENTIMENT_CONVENTION["US10Y"])

        def _prep(raw: dict) -> dict:
            d = dict(raw)
            qm = score_news_article(d)
            d["quality_score"] = qm["quality_score"]
            d["quality_grade"] = qm["quality_grade"]
            d["quality_breakdown"] = qm["quality_breakdown"]
            met = qm["quality_breakdown"]["metrics"]
            d["is_watch_stub"] = bool(met["is_watch_stub"])
            d["is_price_stub"] = bool(met["is_price_stub"])
            d["is_opinion_or_video"] = bool(met["is_opinion_or_video"])
            d["is_forecast_or_scenario"] = bool(met["is_forecast_or_scenario"])
            d["is_non_market_story"] = bool(met["is_non_market_story"])
            ok_3w, r_3w = verify_three_way_alignment(
                d.get("title_en", ""),
                d.get("summary_en", ""),
                title_zh=d.get("title_zh", ""),
                paragraphs=d.get("paragraphs", []),
                pub_iso=d.get("raw_published_at", ""),
                url=d.get("url", ""),
            )
            if not ok_3w:
                d["summary_mismatch_blocked"] = True
                d["integrity_flags"] = [r_3w]
                d.setdefault("trading_signals", {})
                d["trading_signals"]["sentiment"] = "neutral"
                d["trading_signals"]["sentiment_score"] = 0.0
                d["trading_signals"]["impact_level"] = "low"
            d["primary_country"] = extract_primary_country(
                d.get("title_en", ""),
                "" if d.get("summary_mismatch_blocked") else d.get("summary_en", ""),
                d.get("paragraphs", []),
            )
            d["evidence_tier"] = infer_evidence_tier(d)
            d["issuer_entity"] = extract_issuer_entity(d)
            return d

        batch = [
            # 1. cc4b4f2cf3bd — Bloomberg leader injection mismatch
            _prep({
                "id": "cc4b4f2cf3bd520c",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-23T17:21:47+00:00",
                "url": "https://www.bloomberg.com/news/articles/2026-12-23/russian-gasoline-price-rise-slows-on-repairs-to-some-refineries",
                "title_en": "Russian Gasoline Price Rise Slows on Repairs to Some Refineries",
                "summary_en": "U.S. President Trump stated that he asked Ukrainian President Zelenskyy to slow down strikes on Russian oil refineries.",
                "title_zh": "特朗普要求泽连斯基减少对俄罗斯炼油厂的打击以防全球油价上涨",
                "paragraphs": ["Trump said that he had asked Zelenskyy to slow down strikes on Russian oil refineries.", "Russian refining capacity fell.", "Fuel shortages remained a risk."],
                "sector": "commodities",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.4, "impact_level": "medium", "related_assets": ["OIL", "GOLD", "BTC"]},
            }),
            # 2. c0e4795252a0 — MarketWatch counterfactual vs Fed hold/Dow -1100
            _prep({
                "id": "c0e4795252a06071",
                "source": "MarketWatch",
                "raw_published_at": "2026-12-23T09:59:00+00:00",
                "url": "https://www.marketwatch.com/story/the-s-p-500-would-be-trading-at-3-290-if-you-take-out-all-fed-decision-days-e3fc11cc",
                "title_en": "The S&P 500 would be trading at 3,290 — if you take out all Fed decision days",
                "summary_en": "The Federal Reserve left interest rates unchanged at 3.5% to 3.75% with a hawkish twist as the Dow tumbled over 1,100 points.",
                "paragraphs": ["Tech-heavy Nasdaq is now down 10%.", "The Dow Jones Industrial Average tumbled more than 1,100 points.", "Microsoft reported earnings after the bell."],
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.65, "impact_level": "high", "related_assets": ["SPX", "US10Y", "DXY"]},
            }),
            # 3. c04b87385f6a — WSJ China CPI must NOT enter US PCE cluster
            _prep({
                "id": "c04b87385f6a63c8",
                "source": "Wall Street Journal",
                "raw_published_at": "2026-12-23T15:58:00+00:00",
                "url": "https://www.wsj.com/economy/central-banking/key-inflation-measure-hits-3-year-high-259a9994",
                "title_en": "Key Inflation Measure Hits 3-Year High",
                "summary_en": "Data from the National Bureau of Statistics on Friday showed China's consumer price index (CPI) rose 0.8% year-on-year in December.",
                "paragraphs": ["China's consumer inflation accelerated in December.", "Consumer prices rose 0.8% from a year earlier, according to data from the National Bureau of Statistics on Friday.", "Producer prices remained weak."],
                "sector": "macro",
                "trading_signals": {"sentiment": "mixed", "sentiment_score": 0.0, "impact_level": "medium", "related_assets": ["DXY", "OIL"]},
            }),
            # 4. US Nov PCE group (4 outlets unified + no Fed issuer + no YYYY-11-01 + no fake stage update)
            _prep({
                "id": "0be11d385f997af9",
                "source": "Reuters",
                "raw_published_at": "2026-12-23T14:24:01+00:00",
                "url": "https://www.reuters.com/business/monthly-us-inflation-slows-expected-november-2026-12-23",
                "title_en": "Fed's favored inflation gauge remained elevated in November",
                "summary_en": "Data from the Commerce Department showed PCE rose 0.1% monthly and 3.8% annually in November. Core PCE increased 0.2% monthly and 3.4% annually.",
                "paragraphs": ["The Federal Reserve's preferred inflation gauge remained elevated in November.", "PCE rose 3.8% on Wednesday, according to the Commerce Department.", "Core PCE rose 3.4%."],
                "ai_analysis": {"market_impact_en": "Slightly hotter-than-expected inflation reinforces a hawkish Fed posture, supporting the USD and US yields while exerting short-term pressure on equities and crypto (BTC/ETH)."},
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "high", "related_assets": ["BTC", "ETH", "DXY", "US10Y", "SPX"]},
            }),
            _prep({
                "id": "802ba660575fb11f",
                "source": "The New York Times",
                "raw_published_at": "2026-12-23T13:35:09+00:00",
                "url": "https://www.nytimes.com/2026/12/23/business/economy/inflation-pce-interest-rates.html",
                "title_en": "Prices Remained Elevated in November Despite Falling Energy Costs",
                "summary_en": "U.S. consumer prices rose 3.8 percent year-over-year in November, with core inflation at 3.4 percent, according to the PCE index released by the Commerce Department.",
                "paragraphs": ["U.S. inflation stayed stubbornly high in November.", "Consumer prices rose 3.8 percent according to the PCE index released on Wednesday by the Commerce Department.", "Energy costs eased."],
                "ai_analysis": {"market_impact_en": "Stubborn U.S. inflation reinforces the Fed's hawkish stance, supporting the USD and Treasury yields while pressuring risk assets such as equities (SPX, NDX) and cryptocurrencies (BTC, ETH)."},
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.5, "impact_level": "high", "related_assets": ["BTC", "ETH", "DXY", "US10Y", "SPX"]},
            }),
            _prep({
                "id": "e765b7aa5c2a9805",
                "source": "CNBC",
                "raw_published_at": "2026-12-23T13:33:39+00:00",
                "url": "https://www.cnbc.com/2026/12/23/pce-inflation-november.html",
                "title_en": "Core inflation accelerated to a three-year high, Fed’s preferred measure shows",
                "summary_en": "U.S. headline PCE inflation for November came in at 3.8% annually while core PCE rose to 3.4%.",
                "paragraphs": ["Inflation remained elevated in November as core inflation hit a multi-year high.", "The personal consumption expenditures price index showed 3.8%.", "Core rose to 3.4%."],
                "ai_analysis": {"market_impact_en": "Hotter-than-expected inflation pushed Treasury yields higher (10-year above 5.02%) and pressured USD and risk assets, introducing short-term headwinds for equities and crypto (BTC/ETH)."},
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.6, "impact_level": "high", "related_assets": ["BTC", "ETH", "DXY", "US10Y", "SPX"]},
            }),
            _prep({
                "id": "d18c020501ca1784",
                "source": "Reuters",
                "raw_published_at": "2026-12-23T14:26:25+00:00",
                "url": "https://www.reuters.com/markets/stocks/traders-bet-further-fed-rate-hikes-2027-2026-12-23",
                "title_en": "Sticky US inflation keeps Fed on track for 2027 rate hikes",
                "summary_en": "Data shows the US PCE price index rose 3.8% in the 12 months through November while core PCE hit 3.4%. Driven by sticky inflation, interest-rate futures traders are betting on two more Fed rate hikes in early 2027.",
                "paragraphs": ["Traders bet on Wednesday on two more Fed hikes in 2027.", "The PCE price index rose 3.8%, the Bureau of Economic Analysis reported.", "Core PCE reached 3.4%."],
                "ai_analysis": {"market_impact_en": "Sticky inflation reinforces hawkish expectations, boosting the USD and Treasury yields (US10Y), while exerting valuation pressure on risk assets like equities (SPX, NDX) and cryptocurrencies (BTC, ETH)."},
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.6, "impact_level": "high", "related_assets": ["BTC", "ETH", "DXY", "US10Y", "SPX"]},
            }),
            # 5. 772119edd4c9 — 2027 oil fall forecast (OIL < 0, ANALYST_CALL, no stage update)
            _prep({
                "id": "772119edd4c903e6",
                "source": "Financial Times",
                "raw_published_at": "2026-12-23T12:00:07+00:00",
                "url": "https://www.ft.com/content/a7d09468-8f83-47f5-993c-4f0d947a2294",
                "title_en": "Oil prices to fall in 2027 as Middle East exports return, Wall Street banks forecast",
                "summary_en": "Wall Street banks forecast that oil prices will fall in 2027 as Middle East de-escalation releases crude back into the market.",
                "paragraphs": ["Wall Street banks forecast oil prices will fall in 2027.", "Goldman Sachs projects Brent near $80.", "Morgan Stanley sees $75."],
                "ai_analysis": {"market_impact_en": "Longer-term expectations of lower oil prices help ease global inflation pressures."},
                "sector": "commodities",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "medium", "related_assets": ["OIL", "DXY"]},
            }),
            # 6. 840613970dd5 — Rare earths (GOLD >= 0)
            _prep({
                "id": "840613970dd5a334",
                "source": "The New York Times",
                "raw_published_at": "2026-12-23T18:30:48+00:00",
                "url": "https://www.nytimes.com/2026/12/23/business/us-manufacturers-rare-earths-china.html",
                "title_en": "U.S. Firms Fear Renewed Restrictions on Rare Earths From China",
                "summary_en": "American manufacturers fear China may restrict rare earth supplies.",
                "paragraphs": ["American manufacturers seek alternatives to rare earths.", "Imports fell sharply.", "Beijing warned of countermeasures."],
                "ai_analysis": {"market_impact_en": "Escalating U.S.-China trade tensions could disrupt supply chains, boosting safe-haven assets like gold while exerting macro pressure on equities and risk sentiment."},
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.6, "impact_level": "high", "related_assets": ["GOLD", "SPX"]},
            }),
            # 7a-7d. Neutral / MUFG / Hepsiburada / GDP
            _prep({
                "id": "b3519f3183cc9b47",
                "source": "Wall Street Journal",
                "raw_published_at": "2026-12-23T15:03:00+00:00",
                "url": "https://www.wsj.com/economy/trade/treasurys-steady-european-bond-yields-mostly-higher-ahead-of-u-s-data-367be91a",
                "title_en": "Treasurys Steady, European Bond Yields Mostly Higher Ahead of U.S. Data",
                "summary_en": "U.S. Treasury yields held mostly steady early Wednesday as investors awaited November PCE data.",
                "paragraphs": ["The 10-year Treasury yield stood at 5.017%.", "Yields were little changed ahead of inflation data.", "Markets awaited policy clues."],
                "sector": "rates_fx",
                "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "medium", "related_assets": ["US10Y", "DXY"]},
            }),
            _prep({
                "id": "3f36d03d42d99932",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-23T20:19:34+00:00",
                "url": "https://www.bloomberg.com/news/articles/2026-12-23/mufg-sees-us-two-year-yield-at-3-75-in-2027-on-fed-rate-cuts",
                "title_en": "MUFG Sees US Two-Year Yield at 3.75% in 2027 on Fed Rate Cuts",
                "summary_en": "MUFG forecasts that the Federal Reserve could pivot to rate cuts in the second half of 2027.",
                "paragraphs": ["Researchers at Mitsubishi UFJ Financial Group (MUFG) said conditions are tight.", "Two-year yields could fall to 3.75%.", "10-year yields could reach 4.375%."],
                "ai_analysis": {"market_impact_en": "Aggressive Fed rate cuts would drive down Treasury yields and act as a tailwind for crypto (BTC/ETH) and tech equities."},
                "sector": "rates_fx",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.35, "impact_level": "medium", "related_assets": ["US10Y", "DXY", "BTC", "ETH"]},
            }),
            _prep({
                "id": "074692527a379483",
                "source": "Fortune",
                "raw_published_at": "2026-12-23T13:30:00+00:00",
                "url": "https://fortune.com/2026/12/23/hepsiburada-nasdaq-delisting-kaspi-minority-shareholders",
                "title_en": "Hepsiburada, the Turkish Amazon, fell as much as 59% on news it’s leaving Nasdaq. Why doesn’t its 93.5% owner have to buy out everyone else?",
                "summary_en": "Turkish e-commerce firm Hepsiburada plans to delist from Nasdaq and deregister with the SEC.",
                "paragraphs": ["Investors learned what leaving Nasdaq costs on Dec. 21.", "Hepsiburada approved deregistering with the SEC.", "Kaspi.kz owns 93.5%."],
                "sector": "markets",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.8, "impact_level": "medium", "related_assets": ["DXY"]},
            }),
            _prep({
                "id": "def2c310eb2bb247",
                "source": "Wall Street Journal",
                "raw_published_at": "2026-12-23T14:00:00+00:00",
                "url": "https://www.wsj.com/economy/central-banking/third-quarter-u-s-gdp-grew-at-4-3-in-third-estimate-91ffdc1a",
                "title_en": "Third-Quarter U.S. GDP Grew at 4.3% in Third Estimate",
                "summary_en": "Revised figures released by the Commerce Department on Wednesday showed U.S. GDP expanded 4.3%.",
                "paragraphs": ["The US economy grew 4.3% in Q3 2026 according to the Commerce Department on Wednesday.", "Previously estimated at 3.4%.", "Economists expected 3.6%."],
                "ai_analysis": {"market_impact_en": "The sharp upward revision signals resilience, potentially dampening Fed rate cut bets while supporting USD and US10Y yields, creating short-term tightening headwinds for equities and crypto."},
                "sector": "macro",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.5, "impact_level": "high", "related_assets": ["DXY", "US10Y", "SPX", "BTC", "ETH"]},
            }),
            # 8. Converter & Watch stubs
            _prep({
                "id": "f136fa6fc845f559",
                "source": "The Block",
                "raw_published_at": "2026-12-23T14:54:00+00:00",
                "url": "https://www.theblock.co/convert/eurcv-eur",
                "title_en": "EURCV to EUR | EUR CoinVertible to Euro Converter",
                "summary_en": "This article provides the live exchange rate data between EUR CoinVertible (EURCV) and Tether (USDT).",
                "paragraphs": ["Reporting the AI industry as it is built.", "1 EUR CoinVertible converts to 1.06 Tether Live rate.", "Updated hourly."],
                "sector": "crypto",
                "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["BTC"]},
            }),
            _prep({
                "id": "66af57e49ac43261",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-24T05:05:55+00:00",
                "url": "https://www.bloomberg.com/news/videos/2026-12-24/nissan-jumps-on-reports-of-honda-merger-talk-video",
                "title_en": "Watch Nissan Jumps on Reports of Honda Merger Talk",
                "summary_en": "Nissan is reportedly in talks with Honda regarding potential partnerships.",
                "paragraphs": ["AI-translated article with transliterated names.", "Nissan shares jumped 15%.", "Talks are ongoing."],
                "sector": "deals",
                "is_major_breaking": True,
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.65, "impact_level": "medium", "related_assets": ["JPY"]},
            }),
            # 9. Scenario & lifestyle noise
            _prep({
                "id": "57b31fca823a058c",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-24T05:00:17+00:00",
                "url": "https://www.bloomberg.com/news/articles/2026-12-24/what-could-knock-the-global-economy-off-course-in-2027",
                "title_en": "What Could Knock the Global Economy Off Course in 2027?",
                "summary_en": "Bloomberg Economics has explored eight scenarios that could upend the global economy and markets in 2027.",
                "paragraphs": ["Bloomberg Economics explored eight scenarios.", "Global growth forecast 3.1%.", "Inflation projected at 3%."],
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.65, "impact_level": "high", "related_assets": ["SPX", "BTC"]},
            }),
            _prep({
                "id": "bcc5c8db3d82288a",
                "source": "Fortune",
                "raw_published_at": "2026-12-23T11:32:00+00:00",
                "url": "https://fortune.com/2026/12/23/silicon-valley-girl-youtube-marina-mogilko-slow-ventures-creator-earnings-deal",
                "title_en": "YouTuber Marina Mogilko sold 5% of 30 years of earnings for $1.7 million. She’d do it again, on new terms",
                "summary_en": "In 2021, YouTuber Marina Mogilko sold 5% of her future 30-year career earnings for $1.7 million.",
                "paragraphs": ["In 2021, Marina Mogilko sold future earnings.", "Her subscribers doubled to 12.6 million.", "Slow Ventures launched a $60 million creator fund."],
                "sector": "deals",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.3, "impact_level": "low", "related_assets": ["SPX"]},
            }),
            _prep({
                "id": "f71b9f7fab3d4a8a",
                "source": "The Washington Post",
                "raw_published_at": "2026-12-23T10:00:00+00:00",
                "url": "https://www.washingtonpost.com/business/2026/12/23/holiday-gift-christmas-tree-prices-didnt-rise-this-year",
                "title_en": "How the Christmas tree escaped inflation",
                "summary_en": "Live Christmas tree prices have remained stable due to a supply glut.",
                "paragraphs": ["Christmas tree wholesale prices stayed flat.", "Growers cited 2016-2018 planting rates.", "Artificial trees remain popular."],
                "sector": "macro",
                "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["SPX"]},
            }),
            # 10. Russia oil revenue + ZH scale & proper-noun errors
            _prep({
                "id": "dd70161871e9d926",
                "source": "Reuters",
                "raw_published_at": "2026-12-23T14:43:12+00:00",
                "url": "https://www.reuters.com/business/energy/russias-oil-gas-revenue-seen-six-year-low-despite-price-surge-2026-12-23",
                "title_en": "Russia's oil and gas revenue seen at six-year low despite price surge",
                "summary_en": "Russia's oil and gas revenue is set to fall 6% this year despite global oil prices surging, coming 11% below the finance ministry budget forecast.",
                "paragraphs": ["Russia's oil and gas revenue is set to fall 6%.", "Refinery attacks reduced output.", "Total expected at 7.94 trillion rubles."],
                "ai_analysis": {"market_impact_en": "Tight energy supplies support Brent crude and broader commodity prices."},
                "sector": "commodities",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.4, "impact_level": "medium", "related_assets": ["OIL", "DXY"]},
            }),
            _prep({
                "id": "3d27491aa03ea95a",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-23T13:00:00+00:00",
                "url": "https://www.bloomberg.com/news/articles/2026-12-23/the-75-billion-crypto-etf-boom-risks-a-trail-of-zombie-funds",
                "title_en": "The $75 Billion Crypto ETF Boom Risks a Trail of ‘Zombie’ Funds",
                "summary_en": "Wall Street's rush to launch nearly 200 crypto ETFs has resulted in about two-thirds of the funds generating less than the $300,000 estimated annual fee revenue break-even benchmark.",
                "summary_zh": "约三分之二的基金年费用收入低于300万美元的盈亏平衡标准。",
                "paragraphs": ["Nearly 200 funds were created since the SEC started signing off in 2021.", "Two-thirds generate under $300,000.", "They hold under 2% of $75 billion."],
                "sector": "crypto",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.35, "impact_level": "medium", "related_assets": ["BTC", "ETH"]},
            }),
            _prep({
                "id": "bb7723e3329a18b7",
                "source": "Nikkei Asia",
                "raw_published_at": "2026-12-23T09:55:58+00:00",
                "url": "https://asia.nikkei.com/business/finance/mizuho-targets-18.6bn-leveraged-buyout-fund-among-japan-s-largest",
                "title_en": "Mizuho targets $18.6bn leveraged buyout fund, among Japan's largest",
                "summary_en": "Mizuho Financial Group plans a fund targeting around 3 trillion yen ($18.6 billion) in assets.",
                "summary_zh": "瑞穗金融集团计划设立一只规模达3万亿日元（约合18.6亿美元）的收购基金。",
                "paragraphs": ["Mizuho Financial Group will set up a 3 trillion yen ($18.6 billion) buyout fund.", "Over 10 Japanese institutions will join.", "Target return is 4% to 5%."],
                "sector": "deals",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.35, "impact_level": "medium", "related_assets": ["SPX", "DXY"]},
            }),
            _prep({
                "id": "a7cda859f70a4246",
                "source": "Fortune",
                "raw_published_at": "2026-12-23T11:03:18+00:00",
                "url": "https://fortune.com/2026/12/23/stocks-sp-500-santa-rally-nvidia",
                "title_en": "Stocks: S&P 500 clings to Santa Rally despite tech stocks like Nvidia ruining the party",
                "title_zh": "标普500期货微涨，科技股拖累下力争保住圣迭戈反弹行情",
                "summary_en": "S&P 500 futures edged up this morning.",
                "paragraphs": ["S&P 500 futures edged up.", "Nvidia fell since October.", "Analysts warned on AI capex."],
                "sector": "markets",
                "trading_signals": {"sentiment": "mixed", "sentiment_score": -0.15, "impact_level": "medium", "related_assets": ["SPX", "NDX", "BTC"]},
            }),
        ]

        assign_event_clusters(batch)
        rmap = {r["id"]: r for r in (build_okx_signal_record(x) for x in batch)}

        # Assert 1 & 2
        self.assertTrue(rmap["cc4b4f2cf3bd520c"]["summary_mismatch_blocked"])
        self.assertFalse(rmap["cc4b4f2cf3bd520c"]["is_market_actionable"])
        self.assertEqual(rmap["cc4b4f2cf3bd520c"]["asset_sentiment"]["OIL"], 0.0)
        self.assertTrue(rmap["c0e4795252a06071"]["summary_mismatch_blocked"])
        self.assertFalse(rmap["c0e4795252a06071"]["is_market_actionable"])
        self.assertNotEqual(rmap["c0e4795252a06071"]["evidence_tier"], "HARD_FACT")

        # Assert 3 & 4
        self.assertEqual(rmap["c04b87385f6a63c8"]["event_cluster_id"], "cn_cpi_202612")
        self.assertEqual(rmap["c04b87385f6a63c8"]["primary_country"], "CN")
        self.assertFalse(rmap["c04b87385f6a63c8"]["is_stage_update"])
        self.assertEqual(rmap["c04b87385f6a63c8"]["event_time_utc"], "")
        for pid in ("0be11d385f997af9", "802ba660575fb11f", "e765b7aa5c2a9805", "d18c020501ca1784"):
            self.assertEqual(rmap[pid]["event_cluster_id"], "us_pce_inflation_202611")
            self.assertNotEqual(rmap[pid]["issuer_entity"], "Federal Reserve")
        self.assertNotEqual(rmap["e765b7aa5c2a9805"]["event_time_utc"], "2026-11-01T00:00:00+00:00")
        self.assertFalse(rmap["d18c020501ca1784"]["is_stage_update"])
        # e765b7aa5c2a: outlier 'pressured USD' inside hot US PCE cluster must be zeroed & flagged
        self.assertEqual(rmap["e765b7aa5c2a9805"]["asset_sentiment"]["DXY"], 0.0)
        self.assertTrue(
            any(f in rmap["e765b7aa5c2a9805"]["integrity_flags"] for f in ("dxy_cluster_sign_conflict", "dxy_macro_sign_conflict")),
            f"Expected DXY conflict flag, got {rmap['e765b7aa5c2a9805']['integrity_flags']}",
        )

        # Assert 5 & 6
        self.assertLess(rmap["772119edd4c903e6"]["asset_sentiment"]["OIL"], 0.0)
        self.assertEqual(rmap["772119edd4c903e6"]["evidence_tier"], "ANALYST_CALL")
        self.assertFalse(rmap["772119edd4c903e6"]["is_stage_update"])
        self.assertGreaterEqual(rmap["840613970dd5a334"]["asset_sentiment"]["GOLD"], 0.0)

        # Assert 7a-7d
        self.assertTrue(all(abs(v) <= 0.15 for v in rmap["b3519f3183cc9b47"]["asset_sentiment"].values()))
        self.assertEqual(rmap["3f36d03d42d99932"]["issuer_entity"], "MUFG")
        self.assertLessEqual(rmap["3f36d03d42d99932"]["asset_sentiment"]["DXY"], 0.0)
        self.assertGreaterEqual(rmap["3f36d03d42d99932"]["asset_sentiment"]["US10Y"], 0.0)
        self.assertNotEqual(rmap["074692527a379483"]["issuer_entity"], "SEC")
        self.assertEqual(rmap["074692527a379483"]["asset_sentiment"]["DXY"], 0.0)
        self.assertGreater(rmap["def2c310eb2bb247"]["asset_sentiment"]["DXY"], 0.0)
        self.assertLess(rmap["def2c310eb2bb247"]["asset_sentiment"]["US10Y"], 0.0)
        self.assertLess(rmap["def2c310eb2bb247"]["asset_sentiment"]["SPX"], 0.0)

        # Assert 8 & 9
        self.assertTrue(rmap["f136fa6fc845f559"]["is_price_stub"])
        self.assertFalse(rmap["f136fa6fc845f559"]["is_market_actionable"])
        self.assertTrue(rmap["66af57e49ac43261"]["is_watch_stub"])
        self.assertFalse(rmap["66af57e49ac43261"]["is_market_actionable"])
        self.assertFalse(rmap["66af57e49ac43261"]["is_major_breaking"])
        self.assertNotEqual(rmap["57b31fca823a058c"]["evidence_tier"], "HARD_FACT")
        self.assertNotEqual(rmap["57b31fca823a058c"]["impact_level"], "high")
        self.assertTrue(rmap["57b31fca823a058c"]["is_forecast_or_scenario"])
        self.assertLess(rmap["bcc5c8db3d82288a"]["quality_score"], 60.0)
        self.assertFalse(rmap["bcc5c8db3d82288a"]["is_market_actionable"])
        self.assertLess(rmap["f71b9f7fab3d4a8a"]["quality_score"], 60.0)
        self.assertFalse(rmap["f71b9f7fab3d4a8a"]["is_market_actionable"])

        # Assert 10 & numeric warning
        self.assertNotEqual(rmap["dd70161871e9d926"]["issuer_entity"], "Japan Finance Ministry")
        self.assertGreater(rmap["dd70161871e9d926"]["asset_sentiment"]["OIL"], 0.0)
        self.assertIn("30万美元", rmap["3d27491aa03ea95a"]["summary_zh"])
        self.assertNotIn("300万美元", rmap["3d27491aa03ea95a"]["summary_zh"])
        self.assertIn("186亿美元", rmap["bb7723e3329a18b7"]["summary_zh"])
        self.assertNotIn("18.6亿美元", rmap["bb7723e3329a18b7"]["summary_zh"])
        self.assertIn("圣诞行情", rmap["a7cda859f70a4246"]["title_zh"])
        self.assertNotIn("圣迭戈", rmap["a7cda859f70a4246"]["title_zh"])
        self.assertTrue(detect_summary_number_warnings(
            "10-year Treasury yield surging above 5.2%.",
            ["The 10-year Treasury yield stood at 5.017%."],
        ))

        # Global invariants across batch
        for r in rmap.values():
            for req_k in ("primary_country", "is_forecast_or_scenario", "is_non_market_story", "asset_sentiment_engine"):
                self.assertIn(req_k, r)
            self.assertEqual(r["asset_sentiment_engine"], "v2")
            if r["is_watch_stub"] or r["is_price_stub"] or r["url_slug_conflict"] or r["summary_mismatch_blocked"]:
                self.assertFalse(r["is_market_actionable"])
                self.assertFalse(r["is_major_breaking"])
            self.assertIsNone(re.match(r"^20\d{2}-\d{2}-01", str(r.get("event_time_utc") or "")))
        nz_as = [json.dumps(r["asset_sentiment"], sort_keys=True) for r in rmap.values() if any(abs(v) > 0 for v in r["asset_sentiment"].values())]
        self.assertEqual(len(nz_as), len(set(nz_as)), "Found cloned non-zero asset_sentiment dicts")

        # 2027 cycle outlook + realized ETF outflows (02a6c53bc7ae315e)
        c02 = build_okx_signal_record(_prep({
            "id": "02a6c53bc7ae315e",
            "source": "CNBC",
            "raw_published_at": "2026-12-23T17:48:13+00:00",
            "url": "https://www.cnbc.com/2026/12/23/bitcoin-four-year-cycle-2027.html",
            "title_en": "Bitcoin's four-year cycle faces a major test in 2027 as rate hikes, quantum concerns challenge institutional demand",
            "summary_en": "Bitcoin is heading toward consecutive annual losses. U.S. bitcoin ETFs faced $6.2 billion in outflows in November and another $1.92 billion in December to date.",
            "summary_zh": "美国比特币ETF在11月遭遇62亿美元净流出，12月至今进一步流出1.92亿美元。",
            "paragraphs": ["Bitcoin is heading toward its first consecutive annual losses.", "Now, the four-year cycle faces a major test in 2027.", "ETFs saw $6.2 billion in outflows."],
            "sector": "crypto",
            "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.65, "impact_level": "high", "related_assets": ["BTC", "ETH"]},
        }))
        self.assertEqual(c02["evidence_tier"], "ANALYST_CALL")
        self.assertTrue(c02["is_forecast_or_scenario"])
        self.assertNotEqual(c02["impact_level"], "high")
        self.assertIn("mixed_fact_and_forecast", c02["integrity_flags"])
        self.assertIn("19.2亿美元", c02["summary_zh"])

        # Mirror contract: preserve old string convention on legacy cloud response, and purge legacy v1 records on v2 pull
        with tempfile.TemporaryDirectory() as tmpdir:
            sig_p = os.path.join(tmpdir, "local_okx_signals.json")
            shared_p = os.path.join(tmpdir, "finance_signals_feed.json")
            st_p = os.path.join(tmpdir, "local_okx_state.json")
            now_iso = datetime.now(timezone.utc).isoformat()
            legacy_cloud = {
                "schema_version": "1.1",
                "asset_sentiment_convention": "legacy_string_header",
                "updated_at": now_iso,
                "signals": [{"id": "old1", "published_at": now_iso, "title_en": "Fed holds rates steady", "sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low"}],
            }
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
                 patch("scripts.finance_local_feed.FINANCE_SIGNALS_PATH", shared_p), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", st_p), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(200, legacy_cloud, "e_old", "")):
                sync_finance_signals(max_cloud_age_hours=2.0)
                with open(sig_p, "r", encoding="utf-8") as f:
                    loc_doc = json.load(f)
                self.assertEqual(loc_doc["asset_sentiment_convention"], "legacy_string_header")

            v2_fresh = {
                **c02,
                "published_at": now_iso,
                "raw_published_at": now_iso,
                "quality_score": 80.0,
                "is_market_actionable": True,
                "evidence_tier": "HARD_FACT",
            }
            v2_cloud = {
                "schema_version": "1.1",
                "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
                "updated_at": now_iso,
                "signals": [v2_fresh],
            }
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
                 patch("scripts.finance_local_feed.FINANCE_SIGNALS_PATH", shared_p), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", st_p), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(200, v2_cloud, "e_v2", "")):
                sync_finance_signals(max_cloud_age_hours=2.0)
                with open(sig_p, "r", encoding="utf-8") as f:
                    loc_v2 = json.load(f)
                with open(shared_p, "r", encoding="utf-8") as f:
                    sh_v2 = json.load(f)
                self.assertEqual(loc_v2["asset_sentiment_convention"], ASSET_SENTIMENT_CONVENTION)
                self.assertEqual(sh_v2["asset_sentiment_convention"], ASSET_SENTIMENT_CONVENTION)
                self.assertEqual([x["id"] for x in loc_v2["signals"]], ["02a6c53bc7ae315e"])

        # Direct helper sanity check for $1.92bn
        fixed_192, fl_192 = sanitize_zh_translation("12月流出1.92亿美元。", "ETFs faced $1.92 billion in outflows.")
        self.assertEqual(fixed_192, "12月流出19.2亿美元。")
        self.assertTrue(fl_192)

    def test_five_precision_quality_fixes_schema_v11(self) -> None:
        from scripts.finance_news_pipeline import (
            ASSET_SENTIMENT_CONVENTION,
            SCHEMA_VERSION,
            build_okx_signal_record,
            extract_bill_status,
            infer_evidence_tier,
            split_primary_event_and_backdrop,
        )
        from scripts.news_quality_scorer import score_news_article

        self.assertEqual(SCHEMA_VERSION, "1.1")
        self.assertIsInstance(ASSET_SENTIMENT_CONVENTION, dict)
        self.assertIn("bond_price_direction", ASSET_SENTIMENT_CONVENTION["US10Y"])

        # 1. 9221fe2028936b5b: split primary_event_summary vs macro_backdrop_note (preserve summary_en)
        sum_922 = (
            "Global stocks climbed on Christmas Eve as the US and China extended their Busan trade agreement "
            "by six months to July 10, while the offshore yuan posted its sharpest daily gain in nearly nine months. "
            "Meanwhile, sticky US inflation and interest rate hike bets kept the dollar on track for its biggest annual rise in four years."
        )
        pes, mbn = split_primary_event_and_backdrop(sum_922)
        self.assertIn("extended their Busan trade agreement", pes)
        self.assertNotIn("Meanwhile,", pes)
        self.assertTrue(mbn.startswith("Meanwhile, sticky US inflation"))
        rec_922 = build_okx_signal_record({
            "id": "9221fe2028936b5b",
            "source": "Bloomberg",
            "raw_published_at": "2026-12-24T10:31:09+00:00",
            "title_en": "EM Stocks, Currencies Gain as US-China Trade Truce Extended",
            "summary_en": sum_922,
            "paragraphs": ["Global stocks climbed as US-China trade truce extended.", "Offshore yuan gained.", "Sticky inflation persisted."],
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.35, "impact_level": "medium", "related_assets": ["SPX", "DXY"]},
        })
        self.assertEqual(rec_922["summary_en"], sum_922)
        self.assertEqual(rec_922["primary_event_summary"], pes)
        self.assertEqual(rec_922["macro_backdrop_note"], mbn)

        # 2. c302e9e5ac530a05: single CB official forward guidance -> POLICY_GUIDANCE (overrides Gemini HARD_FACT)
        rec_c30 = build_okx_signal_record({
            "id": "c302e9e5ac530a05",
            "source": "Reuters",
            "raw_published_at": "2026-12-24T10:01:22+00:00",
            "title_en": "ECB likely to pause rate hikes at next meeting, Stournaras says",
            "summary_en": "European Central Bank policymaker Yannis Stournaras told Reuters on Thursday that the ECB is very likely to pause raising interest rates at its next meeting and sees no need for more forceful responses.",
            "evidence_tier": "HARD_FACT",
            "paragraphs": ["The ECB is very likely to take a break from raising interest rates at its next meeting.", "Stournaras told Reuters on Thursday."],
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.35, "impact_level": "medium", "related_assets": ["SPX", "DXY", "US10Y"]},
        })
        self.assertEqual(rec_c30["evidence_tier"], "POLICY_GUIDANCE")
        # Enacted CB rate decision stays HARD_FACT
        self.assertEqual(infer_evidence_tier({
            "source": "Reuters",
            "title_en": "Seychelles Central Bank Holds Key Interest Rate at 1.75% for 1Q",
            "summary_en": "The central bank left its policy rate unchanged at 1.75%.",
        }), "HARD_FACT")
        # Weighing bill -> DEVELOPING_REPORT
        self.assertEqual(infer_evidence_tier({
            "source": "Reuters",
            "title_en": "Trump weighs AI chip export bill",
            "summary_en": "The White House is weighing restrictions on AI chip exports.",
            "evidence_tier": "HARD_FACT",
        }), "DEVELOPING_REPORT")

        # 3. Multi-scenario / 2027 cycle outlook -> is_market_actionable=False, sentiment_score=0.0, asset_sentiment=all 0.0
        for raw_out in (
            {
                "id": "57b31fca823a058c",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-24T05:00:17+00:00",
                "title_en": "What Could Knock the Global Economy Off Course in 2027?",
                "summary_en": "Bloomberg Economics has explored eight scenarios that could upend the global economy and markets in 2027.",
                "paragraphs": ["Bloomberg Economics explored eight scenarios.", "Global growth forecast 3.1%.", "Inflation projected at 3%."],
                "is_forecast_or_scenario": True,
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.65, "impact_level": "low", "related_assets": ["SPX", "BTC", "ETH"]},
            },
            {
                "id": "02a6c53bc7ae315e",
                "source": "CNBC",
                "raw_published_at": "2026-12-23T17:48:13+00:00",
                "title_en": "Bitcoin's four-year cycle faces a major test in 2027 as rate hikes, quantum concerns challenge institutional demand",
                "summary_en": "Bitcoin is heading toward consecutive annual losses. U.S. bitcoin ETFs faced $6.2 billion in outflows in November and another $1.92 billion in December to date.",
                "paragraphs": ["Bitcoin faces a major test in 2027.", "ETFs saw $6.2 billion in outflows."],
                "is_forecast_or_scenario": True,
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.65, "impact_level": "low", "related_assets": ["BTC", "ETH"]},
            },
        ):
            rec_out = build_okx_signal_record(raw_out)
            self.assertFalse(rec_out["is_market_actionable"])
            self.assertEqual(rec_out["sentiment"], "neutral")
            self.assertEqual(rec_out["sentiment_score"], 0.0)
            self.assertTrue(all(v == 0.0 for v in rec_out["asset_sentiment"].values()))

        # 4. c3cb946f67954e36: NOISE / yield_number_mismatch zeroes BOTH sentiment_score and asset_sentiment
        q_c3 = score_news_article({
            "source": "Barron's",
            "url": "https://www.barrons.com/articles/buy-bonds-2027-treasury-yields-stock-hedge-0d66a8c0",
            "title_en": "Why 2027 Is the Year to Buy Bonds Again: 5% Treasury Yields and Portfolio Protection",
            "paragraphs": ["The 10-year Treasury yield closed September north of 5.2%.", "I think it is the most interesting opportunity."] * 3,
        })
        rec_c3 = build_okx_signal_record({
            "id": "c3cb946f67954e36",
            "source": "Barron's",
            "url": "https://www.barrons.com/articles/buy-bonds-2027-treasury-yields-stock-hedge-0d66a8c0",
            "raw_published_at": "2026-12-23T16:48:00+00:00",
            "title_en": "Why 2027 Is the Year to Buy Bonds Again: 5% Treasury Yields and Portfolio Protection",
            "summary_en": "With the 10-year Treasury yield surging above 5.2% investors see a viable bond hedge.",
            "integrity_flags": ["summary_yield_number_mismatch:5.2%_vs_2.3%"],
            "quality_breakdown": q_c3["quality_breakdown"],
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.6, "impact_level": "medium", "related_assets": ["US10Y", "SPX"]},
        })
        self.assertEqual(rec_c3["evidence_tier"], "NOISE")
        self.assertFalse(rec_c3["is_market_actionable"])
        self.assertEqual(rec_c3["sentiment"], "neutral")
        self.assertEqual(rec_c3["sentiment_score"], 0.0)
        self.assertTrue(all(v == 0.0 for v in rec_c3["asset_sentiment"].values()))

        # 5. a1b4b921619618c0: Rhetorical question NEVER HARD_FACT + explicit bill_status & conflict guard
        rec_a1 = build_okx_signal_record({
            "id": "a1b4b921619618c0",
            "source": "Financial Times",
            "raw_published_at": "2026-12-24T01:04:15+00:00",
            "title_en": "Is this the end for Nvidia in China?",
            "summary_en": "A CBS News analysis found that Chinese companies disclosed half a billion dollars in deals for banned Nvidia chips over the past three years, prompting the U.S. Congress to pass new legislation tightening export controls.",
            "paragraphs": [
                "Chinese companies have inked deals in the past three years for banned Nvidia chips, a CBS News analysis found.",
                "New legislation, which awaits a signature from President Trump, would require companies like Nvidia to track chip locations.",
            ],
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "mixed", "sentiment_score": -0.2, "impact_level": "medium", "related_assets": ["SPX", "NDX"]},
        })
        self.assertNotEqual(rec_a1["evidence_tier"], "HARD_FACT")
        self.assertEqual(rec_a1["bill_status"], "passed_senate")

        b_weigh, b_fl = extract_bill_status(
            "Trump weighs AI chip export bill",
            "The move is prompting the U.S. Congress to pass new legislation.",
            ["The White House is weighing restrictions on AI chip exports in a proposed bill."],
        )
        self.assertEqual(b_weigh, "weighing")
        self.assertIn("bill_status_conflict", b_fl)

        b_enacted, _ = extract_bill_status(
            "President signs export control bill into law",
            "The export control bill was signed into law on Monday.",
            ["The legislation was signed into law after passing both chambers."],
        )
        self.assertEqual(b_enacted, "enacted")

    def test_24h_audit_hardening_regressions(self) -> None:
        from scripts.finance_news_pipeline import (
            _detect_bond_vs_tax_mismatch,
            _detect_injected_leader,
            _has_stale_month_reference,
            _strip_verbatim_title_paras,
            detect_summary_number_warnings,
            extract_primary_country,
            sanitize_zh_translation,
            split_primary_event_and_backdrop,
            verify_title_body_alignment,
        )
        from scripts.news_quality_scorer import is_strictly_economic_finance_article
        from crawlers.content_filters import clean_article_paragraphs

        # 1. Xi surname in English headline must NOT trigger false entity_injection
        bad_xi, r_xi = _detect_injected_leader(
            "Trump and Xi extend U.S.-China trade truce, with farmers and chips both held hostage",
            "President Donald Trump and President Xi Jinping agreed to extend the trade truce.",
            title_zh="特朗普与习近平将中美贸易休战延长六个月",
        )
        self.assertFalse(bad_xi, r_xi)

        # 2. Parenthesized stale dateline (Aug 21) and bare stale ordinal 'on the 14th'
        st_p, r_p = _has_stale_month_reference(
            "[BEIJING] China will roll out fiscal measures, Vice Finance Minister Liao Min said on Friday (Aug 21).",
            "2026-12-25T05:20:00+00:00",
        )
        self.assertTrue(st_p)
        self.assertIn("Aug 21", r_p)

        st_o, r_o = _has_stale_month_reference(
            "The sales tax reduction law was put to a vote on the 14th in a plenary session.",
            "2026-12-25T00:22:00+00:00",
        )
        self.assertTrue(st_o)
        self.assertIn("on_the_14", r_o)

        # 3. Bond sales vs consumption tax cross-article swap blocked
        bt_bad, bt_r = _detect_bond_vs_tax_mismatch(
            "Japan to Cut 2-Year Sales, Boost Retail Bonds For FY 2027",
            "The sales tax reduction law lowers the consumption tax rate on food and beverages from 8% to 1%.",
        )
        self.assertTrue(bt_bad)
        self.assertEqual(bt_r, "headline_thesis_mismatch:bond_vs_tax")
        ok_bt, _ = verify_title_body_alignment(
            "Japan to Cut 2-Year Sales, Boost Retail Bonds For FY 2027",
            ["The sales tax reduction law lowers the consumption tax rate on food and beverages from 8% to 1%."] * 3,
            pub_iso="2026-12-25T00:22:00+00:00",
        )
        self.assertFalse(ok_bt)

        # 4. /convert/, /news-release/, and humanitarian mosquito-net PR rejected
        self.assertFalse(is_strictly_economic_finance_article(
            "PEARL to EUR | Pearl to Euro Converter",
            "Live exchange rate",
            "https://www.theblock.co/convert/pearl-eur",
        )[0])
        self.assertFalse(is_strictly_economic_finance_article(
            "Plesio: Signing of the lock-up agreement postponed",
            "Restructuring update",
            "https://markets.businessinsider.com/news-release/2026/12/24/3427206/0/en/plesio",
        )[0])
        self.assertFalse(is_strictly_economic_finance_article(
            "Nigerian manufacturer delivers 1.2 million insecticide-treated nets under World Bank project",
            "Public health malaria elimination programme.",
            "https://africa.businessinsider.com/local/nets",
        )[0])

        # 5. GBP billion missing '亿' fixed + UK-listed firm takes country precedence over foreign bidder
        zh_gbp, fl_gbp = sanitize_zh_translation(
            "Imperial Brands 倾向于接受价值 302 英镑的收购标的",
            "Imperial Brands minded to recommend a £30.2 billion takeover approach from Altria and Japan Tobacco.",
            is_title=True,
        )
        self.assertIn("302亿英镑", zh_gbp)
        self.assertTrue(fl_gbp)
        self.assertEqual(
            extract_primary_country(
                "Watch Imperial Brands Minded to Accept Takeover Bid | The Pulse 12/24/2026",
                "Imperial Brands has told shareholders it is minded to recommend a £30.2 billion takeover approach from Altria and Japan Tobacco, one of the largest takeovers of a UK-listed firm.",
            ),
            "UK",
        )

        # 6. Strip 'Meanwhile, unrelated reports covered ... U.S. stocks ...' & Bloomberg sidebar headlines
        pes, mbn = split_primary_event_and_backdrop(
            "U.S. retail diesel dropped below $5 a gallon. Meanwhile, unrelated reports covered Nvidia, Bitcoin, and U.S. stocks closing higher."
        )
        self.assertEqual(pes, "U.S. retail diesel dropped below $5 a gallon.")
        self.assertEqual(mbn, "")
        cl_p = clean_article_paragraphs([
            "US retail diesel dropped below $5 a gallon for the first time since July.",
            "Jensen Huang Says Nvidia Created Succession Plan for Emergencies",
            "OpenAI Halts Experimental AI After Agents Pursue Own Goals",
            "Bitcoin Surges After Anthropic Research on Quantum Threat",
            "The nationwide average retail price slipped to $4.99 a gallon.",
            "--With assistance from Jack Wittels.",
            "Most Read from Bloomberg Businessweek",
            "Unrelated Feature Story Title",
        ])
        self.assertEqual(len(cl_p), 2)
        self.assertEqual(
            _strip_verbatim_title_paras(["Intro.", "Why a Normal Week Is Good News", "More text."], "Why a Normal Week Is Good News"),
            ["Intro.", "More text."],
        )
        # 7. Headline 'Oil Drops' with zero oil mentions in body emits warning
        w_oil = detect_summary_number_warnings(
            "Bitcoin rose above $48,000 on quantum research.",
            ["Bitcoin cleared $48,000 on Coinbase after cryptography notes were released."],
            title_en="Bitcoin Climbs Above $48,000 as Oil Drops, Quantum Concerns Ease",
        )
        self.assertIn("headline_oil_not_in_body", w_oil)

    def test_20261226_six_quality_remediations(self) -> None:
        from scripts.finance_news_pipeline import (
            assign_event_clusters,
            converge_sentiment_to_assets,
            is_tradable_signal_export,
            validate_related_assets,
        )
        from scripts.news_quality_scorer import score_news_article

        # 1. The Block retrospective / 12 biggest stories of 2026 (overrides hack/bear market verbs!)
        tb_raw = {
            "id": "4834038f7cd54ebf",
            "source": "The Block",
            "sector": "crypto",
            "raw_published_at": "2026-12-25T15:00:00+00:00",
            "url": "https://www.theblock.co/news/markets/2026-12-25-cryptos-12-biggest-stories-of-2026",
            "title_en": "Crypto's 12 biggest stories of 2026: From bitcoin's bear market to Strategy's BTC sales, tokenized stocks and the $6.3 billion Binance hack",
            "summary_en": "Reviewing 12 of the biggest crypto stories of 2026, highlighted by bitcoin's pullback from $126,000 down toward $40,000.",
            "paragraphs": ["There's always something going on in crypto.", "Bitcoin dropped toward $40,000 after the $6.3 billion hack."] * 6,
            "evidence_tier": "HARD_FACT",
            "event_cluster_id": "bitcoin_sell_buy",
            "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.75, "impact_level": "high", "related_assets": ["BTC", "ETH"]},
            "asset_sentiment_engine": "v2",
            "asset_sentiment": {"OIL": 0.0, "GOLD": 0.0, "DXY": 0.0, "US10Y": 0.0, "SPX": 0.0, "BTC": -0.85, "ETH": -0.8},
        }
        tb_rec = build_okx_signal_record(tb_raw)
        self.assertTrue(tb_rec["is_retrospective_or_roundup"])
        self.assertEqual(tb_rec["evidence_tier"], "NOISE")
        self.assertEqual(tb_rec["impact_level"], "low")
        self.assertFalse(tb_rec["is_market_actionable"])
        self.assertEqual(tb_rec["sentiment"], "neutral")
        self.assertEqual(tb_rec["sentiment_score"], 0.0)
        self.assertTrue(all(v == 0.0 for v in tb_rec["asset_sentiment"].values()))
        self.assertTrue(tb_rec["event_cluster_id"].startswith("singleton_"))
        self.assertLessEqual(tb_rec["quality_score"], 45.0)
        self.assertEqual(tb_rec["tradability_score"], 0.0)
        self.assertIn("quality_breakdown", tb_rec)
        self.assertFalse(is_tradable_signal_export(tb_rec))

        # 2. Non-market human-interest anecdote / ranking trivia / demographic trend
        fortune_bio = build_okx_signal_record({
            "id": "715e6301f857a6f7",
            "source": "Fortune",
            "sector": "macro",
            "raw_published_at": "2026-12-25T16:00:00+00:00",
            "title_en": "Billionaire behind $12.5 billion BlackRock deal has hunted 50 years for the Harvard worker who helped him",
            "summary_en": "Billionaire Adebayo Ogunlesi shared in an interview that he is still searching for the Harvard Business School assistant who helped him submit a late application 50 years ago.",
            "paragraphs": ["About 50 years ago, an assistant accepted his application."] * 8,
            "market_impact_en": "This news is a biographical anecdote and has no direct financial impact on current market pricing.",
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["SPX"]},
        })
        self.assertTrue(fortune_bio["is_non_market_story"])
        self.assertEqual(fortune_bio["evidence_tier"], "NOISE")
        self.assertFalse(fortune_bio["is_market_actionable"])
        self.assertLessEqual(fortune_bio["quality_score"], 45.0)
        self.assertFalse(is_tradable_signal_export(fortune_bio))

        bi_top10 = build_okx_signal_record({
            "id": "9262dfd47b48d7a9",
            "source": "Business Insider",
            "sector": "macro",
            "raw_published_at": "2026-12-25T17:00:00+00:00",
            "title_en": "Top 10 African countries with the lowest debt to the IMF in December 2026",
            "summary_en": "As of 2026, Nigeria appears on the IMF's list of countries with no outstanding loans.",
            "paragraphs": ["African countries with little or no IMF debt have greater flexibility."] * 8,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["OIL", "CNH"]},
        })
        self.assertTrue(bi_top10["is_retrospective_or_roundup"])
        self.assertTrue(bi_top10["is_non_market_story"])
        self.assertEqual(bi_top10["evidence_tier"], "NOISE")
        self.assertFalse(bi_top10["is_market_actionable"])
        self.assertEqual(bi_top10["related_assets"], [])
        self.assertFalse(is_tradable_signal_export(bi_top10))

        fortune_demo = build_okx_signal_record({
            "id": "e67694dbf47963d4",
            "source": "Fortune",
            "sector": "macro",
            "raw_published_at": "2026-12-25T18:00:00+00:00",
            "title_en": "Millennials are leapfrogging Gen X in the housing market—the score is 921,666 to 214,458",
            "summary_en": "Millennials added 921,666 homeowner households between 2025 and 2026, outpacing Gen X's 214,458.",
            "paragraphs": ["Generation X was supposed to succeed boomers. Homeownership rose to 56.9% from 54.8%."] * 10,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.05, "impact_level": "low", "related_assets": ["SPX"]},
        })
        self.assertTrue(fortune_demo["is_non_market_story"])
        self.assertEqual(fortune_demo["evidence_tier"], "NOISE")
        self.assertFalse(fortune_demo["is_market_actionable"])
        self.assertEqual(fortune_demo["sentiment_score"], 0.0)
        self.assertLessEqual(fortune_demo["quality_score"], 45.0)
        self.assertFalse(is_tradable_signal_export(fortune_demo))

        # 3. Evidence tier alignment: preview/wrap -> PRICE_RECAP (0 sentiment); China fiscal -> POLICY_GUIDANCE; Amazon talks -> DEVELOPING_REPORT
        reuters_eye = build_okx_signal_record({
            "id": "4b6c967de3a1e3d7",
            "source": "Reuters",
            "sector": "macro",
            "raw_published_at": "2026-12-25T14:00:00+00:00",
            "url": "https://www.reuters.com/business/wall-st-week-ahead-investors-eye-fed-minutes-close-out-volatile-us-stocks-year-2026-12-24",
            "title_en": "Investors eye Fed minutes to close out volatile US stocks year",
            "summary_en": "Investors will close out a turbulent year for US stocks next week by scrutinizing minutes from the latest Federal Reserve meeting.",
            "paragraphs": ["Investors will scrutinize minutes next week."] * 6,
            "evidence_tier": "POLICY_GUIDANCE",
            "trading_signals": {"sentiment": "mixed", "sentiment_score": 0.05, "impact_level": "medium", "related_assets": ["SPX", "NDX", "US10Y", "DXY"]},
            "asset_sentiment_engine": "v2",
            "asset_sentiment": {"OIL": 0.0, "GOLD": 0.0, "DXY": 0.1, "US10Y": -0.1, "SPX": 0.2, "BTC": 0.0, "ETH": 0.0},
        })
        self.assertIn(reuters_eye["evidence_tier"], ("POLICY_GUIDANCE", "DEVELOPING_REPORT"))
        self.assertNotEqual(reuters_eye["evidence_tier"], "PRICE_RECAP")
        self.assertFalse(reuters_eye["is_market_actionable"])
        self.assertEqual(reuters_eye["sentiment_score"], 0.0)
        self.assertTrue(all(v == 0.0 for v in reuters_eye["asset_sentiment"].values()))

        reuters_cn = build_okx_signal_record({
            "id": "ac74fd89812288f6",
            "source": "Reuters",
            "sector": "macro",
            "raw_published_at": "2026-12-25T13:00:00+00:00",
            "title_en": "China plans to boost spending next year to prop up economy",
            "summary_en": "China's finance ministry plans to increase spending in 2027 to provide strong support for economic growth, following a two-day fiscal work conference.",
            "paragraphs": ["China's finance ministry plans to increase spending in 2027 to provide \"strong support\" for economic growth."] * 5,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.35, "impact_level": "medium", "related_assets": ["SPX", "BTC", "ETH", "OIL", "GOLD"]},
        })
        self.assertEqual(reuters_cn["evidence_tier"], "POLICY_GUIDANCE")
        # 4. Quality/materiality inversion fixed: China fiscal policy materiality far outranks Fortune anecdotes
        self.assertGreater(reuters_cn["quality_score"], fortune_demo["quality_score"])
        self.assertGreater(reuters_cn["quality_score"], fortune_bio["quality_score"])
        self.assertGreater(reuters_cn["event_materiality"], fortune_demo["event_materiality"])
        self.assertGreater(reuters_cn["tradability_score"], fortune_bio["tradability_score"])

        ft_amz = build_okx_signal_record({
            "id": "5b4c6c00936fa5e9",
            "source": "Financial Times",
            "sector": "markets",
            "raw_published_at": "2026-12-25T12:00:00+00:00",
            "title_en": "Amazon opens door to AI shopping assistants despite ad revenue threat",
            "summary_en": "Amazon is in discussions with OpenAI and Meta Platforms. No final agreements have been reached.",
            "paragraphs": ["Amazon is in discussions with OpenAI and Meta."] * 4,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "medium", "related_assets": ["SPX", "NDX"]},
        })
        self.assertEqual(ft_amz["evidence_tier"], "DEVELOPING_REPORT")
        self.assertEqual(ft_amz["related_assets"], ["NDX"])

        # 5. Thailand AI trade deficit: NO hallucinated OIL -> NDX; refinery scalar convergence; deals/watch excluded
        th_assets = validate_related_assets(
            ["OIL"],
            "Thailand’s Trade Deficit, Import Growth Hit Records on AI Boom",
            "Driven by the global AI investment boom, Thailand's trade deficit widened to a record $14.8 billion with electronics supply chain and data center buildout.",
        )
        self.assertNotIn("OIL", th_assets)
        self.assertIn("NDX", th_assets)

        c_s, c_v, c_fl = converge_sentiment_to_assets(
            "bullish",
            0.40,
            {"OIL": 0.10, "GOLD": 0.0, "DXY": 0.0, "US10Y": 0.0, "SPX": 0.0, "BTC": 0.0, "ETH": 0.0},
            evidence_tier="DEVELOPING_REPORT",
            is_actionable=True,
        )
        self.assertEqual(c_s, "neutral")
        self.assertEqual(c_v, 0.10)
        self.assertIn("sentiment_converged_to_asset_max", c_fl)

        # 6. Cluster isolation + export filtering of deals & watch stubs
        cl_items = [tb_raw]
        assign_event_clusters(cl_items)
        self.assertTrue(cl_items[0]["event_cluster_id"].startswith("singleton_"))
        self.assertFalse(is_tradable_signal_export({"sector": "deals", "evidence_tier": "HARD_FACT"}))
        self.assertFalse(is_tradable_signal_export({"sector": "commodities", "evidence_tier": "NOISE", "is_opinion_or_video": True}))
        self.assertTrue(score_news_article(reuters_cn)["quality_breakdown"]["tradability_score"] > 50.0)

    def test_p1_p2_scale_scalar_country_actionability_vaults_and_event_time(self) -> None:
        from collections import Counter
        from scripts.finance_news_pipeline import (
            ASSET_SENTIMENT_CONVENTION,
            assign_event_clusters,
            build_okx_signal_record,
            extract_event_time_utc,
            extract_issuer_entity,
            extract_primary_country,
            sanitize_zh_translation,
        )
        from scripts.news_quality_scorer import score_news_article

        # Top-level scalar convention must explicitly declare primary_asset_price_direction
        self.assertEqual(ASSET_SENTIMENT_CONVENTION.get("scalar_sentiment"), "primary_asset_price_direction")
        self.assertIn("related_assets[0]", ASSET_SENTIMENT_CONVENTION.get("scalar_sentiment_definition", ""))

        # Case 1: 53d46b8a281c (Dangote Kenya refinery: 700,000 barrels -> 70万桶, primary_country == KE)
        zh_fixed, zh_fl = sanitize_zh_translation(
            "该工业综合体设计日加工原油7万桶，并有望创造6万个就业岗位。",
            "Kenya projects that Dangote's $16 billion refinery could increase annual FDI to $7.2 billion. The industrial complex is designed to process 700,000 barrels of crude oil daily and create 60,000 jobs.",
        )
        self.assertIn("70万桶", zh_fixed)
        self.assertNotIn("7万桶", zh_fixed)
        self.assertIn("6万个", zh_fixed)
        self.assertTrue(any(f.startswith("zh_scale_fixed:") for f in zh_fl))
        self.assertEqual(
            extract_primary_country(
                "Africa’s richest man’s $16 billion refinery could more than double East African nation’s annual foreign investment to $7.2 billion",
                "Kenya projects that Dangote's $16 billion refinery could increase annual foreign direct investment to $7.2 billion.",
                ["The refinery, located in Kenya’s coastal Lamu County, represents Dangote’s largest refining venture outside Nigeria."],
            ),
            "KE",
        )
        # Also verify 70 million / 60 million scale correction (46ec4434fb3d)
        zh_m_fix, zh_m_fl = sanitize_zh_translation(
            "这些投资账户旨在为超过700万名儿童建立，目前仍有约60万个账户等待家长认领。",
            "The investment accounts were established for more than 70 million kids, with roughly 60 million still waiting for parents to claim them.",
        )
        self.assertIn("7000万名儿童", zh_m_fix)
        self.assertIn("6000万", zh_m_fix)
        self.assertTrue(zh_m_fl)

        # Case 2 & 3: 691153dd1328 (Nikkei LNG recovery) & f08e6c9be4c0 (WSJ Middle East shipping risk)
        rec_lng = build_okx_signal_record({
            "id": "691153dd1328c056",
            "source": "Nikkei Asia",
            "sector": "commodities",
            "raw_published_at": "2026-12-27T02:00:00+00:00",
            "title_en": "Middle East LNG shipping recovers to 50% of precrisis level",
            "summary_en": "Global energy supplies are recovering from bottlenecks triggered by the Middle East crisis, with crude oil and LNG transiting the Strait of Hormuz. Qatar's production site is ramping up supplies.",
            "paragraphs": ["TOKYO -- Global energy supplies are recovering from the bottleneck triggered by the Middle East crisis."] * 4,
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.35, "impact_level": "medium", "related_assets": ["OIL"]},
            "asset_sentiment_engine": "v2",
            "asset_sentiment": {"OIL": -0.30, "GOLD": -0.10, "DXY": 0.0, "US10Y": 0.0, "SPX": 0.10, "BTC": 0.10, "ETH": 0.10},
        })
        self.assertIn(rec_lng["primary_country"], ("QA", "ME", "GLOBAL"))
        self.assertNotEqual(rec_lng["primary_country"], "JP")
        self.assertEqual(rec_lng["sentiment"], "bearish")
        self.assertLess(rec_lng["sentiment_score"], 0.0)
        self.assertIn("scalar_sentiment_aligned_to_primary_asset", rec_lng["integrity_flags"])

        rec_wsj_oil = build_okx_signal_record({
            "id": "f08e6c9be4c0092b",
            "source": "Wall Street Journal",
            "sector": "commodities",
            "raw_published_at": "2026-12-27T03:00:00+00:00",
            "title_en": "Oil Prices Rise as Middle East Shipping Risks Escalate",
            "summary_en": "Oil prices rose Tuesday as mounting security risks in Middle Eastern waters and escalating tensions raised fears of supply disruptions.",
            "paragraphs": ["Oil prices rose Tuesday, with Brent crude holding above $90 a barrel as investors weighed mounting security risks in Middle Eastern waters."] * 5,
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.65, "impact_level": "high", "related_assets": ["OIL"]},
            "asset_sentiment_engine": "v2",
            "asset_sentiment": {"OIL": 0.80, "GOLD": 0.30, "DXY": 0.10, "US10Y": -0.10, "SPX": -0.20, "BTC": -0.10, "ETH": -0.10},
        })
        self.assertIn(rec_wsj_oil["primary_country"], ("ME", "IR", "GLOBAL"))
        self.assertNotEqual(rec_wsj_oil["primary_country"], "US")
        self.assertEqual(rec_wsj_oil["sentiment"], "bullish")
        self.assertGreater(rec_wsj_oil["sentiment_score"], 0.0)

        # Tradability weight sanity: Middle East shipping risk must outrank Thailand trade deficit
        th_q = score_news_article({
            "source": "Bloomberg",
            "title_en": "Thailand’s Trade Deficit, Import Growth Hit Records on AI Boom",
            "summary_en": "Driven by the global AI investment boom, Thailand's trade deficit widened to a record $14.8 billion in November.",
            "paragraphs": ["Driven by the global AI investment boom, Thailand's trade deficit widened to a record $14.8 billion."] * 6,
        })
        self.assertGreater(rec_wsj_oil["tradability_score"], th_q["quality_breakdown"]["tradability_score"])

        # Case 4: Actionability & stub gating (6805553b343a, 16493c451129, 46ec4434fb3d, 4b6c967de3a1, f136fa6fc845)
        rec_af = build_okx_signal_record({
            "id": "6805553b343aac45",
            "source": "Business Insider",
            "sector": "macro",
            "raw_published_at": "2026-12-26T10:00:00+00:00",
            "title_en": "10 African countries with the weakest currencies at the end of 2026",
            "summary_en": "This article reviews the 10 African countries with the weakest currencies at the end of 2026.",
            "market_impact_en": "This article is a macro retrospective review and listicle, providing no direct actionable trading impact for major financial or crypto markets.",
            "paragraphs": ["A weakening domestic currency makes imported goods more expensive."] * 5,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["DXY"]},
        })
        self.assertTrue(rec_af["is_retrospective_or_roundup"])
        self.assertFalse(rec_af["is_market_actionable"])
        self.assertNotEqual(rec_af["evidence_tier"], "HARD_FACT")

        rec_syz = build_okx_signal_record({
            "id": "16493c4511293b5c",
            "source": "CNBC",
            "sector": "macro",
            "raw_published_at": "2026-12-26T10:00:00+00:00",
            "title_en": "An AI attack on a central bank and UBS in Miami? One bank’s 10 wild predictions for 2027",
            "summary_en": "Swiss private bank Syz Group released 10 wild market predictions for 2027.",
            "market_impact_en": "These long-term speculative and tail-risk predictions are thought experiments that currently have negligible direct impact on short-term crypto or macro markets.",
            "paragraphs": ["The tongue-in-cheek list also posits a humanoid robot."] * 5,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["BTC"]},
        })
        self.assertTrue(rec_syz["is_forecast_or_scenario"])
        self.assertFalse(rec_syz["is_market_actionable"])
        self.assertNotEqual(rec_syz["evidence_tier"], "HARD_FACT")

        rec_trump = build_okx_signal_record({
            "id": "46ec4434fb3d5e42",
            "source": "Fortune",
            "sector": "macro",
            "raw_published_at": "2026-12-26T12:00:00+00:00",
            "title_en": "1 million Trump Accounts were claimed in one day after Elon Musk and SpaceX’s $2.8 billion gift, Treasury says",
            "summary_en": "The Treasury Department said 1 million Trump Accounts were claimed in a single day.",
            "market_impact_en": "This is a targeted fiscal and child investment account event with no direct material impact on macro markets, interest rates, or crypto trends.",
            "paragraphs": ["The Treasury Department said 1 million accounts were claimed."] * 5,
            "evidence_tier": "HARD_FACT",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["US10Y"]},
        })
        self.assertFalse(rec_trump["is_market_actionable"])
        self.assertNotEqual(rec_trump["evidence_tier"], "HARD_FACT")
        self.assertEqual(rec_trump["issuer_entity"], "U.S. Treasury")

        rec_conv = build_okx_signal_record({
            "id": "f136fa6fc845f559",
            "source": "The Block",
            "url": "https://www.theblock.co/convert/eurcv-eur",
            "title_en": "EURCV to EUR | EUR CoinVertible to Euro Converter",
            "summary_en": "EURCV to EUR live exchange rate.",
            "paragraphs": ["1 EUR CoinVertible converts to 1.06 Tether."] * 3,
            "is_price_stub": False,
            "is_market_actionable": True,
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["EUR"]},
        })
        self.assertTrue(rec_conv["is_price_stub"])
        self.assertFalse(rec_conv["is_market_actionable"])

        # Case 5: Vault entity isolation (6b47185764b4 & 688d914163aa) + <= 1 lead per cluster
        vaults = [
            {
                "id": "6b47185764b40c86",
                "source": "The Block",
                "url": "https://www.theblock.co/ratings/vaults/wintermute-usdt-select-eth",
                "raw_published_at": "2026-12-26T12:00:00+00:00",
                "title_en": "Wintermute USDT Select on Ethereum Risk Rating: Grade A",
                "summary_en": "Wintermute USDT Select risk rating Grade A.",
                "paragraphs": ["USDT peg, underlying asset"] * 3,
                "quality_score": 44.4,
                "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["ETH"]},
            },
            {
                "id": "688d914163aaebcf",
                "source": "The Block",
                "url": "https://www.theblock.co/ratings/vaults/evk-vault-epyusd-6-eth",
                "raw_published_at": "2026-12-26T12:05:00+00:00",
                "title_en": "EVK Vault ePYUSD-6 on Ethereum Risk Rating: Grade A-",
                "summary_en": "EVK Vault ePYUSD-6 risk rating Grade A-.",
                "paragraphs": ["PYUSD peg, underlying asset"] * 3,
                "quality_score": 29.4,
                "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": ["ETH"]},
            },
        ]
        assign_event_clusters(vaults)
        self.assertNotEqual(vaults[0]["event_cluster_id"], vaults[1]["event_cluster_id"])
        lead_counts = Counter(v["event_cluster_id"] for v in vaults if v.get("is_cluster_lead"))
        self.assertTrue(all(c <= 1 for c in lead_counts.values()))

        # Case 6: a9206014171e stale background citation date (>7d before pub_iso)
        evt_crea = extract_event_time_utc(
            "Russian LNG Rushes to Make It to EU Before Looming Import Ban",
            [
                "Russia's fossil fuel exports shrank to a wartime low in November as EU buyers rushed for Russian LNG before a ban.",
                "Russia's fossil fuel exports shrank to a wartime low in November, the Centre for Research on Energy and Clean Air (CREA) said on December 11.",
            ],
            "2026-12-26T13:49:43+00:00",
        )
        self.assertEqual(evt_crea, "")

        # Optional P2: relaxed issuer_entity checks
        self.assertEqual(
            extract_issuer_entity({
                "title_en": "China plans to boost spending next year to prop up economy",
                "summary_en": "China's finance ministry plans to increase spending in 2027.",
                "paragraphs": ["China's finance ministry plans to increase spending in 2027."],
                "primary_country": "CN",
            }),
            "China Finance Ministry",
        )
        self.assertEqual(
            extract_issuer_entity({
                "title_en": "Thailand’s Trade Deficit Hit Records",
                "summary_en": "Thailand's Commerce Ministry data showed imports surging.",
                "paragraphs": ["Commerce Ministry data showed imports surging."],
                "primary_country": "TH",
            }),
            "Thailand Commerce Ministry",
        )

    def test_okx_export_five_issues_20261228(self) -> None:
        import json
        import tempfile
        from datetime import datetime, timedelta, timezone
        from pathlib import Path
        from unittest.mock import patch

        from scripts.finance_local_feed import load_finance_signals, sync_finance_signals
        from scripts.finance_news_pipeline import (
            MIN_TRADABLE_QUALITY_SCORE,
            SCHEMA_VERSION,
            ASSET_SENTIMENT_CONVENTION,
            assign_event_clusters,
            build_okx_signal_record,
            is_section_index_or_hub_page,
            is_tradable_signal_export,
        )
        from scripts.news_quality_scorer import OFFICIAL_POLICY_SIGNIFICANCE_RE, score_news_article

        # 1. Negative controls (travel review, hub page, stock-pick listicle, dividend pitch, annual recap)
        emirates = {
            "id": "6320e651483d",
            "source": "Business Insider",
            "url": "https://www.businessinsider.com/flew-emirates-premium-economy-cabin-review-long-haul-2026-11",
            "raw_published_at": "2026-12-27T10:27:01+00:00",
            "title_en": "I flew 28 hours in Emirates' premium economy cabin, review",
            "summary_en": "As this is a biographical travel review, it carries no macro-financial or trading significance.",
            "paragraphs": [
                "The author paid $4,200 per person for multi-city tickets between Australia and the Middle East.",
                "Seat pitch, dining, and cabin lighting were evaluated across long-haul Airbus A380 routes.",
                "The flight was comfortable overall for leisure travel.",
            ],
            "ai_analysis": {
                "market_impact_en": "This is a personal travel review with no relevance to macroeconomics, interest rates, foreign exchange, or crypto markets, and carries zero financial market impact."
            },
            "sector": "macro",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "low", "related_assets": []},
        }
        s_em = build_okx_signal_record(emirates)
        self.assertTrue(s_em["is_non_market_story"])
        self.assertFalse(s_em["is_market_actionable"])
        self.assertEqual(s_em["evidence_tier"], "NOISE")
        self.assertFalse(is_tradable_signal_export(s_em))

        hub_page = {
            "id": "de8d889de072",
            "source": "Bloomberg",
            "url": "https://www.bloomberg.com/fixed-income",
            "raw_published_at": "2026-12-27T21:19:03+00:00",
            "title_en": "All Fixed Income Insights",
            "summary_en": "Fixed income insights and credit spread coverage across global bond markets.",
            "paragraphs": ["Bond yields climbed.", "Credit spreads widened.", "Treasury auctions drew demand."],
            "sector": "rates_fx",
            "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.35, "impact_level": "medium", "related_assets": ["US10Y", "DXY"]},
        }
        self.assertTrue(is_section_index_or_hub_page(hub_page["title_en"], hub_page["url"]))
        s_hub = build_okx_signal_record(hub_page)
        self.assertTrue(s_hub["is_watch_stub"])
        self.assertFalse(s_hub["is_market_actionable"])
        self.assertEqual(s_hub["evidence_tier"], "NOISE")
        self.assertFalse(is_tradable_signal_export(s_hub))

        stock_list = {
            "id": "cf4b36b455fa",
            "source": "Business Insider",
            "url": "https://www.businessinsider.com/9-tech-stocks-to-buy-2026-12",
            "raw_published_at": "2026-12-27T10:30:00+00:00",
            "title_en": "9 tech stocks to buy as AI enters a 'make-or-break year'",
            "summary_en": "An analyst shares nine software and semiconductor stock picks for next year.",
            "paragraphs": ["Analysts highlighted nine names.", "Valuations vary widely.", "Earnings remain key."],
            "sector": "markets",
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.4, "impact_level": "low", "related_assets": ["SPX"]},
        }
        q_sl = score_news_article(stock_list)
        self.assertTrue(q_sl["quality_breakdown"]["metrics"]["is_opinion_or_video"])
        s_sl = build_okx_signal_record(stock_list)
        self.assertFalse(s_sl["is_market_actionable"])
        self.assertFalse(is_tradable_signal_export(s_sl))

        div_pitch = {
            "id": "c7e25ff111e4",
            "source": "Barron's",
            "url": "https://www.barrons.com/articles/asset-manager-dividend-yield-bargain-2026",
            "raw_published_at": "2026-12-26T18:00:00+00:00",
            "title_en": "This Asset Manager Has an 11% Dividend Yield—and Looks Like a Bargain",
            "summary_en": "A fund manager explains why this stock's dividend payout looks attractive.",
            "paragraphs": ["Shares yield 11%.", "Management defended the payout.", "Income investors remain cautious."],
            "sector": "markets",
            "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.25, "impact_level": "low", "related_assets": ["SPX"]},
        }
        self.assertTrue(score_news_article(div_pitch)["quality_breakdown"]["metrics"]["is_opinion_or_video"])

        ft_recap = {
            "id": "4fbf458850c5",
            "source": "Financial Times",
            "url": "https://www.ft.com/content/688da54d-66e7-4abe-8309-915ecbc58cbc",
            "raw_published_at": "2026-12-27T05:00:20+00:00",
            "title_en": "Wall Street’s value stocks beat growth by widest margin in decades",
            "summary_en": "US value stocks are on track to record their strongest annual performance relative to growth stocks since the dot-com crash.",
            "paragraphs": ["Value gained 21.8% while growth declined 4.5%.", "Rotation favored banks and energy.", "Investors reassessed tech multiples."],
            "sector": "markets",
            "trading_signals": {"sentiment": "neutral", "sentiment_score": 0.0, "impact_level": "medium", "related_assets": ["SPX", "NDX"]},
        }
        s_ft = build_okx_signal_record(ft_recap)
        self.assertTrue(s_ft["is_retrospective_or_roundup"])
        self.assertFalse(s_ft["is_market_actionable"])
        self.assertFalse(is_tradable_signal_export(s_ft))

        # Policy distinction: China market stabilization is NOT conflated with retail stock-pick listicles
        cn_policy_title = "China’s Stock Market Group Calls for Coordinated Support: Report"
        cn_policy_summary = "Beijing called on state-backed national team investors and Central Huijin Investment to stabilize domestic A-shares."
        self.assertTrue(bool(OFFICIAL_POLICY_SIGNIFICANCE_RE.search(f"{cn_policy_title} {cn_policy_summary}")))

        # 2. tradable_only strict contract (must reject non-actionable & quality_score < 60)
        self.assertEqual(MIN_TRADABLE_QUALITY_SCORE, 60.0)
        self.assertFalse(is_tradable_signal_export({"id": "t1", "is_market_actionable": False, "quality_score": 82.0, "evidence_tier": "HARD_FACT"}))
        self.assertFalse(is_tradable_signal_export({"id": "t2", "is_market_actionable": True, "quality_score": 54.5, "evidence_tier": "HARD_FACT"}))

        # Positive controls: BOJ, export controls, OIL supply risk, BTC ETF inflow, exchange hack
        positives = [
            {
                "id": "2ef2644c3892",
                "source": "Reuters",
                "raw_published_at": "2026-12-28T02:15:00+00:00",
                "title_en": "Bank of Japan debated inflationary impact of weak yen, December summary shows",
                "summary_en": "A summary of opinions from the Bank of Japan's December meeting showed policymakers debated the inflationary impact of a weak yen, with one board member calling currency moves a key factor for domestic prices.",
                "paragraphs": ["BOJ board members discussed weak yen inflation.", "Rate hike odds rose.", "JGB yields climbed."],
                "ai_analysis": {"market_impact_en": "Hawkish signals from the BOJ supporting further rate hikes provide upward pressure on Japanese government bond yields and support the yen, putting downward pressure on USD/JPY."},
                "quality_score": 83.9,
                "sector": "rates_fx",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.2, "impact_level": "medium", "related_assets": ["DXY"]},
            },
            {
                "id": "b387470bfefd",
                "source": "Financial Times",
                "raw_published_at": "2026-12-27T23:30:00+00:00",
                "title_en": "Trump says China export controls bill will become law without his signature",
                "summary_en": "The U.S. export controls bill targeting AI chips sent to China will become law.",
                "paragraphs": ["The White House confirmed the export controls bill will become law.", "Chipmakers face new restrictions.", "Tech stocks declined."],
                "ai_analysis": {"market_impact_en": "Tighter chip export controls weigh on SPX and risk assets."},
                "quality_score": 74.1,
                "sector": "macro",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.45, "impact_level": "high", "related_assets": ["SPX", "BTC"]},
            },
            {
                "id": "f08e6c9be4c0",
                "source": "Wall Street Journal",
                "raw_published_at": "2026-12-27T02:45:00+00:00",
                "title_en": "Oil Prices Rise as Middle East Shipping Risks Escalate",
                "summary_en": "Crude oil climbed after fresh attacks raised shipping risks in the Strait of Hormuz.",
                "paragraphs": ["Tanker insurers raised rates.", "Brent crude rose 2.4%.", "Shipping disruptions escalated."],
                "ai_analysis": {"market_impact_en": "Middle East supply risks lift crude oil prices and pressure risk assets."},
                "quality_score": 83.3,
                "sector": "commodities",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.65, "impact_level": "high", "related_assets": ["OIL", "SPX"]},
            },
            {
                "id": "66390204c295",
                "source": "The Block",
                "raw_published_at": "2026-12-27T18:55:00+00:00",
                "title_en": "Bitcoin ETFs see $282 million Christmas Eve rebound while Zcash surges",
                "summary_en": "Spot Bitcoin ETFs logged $282 million in net inflows on Christmas Eve.",
                "paragraphs": ["Spot Bitcoin ETFs added $282 million in net inflows.", "Institutional demand rebounded.", "BTC held firm."],
                "ai_analysis": {"market_impact_en": "Net ETF inflows support BTC prices and crypto sentiment."},
                "quality_score": 72.9,
                "sector": "crypto",
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.45, "impact_level": "medium", "crypto_relevance": 1.0, "related_assets": ["BTC"]},
            },
            {
                "id": "hack_pos_1",
                "source": "The Block",
                "raw_published_at": "2026-12-28T03:00:00+00:00",
                "title_en": "Major crypto exchange hacked for $120 million in hot wallet exploit",
                "summary_en": "Security researchers confirmed $120 million drained from exchange hot wallets.",
                "paragraphs": ["The exchange halted withdrawals.", "On-chain trackers flagged the exploit.", "BTC dipped on the news."],
                "ai_analysis": {"market_impact_en": "Major exchange hack weighs on BTC and ETH prices short term."},
                "quality_score": 79.0,
                "sector": "crypto",
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.55, "impact_level": "high", "crypto_relevance": 1.0, "related_assets": ["BTC", "ETH"]},
            },
        ]
        for p_item in positives:
            sig_p = build_okx_signal_record(p_item)
            self.assertTrue(sig_p["is_market_actionable"], f"Expected actionable for {p_item['id']}")
            self.assertTrue(is_tradable_signal_export(sig_p), f"Expected tradable export for {p_item['id']}")

        # 3. Crypto subtopic anti-overmerge in Tier-2 clustering
        crypto_pair = [
            {
                "id": "btc_price_old",
                "source": "Bloomberg",
                "raw_published_at": "2026-12-24T11:13:44+00:00",
                "title_en": "Bitcoin Climbs Above $48,000 as Oil Drops, Quantum Concerns Ease",
                "summary_en": "Bitcoin rose above $48,000 as crude retreated.",
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "crypto",
                "quality_score": 78.0,
                "trading_signals": {"sentiment": "bullish", "sentiment_score": 0.4, "impact_level": "medium", "related_assets": ["BTC"]},
            },
            {
                "id": "2c723ea0ae75",
                "source": "The Block",
                "raw_published_at": "2026-12-27T16:20:35-05:00",
                "title_en": "Bitcoin mining difficulty drops 5.9%, making 2026 its first down year ever",
                "summary_en": "Bitcoin's mining difficulty dropped 5.94% to 126.67 trillion.",
                "paragraphs": ["p1", "p2", "p3"],
                "sector": "crypto",
                "quality_score": 84.9,
                "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.2, "impact_level": "medium", "related_assets": ["BTC"]},
            },
        ]
        assign_event_clusters(crypto_pair)
        self.assertNotEqual(crypto_pair[0]["event_cluster_id"], crypto_pair[1]["event_cluster_id"])
        self.assertTrue(crypto_pair[1]["is_cluster_lead"])

        # 5. DXY sign inversion fix on "strong dollar ... weigh on non-USD currencies"
        reuters_fx = {
            "id": "8c475999a549",
            "source": "Reuters",
            "raw_published_at": "2026-12-28T01:56:28+00:00",
            "title_en": "Euro set for worst year since 2015; yen on intervention watch",
            "summary_en": "The dollar index held steady at 106.13, heading for its best year since 2022.",
            "paragraphs": ["The dollar index stood at 106.13.", "Yen hovered near intervention levels.", "Euro slid 8.9% this year."],
            "ai_analysis": {
                "market_impact_en": "A strong dollar and Federal Reserve rate-hike expectations continue to weigh on non-USD currencies, while intervention risks for the yen require close monitoring for potential FX volatility. Macro currency dynamics maintain a neutral to slightly dampening liquidity transmission to crypto assets like BTC and ETH."
            },
            "quality_score": 84.9,
            "sector": "rates_fx",
            "trading_signals": {"sentiment": "bearish", "sentiment_score": -0.36, "impact_level": "medium", "related_assets": ["DXY"]},
        }
        s_fx = build_okx_signal_record(reuters_fx)
        self.assertGreater(s_fx["asset_sentiment"]["DXY"], 0.0)
        self.assertGreater(s_fx["sentiment_score"], 0.0)
        self.assertEqual(s_fx["sentiment"], "bullish")

        # 4. sync_finance_signals() must prune >24h stale cached signals & record producer metadata
        now = datetime.now(timezone.utc)
        fresh_ts = (now - timedelta(hours=2)).isoformat()
        stale_ts = (now - timedelta(hours=36)).isoformat()
        with tempfile.TemporaryDirectory() as td:
            sig_path = Path(td) / "local_okx_signals.json"
            shared_path = Path(td) / "finance_signals_feed.json"
            state_path = Path(td) / "local_okx_state.json"
            sig_path.write_text(json.dumps({
                "schema_version": SCHEMA_VERSION,
                "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
                "updated_at": stale_ts,
                "signals": [{"id": "stale_old_1", "published_at": stale_ts, "quality_score": 80.0, "is_market_actionable": True, "evidence_tier": "HARD_FACT"}],
            }), encoding="utf-8")
            cloud_doc = {
                "schema_version": SCHEMA_VERSION,
                "asset_sentiment_convention": ASSET_SENTIMENT_CONVENTION,
                "updated_at": now.isoformat(),
                "push_window_hours": 24,
                "filtered_out_count": 3,
                "tradable_only": True,
                "signals": [
                    {
                        "id": "fresh_ok_1",
                        "title_en": "Bitcoin ETF records $320M net inflow",
                        "published_at": fresh_ts,
                        "quality_score": 82.0,
                        "is_market_actionable": True,
                        "evidence_tier": "HARD_FACT",
                        "sector": "crypto",
                        "asset_sentiment_engine": "v2",
                        "asset_sentiment": {"BTC": 0.45},
                        "sentiment": "bullish",
                        "sentiment_score": 0.45,
                    },
                    {
                        "id": "drop_low_q",
                        "title_en": "Small cap bond note",
                        "published_at": fresh_ts,
                        "quality_score": 48.0,
                        "is_market_actionable": True,
                        "evidence_tier": "HARD_FACT",
                        "sector": "markets",
                        "asset_sentiment_engine": "v2",
                    },
                    {
                        "id": "drop_non_act",
                        "title_en": "Lifestyle commentary",
                        "published_at": fresh_ts,
                        "quality_score": 76.0,
                        "is_market_actionable": False,
                        "evidence_tier": "HARD_FACT",
                        "sector": "markets",
                        "asset_sentiment_engine": "v2",
                    },
                ],
            }
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", str(sig_path)), \
                 patch("scripts.finance_local_feed.FINANCE_SIGNALS_PATH", str(shared_path)), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", str(state_path)), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(200, cloud_doc, '"test-etag"', "")):
                res = sync_finance_signals(max_cloud_age_hours=2.0)
            self.assertEqual(res["mode"], "cloud_200")
            saved = json.loads(sig_path.read_text(encoding="utf-8"))
            self.assertEqual([x["id"] for x in saved["signals"]], ["fresh_ok_1"])
            self.assertEqual(saved["push_window_hours"], 24)
            self.assertEqual(saved["producer_mode"], "cloud_primary")
            self.assertEqual(saved["sync_role"], "cloud_mirror_signals_only")
            self.assertGreaterEqual(saved["filtered_out_count"], 5)
            # Also check load_finance_signals respects tradable_only
            loaded = load_finance_signals(signals_path=str(sig_path), tradable_only=True)
            self.assertEqual([x["id"] for x in loaded], ["fresh_ok_1"])


if __name__ == "__main__":
    unittest.main()
