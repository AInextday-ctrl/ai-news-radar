#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for Financial Times dedicated isolated crawler (`crawlers/ft_crawler.py`).
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawlers.ft_crawler import (
    crawl_ft,
    is_ft_url,
    _is_valid_ft_image,
    _ft_media_stem,
)
from article_extractor import ArticleExtractor


SAMPLE_FT_HTML = """<!DOCTYPE html>
<html>
<head>
  <title>Plural raises €1bn fund to back European tech start-ups | Financial Times</title>
  <meta property="og:title" content="Plural raises €1bn fund to back European tech start-ups" />
  <meta property="og:image" content="https://images.ft.com/v3/image/raw/https%3A%2F%2Fd1e00ek4ebabms.cloudfront.net%2Fproduction%2F15e21b6f-8c7a-414d-ab8d-ca1234567890.jpg?source=next-article" />
  <script type="application/ld+json">
    {"@type": "NewsArticle", "headline": "Plural raises €1bn fund to back European tech start-ups", "datePublished": "2026-11-17T06:00:00Z"}
  </script>
</head>
<body>
  <h1 class="o-topper__headline">Plural raises €1bn fund to back European tech start-ups</h1>
  <div class="n-content-byline">
    <a data-trackable="author" href="/rachel-rees">Rachel Rees</a>
    <a data-trackable="author" href="/tim-bradshaw">Tim Bradshaw</a>
  </div>
  <div class="n-content-body">
    <p>Simply sign up to the Technology myFT Digest -- delivered directly to your inbox.</p>
    <p>One of Europe’s most ambitious tech investors has raised €1bn to back the continent’s start-ups in a milestone for venture capital funding.</p>
    <h2>Scaling European Deep Tech</h2>
    <p>Plural said the new fund will focus on frontier artificial intelligence, robotics, and energy infrastructure founders across Europe.</p>
    <figure>
      <img src="https://images.ft.com/v3/image/raw/https%3A%2F%2Fd1e00ek4ebabms.cloudfront.net%2Fproduction%2F15e21b6f-8c7a-414d-ab8d-ca1234567890.jpg?width=700" alt="Duplicate cover" />
      <figcaption>Duplicate cover should be stripped by UUID stem.</figcaption>
    </figure>
    <figure>
      <img src="https://images.ft.com/v3/image/raw/https%3A%2F%2Fd1e00ek4ebabms.cloudfront.net%2Fproduction%2F8c557039-f6ec-42ed-b50d-76177fa95c49.jpg?width=700" alt="Founders summit" />
      <figcaption>Plural partners at the London founders summit.</figcaption>
    </figure>
    <p>Partners argued that European founders increasingly have the technical talent required to build globally competitive companies without relocating to Silicon Valley.</p>
    <p>Unlock the Editor’s Digest for free.</p>
  </div>
</body>
</html>
"""


