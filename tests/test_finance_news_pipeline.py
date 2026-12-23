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
            "summary_en": "FOMC officials flagged persistent inflation risk for bond yields.",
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
        with tempfile.TemporaryDirectory() as tmpdir:
            sig_p = os.path.join(tmpdir, "local_okx_signals.json")
            st_p = os.path.join(tmpdir, "local_okx_state.json")
            now_iso = datetime.now(timezone.utc).isoformat()
            with open(sig_p, "w", encoding="utf-8") as f:
                json.dump({"updated_at": now_iso, "signals": [rec]}, f)
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
                 patch("scripts.finance_local_feed.LOCAL_OKX_STATE_PATH", st_p), \
                 patch("scripts.finance_local_feed._fetch_remote_signals", return_value=(304, None, "e1", "")), \
                 patch("scripts.finance_local_feed.get_finance_api_key", return_value=None), \
                 patch("scripts.finance_local_feed.run_local_lite_finance_crawl") as mock_lite:
                r_skip = sync_finance_signals(fast_local=True, max_cloud_age_hours=1.0)
                self.assertEqual(r_skip.get("local_fast_skipped"), "missing_local_finance_api_key")
                self.assertFalse(mock_lite.called)

            # When local FINANCE_API_KEY IS set, fast_local polls direct RSS + throttled secondary
            with patch("scripts.finance_local_feed.LOCAL_OKX_SIGNALS_PATH", sig_p), \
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


if __name__ == "__main__":
    unittest.main()
