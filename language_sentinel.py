"""
Language Sentinel & Consistency Engine (语言规范与质检自愈哨兵)
24x7 守护全站双语内容纯净度：
1. 保证 *_zh 体系 (title_zh, summary_zh, article_content_zh, ai_analysis.briefing_zh 等) 100% 纯中文，严禁夹带未翻译整句英文、生硬机翻或机械伪标签；
2. 保证 *_en 体系 (title_en, summary_en, article_content, ai_analysis.briefing_en 等) 纯正英文；
3. 自动侦测并自愈中英文混杂、伪装前缀、段落乱炖等问题；
4. 作为抓取整理管道与 CI/CD 的不可逾越门禁。
"""

from __future__ import annotations

import re
import sys
import os
import json
from typing import Dict, Any, List, Tuple
from concurrent.futures import ThreadPoolExecutor

# 引入项目基础翻译能力
try:
    from processor import (
        free_translate_zh,
        free_translate_en,
        clean_news_text,
        has_chinglish_seams,
        strip_chinglish_to_english,
        normalize_ai_terminology_zh,
    )
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from processor import (
        free_translate_zh,
        free_translate_en,
        clean_news_text,
        has_chinglish_seams,
        strip_chinglish_to_english,
        normalize_ai_terminology_zh,
    )
from crawlers.content_filters import is_paywall_or_login_noise, scrub_poisoned_news_item


def has_cjk(text: str) -> bool:
    """检测文本是否包含中日韩字符"""
    if not text:
        return False
    return bool(re.search(r'[\u4e00-\u9fa5\u3040-\u30ff\uac00-\ud7af]', str(text)))


def count_chinese_chars(text: str) -> int:
    """统计有效汉字数量 (剔除标签标点)"""
    if not text:
        return 0
    clean = re.sub(r'[【\[].*?[】\]]|<[^>]+>', '', str(text))
    return len(re.findall(r'[\u4e00-\u9fa5]', clean))


def is_pure_chinese_paragraph(p: str, min_chars: int = 6) -> bool:
    """
    判断单个段落是否为合格纯中文段落：
    1. 汉字数达到门槛；
    2. 严禁包含单词级机翻拼接痕迹 (has_chinglish_seams)；
    3. 汉字占比至少 22%（允许包含人名、模型名如 GPT-5、Claude 3.5、OpenAI 等专业专有名词，但不允许整句未翻译英文）。
    """
    if not p:
        return False
    clean = p.strip()
    if has_chinglish_seams(clean):
        return False
    zh_count = count_chinese_chars(clean)
    if zh_count < min_chars:
        return False
    ratio = zh_count / max(len(clean), 1)
    if ratio < 0.22 and zh_count < 15:
        return False
    if re.search(r'(?:[A-Za-z0-9\',.-]+\s+){6,}[A-Za-z0-9\',.-]+', clean):
        return False
    return True


def translate_and_purify_article(content: str) -> str:
    """
    将原始外媒长文 (article_content) 逐段编译为 100% 纯正中文实录：
    - 逐段校验，已有中文段落直接保留；
    - 英文段落逐一翻译；
    - 翻译后再次执行纯中文质检，未通过的坚决剔除，决不让任何未经翻译的英文段落漏网。
    """
    if not content or len(str(content).strip()) < 20:
        return ""
        
    raw_paras = [p.strip() for p in re.split(r'\n+', str(content)) if p.strip()]
    if len(raw_paras) > 8:
        raw_paras = raw_paras[:8]
        
    pure_zh_paras = []
    for p in raw_paras:
        # 去除陈旧伪标签
        p_clean = re.sub(r'^[【\[].*?[】\]]\s*', '', p).strip()
        if not p_clean or len(p_clean) < 10:
            continue
            
        if is_pure_chinese_paragraph(p_clean):
            pure_zh_paras.append(normalize_ai_terminology_zh(p_clean))
        else:
            # 翻译英文段落
            t = free_translate_zh(strip_chinglish_to_english(p_clean)[:350])
            t_clean = re.sub(r'^[【\[].*?[】\]]\s*', '', t).strip()
            if is_pure_chinese_paragraph(t_clean, min_chars=8):
                pure_zh_paras.append(normalize_ai_terminology_zh(t_clean))
            
    return '\n\n'.join(pure_zh_paras) if pure_zh_paras else ""


