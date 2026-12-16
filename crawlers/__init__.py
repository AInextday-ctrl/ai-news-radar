"""
Crawlers Module - Dedicated, Isolated Source Crawlers
=====================================================
Each news source has its own isolated crawler implementation to guarantee:
1. Complete separation of concerns: modifying one source never impacts another.
2. Source-specific DOM selectors, anti-bot handling, and syndication resolution.
3. Lockable contracts: once verified and accepted by user, each module is locked.
"""

from __future__ import annotations

from .reuters_crawler import crawl_reuters, is_reuters_url
from .bloomberg_crawler import crawl_bloomberg, is_bloomberg_url, resolve_bloomberg_broadcast_media
from .fortune_crawler import crawl_fortune, is_fortune_url
from .wsj_crawler import crawl_wsj, is_wsj_url
from .forbes_crawler import crawl_forbes, is_forbes_url
from .verge_crawler import crawl_verge, is_verge_url
from .nyt_crawler import crawl_nyt, is_nyt_url
from .wapo_crawler import crawl_wapo, is_wapo_url
from .washsun_crawler import crawl_washsun, is_washsun_url
from .ft_crawler import crawl_ft, is_ft_url
from .wired_crawler import crawl_wired, is_wired_url
from .mittr_crawler import crawl_mittr, is_mittr_url
from .techcrunch_crawler import crawl_techcrunch, is_techcrunch_url
from .arstechnica_crawler import crawl_arstechnica, is_arstechnica_url
from .cnbc_crawler import crawl_cnbc, is_cnbc_url
from .decoder_crawler import crawl_decoder, is_decoder_url
from .openai_crawler import crawl_openai, is_openai_url
from .siliconangle_crawler import crawl_siliconangle, is_siliconangle_url
from .semafor_crawler import crawl_semafor, is_semafor_url
from .coindesk_crawler import crawl_coindesk, is_coindesk_url
from .cbsnews_crawler import crawl_cbsnews, is_cbsnews_url
from .ifixit_crawler import crawl_ifixit, is_ifixit_url
from .nineto5mac_crawler import crawl_nineto5mac, is_nineto5mac_url
from .tomshardware_crawler import crawl_tomshardware, is_tomshardware_url
from .bbc_crawler import crawl_bbc, is_bbc_url
from .nypost_crawler import crawl_nypost, is_nypost_url
from .techfundingnews_crawler import crawl_techfundingnews, is_techfundingnews_url
from .ign_crawler import crawl_ign, is_ign_url
from .anthropic_crawler import crawl_anthropic, is_anthropic_url
from .techeu_crawler import crawl_techeu, is_techeu_url
from .deepmind_crawler import crawl_deepmind, is_deepmind_url
from .hackernews_crawler import crawl_hackernews, is_hackernews_url
from .venturebeat_crawler import crawl_venturebeat, is_venturebeat_url
from .axios_crawler import crawl_axios, is_axios_url
from .guardian_crawler import crawl_guardian, is_guardian_url
from .googleblog_crawler import crawl_googleblog, is_googleblog_url
from .businessinsider_crawler import crawl_businessinsider, is_businessinsider_url
from .politico_crawler import crawl_politico, is_politico_url
from .theregister_crawler import crawl_theregister, is_theregister_url
from .barrons_crawler import crawl_barrons, is_barrons_url
from .nikkei_crawler import crawl_nikkei, is_nikkei_url
from .economist_crawler import crawl_economist, is_economist_url
from .marketwatch_crawler import crawl_marketwatch, is_marketwatch_url
from .theblock_crawler import crawl_theblock, is_theblock_url
from .content_filters import is_low_value_roundup_or_promo, detect_low_value_roundup_or_promo, is_ad_or_promo_image, strip_ad_and_promo_tags

__all__ = [
    "crawl_reuters",
    "is_reuters_url",
    "crawl_bloomberg",
    "is_bloomberg_url",
    "resolve_bloomberg_broadcast_media",
    "crawl_fortune",
    "is_fortune_url",
    "crawl_wsj",
    "is_wsj_url",
    "crawl_forbes",
    "is_forbes_url",
    "crawl_verge",
    "is_verge_url",
    "crawl_nyt",
    "is_nyt_url",
    "crawl_wapo",
    "is_wapo_url",
    "crawl_washsun",
    "is_washsun_url",
    "crawl_ft",
    "is_ft_url",
    "crawl_wired",
    "is_wired_url",
    "crawl_mittr",
    "is_mittr_url",
    "crawl_techcrunch",
    "is_techcrunch_url",
    "crawl_arstechnica",
    "is_arstechnica_url",
    "crawl_cnbc",
    "is_cnbc_url",
    "crawl_decoder",
    "is_decoder_url",
    "crawl_openai",
    "is_openai_url",
    "crawl_siliconangle",
    "is_siliconangle_url",
    "crawl_semafor",
    "is_semafor_url",
    "crawl_coindesk",
    "is_coindesk_url",
    "crawl_cbsnews",
    "is_cbsnews_url",
    "crawl_ifixit",
    "is_ifixit_url",
    "crawl_nineto5mac",
    "is_nineto5mac_url",
    "crawl_tomshardware",
    "is_tomshardware_url",
    "crawl_bbc",
    "is_bbc_url",
    "crawl_nypost",
    "is_nypost_url",
    "crawl_techfundingnews",
    "is_techfundingnews_url",
    "crawl_ign",
    "is_ign_url",
    "crawl_anthropic",
    "is_anthropic_url",
    "crawl_techeu",
    "is_techeu_url",
    "crawl_deepmind",
    "is_deepmind_url",
    "crawl_hackernews",
    "is_hackernews_url",
    "crawl_venturebeat",
    "is_venturebeat_url",
    "crawl_axios",
    "is_axios_url",
    "crawl_guardian",
    "is_guardian_url",
    "crawl_googleblog",
    "is_googleblog_url",
    "crawl_businessinsider",
    "is_businessinsider_url",
    "crawl_politico",
    "is_politico_url",
    "crawl_theregister",
    "is_theregister_url",
    "crawl_barrons",
    "is_barrons_url",
    "crawl_nikkei",
    "is_nikkei_url",
    "crawl_economist",
    "is_economist_url",
    "crawl_marketwatch",
    "is_marketwatch_url",
    "crawl_theblock",
    "is_theblock_url",
    "is_low_value_roundup_or_promo",
    "detect_low_value_roundup_or_promo",
    "is_ad_or_promo_image",
    "strip_ad_and_promo_tags"
]
