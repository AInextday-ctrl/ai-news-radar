#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression unit tests for upgraded tool discovery filters and X-tweet GitHub repo miner."""

from __future__ import annotations

import os
import sys
import unittest

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from scripts.daily_tools_radar import (
    _clean_english_desc,
    classify_tool_sector,
    extract_github_repos_from_tweets,
    is_banned_tool_repo,
)


class TestDailyToolsRadarDiscovery(unittest.TestCase):
    def test_actionable_skills_and_awesome_packs_allowed_while_roadmaps_blocked(self) -> None:
        # Pure link dumps / roadmaps / low-star awesome lists stay blocked
        self.assertTrue(is_banned_tool_repo("jwasham/coding-interview-university", "Interview prep", stars=300000))
        self.assertTrue(is_banned_tool_repo("kamranahmedse/developer-roadmap", "Roadmap", stars=300000))
        self.assertTrue(is_banned_tool_repo("foo/awesome-gamedev-links", "Random links", stars=120))

        # High-star actionable Agent Skills / Plugin / MCP / GameDev packs MUST pass
        self.assertFalse(is_banned_tool_repo("gamedev-skills/awesome-gamedev-agent-skills", "82 game dev agent skills for Claude Code", stars=17460))
        self.assertFalse(is_banned_tool_repo("arjun988/blender-skills", "94 specialist Blender skills for Cursor & Claude Code", stars=9137))
        self.assertFalse(is_banned_tool_repo("scenario-labs/skills", "Production-ready images, video, audio, and 3D from AI agents", stars=5981))
        self.assertFalse(is_banned_tool_repo("EpicGames/unreal-engine-skills-for-claude-code-plugin", "", stars=2224))

    def test_extract_github_repos_from_tweets_dedups_and_skips_subpaths(self) -> None:
        tweets = [
            {
                "full_text_en": (
                    "Check out https://github.com/htdt/godogen and "
                    "https://github.com/CoplayDev/unity-mcp.git plus "
                    "https://github.com/microsoft/playwright/issues/123 and "
                    "https://github.com/htdt/godogen again and "
                    "https://github.com/topics/ai-agent"
                )
            },
            {
                "title_en": "Great Blender MCP https://github.com/ahujasid/mcp-for-blender and https://github.com/foo/developer-roadmap"
            },
        ]
        slugs = extract_github_repos_from_tweets(tweets, max_repos=10)
        self.assertEqual(
            slugs,
            ["htdt/godogen", "CoplayDev/unity-mcp", "ahujasid/mcp-for-blender"],
        )

    def test_clean_english_desc_strips_cjk_and_handles_empty(self) -> None:
        res_empty = _clean_english_desc("", "EpicGames/unreal-engine-skills-for-claude-code-plugin")
        self.assertIn("EpicGames/unreal-engine-skills-for-claude-code-plugin", res_empty)
        self.assertRegex(res_empty, r"^[\x00-\x7F]+$")

        res_bi = _clean_english_desc(
            "歸藏 Game Skill：让 AI 从零做出能在浏览器里玩的 3D 动作游戏。Agent skill for Claude Code to build playable 3D browser games.",
            "op7418/guizang-game-skill",
        )
        self.assertIn("Agent skill for Claude Code", res_bi)
        self.assertNotRegex(res_bi, r"[\u4e00-\u9fff]")

    def test_classify_tool_sector_detects_gamedev_3d(self) -> None:
        self.assertEqual(
            classify_tool_sector("godogen", "Build Godot games with Claude Code"),
            ("AI GameDev / 3D", "AI 游戏与 3D"),
        )
        self.assertEqual(
            classify_tool_sector("mcp-for-blender", "Control Blender 3D with any LLM"),
            ("AI GameDev / 3D", "AI 游戏与 3D"),
        )

    def test_rank_radar_stream_demotes_evergreen_and_blocks_fake_trending_now(self) -> None:
        from datetime import datetime, timedelta, timezone
        from tool_fusion import compute_tool_freshness_tier, rank_radar_stream

        now = datetime.now(timezone.utc)
        new_repo = {
            "id": "new1",
            "app_name": "fresh-breakout",
            "url": "https://github.com/acme/fresh-breakout",
            "tool_origin": "github",
            "stars": 1800,
            "weekly_stars": 1400,
            "repo_created_at": (now - timedelta(days=5)).isoformat(),
            "first_seen_at": (now - timedelta(days=2)).isoformat(),
            "raw_published_at": (now - timedelta(hours=6)).isoformat(),
            "is_evergreen_repeat": False,
        }
        old_repeat = {
            "id": "old1",
            "app_name": "hermes-agent",
            "url": "https://github.com/NousResearch/hermes-agent",
            "tool_origin": "github",
            "stars": 275000,
            "weekly_stars": 3000,
            "repo_created_at": (now - timedelta(days=500)).isoformat(),
            "first_seen_at": (now - timedelta(days=45)).isoformat(),
            "raw_published_at": now.isoformat(),
            "is_evergreen_repeat": True,
        }
        self.assertEqual(compute_tool_freshness_tier(new_repo, now_ts=now.timestamp()), 2)
        self.assertEqual(compute_tool_freshness_tier(old_repeat, now_ts=now.timestamp()), 0)
        ranked = rank_radar_stream([old_repeat, new_repo])
        self.assertEqual([x["id"] for x in ranked], ["new1", "old1"])

        # Static anti-regression: _scrape_github_weekly_trending_map must NEVER spoof created_at/pushed_at with datetime.now()
        with open(os.path.join(WORKSPACE_DIR, "fetcher.py"), "r", encoding="utf-8") as f:
            src = f.read()
        start = src.index("def _scrape_github_weekly_trending_map(")
        end = src.index("return trending_map", start)
        body = src[start:end]
        self.assertNotIn('"pushed_at": datetime.now(', body)
        self.assertNotIn('"created_at": datetime.now(', body)


if __name__ == "__main__":
    unittest.main()