def fix_zh_brand_and_scale_errors(text_zh: str, en_ref: str = "") -> Tuple[str, List[str]]:
    """修复常见 AI 品牌直译错误、零宽字符、机器直译瑕疵与英文 billion -> 亿美元 10 倍数量级翻译错误。"""
    zh = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", str(text_zh or ""))
    en = str(en_ref or "")
    if not zh:
        return zh, []
    fixed: List[str] = []
    if zh != str(text_zh or ""):
        fixed.append("strip_zwsp")
    if re.search(r"\banthropic\b", en, re.I) or re.search(r"(?:Claude|Opus|Anthropic|克劳德|人择)", zh, re.I):
        for bad, good in (
            ("一位人类研究人员", "一位 Anthropic 研究人员"),
            ("人类研究人员", "Anthropic 研究人员"),
            ("人类研究员", "Anthropic 研究员"),
            ("人类通讯", "Anthropic 通讯"),
            ("抵制人类", "抵制 Anthropic "),
            ("人类资助", "Anthropic 资助"),
            ("人类公司", "Anthropic 公司"),
            ("人类在克劳德", "Anthropic 在 Claude"),
            ("人类在 Claude", "Anthropic 在 Claude"),
            ("人类在Claude", "Anthropic 在 Claude"),
        ):
            if bad in zh:
                zh = zh.replace(bad, good)
                fixed.append(f"brand:{bad}->{good}")
        if "人择" in zh and "人择原理" not in zh and (re.search(r"\banthropic\b", en, re.I) or re.search(r"(?:Claude|Opus|Anthropic|人工智能|AI|模型|数学家|公司)", zh, re.I)):
            new_zh = re.sub(r"(?<!原理)人择(?!原理)", "Anthropic", zh)
            if new_zh != zh:
                zh = new_zh
                fixed.append("brand:人择->Anthropic")
        if re.search(r"\banthropic\s+engineer\b", en, re.I) and not re.search(r"\bhuman\s+engineer\b", en, re.I) and "人类工程师" in zh:
            zh = zh.replace("人类工程师", "Anthropic 工程师")
            fixed.append("brand:人类工程师->Anthropic 工程师")
        if re.search(r"\banthropic\s+updated\b", en, re.I) and not re.search(r"\bhuman\w*\s+updated\b", en, re.I) and "人类更新了" in zh:
            zh = zh.replace("人类更新了", "Anthropic 更新了")
            fixed.append("brand:人类更新了->Anthropic 更新了")
    if "法学硕士" in zh and not re.search(r"\b(?:law\s+school|juris|master\s+of\s+laws|ll\.m\.)\b", en, re.I) and not re.search(r"(?:法学院|律师|法学学位|硕士学位)", zh):
        if re.search(r"\bllms?\b", en, re.I) or re.search(r"(?:AI|人工智能|模型|智能体|权重|推理|训练|模拟|开源|本地|排行榜|基准|评估|编程|框架|参数|提示|微调|Claude|GPT|DeepSeek|Gemini|ChatGPT|Qwen|Mistral|Python|PyTorch|安全|应用|代码|渗透测试|机器人|开发者)", f"{en} {zh}", re.I):
            zh = zh.replace("法学硕士", "LLM")
            fixed.append("term:法学硕士->LLM")
    if re.search(r"\bsift\b", en, re.I) and "筛选信标" in zh:
        zh = zh.replace("筛选信标", "Sift 信标")
        fixed.append("brand:筛选信标->Sift 信标")
    if re.search(r"\b100%", en) and not re.search(r"\b100\s*(?:x|times|fold)\b", en, re.I) and "百倍" in zh:
        new_zh = zh.replace("超百倍", "超100%").replace("逾百倍", "逾100%").replace("百倍", "100%")
        if new_zh != zh:
            zh = new_zh
            fixed.append("scale:百倍->100%")
    if (re.search(r"\bclaude\b", en, re.I) or re.search(r"Anthropic|AI|人工智能|桌面|模型|提示|黑客|编程|智能体|视频编辑器|日内交易|技能|特工", zh, re.I)) and "克劳德" in zh:
        zh = zh.replace("克劳德", "Claude")
        fixed.append("brand:克劳德->Claude")
    if (re.search(r"\bgemini\b", en, re.I) or re.search(r"google\s*ai|google\s*blog|谷歌|人工智能|前沿|模型|代理|完整课程|计划|升级|AI", zh, re.I)) and "双子座" in zh:
        zh = zh.replace("双子座", "Gemini")
        fixed.append("brand:双子座->Gemini")
    for bad_mt, good_mt in (
        ("编码剂", "编程智能体"),
        ("人工分析编码智能体指数", "Artificial Analysis 编程智能体指数"),
        ("人工分析编程智能体指数", "Artificial Analysis 编程智能体指数"),
        ("人工智能分析智能指数", "Artificial Analysis 智能指数"),
        ("人工分析智能指数", "Artificial Analysis 智能指数"),
        ("AA 情报指数", "AA 智能指数"),
        ("终端长凳", "Terminal-Bench"),
        ("编码台", "Coding Bench"),
        ("创投人工智能", "VentureBeat AI"),
        ("超越飞行员播客", "Beyond The Pilot 播客"),
        ("（咖啡因含量高）", ""),
        ("(咖啡因含量高)", ""),
    ):
        if bad_mt in zh:
            zh = zh.replace(bad_mt, good_mt)
            fixed.append(f"mt:{bad_mt}->{good_mt}")
    if "反重力" in zh and re.search(r"antigravity|varun|gemini|配额|quota", f"{en} {zh}", re.I):
        zh = zh.replace("反重力", "Antigravity ")
        fixed.append("brand:反重力->Antigravity")
    if "美人鱼图" in zh and re.search(r"mermaid|diagram|mcp|statelyai|图表|绘制", f"{en} {zh}", re.I):
        zh = zh.replace("美人鱼图", "Mermaid 图")
        fixed.append("term:美人鱼图->Mermaid 图")
    if "dan wang" in en.lower() and "王丹" in zh:
        zh = zh.replace("（王丹）", "").replace("(王丹)", "").replace("王丹", "丹·王")
        fixed.append("name:王丹->丹·王")
    if re.match(r"^\s*华尔街日报》", zh):
        zh = "《" + zh.lstrip()
        fixed.append("punct:《华尔街日报》")
    if "安全带" in zh and re.search(r"deepseek|vibe|claude|gpt|mistral|grok|cursor|codex|harness|agent|智能体|模型|订阅|subscription", f"{en} {zh}", re.I):
        zh = zh.replace("安全带", "框架")
        fixed.append("mt:安全带->框架")
    if re.search(r"\bfor\s+cyber\b", en, re.I) and "for cyber是" in zh:
        zh = zh.replace("for cyber是", "网络安全版是")
        fixed.append("brand:for_cyber_zh")
    if en:
        for m_bn in re.finditer(r"(?:US)?\$\s*(\d+(?:\.\d+)?)\s*(?:billion|bn)\b", en, re.I):
            raw_num = m_bn.group(1)
            try:
                f_val = float(raw_num)
            except ValueError:
                continue
            if f_val <= 0 or f_val >= 1000:
                continue
            wrong_yi = f"{raw_num}亿美元"
            right_f = round(f_val * 10.0, 2)
            right_str = str(int(right_f)) if float(right_f).is_integer() else f"{right_f:g}"
            right_yi = f"{right_str}亿美元"
            if re.search(rf"(?<!\d){re.escape(wrong_yi)}", zh) and right_yi not in zh:
                zh = re.sub(rf"(?<!\d){re.escape(wrong_yi)}", right_yi, zh)
                fixed.append(f"scale:{wrong_yi}->{right_yi}")
    zh = re.sub(r"Anthropic\s{2,}", "Anthropic ", zh)
    return zh, fixed


