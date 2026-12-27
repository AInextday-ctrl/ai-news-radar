# -*- coding: utf-8 -*-
"""
Audits all 44 isolated source crawlers in the crawlers/ package.
Verifies contract integrity, dispatch routing, DOM parsing safety,
and compliance with Architecture & Quality Gate Rules.
"""
from __future__ import annotations

import os
import sys
import inspect

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def audit_all_crawlers():
    import crawlers
    
    crawler_specs = [
        ("reuters", crawlers.crawl_reuters, crawlers.is_reuters_url, "https://www.reuters.com/technology/artificial-intelligence/sample-article-2026"),
        ("bloomberg", crawlers.crawl_bloomberg, crawlers.is_bloomberg_url, "https://www.bloomberg.com/news/articles/2026-11-20/sample-ai-feature"),
        ("fortune", crawlers.crawl_fortune, crawlers.is_fortune_url, "https://fortune.com/2026/11/20/sample-ai-funding"),
        ("wsj", crawlers.crawl_wsj, crawlers.is_wsj_url, "https://www.wsj.com/tech/ai/sample-article"),
        ("forbes", crawlers.crawl_forbes, crawlers.is_forbes_url, "https://www.forbes.com/sites/author/2026/11/20/sample-ai-breakthrough"),
        ("verge", crawlers.crawl_verge, crawlers.is_verge_url, "https://www.theverge.com/2026/11/20/sample-ai-update"),
        ("nyt", crawlers.crawl_nyt, crawlers.is_nyt_url, "https://www.nytimes.com/2026/11/20/technology/sample-ai.html"),
        ("wapo", crawlers.crawl_wapo, crawlers.is_wapo_url, "https://www.washingtonpost.com/technology/2026/11/20/sample-ai"),
        ("washsun", crawlers.crawl_washsun, crawlers.is_washsun_url, "https://www.washingtonsun.com/news/sample-ai"),
        ("ft", crawlers.crawl_ft, crawlers.is_ft_url, "https://www.ft.com/content/12345678-abcd-ef01-2345-6789abcdef01"),
        ("wired", crawlers.crawl_wired, crawlers.is_wired_url, "https://www.wired.com/story/sample-ai-story"),
        ("mittr", crawlers.crawl_mittr, crawlers.is_mittr_url, "https://www.technologyreview.com/2026/11/20/sample-ai"),
        ("techcrunch", crawlers.crawl_techcrunch, crawlers.is_techcrunch_url, "https://techcrunch.com/2026/11/20/sample-ai-startup"),
        ("arstechnica", crawlers.crawl_arstechnica, crawlers.is_arstechnica_url, "https://arstechnica.com/ai/2026/11/sample-ai-model"),
        ("cnbc", crawlers.crawl_cnbc, crawlers.is_cnbc_url, "https://www.cnbc.com/2026/11/20/sample-ai-chips.html"),
        ("decoder", crawlers.crawl_decoder, crawlers.is_decoder_url, "https://the-decoder.com/sample-ai-benchmark"),
        ("openai", crawlers.crawl_openai, crawlers.is_openai_url, "https://openai.com/index/sample-research"),
        ("siliconangle", crawlers.crawl_siliconangle, crawlers.is_siliconangle_url, "https://siliconangle.com/2026/11/20/sample-ai-cloud"),
        ("semafor", crawlers.crawl_semafor, crawlers.is_semafor_url, "https://www.semafor.com/article/11/20/2026/sample-ai"),
        ("coindesk", crawlers.crawl_coindesk, crawlers.is_coindesk_url, "https://www.coindesk.com/tech/2026/11/20/sample-ai-crypto"),
        ("cbsnews", crawlers.crawl_cbsnews, crawlers.is_cbsnews_url, "https://www.cbsnews.com/news/sample-ai-report"),
        ("ifixit", crawlers.crawl_ifixit, crawlers.is_ifixit_url, "https://www.ifixit.com/News/12345/sample-ai-hardware"),
        ("nineto5mac", crawlers.crawl_nineto5mac, crawlers.is_nineto5mac_url, "https://9to5mac.com/2026/11/20/sample-apple-intelligence"),
        ("tomshardware", crawlers.crawl_tomshardware, crawlers.is_tomshardware_url, "https://www.tomshardware.com/pc-components/gpus/sample-ai-gpu"),
        ("bbc", crawlers.crawl_bbc, crawlers.is_bbc_url, "https://www.bbc.com/news/technology-12345678"),
        ("nypost", crawlers.crawl_nypost, crawlers.is_nypost_url, "https://nypost.com/2026/11/20/sample-ai-scandal"),
        ("techfundingnews", crawlers.crawl_techfundingnews, crawlers.is_techfundingnews_url, "https://techfundingnews.com/sample-ai-round"),
        ("ign", crawlers.crawl_ign, crawlers.is_ign_url, "https://www.ign.com/articles/sample-ai-gaming"),
        ("anthropic", crawlers.crawl_anthropic, crawlers.is_anthropic_url, "https://www.anthropic.com/news/sample-claude"),
        ("techeu", crawlers.crawl_techeu, crawlers.is_techeu_url, "https://tech.eu/2026/11/20/sample-european-ai"),
        ("deepmind", crawlers.crawl_deepmind, crawlers.is_deepmind_url, "https://deepmind.google/discover/blog/sample-ai-science"),
        ("hackernews", crawlers.crawl_hackernews, crawlers.is_hackernews_url, "https://news.ycombinator.com/item?id=50871000"),
        ("venturebeat", crawlers.crawl_venturebeat, crawlers.is_venturebeat_url, "https://venturebeat.com/ai/sample-ai-story"),
        ("axios", crawlers.crawl_axios, crawlers.is_axios_url, "https://www.axios.com/2026/12/01/sample-ai-story"),
        ("guardian", crawlers.crawl_guardian, crawlers.is_guardian_url, "https://www.theguardian.com/technology/2026/dec/01/sample-ai-story"),
        ("googleblog", crawlers.crawl_googleblog, crawlers.is_googleblog_url, "https://blog.google/technology/ai/sample-ai-story/"),
        ("businessinsider", crawlers.crawl_businessinsider, crawlers.is_businessinsider_url, "https://www.businessinsider.com/sample-ai-story-2026-12"),
        ("politico", crawlers.crawl_politico, crawlers.is_politico_url, "https://www.politico.com/news/2026/12/01/sample-ai-story-0001"),
        ("theregister", crawlers.crawl_theregister, crawlers.is_theregister_url, "https://www.theregister.com/2026/12/01/sample-ai-story/"),
        ("barrons", crawlers.crawl_barrons, crawlers.is_barrons_url, "https://www.barrons.com/articles/sample-ai-market-2026"),
        ("nikkei", crawlers.crawl_nikkei, crawlers.is_nikkei_url, "https://asia.nikkei.com/Business/Technology/sample-ai-story"),
        ("economist", crawlers.crawl_economist, crawlers.is_economist_url, "https://www.economist.com/science-and-technology/2026/12/01/sample-ai-story"),
        ("marketwatch", crawlers.crawl_marketwatch, crawlers.is_marketwatch_url, "https://www.marketwatch.com/story/sample-ai-market-2026"),
        ("theblock", crawlers.crawl_theblock, crawlers.is_theblock_url, "https://www.theblock.co/post/330001/sample-ai-etf-story"),
    ]

    print("============================================================")
    print(f"🛡️ [SOURCE CRAWLERS AUDIT] 正在全面审计 {len(crawler_specs)} 个专属独立信源爬虫")
    print("============================================================")

    sample_html = """
    <!DOCTYPE html>
    <html>
    <head>
      <title>Test AI Breakthrough Article - Technology Headline</title>
      <meta property="og:title" content="Test AI Breakthrough Article">
      <meta property="og:image" content="https://example.com/images/hero-1200x800.jpg">
      <meta property="og:description" content="Leading AI researchers demonstrate unprecedented reasoning capabilities.">
      <meta name="author" content="Dr. Alan Turing">
    </head>
    <body>
      <article>
        <h1>Test AI Breakthrough Article</h1>
        <p class="byline">By Dr. Alan Turing</p>
        <p>Leading AI researchers have demonstrated unprecedented reasoning capabilities across rigorous mathematical benchmarks.</p>
        <p>The new architecture incorporates test-time compute scaling and dynamic search trees to systematically verify intermediate steps.</p>
        <p>Across extensive industrial evaluations, the model achieved a 45 percent improvement in bug detection precision compared to baseline agents.</p>
        <p>Industry analysts project rapid adoption in autonomous enterprise engineering pipelines over the coming quarters.</p>
      </article>
    </body>
    </html>
    """

    all_passed = True
    tested_count = 0

    for name, crawl_fn, is_url_fn, test_url in crawler_specs:
        tested_count += 1
        # 1. Test URL matcher
        is_match = is_url_fn(test_url)
        is_not_match = not is_url_fn("https://example.com/unrelated/path")
        
        if not is_match or not is_not_match:
            print(f"❌ [{name:16s}] URL 判定器异常 (is_match={is_match}, is_not_match={is_not_match})")
            all_passed = False
            continue

        # 2. Test crawl with sample HTML
        try:
            res = crawl_fn(test_url, html_text=sample_html)
            if not isinstance(res, dict):
                print(f"❌ [{name:16s}] 返回值类型错误: {type(res)}")
                all_passed = False
                continue
            
            # Check fields
            paras = res.get("paragraphs", [])
            paras_count = res.get("paras_count", 0)
            has_title = bool(res.get("title"))

            if len(paras) < 3 or not has_title:
                print(f"❌ [{name:16s}] 契约未达标 | 段落数: {len(paras):2d} (<3) | 标题: {res.get('title', '')[:40]!r}")
                all_passed = False
                continue

            print(f"✅ [{name:16s}] 契约合规 | 路由正常 | 段落数: {len(paras):2d} | 标题: {res.get('title', 'None')[:40]}")
        except Exception as e:
            print(f"❌ [{name:16s}] 执行异常: {e}")
            all_passed = False

    import pathlib
    import re as _re

    crawlers_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "crawlers")
    for name, _, _, _ in crawler_specs:
        c_path = pathlib.Path(crawlers_dir) / f"{name}_crawler.py"
        if not c_path.exists():
            print(f"❌ [{name:16s}] 缺失独立爬虫文件: {c_path}")
            all_passed = False
            continue
        src_text = c_path.read_text(encoding="utf-8", errors="ignore")
        if _re.search(r"re\.findall\([^)]*<p[^>]*,\s*html_text\b", src_text):
            print(f"❌ [{name:16s}] 静态红线违规: 检测到裸全页 <p> 降级 (re.findall '<p>' on html_text)")
            all_passed = False
        if _re.search(r"\belse\s+html_text\b", src_text):
            print(f"❌ [{name:16s}] 静态红线违规: 检测到 `else html_text` 裸兜底")
            all_passed = False
        if _re.search(r"soup\.find\([\"']article[\"']\)\s+or\s+soup(?![\.\w])", src_text):
            print(f"❌ [{name:16s}] 静态红线违规: 检测到 `soup.find('article') or soup` 全页裸兜底")
            all_passed = False
        if _re.search(r"\bhtml_text\[:[0-9]{3,4}\]", src_text):
            print(f"❌ [{name:16s}] 静态红线违规: 检测到 `html_text[:N]` 半截 WAF/拦截检测")
            all_passed = False
        if "content_filters" not in src_text and "editorial_dom" not in src_text:
            print(f"❌ [{name:16s}] 静态红线违规: 未接入 `content_filters` 或 `editorial_dom`")
            all_passed = False

    print("\n============================================================")
    if all_passed:
        print(f"🎉 全部 {tested_count} 个专属信源爬虫审计 100% 通过！契约与静态防污染红线达标。")
    else:
        print("⚠️ 存在不合规爬虫，请检查上方报错输出！")
        sys.exit(1)
    print("============================================================")

if __name__ == '__main__':
    audit_all_crawlers()