class TestFtCrawler(unittest.TestCase):
    def test_url_and_image_validation(self):
        self.assertTrue(is_ft_url("https://www.ft.com/content/26e52d2a-b259-4283-af83-e2c75d67a2fc"))
        self.assertFalse(is_ft_url("https://www.nytimes.com/2026/11/17/test.html"))
        self.assertTrue(_is_valid_ft_image("https://images.ft.com/v3/image/raw/https%3A%2F%2Fd1e00ek4ebabms.cloudfront.net%2Fproduction%2F15e21b6f-8c7a-414d-ab8d-ca1234567890.jpg"))
        self.assertFalse(_is_valid_ft_image("https://images.ft.com/v3/image/raw/author-headshot.jpg"))
        self.assertEqual(
            _ft_media_stem("https://images.ft.com/v3/image/raw/https%3A%2F%2Fd1e00ek4ebabms.cloudfront.net%2Fproduction%2F15e21b6f-8c7a-414d-ab8d-ca1234567890.jpg?width=700"),
            "15e21b6f-8c7a-414d-ab8d-ca1234567890",
        )

    def test_ad_and_promo_image_filtering(self):
        from crawlers.content_filters import is_ad_or_promo_image

        # Ad networks, ad directories, IAB ad dimensions, and sponsored HTML contexts must be blocked
        self.assertFalse(_is_valid_ft_image("https://pagead2.googlesyndication.com/pagead/imgad?id=123"))
        self.assertFalse(_is_valid_ft_image("https://cdn.example.com/ads/sidebar-promo.jpg"))
        self.assertFalse(_is_valid_ft_image("https://cdn.example.com/images/hero-728x90.jpg"))
        self.assertTrue(is_ad_or_promo_image("https://cdn.example.com/img.jpg", width=300, height=250))
        self.assertTrue(is_ad_or_promo_image("https://cdn.example.com/img.jpg", context_text='<img src="..." alt="Advertisement">'))
        # Genuine editorial images (including stories about ads) must remain valid
        self.assertTrue(_is_valid_ft_image("https://www.pymnts.com/wp-content/uploads/2026/12/Computer-Prices-AI-1.jpeg"))
        self.assertFalse(is_ad_or_promo_image("https://cdn.example.com/uploads/2026/12/chatgpt-ad-revenue-report.jpg", width=1200, height=675))

    def test_semantic_overlap_and_anti_poisoning(self):
        from crawlers.ft_crawler import _extract_tokens, _semantic_overlap_ratio, _clean_ft_paragraph

        ref = _extract_tokens("AI boom drives record rise in computer prices")
        ov_bad, shared_bad = _semantic_overlap_ratio(ref, "SK Hynix hits record quarterly revenue on Q3 DRAM demand")
        self.assertLess(ov_bad, 0.35)
        self.assertLess(shared_bad, 2)

        ov_good, shared_good = _semantic_overlap_ratio(ref, "Computer Prices Jump 10.5% Amid Rising AI Demand in US and Eurozone")
        self.assertGreaterEqual(ov_good, 0.35)
        self.assertGreaterEqual(shared_good, 2)

        # Anti-bot challenge & third-party wire dateline checks
        self.assertEqual(_clean_ft_paragraph("This check is automatic and usually takes a few seconds."), "")
        self.assertEqual(
            _clean_ft_paragraph("LONDON (Reuters) - Computer hardware costs climbed across major Western markets."),
            "Computer hardware costs climbed across major Western markets.",
        )

    def test_www_prefix_stripping_preserves_w_domains(self):
        from fetcher import resolve_canonical_source_from_url
        self.assertEqual(resolve_canonical_source_from_url("https://www.wsj.com/tech/ai/test", "Hacker News"), "Wall Street Journal")
        self.assertEqual(resolve_canonical_source_from_url("https://www.wired.com/story/test", "Hacker News"), "WIRED")
        self.assertEqual(resolve_canonical_source_from_url("https://www.washingtonpost.com/tech/test", "Hacker News"), "The Washington Post")

    def test_ft_extraction_and_routing(self):
        url = "https://www.ft.com/content/26e52d2a-b259-4283-af83-e2c75d67a2fc"
        res = ArticleExtractor.extract_article(url, html_text=SAMPLE_FT_HTML)
        self.assertTrue(res["is_substantive"])
        self.assertFalse(res["is_paywalled"])
        self.assertEqual(res["title"], "Plural raises €1bn fund to back European tech start-ups")
        self.assertEqual(res["author"], "Rachel Rees and Tim Bradshaw")
        self.assertEqual(res["paras_count"], 3)
        self.assertEqual(res["subheadings"], ["Scaling European Deep Tech"])
        self.assertNotIn("myFT Digest", res["full_text"])
        self.assertNotIn("Editor’s Digest", res["full_text"])
        # Cover UUID duplicate stripped; distinct inline photo kept
        self.assertEqual(len(res["inline_images"]), 1)
        self.assertIn("8c557039-f6ec-42ed-b50d-76177fa95c49", res["inline_images"][0]["url"])

    def test_ft_pricing_barrier_html_is_rejected(self):
        from crawlers.content_filters import is_paywall_or_login_noise
        from crawlers.ft_crawler import _parse_ft_html

        barrier_html = """<!DOCTYPE html>
        <html>
        <head><title>Chip-backed AI debt deals surpass $200bn | Financial Times</title></head>
        <body>
          <div data-trackable="barrier">
            <p>Then $75 per month. Complete digital access to quality FT journalism on any device. Cancel or change your plan anytime during your trial.</p>
            <p>Essential digital access to quality FT journalism on any device. Pay a year upfront and save 20%.</p>
            <p>Check whether you already have free access via your university or organisation.</p>
            <p>Digital access for organisations. Includes exclusive features and content.</p>
          </div>
        </body>
        </html>"""
        parsed = _parse_ft_html("https://www.ft.com/content/5de196b7-e4a3-18f2-9999-111122223333", barrier_html)
        self.assertTrue(parsed["is_paywalled"])
        self.assertFalse(parsed["is_substantive"])
        self.assertEqual(parsed["paragraphs"], [])

        self.assertTrue(is_paywall_or_login_noise("Then $75 per month. Complete digital access to quality FT journalism on any device."))
        self.assertTrue(is_paywall_or_login_noise("然后每月 75 美元。在任何设备上以数字方式完整访问高质量的《金融时报》新闻。"))
        self.assertTrue(is_paywall_or_login_noise("检查您是否已经可以通过您的大学或组织免费访问。"))

    def test_trusted_open_domains_aligned_with_tier2_allowlist(self):
        from crawlers.content_filters import is_trusted_tier2_syndication_url
        from crawlers.ft_crawler import _TRUSTED_OPEN_DOMAINS

        for domain in _TRUSTED_OPEN_DOMAINS:
            self.assertTrue(
                is_trusted_tier2_syndication_url(f"https://{domain}/article/test"),
                f"ft_crawler._TRUSTED_OPEN_DOMAINS contains '{domain}' missing from TRUSTED_TIER2_SYNDICATION_DOMAINS",
            )

    def test_build_ft_search_queries_prioritizes_named_entities(self):
        from crawlers.ft_crawler import _build_ft_search_queries

        qs_poll = _build_ft_search_queries(
            "Brands and political groups turn to AI to predict consumer sentiment",
            lead_hint="Start-ups such as Aaru and Electric Twin say AI polling groups are faster and more accurate than traditional surveys",
        )
        self.assertGreaterEqual(len(qs_poll), 2)
        self.assertIn("Aaru", qs_poll[1])
        self.assertIn("Electric Twin", qs_poll[1])
        self.assertNotIn("Start", qs_poll[1].split())
        self.assertNotIn("ups", qs_poll[1].split())

        qs_law = _build_ft_search_queries(
            "AI giants must rapidly report safety breaches under US states’ new laws",
            lead_hint="Legislation in New York and Illinois takes effect as incoming Congress looks to tighten regulations governing the industry",
        )
        self.assertGreaterEqual(len(qs_law), 2)
        self.assertIn("New York", qs_law[1])
        self.assertIn("Illinois", qs_law[1])
        self.assertNotIn("Legislation", qs_law[1].split())

        qs_eu = _build_ft_search_queries(
            "Brussels set to shake up EU copyright laws for the age of AI",
            lead_hint="The European Commission is planning a review of the bloc’s legislation",
        )
        self.assertGreaterEqual(len(qs_eu), 2)
        self.assertIn("European Commission", qs_eu[1])
        self.assertNotIn("The", qs_eu[1].split())


if __name__ == "__main__":
    unittest.main()
