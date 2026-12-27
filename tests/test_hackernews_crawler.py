#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for Hacker News high-signal discovery & thread crawler (`crawlers/hackernews_crawler.py`).
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from article_extractor import ArticleExtractor
from crawlers.hackernews_crawler import (
    crawl_hackernews,
    is_hackernews_url,
    is_high_value_hn_story,
    is_low_value_hn_content,
    is_substantive_hn_external_article,
)


SAMPLE_HN_THREAD_HTML = """<!DOCTYPE html>
<html>
<head>
  <title>Ask HN: Why doesn't Anthropic ship a software factory? | Hacker News</title>
  <meta property="og:title" content="Ask HN: Why doesn't Anthropic ship a software factory?" />
</head>
<body>
  <span class="titleline"><a href="item?id=50871000">Ask HN: Why doesn't Anthropic ship a software factory?</a></span>
  <a class="hnuser" href="user?id=devbuilder">devbuilder</a>
  <div class="toptext">Teams building automated software engineering loops keep running into tool orchestration and verification bottlenecks across multi-repo architectures.</div>
  <div class="commtext">eng_lead: Deterministic sandbox state verification and repository-wide indexing remain the primary technical hurdles before autonomous software factories scale.</div>
  <div class="commtext">systems_hacker: Separating planning, patch execution, and AST regression gates cuts agent error propagation by half in our internal benchmarks.</div>
</body>
</html>
"""


class TestHackerNewsCrawler(unittest.TestCase):
    def test_url_matcher_and_signal_gating(self):
        self.assertTrue(is_hackernews_url("https://news.ycombinator.com/item?id=50883203"))
        self.assertFalse(is_hackernews_url("https://www.ft.com/content/12345"))

        # Low-score & anti-AI Ask HN chatter must be rejected
        ok_no_ai, reason_no_ai = is_high_value_hn_story({
            "title": "Ask HN: What are you working on without AI? (December 2026)",
            "url": "",
            "points": 5,
            "num_comments": 2,
        })
        self.assertFalse(ok_no_ai)
        self.assertEqual(reason_no_ai, "anti_or_offtopic_title")

        ok_low_self, _ = is_high_value_hn_story({
            "title": "Ask HN: Has anyone tried Claude for backend microservices?",
            "url": "",
            "points": 5,
            "num_comments": 2,
        })
        self.assertFalse(ok_low_self)

        # Idle/meta Ask HN chatter must be rejected even with moderate points
        for chatter in (
            "Ask HN: Any way we could have an additional, non-AI frontpage?",
            'Ask HN: When was last time AI answered you honestly "I Don\'t know"',
            "Ask HN: How are you hoping to build a business in the AI era?",
            "Ask HN: Where did you move to from Claude Code",
            "Ask HN: Are you going to stop using Claude at work?",
            'Ask HN: Will "AI Safety and Guardrails" ultimately lead us to a dystopia?',
            "Ask HN: What is your experience with DeepSeek harness?",
        ):
            ok_chatter, _ = is_high_value_hn_story({"title": chatter, "url": "", "points": 200, "num_comments": 150})
            self.assertFalse(ok_chatter, f"Expected chatter rejected: {chatter}")

        # High-signal engineering & high-heat Ask HN stories must be accepted
        ok_high_self, _ = is_high_value_hn_story({
            "title": "Ask HN: Why doesn't Anthropic ship a software factory?",
            "url": "",
            "points": 104,
            "num_comments": 141,
        })
        self.assertTrue(ok_high_self)

        ok_ext, _ = is_high_value_hn_story({
            "title": "AI agent cracks HDMI's HDCP 2.x encryption using private keys from 303 monitors",
            "url": "https://mlq.ai/news/ai-agent-cracks-hdcp-2x/",
            "points": 529,
            "num_comments": 180,
        })
        self.assertTrue(ok_ext)

        # Job postings mentioning AI must be rejected
        ok_job, reason_job = is_high_value_hn_story({
            "title": "Bild AI (YC W25) Is a Founding Product Engineer",
            "url": "https://jobs.ashbyhq.com/bild-ai/f147",
            "points": 80,
            "num_comments": 10,
        })
        self.assertFalse(ok_job)
        self.assertEqual(reason_job, "anti_or_offtopic_title")

    def test_thread_extraction_and_routing(self):
        url = "https://news.ycombinator.com/item?id=50871000"
        res = ArticleExtractor.extract_article(url, html_text=SAMPLE_HN_THREAD_HTML)
        self.assertEqual(res["source"], "Hacker News")
        self.assertEqual(res["author"], "devbuilder")
        self.assertTrue(res["is_substantive"])
        self.assertEqual(res["paras_count"], 3)
        self.assertIn("Deterministic sandbox state verification", res["full_text"])

    def test_readme_code_comment_and_shallow_demo_rejection(self):
        readme_body = (
            "Your year in Claude Code, as 12 shareable cards.\n\n"
            "// A plugin reads your local logs, your own Claude writes the jokes, "
            "and the cards open on your computer. Nothing is uploaded.\n\n"
            "// made yours? share it and tag @Sukicurates on X\n\n"
            "// only install plugins from sources you trust. read the code first."
        )
        bad, reason = is_low_value_hn_content(readme_body, title="Show HN: Compiled", url="https://sukipark.com/compiled/")
        self.assertTrue(bad)
        self.assertIn("code_comment_readme", reason)
        self.assertFalse(is_substantive_hn_external_article(readme_body))

        shallow_demo = "I built this mini game in an afternoon with Claude Code and deployed it online."
        self.assertFalse(is_substantive_hn_external_article(shallow_demo))

        deep_article = "\n\n".join([
            "Security researchers uncovered a technique dubbed search smuggling that manipulates AI deep-research agents into amplifying unverified citations across automated web retrieval pipelines.",
            "In controlled evaluations across four frontier reasoning models, injecting targeted anchor phrases into secondary web pages skewed synthesized reports even when primary statistical evidence contradicted those claims.",
            "Engineering teams deploying retrieval-augmented research agents are urged to enforce multi-source corroboration, cryptographic provenance checks, and strict semantic overlap verification before finalizing briefs.",
            "Furthermore, production monitoring logs demonstrate that independent source isolation prevents cascading downstream hallucinations when third-party aggregators echo manipulated benchmark narratives across developer forums.",
        ])
        self.assertTrue(is_substantive_hn_external_article(deep_article))


if __name__ == "__main__":
    unittest.main()