def sanitize_item_language(item: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    核心哨兵规则：对单条资讯执行严格的双向语言规范审查与自愈修正。
    返回: (修正后的 item, 修复日志列表)
    """
    fixes = []
    cat = item.get("category", "")

    # 落地工具、实操提示词与前沿视频专区：严格执行双向 *_en 无中文、*_zh 纯中文校验（严禁半英半中 Chinglish）
    if cat in ("tools", "prompts", "videos"):
        app_name = item.get("app_name_en") or item.get("app_name") or "AI Tool"
        # 校验 *_en 字段严禁含中文
        for en_key in ("title_en", "summary_en", "app_hook_en", "overview_en", "prompt_content_en"):
            val = item.get(en_key)
            if val and has_cjk(val):
                item[en_key] = strip_chinglish_to_english(str(val))
                if has_cjk(item[en_key]):
                    item[en_key] = free_translate_en(str(val))
                fixes.append(f"{en_key} 剔除中文混杂并转为纯英文")
        # 校验 tools 的 *_zh 字段必须为流畅中文，彻底消灭半英半中单词替换残留
        if cat == "tools":
            hook_zh = str(item.get("app_hook") or "").strip()
            hook_en = str(item.get("app_hook_en") or "").strip() or strip_chinglish_to_english(hook_zh)
            scen = item.get("scenario_tag") or "💻 编程与开发"
            rt_badge = item.get("runtime_badge") or "开源部署"
            if not hook_zh or not has_cjk(hook_zh) or has_chinglish_seams(hook_zh):
                t_zh = clean_news_text(free_translate_zh(hook_en[:160]))
                if has_cjk(t_zh) and not has_chinglish_seams(t_zh):
                    item["app_hook"] = t_zh[:120]
                    fixes.append("tools.app_hook 重新完整翻译为纯中文")
                else:
                    item["app_hook"] = f"专注于 {scen} 场景的高热度开源 AI 工具，支持 {rt_badge} 与自动化工作流集成"
                    fixes.append("tools.app_hook 清除半英半中乱码")
                item["title_zh"] = f"【{app_name}】{item['app_hook'][:65]}"
                item["title"] = item["title_zh"]

            sum_zh = str(item.get("summary_zh") or "").strip()
            if not sum_zh or not has_cjk(sum_zh) or has_chinglish_seams(sum_zh):
                wk_s = int(item.get("weekly_stars") or (item.get("metrics") or {}).get("weekly_stars") or 0)
                stars_tot = int(item.get("stars") or (item.get("metrics") or {}).get("stars") or 0)
                if item.get("tool_origin") == "github" and wk_s > 0:
                    item["summary_zh"] = f"📈 本周暴涨 +{wk_s:,} ★（总计 ⭐ {stars_tot:,}）· {item.get('app_hook', '')}"
                else:
                    item["summary_zh"] = item.get("app_hook") or f"【{app_name}】面向 {scen} 的 AI 生产力工具"
                fixes.append("tools.summary_zh 清除半英半中残留")

            ov_zh = str(item.get("overview_zh") or "").strip()
            if ov_zh and (has_chinglish_seams(ov_zh) or re.search(r'(?:[A-Za-z0-9\',.-]+\s+){6,}[A-Za-z0-9\',.-]+', ov_zh)):
                hook_c = item.get("app_hook") if (has_cjk(item.get("app_hook", "")) and not has_chinglish_seams(item.get("app_hook", ""))) else f"提供面向 {scen} 的前沿生成式 AI 与自动化工作流能力"
                item["overview_zh"] = f"{app_name} 是一款专注于 {scen} 领域的开源与实战 AI 工具。{hook_c}，支持开发者与创作者快速集成部署。"
                fixes.append("tools.overview_zh 清除英文长句与半英半中")

        if cat == "videos":
            for v_key in ("title_zh", "title"):
                v_val = str(item.get(v_key) or "").strip()
                if v_val:
                    v_val = re.sub(r'^(?:【[^】]+】\s*)?[^：:]{2,25}最新\s*AI\s*前沿解析[：:]\s*', '', v_val)
                    item[v_key] = normalize_ai_terminology_zh(v_val)

        if not item.get("title_zh"):
            item["title_zh"] = item.get("title") or "AI 创新前沿内容"
        if not item.get("title_en"):
            item["title_en"] = free_translate_en(item.get("title") or item["title_zh"])
        if not item.get("summary_zh"):
            item["summary_zh"] = item.get("content_snippet") or "热门 AI 场景落地与多模态动态"
        if not item.get("summary_en"):
            fallback_en = str(item.get("title_en") or item.get("title") or "").strip()
            item["summary_en"] = free_translate_en(item.get("content_snippet") or fallback_en or "Practical AI workflow and prompt template")
        return item, fixes

    # 0. 全衍生字段原子清除自愈（防付费墙/广告/付费通稿残毒与串稿摘要在 content_snippet / summary_zh / ai_analysis / fact_bullets_zh 中回流）
    if cat == "news" and scrub_poisoned_news_item(item):
        fixes.append("news 全衍生字段清除付费墙/广告残毒")
    if cat == "news":
        try:
            from crawlers.content_filters import canonicalize_news_url, clean_techmeme_title, has_semantic_summary_match
            if item.get("url"):
                canon_u = canonicalize_news_url(str(item["url"]))
                if canon_u and canon_u != item["url"] and "bloomberg.com" not in str(item["url"]).lower():
                    item["url"] = canon_u
                    fixes.append("news.url 剔除分享/追踪令牌")
            for tk in ("title", "title_en"):
                if item.get(tk):
                    ct = clean_techmeme_title(str(item[tk]))
                    if ct and ct != item[tk]:
                        item[tk] = ct
                        fixes.append(f"news.{tk} 剥离聚合媒体后缀/零宽字符")
            ref_title = str(item.get("title_en") or item.get("title") or "")
            ref_body = str(item.get("article_content") or item.get("content_snippet") or (" ".join(str(p) for p in (item.get("paragraphs") or [])[:4])))
            cur_sum_en = str(item.get("summary_en") or "")
            cur_bul_en = " ".join(str(x or "") for x in (item.get("fact_bullets_en") or []))
            sum_shifted = bool(cur_sum_en and not has_semantic_summary_match(ref_title, ref_body, cur_sum_en))
            bul_shifted = bool(cur_bul_en and not has_semantic_summary_match(ref_title, ref_body, cur_bul_en))
            if sum_shifted or bul_shifted:
                lead_src = str(item.get("content_snippet") or (item.get("paragraphs") or [""])[0] or ref_title).strip()
                item["summary_en"] = lead_src[:280]
                item["summary_zh"] = ""
                if sum_shifted:
                    # Also reset title_zh so a shifted cross-article Gemini headline cannot survive!
                    item["title_zh"] = ""
                if bul_shifted or sum_shifted:
                    item["fact_bullets_en"] = []
                    item["fact_bullets_zh"] = []
                if isinstance(item.get("ai_analysis"), dict):
                    item["ai_analysis"]["briefing_en"] = item["summary_en"]
                    item["ai_analysis"]["briefing_zh"] = ""
                    item["ai_analysis"]["insight_zh"] = ""
                    item["ai_analysis"]["insight_en"] = ""
                    if bul_shifted or sum_shifted:
                        item["ai_analysis"]["fact_bullets_en"] = []
                        item["ai_analysis"]["fact_bullets_zh"] = []
                fixes.append("news.summary 拦截并自愈跨稿错配摘要/标题/要点")
        except Exception:
            pass

    # 1. 标题治理：title_zh 必须为纯正中文，title_en 必须为纯正英文
    title_zh = item.get("title_zh") or ""
    # 剔除机械伪前缀
    title_zh = re.sub(r'^[【\[].*?[】\]]\s*', '', str(title_zh)).strip()
    if not title_zh or not is_pure_chinese_paragraph(title_zh, min_chars=4):
        raw_en = strip_chinglish_to_english(item.get("title_en") or item.get("title") or title_zh)
        if raw_en:
            t = clean_news_text(free_translate_zh(raw_en[:180]))
            t = re.sub(r'^[【\[].*?[】\]]\s*', '', t).strip()
            if is_pure_chinese_paragraph(t, min_chars=4):
                item["title_zh"] = normalize_ai_terminology_zh(t)
                fixes.append("title_zh 自动翻译重构为纯中文")
            else:
                item["title_zh"] = normalize_ai_terminology_zh(clean_news_text(raw_en))
        else:
            item["title_zh"] = "AI 前沿动态快讯"
    else:
        item["title_zh"] = normalize_ai_terminology_zh(clean_news_text(title_zh))

    # 保证 title_en 存在、剔除末尾媒体括号且不含中文
    title_en = re.sub(r'\s*\([A-Z][A-Za-z0-9\s\.\-&]{1,35}\)\s*$', '', str(item.get("title_en") or item.get("title") or "")).strip()
    if not title_en or has_cjk(title_en):
        item["title_en"] = free_translate_en(strip_chinglish_to_english(title_en) or item.get("title_zh", "AI Industry Update"))
        fixes.append("title_en 纯英文自愈")
    else:
        item["title_en"] = title_en

    # 2. 摘要治理：summary_zh 必须为纯中文，且严禁注入空洞水词
    sum_zh = item.get("summary_zh") or ""
    sum_zh = re.sub(r'^[【\[].*?[】\]]\s*', '', str(sum_zh)).strip()
    sum_zh = re.sub(r'[。！？]?\s*(?:相关动态引发全球产业界广泛讨论与技术跟踪|该动态引发了产业界与前沿开发者的广泛讨论与技术跟踪|该事件反映了当前技术演进与落地实践中的关键考量)[。！]?', '', sum_zh).strip()
    if not sum_zh or not is_pure_chinese_paragraph(sum_zh, min_chars=8):
        cand_en = strip_chinglish_to_english(item.get("summary_en") or item.get("content_snippet") or item.get("article_content") or "")
        if cand_en and len(cand_en) > 20:
            trans_sum = clean_news_text(free_translate_zh(cand_en[:260]))
            trans_sum = re.sub(r'^[【\[].*?[】\]]\s*', '', trans_sum).strip()
            if is_pure_chinese_paragraph(trans_sum, min_chars=8):
                item["summary_zh"] = normalize_ai_terminology_zh(trans_sum)
                fixes.append("summary_zh 自动翻译重构为纯中文")
            else:
                item["summary_zh"] = normalize_ai_terminology_zh(f"{item['title_zh']}。")
        else:
            item["summary_zh"] = normalize_ai_terminology_zh(f"{item['title_zh']}。")
    else:
        item["summary_zh"] = normalize_ai_terminology_zh(clean_news_text(sum_zh))

    sum_en = item.get("summary_en") or ""
    if not sum_en or has_cjk(sum_en):
        item["summary_en"] = free_translate_en(sum_en or item.get("title_en") or "Latest development and technical analysis in AI.")
        fixes.append("summary_en 纯英文自愈")

    # 3. 深度长文实录治理：paragraphs / article_content 与 article_content_zh
    if isinstance(item.get("paragraphs"), list) and item["paragraphs"]:
        try:
            from crawlers.content_filters import clean_article_paragraphs
            cleaned_p = clean_article_paragraphs(
                [str(p) for p in item["paragraphs"]],
                inline_images=item.get("inline_images"),
                cover_caption=item.get("image_caption"),
            )
            if len(cleaned_p) != len(item["paragraphs"]):
                item["paragraphs"] = cleaned_p
                item["article_content"] = "\n\n".join(cleaned_p) if cleaned_p else None
                item["lead_paragraph"] = cleaned_p[0] if cleaned_p else ""
                fixes.append("news.paragraphs 剔除非正文推广/图注/水印杂质")
        except Exception:
            pass
    # 严格判断是否抓取到实质全文；若仅为单句导语/短摘要碎片，坚决置为 None，由前台无缝隐藏中间原文卡片
    art_en = item.get("article_content")
    if art_en:
        art_en_str = str(art_en).strip()
        # 排除少于 220 字符或单句碎片的伪长文
        if len(art_en_str) < 220 or (not '\n' in art_en_str and len(re.findall(r'[.!?]\s+[A-Z]', art_en_str)) < 1):
            item["article_content"] = None
            fixes.append("清理未抓到全文的英文单句导语")

    art_zh = item.get("article_content_zh") or item.get("full_text_zh")
    if (not art_zh or len(str(art_zh).strip()) < 50) and item.get("article_content") and len(str(item.get("article_content") or "").strip()) >= 220:
        art_zh = translate_and_purify_article(str(item.get("article_content") or ""))
    if art_zh and len(str(art_zh).strip()) >= 50:
        # 净化现存的 article_content_zh，过滤掉其中的纯英文或广告段落，保留纯正中文段落
        clean_paras = []
        for p in re.split(r'\n+', str(art_zh)):
            p_clean = re.sub(r'^[【\[].*?[】\]]\s*', '', p).strip()
            if count_chinese_chars(p_clean) >= 6 and not re.search(r'(?:[A-Za-z0-9\',.-]+\s+){8,}[A-Za-z0-9\',.-]+', p_clean):
                clean_paras.append(p_clean)
        # 实质中文长文必须具备 80 个以上汉字
        if clean_paras and count_chinese_chars('\n\n'.join(clean_paras)) >= 80:
            item["article_content_zh"] = '\n\n'.join(clean_paras)
            if item.get("full_text_en") and not str(item.get("full_text_zh") or "").strip():
                item["full_text_zh"] = item["article_content_zh"]
        else:
            item["article_content_zh"] = None
            fixes.append("清理中文过短单句伪长文")
    else:
        # 无中文长文实录或过短，置空以防英文泄露（前台自动降级为AI精炼速览与深度拆解）
        item["article_content_zh"] = None

    # 4. 结构化 AI 深度解读治理：ai_analysis 内部中英对齐
    ai_ana = item.get("ai_analysis")
    if isinstance(ai_ana, dict):
        # briefing_zh
        b_zh = ai_ana.get("briefing_zh")
        if b_zh:
            b_zh_clean = re.sub(r'^[【\[].*?[】\]]\s*', '', str(b_zh)).strip()
            if not is_pure_chinese_paragraph(b_zh_clean, min_chars=12):
                ai_ana["briefing_zh"] = item["summary_zh"]
                fixes.append("ai_analysis.briefing_zh 纠偏为纯中文摘要")
            else:
                ai_ana["briefing_zh"] = clean_news_text(b_zh_clean)
        elif item.get("summary_zh"):
            ai_ana["briefing_zh"] = item["summary_zh"]
            fixes.append("ai_analysis.briefing_zh 由纯净摘要重建")

        if not str(ai_ana.get("briefing_en") or "").strip() and item.get("summary_en"):
            ai_ana["briefing_en"] = item["summary_en"]
                
        # insight_zh (AI 点评)
        ins_zh = ai_ana.get("insight_zh")
        if ins_zh:
            ins_zh_clean = re.sub(r'^[【\[].*?[】\]]\s*', '', str(ins_zh)).strip()
            if not is_pure_chinese_paragraph(ins_zh_clean, min_chars=6):
                ai_ana["insight_zh"] = ""
                fixes.append("ai_analysis.insight_zh 含有英文或模板，安全置空隐藏")
            else:
                ai_ana["insight_zh"] = clean_news_text(ins_zh_clean)
                
        # elements_zh
        elems_zh = ai_ana.get("elements_zh")
        if isinstance(elems_zh, dict):
            for k in ["who", "where", "what", "why"]:
                v = elems_zh.get(k)
                if v and not count_chinese_chars(str(v)) and len(str(v)) > 10:
                    elems_zh[k] = clean_news_text(free_translate_zh(str(v)[:120]))
                    fixes.append(f"ai_analysis.elements_zh.{k} 自动翻译为中文")

    # 4.5. news 新闻六要素与深度事实要点自愈
    if cat == "news":
        # 剔除混入正文段落与事实要点的付费墙/订阅提示杂质
        raw_paras = item.get("paragraphs")
        if isinstance(raw_paras, list):
            cleaned_paras = [p for p in raw_paras if str(p or "").strip() and not is_paywall_or_login_noise(str(p))]
            if len(cleaned_paras) != len(raw_paras):
                item["paragraphs"] = cleaned_paras
                fixes.append("news.paragraphs 清除付费墙/订阅提示残留")
        raw_paras_zh = item.get("paragraphs_zh")
        if isinstance(raw_paras_zh, list):
            cleaned_pzh = [p for p in raw_paras_zh if str(p or "").strip() and not is_paywall_or_login_noise(str(p))]
            if len(cleaned_pzh) != len(raw_paras_zh):
                item["paragraphs_zh"] = cleaned_pzh
                fixes.append("news.paragraphs_zh 清除付费墙/订阅提示残留")

        clean_in_b_zh = [b for b in (item.get("fact_bullets_zh") or []) if str(b or "").strip() and not is_paywall_or_login_noise(str(b))]
        clean_in_b_en = [b for b in (item.get("fact_bullets_en") or []) if str(b or "").strip() and not is_paywall_or_login_noise(str(b))]
        if len(clean_in_b_zh) != len(item.get("fact_bullets_zh") or []) or len(clean_in_b_en) != len(item.get("fact_bullets_en") or []):
            item["fact_bullets_zh"] = clean_in_b_zh
            item["fact_bullets_en"] = clean_in_b_en
            fixes.append("news.fact_bullets 清除付费墙残留")

        b_zh = item.get("fact_bullets_zh") or []
        b_en = item.get("fact_bullets_en") or []
        if len(b_zh) < 3 or len(b_en) < 3:
            try:
                from processor import extract_fact_bullets
                fb_zh, fb_en = extract_fact_bullets(item)
                if fb_zh and len(fb_zh) >= 3:
                    item["fact_bullets_zh"] = fb_zh
                if fb_en and len(fb_en) >= 3:
                    item["fact_bullets_en"] = fb_en
                fixes.append("news.fact_bullets 自动提取补全5W1H六要素")
            except Exception:
                pass
        
        # 净化套话与误混入的整句英文
        clean_b_zh = []
        forbidden_phrases_zh = ["推动相关工程应用落地", "关键指标与工程规格", "涉及 $"]
        t_zh = str(item.get("title_zh") or "")
        for b in (item.get("fact_bullets_zh") or []):
            b_s = str(b)
            for fz in forbidden_phrases_zh:
                b_s = b_s.replace(fz, "前沿落地验证与技术推进")
            if b_s == f"核心突破：{t_zh}":
                b_s = f"【技术突破】{t_zh}的技术架构演进与能力升级"
            m_tag = re.match(r'^(【[^】]+】)\s*(.*)$', b_s)
            tag_p = m_tag.group(1) if m_tag else ""
            body_p = m_tag.group(2) if m_tag else b_s
            if re.search(r'(?:[A-Za-z][A-Za-z0-9\'\-\.]*\s+){6,}[A-Za-z]', body_p):
                tr_b = clean_news_text(free_translate_zh(body_p[:280]), preserve_paragraphs=False)
                if count_chinese_chars(tr_b) >= 6:
                    b_s = f"{tag_p}{tr_b}"
                    fixes.append("news.fact_bullets_zh 翻译剔除残留整句英文")
            clean_b_zh.append(b_s)
        item["fact_bullets_zh"] = clean_b_zh

        clean_b_en = []
        forbidden_phrases_en = ["for developer evaluation", "benchmark metrics"]
        for b in (item.get("fact_bullets_en") or []):
            b_s = str(b)
            for fe in forbidden_phrases_en:
                b_s = b_s.replace(fe, "industry benchmark performance")
            clean_b_en.append(b_s)
        item["fact_bullets_en"] = clean_b_en

    # 5. celebrity 社交大V 原文引用与全文实录治理 (保证 quote_zh/full_text_zh 纯中文，quote_en/full_text_en 纯英文)
    if cat == "celebrity" or item.get("sub_category") == "viral_post" or item.get("is_viral"):
        q_zh = item.get("quote_zh") or ""
        if not q_zh or not is_pure_chinese_paragraph(q_zh, min_chars=6):
            source_en = item.get("quote_en") or item.get("full_text_en") or item.get("content_snippet") or item.get("title_en") or item.get("title") or ""
            if source_en:
                trans_q = clean_news_text(free_translate_zh(source_en[:350]))
                if is_pure_chinese_paragraph(trans_q, min_chars=6):
                    item["quote_zh"] = normalize_ai_terminology_zh(trans_q)
                    fixes.append("celebrity.quote_zh 自动翻译重构为纯中文")
                else:
                    item["quote_zh"] = normalize_ai_terminology_zh(f"{item.get('title_zh', '科技领袖最新深度发声')}。")
            else:
                item["quote_zh"] = normalize_ai_terminology_zh(f"{item.get('title_zh', '科技领袖最新深度发声')}。")
        else:
            item["quote_zh"] = normalize_ai_terminology_zh(clean_news_text(q_zh, preserve_paragraphs=True))

        ft_zh = item.get("full_text_zh") or ""
        ft_en_ref = str(item.get("full_text_en") or "")
        en_lines = ft_en_ref.count("\n")

        needs_trans = (
            not ft_zh 
            or not is_pure_chinese_paragraph(ft_zh, min_chars=6)
            or (len(ft_en_ref) > 180 and len(ft_zh) < len(ft_en_ref) * 0.25)
        )

        if needs_trans:
            if en_lines >= 3:
                en_paras = [p.strip() for p in ft_en_ref.split("\n") if p.strip()]
                zh_paras = [clean_news_text(free_translate_zh(p)) for p in en_paras]
                item["full_text_zh"] = normalize_ai_terminology_zh("\n\n".join(zh_paras))
            else:
                item["full_text_zh"] = normalize_ai_terminology_zh(
                    clean_news_text(free_translate_zh(ft_en_ref), preserve_paragraphs=True)
                )

            # 强化兜底：若依然严重不足 25% 水位线，尝试从 quote_zh / summary_zh 扩展（严禁截断 full_text_en）
            if len(ft_en_ref) > 180 and len(item.get("full_text_zh", "")) < len(ft_en_ref) * 0.25:
                alt_zh = item.get("quote_zh") or item.get("summary_zh") or item.get("title_zh") or ""
                if len(alt_zh) >= len(ft_en_ref) * 0.25:
                    item["full_text_zh"] = alt_zh
            fixes.append("celebrity.full_text_zh 纯中文无损译文自愈")
        else:
            cleaned_ft_zh = normalize_ai_terminology_zh(clean_news_text(ft_zh, preserve_paragraphs=True))
            if en_lines >= 3 and cleaned_ft_zh.count("\n") <= 1:
                zh_sents = [s.strip() for s in re.split(r'(?<=[。！？!\?])\s*', cleaned_ft_zh) if s.strip()]
                if len(zh_sents) >= 3:
                    cleaned_ft_zh = "\n\n".join(zh_sents)
                elif "。" in cleaned_ft_zh:
                    cleaned_ft_zh = cleaned_ft_zh.replace("。", "。\n\n").strip()
            item["full_text_zh"] = cleaned_ft_zh

        q_en = item.get("quote_en") or item.get("title_en") or ""
        if not q_en or has_cjk(q_en):
            item["quote_en"] = free_translate_en(strip_chinglish_to_english(q_en) or item.get("quote_zh") or "Influential technical perspective and frontier update.")
            fixes.append("celebrity.quote_en 纯英文自愈")
        ft_en = item.get("full_text_en") or item.get("content_snippet") or item["quote_en"]
        if not ft_en or has_cjk(ft_en):
            item["full_text_en"] = free_translate_en(strip_chinglish_to_english(ft_en) or item.get("full_text_zh") or item["quote_en"])
            fixes.append("celebrity.full_text_en 纯英文自愈")

        if item.get("author_role_en") and has_cjk(item["author_role_en"]):
            item["author_role_en"] = free_translate_en(str(item["author_role_en"]))
            fixes.append("celebrity.author_role_en 纯英文自愈")
        elif not item.get("author_role_en"):
            item["author_role_en"] = "AI Engineer / Tech Builder"

        raw_auth = str(item.get("author") or "").strip()
        auth_en = item.get("author_en")
        if not auth_en or has_cjk(auth_en):
            if has_cjk(raw_auth):
                clean_auth = re.sub(r'[\u4e00-\u9fff\s]+', ' ', raw_auth).strip()
                item["author_en"] = clean_auth or "AI Pioneer"
            else:
                item["author_en"] = raw_auth or "AI Pioneer"
            fixes.append("celebrity.author_en 纯英文自愈")

    # 6. 全量 *_en 字段严禁中文字符硬性兜底
    for en_field in ("title_en", "summary_en", "author_en", "author_role_en", "best_for_en"):
        val = item.get(en_field)
        if val and has_cjk(val):
            item[en_field] = free_translate_en(strip_chinglish_to_english(str(val)))
            fixes.append(f"{en_field} 剔除残余中文字符")
    if "spec_tags_en" in item and isinstance(item["spec_tags_en"], list):
        item["spec_tags_en"] = [re.sub(r'[\u4e00-\u9fff#]', '', str(t)).strip() for t in item["spec_tags_en"]]
        item["spec_tags_en"] = [t for t in item["spec_tags_en"] if t] or ["AI", "Tech"]

    # 7. AI 品牌直译与 billion->亿美元 10x 数量级自愈（仅针对含英文原文参照的字段）
    en_ref_all = "\n".join(
        str(item.get(k) or "")
        for k in ("title_en", "summary_en", "quote_en", "full_text_en")
        if item.get(k)
    )
    if en_ref_all:
        for zh_k, ref_k in (
            ("title_zh", "title_en"),
            ("summary_zh", "summary_en"),
            ("quote_zh", "quote_en"),
            ("full_text_zh", "full_text_en"),
            ("article_content_zh", "article_content"),
        ):
            val_zh = item.get(zh_k)
            if val_zh:
                ref_txt = str(item.get(ref_k) or en_ref_all)
                if zh_k == "title_zh":
                    ref_txt = f"{item.get('title_en') or ''}\n{item.get('summary_en') or ''}"
                elif zh_k == "summary_zh":
                    ref_txt = f"{item.get('title_en') or ''}\n{item.get('summary_en') or ''}"
                new_zh, zh_fixes = fix_zh_brand_and_scale_errors(str(val_zh), ref_txt)
                if zh_fixes:
                    item[zh_k] = new_zh
                    fixes.extend(zh_fixes)
        if isinstance(item.get("ai_analysis"), dict) and item["ai_analysis"].get("briefing_zh"):
            new_b, b_fixes = fix_zh_brand_and_scale_errors(
                str(item["ai_analysis"]["briefing_zh"]),
                f"{item.get('title_en') or ''}\n{item.get('summary_en') or ''}",
            )
            if b_fixes:
                item["ai_analysis"]["briefing_zh"] = new_b
                fixes.extend(b_fixes)

    return item, fixes


def run_pipeline_language_audit(items: List[Dict[str, Any]], max_workers: int = 8) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    全量流水线语言质检与自愈网关。
    在所有新资讯入库前并发执行，确保 100% 达标。
    """
    if not items:
        return items, {"total": 0, "fixed": 0, "clean": 0}
        
    print(f"🛡️ [语言质检哨兵] 启动对 {len(items)} 条资讯的多语言纯净度质检与自愈流水线...")
    
    fixed_count = 0
    clean_items = []
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(sanitize_item_language, items))
        
    for sanitized_item, fixes in results:
        if fixes:
            fixed_count += 1
        clean_items.append(sanitized_item)
        
    stats = {
        "total": len(items),
        "fixed": fixed_count,
        "clean": len(items) - fixed_count
    }
    
    print(f"🛡️ [语言质检哨兵] 审查完毕: 共 {stats['total']} 条 | 完美达标: {stats['clean']} 条 | 拦截并自愈: {stats['fixed']} 条")
    return clean_items, stats


