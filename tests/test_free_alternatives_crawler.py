#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for independent 3-source Free & Open-Source Alternatives crawler."""

from __future__ import annotations

import os
import sys
import unittest

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from scripts.free_alternatives_crawler import (
    PIRACY_OR_NOISE_RE,
    audit_scraped_alternatives,
    build_aligned_tool_records,
    extract_replaces_info,
    is_option_a_true_zero_cost,
)


class TestFreeAlternativesCrawler(unittest.TestCase):
    def test_extract_replaces_info(self) -> None:
        r_en, r_zh, s_en, s_zh = extract_replaces_info("Docmost is an open-source alternative to Notion and Confluence")
        self.assertEqual(r_en, "Notion")
        self.assertEqual(s_en, "Save $10/mo")
        self.assertEqual(s_zh, "省 $10/月")

        r2_en, _, s2_en, _ = extract_replaces_info("Yogurt: Free open-source alternative to Granola meeting notes")
        self.assertEqual(r2_en, "Granola AI Notes")
        self.assertEqual(s2_en, "Save $18/mo")

    def test_piracy_guard_blocks_cracks_and_tutorials(self) -> None:
        self.assertIsNotNone(PIRACY_OR_NOISE_RE.search("Photoshop cracked keygen activator"))
        self.assertIsNotNone(PIRACY_OR_NOISE_RE.search("awesome-list of free alternatives"))
        self.assertIsNone(PIRACY_OR_NOISE_RE.search("Open-source alternative to Notion for teams"))

    def test_option_a_rejects_byok_llm_shells_and_pure_devops(self) -> None:
        ok1, reason1 = is_option_a_true_zero_cost("openwork", "An open-source alternative to Claude Cowork")
        self.assertFalse(ok1)
        self.assertEqual(reason1, "byok_llm_shell")

        ok2, reason2 = is_option_a_true_zero_cost("Rowboat", "Open-source alternative to Claude Desktop")
        self.assertFalse(ok2)
        self.assertEqual(reason2, "byok_llm_shell")

        ok3, reason3 = is_option_a_true_zero_cost("dokploy", "Open-source alternative to Vercel and Heroku")
        self.assertFalse(ok3)
        self.assertEqual(reason3, "pure_devops")

        ok4, reason4 = is_option_a_true_zero_cost("docmost", "Open-source collaborative wiki alternative to Notion")
        self.assertTrue(ok4)
        self.assertEqual(reason4, "ok")

    def test_alignment_dedup_and_website_audit_gate(self) -> None:
        raw = [
            {
                "origin_source": "GitHub Open-Source Alternatives",
                "tool_origin": "github",
                "name": "docmost",
                "full_name": "docmost/docmost",
                "author": "docmost",
                "desc_en": "Docmost is an open-source collaborative wiki and alternative to Notion.",
                "url": "https://github.com/docmost/docmost",
                "official_url": "https://docmost.com",
                "github_url": "https://github.com/docmost/docmost",
                "demo_url": "https://docmost.com",
                "has_live_demo": True,
                "image_url": "https://opengraph.githubassets.com/1/docmost/docmost",
                "stars": 22657,
                "forks": 1100,
                "hn_points": 0,
                "raw_published_at": "2026-12-14T08:00:00+00:00",
                "quickstart_cmd": "git clone https://github.com/docmost/docmost.git",
                "runtime_badge": "🌐 在线免费 / 开源自托管",
                "runtime_en": "Web / Open-Source Self-Hosted",
            },
            # Duplicate via HN pointing to the same repo should be collapsed by triple-fingerprint fusion
            {
                "origin_source": "Hacker News · Show HN",
                "tool_origin": "github",
                "name": "Docmost",
                "full_name": "docmost/docmost",
                "author": "founder",
                "desc_en": "Open-source alternative to Notion",
                "url": "https://github.com/docmost/docmost",
                "official_url": "https://github.com/docmost/docmost",
                "github_url": "https://github.com/docmost/docmost",
                "demo_url": None,
                "has_live_demo": False,
                "image_url": "",
                "stars": 0,
                "forks": 0,
                "hn_points": 320,
                "raw_published_at": "2026-12-13T10:00:00+00:00",
                "quickstart_cmd": "",
                "runtime_badge": "⚡ 开源免费工具",
                "runtime_en": "Open-Source Tool",
            },
        ]
        aligned = build_aligned_tool_records(raw, translate=False)
        self.assertEqual(len(aligned), 1, "Triple-fingerprint dedup must collapse duplicate GitHub/HN entries")
        passed, issues = audit_scraped_alternatives(aligned)
        self.assertTrue(passed, f"Expected audit pass, got issues: {issues}")
        self.assertEqual(aligned[0]["category"], "tools")
        self.assertEqual(aligned[0]["replaces_en"], "Notion")
        self.assertNotEqual(aligned[0]["weekly_stars"], 525)


if __name__ == "__main__":
    unittest.main()
