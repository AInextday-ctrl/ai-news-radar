# -*- coding: utf-8 -*-
"""Regression tests for multi-source tool deduplication and smart fusion (tool_fusion.py)."""
from __future__ import annotations

import os
import sys
import unittest

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

import tool_fusion


class TestToolFusionDedup(unittest.TestCase):
    def test_github_repo_git_suffix_does_not_corrupt_trailing_letters(self) -> None:
        item_agent = {
            "app_name": "hermes-agent",
            "url": "https://github.com/NousResearch/hermes-agent?ref=ainewsradar",
        }
        item_hindsight = {
            "app_name": "hindsight",
            "url": "https://github.com/hindsightai/hindsight.git",
        }
        self.assertEqual(
            tool_fusion.extract_repo_fingerprint(item_agent),
            "gh:nousresearch/hermes-agent",
        )
        self.assertEqual(
            tool_fusion.extract_repo_fingerprint(item_hindsight),
            "gh:hindsightai/hindsight",
        )

    def test_shared_paas_domains_do_not_falsely_collide(self) -> None:
        app_a = {
            "id": "a1",
            "app_name": "AlphaDeck",
            "tool_origin": "web",
            "url": "https://alphadeck.vercel.app/?ref=ainewsradar",
            "official_url": "https://alphadeck.vercel.app/?ref=ainewsradar",
            "preview_images": ["https://example.com/a.webp"],
        }
        app_b = {
            "id": "b2",
            "app_name": "BetaFlow",
            "tool_origin": "web",
            "url": "https://betaflow.vercel.app/?ref=ainewsradar",
            "official_url": "https://betaflow.vercel.app/?ref=ainewsradar",
            "preview_images": ["https://example.com/b.webp"],
        }
        app_c = {
            "id": "c3",
            "app_name": "GammaNotes",
            "tool_origin": "web",
            "url": "https://gammanotes.pages.dev/",
            "official_url": "https://gammanotes.pages.dev/",
            "preview_images": ["https://example.com/c.webp"],
        }
        self.assertIsNone(tool_fusion.extract_apex_domain_fingerprint(app_a))
        self.assertIsNone(tool_fusion.extract_apex_domain_fingerprint(app_c))

        fused = tool_fusion.fuse_and_deduplicate_tools([[app_a, app_b, app_c]])
        self.assertEqual(len(fused), 3)

    def test_cross_channel_github_and_producthunt_smart_fusion(self) -> None:
        gh_item = {
            "id": "gh-gbrain",
            "app_name": "gbrain",
            "tool_origin": "github",
            "source": "GitHub Trending",
            "url": "https://github.com/garrytan/gbrain",
            "stars": 1850,
            "weekly_stars": 620,
            "summary_zh": "开源个人知识大脑。",
        }
        ph_item = {
            "id": "ph-gbrain",
            "app_name": "GBrain",
            "tool_origin": "web",
            "source": "AI 资讯雷达",
            "url": "https://gbrain.io/gratis/product-hunt?ref=ainewsradar",
            "official_url": "https://gbrain.io",
            "demo_url": "https://gbrain.io",
            "summary_zh": "面向 AI 智能体的个人知识大脑，支持自然语言检索、图谱同步与一键托管部署。",
        }
        gh_ref_dup = dict(gh_item)
        gh_ref_dup["url"] = "https://github.com/garrytan/gbrain?ref=ainewsradar"

        fused = tool_fusion.fuse_and_deduplicate_tools([[gh_item, ph_item], [gh_ref_dup]])
        self.assertEqual(len(fused), 1)
        merged = fused[0]
        self.assertEqual(merged.get("stars"), 1850)
        self.assertEqual(merged.get("weekly_stars"), 620)
        self.assertEqual(merged.get("official_url"), "https://gbrain.io")
        self.assertIn("github.com/garrytan/gbrain", str(merged.get("github_url") or ""))
        self.assertTrue(merged.get("has_live_demo"))


if __name__ == "__main__":
    unittest.main()