if __name__ == "__main__":
    # 支持命令行独立自检与校验测试
    verify_only = "--verify-only" in sys.argv
    target_files = ["public/data/latest_news.json", "data/latest_news.json"]
    for test_file in target_files:
        if not os.path.exists(test_file):
            continue
        with open(test_file, "r", encoding="utf-8") as f:
            d = json.load(f)
        _raw_items = d.get("items") or [it for cat in d.get("grouped", {}).values() if isinstance(cat, list) for it in cat]
        items = []
        _seen_flat_ids = set()
        for _it in _raw_items:
            if not isinstance(_it, dict):
                continue
            _fid = str(_it.get("id") or "").strip()
            if _fid and _fid in _seen_flat_ids:
                continue
            if _fid:
                _seen_flat_ids.add(_fid)
            items.append(_it)
        if verify_only:
            violations = 0
            for idx, it in enumerate(items):
                # 检查中文长文
                zh = it.get("article_content_zh")
                if zh:
                    paras = [p.strip() for p in re.split(r'\n+', str(zh)) if p.strip()]
                    for p in paras:
                        if not is_pure_chinese_paragraph(p, min_chars=6):
                            violations += 1
                            print(f"❌ 违规长文段落 [{it.get('id')}]: {p[:60]}...")
                # 检查标题与摘要必须具备中文
                for f_zh in ("title_zh", "summary_zh"):
                    v = str(it.get(f_zh) or "")
                    if v and not re.search(r'[\u4e00-\u9fff]', v):
                        violations += 1
                        print(f"❌ 缺少中文内容 [{it.get('id')}][{f_zh}]: {v[:60]}...")
                # 检查大V引用与全文必须具备中文
                if it.get("category") == "celebrity":
                    for f_zh in ("quote_zh", "full_text_zh"):
                        v = str(it.get(f_zh) or "")
                        if v and not re.search(r'[\u4e00-\u9fff]', v):
                            violations += 1
                            print(f"❌ 引用/全文缺少中文 [{it.get('id')}][{f_zh}]: {v[:60]}...")
                # 检查所有英文字段严禁中文字符
                for f_en in ("title_en", "summary_en", "author_en", "author_role_en", "quote_en", "full_text_en", "best_for_en"):
                    v = str(it.get(f_en) or "")
                    if v and re.search(r'[\u4e00-\u9fff]', v):
                        violations += 1
                        print(f"❌ 英文字段含中文字符 [{it.get('id')}][{f_en}]: {v[:60]}...")

            if violations == 0:
                print(f"✅ 质检通过：{len(items)} 条资讯 100% 满足严格双语纯净度规范！")
            else:
                print(f"⚠️ 质检发现 {violations} 处语言规范不达标！将触发自愈修复...")
                sys.exit(1)
        else:
            is_public = "public" in test_file.replace("\\", "/").split("/")
            cleaned, stats = run_pipeline_language_audit(items)
            
            cleaned_by_id = {}
            for it in cleaned:
                it_id = it.get("id") or it.get("url")
                if it_id:
                    cleaned_by_id[it_id] = it

            if is_public:
                STRIP_PUBLIC_KEYS = {
                    'original_content', 'article_content_en', 'article_content_zh',
                    'full_raw_text', 'wechat_audit', 'wechat_article_draft', 'raw_payload',
                    'wechat_published_draft', 'processed_mark', 'processed_status',
                    'processed_at', 'media_checked', 'raw_content', 'raw_html'
                }
                def _strip_pub(it, cat_hint=None):
                    if not isinstance(it, dict):
                        return it
                    c = {k: v for k, v in it.items() if k not in STRIP_PUBLIC_KEYS and v is not None}
                    cat = cat_hint or c.get('category')
                    if cat == 'celebrity':
                        fte = (c.get('full_text_en') or c.get('title_en') or '').strip()
                        if fte:
                            c['full_text_en'] = fte
                            for k in ['quote_en', 'summary_en', 'content_snippet', 'title_en']:
                                if (c.get(k) or '').strip() == fte: c.pop(k, None)
                        ftz = (c.get('full_text_zh') or c.get('title_zh') or '').strip()
                        if ftz:
                            c['full_text_zh'] = ftz
                            for k in ['quote_zh', 'summary_zh', 'title_zh']:
                                if (c.get(k) or '').strip() == ftz: c.pop(k, None)
                    elif cat == 'news':
                        if c.get('content_snippet') == c.get('summary_en'):
                            c.pop('content_snippet', None)
                        if c.get('article_content') and len(c['article_content']) > 2800:
                            c['article_content'] = c['article_content'][:2800] + '...'
                        if c.get('article_content_zh') and len(c['article_content_zh']) > 1800:
                            c['article_content_zh'] = c['article_content_zh'][:1800] + '...'
                        if isinstance(c.get('paragraphs'), list) and len(c['paragraphs']) > 12:
                            c['paragraphs'] = c['paragraphs'][:12]
                    return c

                category_caps = {"news": 30, "celebrity": 30, "tools": 25, "videos": 24, "prompts": 15, "viral_posts": 15}
                for strip_k in ["items", "celebrity", "leader_opinions"]:
                    d.pop(strip_k, None)
                if "grouped" in d and isinstance(d["grouped"], dict):
                    for cat_k, cat_list in d["grouped"].items():
                        if isinstance(cat_list, list):
                            limit = category_caps.get(cat_k, len(cat_list))
                            if cat_k == "videos":
                                verts = [x for x in cat_list if isinstance(x, dict) and (x.get("aspect_ratio") == "9:16" or x.get("platform") in ("shorts", "tiktok"))]
                                horizs = [x for x in cat_list if x not in verts]
                                selected = horizs[:16] + verts[:8]
                                if len(selected) < limit:
                                    rem = [x for x in cat_list if x not in selected]
                                    selected.extend(rem[:limit - len(selected)])
                                target_slice = selected[:limit]
                            else:
                                target_slice = cat_list[:limit]
                            d["grouped"][cat_k] = [
                                _strip_pub(cleaned_by_id.get(it.get("id") or it.get("url"), it), cat_k)
                                for it in target_slice
                            ]
                if "viral_ticker_tweets" in d and isinstance(d["viral_ticker_tweets"], list):
                    d["viral_ticker_tweets"] = [
                        _strip_pub(cleaned_by_id.get(it.get("id") or it.get("url"), it), "celebrity")
                        for it in d["viral_ticker_tweets"]
                    ]
                if "top_three" in d and isinstance(d["top_three"], list):
                    d["top_three"] = [
                        _strip_pub(cleaned_by_id.get(it.get("id") or it.get("url"), it), "news")
                        for it in d["top_three"]
                    ]
            else:
                # Deduplicate cleaned items by id so grouped.celebrity never absorbs viral_posts twins
                deduped_cleaned = []
                _seen_clean_ids = set()
                for _cit in cleaned:
                    if not isinstance(_cit, dict):
                        continue
                    _cid = str(_cit.get("id") or "").strip()
                    if _cid and _cid in _seen_clean_ids:
                        continue
                    if _cid:
                        _seen_clean_ids.add(_cid)
                    deduped_cleaned.append(_cit)
                d["items"] = deduped_cleaned
                if "grouped" in d and isinstance(d["grouped"], dict):
                    for cat_k in d["grouped"]:
                        if isinstance(d["grouped"][cat_k], list):
                            if cat_k == "viral_posts":
                                _vp_out = []
                                _vp_counts = {}
                                for _vit in deduped_cleaned:
                                    if not (_vit.get("sub_category") == "viral_post" or (_vit.get("category") == "celebrity" and _vit.get("is_viral"))):
                                        continue
                                    _vh = str(_vit.get("author_handle") or _vit.get("author") or "").strip().lower().lstrip("@")
                                    if _vh:
                                        if _vp_counts.get(_vh, 0) >= 2:
                                            continue
                                        _vp_counts[_vh] = _vp_counts.get(_vh, 0) + 1
                                    _vp_out.append(_vit)
                                d["grouped"][cat_k] = _vp_out
                            else:
                                d["grouped"][cat_k] = [it for it in deduped_cleaned if it.get("category") == cat_k]

            _tmp_path = f"{test_file}.tmp"
            with open(_tmp_path, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(_tmp_path, test_file)
            print(f"🎉 质检与自愈完成并已写回 (轻量化无空白压缩): {test_file}")

