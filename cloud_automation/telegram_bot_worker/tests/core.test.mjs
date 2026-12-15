import test from "node:test";
import assert from "node:assert/strict";

import { getPricingPlans, getSourceAuthorityScore, isPremiumSource } from "../src/config.js";
import { areSameStory, rankAndDisperseNews } from "../src/ranker.js";
import {
  buildLanguageInlineKeyboard,
  buildPersistentKeyboard,
  detectLanguage,
  localizeSource,
  maskTitleForTeaser,
  matchKeyboardAction,
  SUPPORTED_LANGS,
  t,
} from "../src/i18n.js";
import {
  buildMultilingualSeoHashtags,
  buildPublicDigestMessage,
  buildPublicRealtimeFlashMessage,
  buildShareGroupUrl,
  buildVipArticleDeepLink,
  buildVipBriefingCard,
  curateVipBriefingSlice,
  pushVipRealtimeAlerts,
} from "../src/broadcaster.js";
import { handleTelegramUpdate, isArticleAllowedForFreeUser } from "../src/bot.js";
import { pickDigestLangForSlot } from "../src/cron.js";
import { isUserInDndWindow } from "../src/db.js";
import {
  formatArticleCaptionHtml,
  formatTweetCardHtml,
  paginateArticleBody,
  splitIntoAiryParagraphs,
  stripRedundantTweetPrefix,
} from "../src/formatter.js";
import { toMicroUnits } from "../src/payment.js";

test("detectLanguage covers global Telegram languages with English default", () => {
  assert.equal(detectLanguage(""), "en");
  assert.equal(detectLanguage("en-US"), "en");
  assert.equal(detectLanguage("zh-hans"), "zh-hans");
  assert.equal(detectLanguage("zh-CN"), "zh-hans");
  assert.equal(detectLanguage("zh-TW"), "zh-hant");
  assert.equal(detectLanguage("zh-HK"), "zh-hant");
  assert.equal(detectLanguage("ru"), "ru");
  assert.equal(detectLanguage("uk"), "ru");
  assert.equal(detectLanguage("pt-BR"), "pt");
  assert.equal(detectLanguage("ja"), "ja");
  assert.equal(detectLanguage("ar"), "ar");
  assert.equal(detectLanguage("unknown-xyz"), "en");
  assert.equal(SUPPORTED_LANGS.length, 15);
});

test("maskTitleForTeaser hard-truncates to first 3-5 chars/words + solid block mask", () => {
  const enTitle = "OpenAI Weighs New Enterprise Pricing Tier Ahead of Next Flagship Model";
  const maskedEn = maskTitleForTeaser(enTitle, "en");
  assert.ok(maskedEn.endsWith("░░░░"));
  assert.ok(maskedEn.startsWith("OpenAI Weighs New"));
  assert.ok(!maskedEn.includes("Flagship"), "Must never leak full headline in masked preview");

  const zhTitle = "英伟达新一代AI机架供应链迎来关键封装瓶颈";
  const maskedZh = maskTitleForTeaser(zhTitle, "zh-hans");
  assert.ok(maskedZh.endsWith("░░░░"));
  assert.ok(maskedZh.startsWith("英伟达新"));
  assert.ok(!maskedZh.includes("封装瓶颈"), "Must never leak full Chinese headline");
});

test("persistent keyboard buttons map cleanly back to actions across languages", () => {
  for (const lang of ["en", "zh-hans", "zh-hant", "ru", "ja", "ko", "es"]) {
    const kb = buildPersistentKeyboard(lang);
    assert.equal(kb.is_persistent, true);
    assert.equal(matchKeyboardAction(kb.keyboard[0][0].text), "checkin");
    assert.equal(matchKeyboardAction(kb.keyboard[0][1].text), "today");
    assert.equal(matchKeyboardAction(kb.keyboard[1][0].text), "premium");
    assert.equal(matchKeyboardAction(kb.keyboard[1][1].text), "celebs");
    assert.equal(matchKeyboardAction(kb.keyboard[2][0].text), "tools");
    assert.equal(matchKeyboardAction(kb.keyboard[2][1].text), "freebies");
    assert.equal(matchKeyboardAction(kb.keyboard[3][0].text), "vip");
    assert.equal(matchKeyboardAction(kb.keyboard[3][1].text), "lang");
  }
  const langKb = buildLanguageInlineKeyboard(false);
  assert.equal(langKb.inline_keyboard.flat().length, 15);
});

test("premium source taxonomy and localized media names", () => {
  assert.equal(isPremiumSource("Bloomberg", false), true);
  assert.equal(isPremiumSource("Wall Street Journal", false), true);
  assert.equal(isPremiumSource("Financial Times", false), true);
  assert.equal(isPremiumSource("Hacker News", false), false);
  assert.equal(isPremiumSource("FOX40", true), false);
  assert.equal(localizeSource("Bloomberg", "zh-hans"), "彭博社");
  assert.equal(localizeSource("Wall Street Journal", "zh-hans"), "华尔街日报");
  assert.equal(localizeSource("Financial Times", "zh-hans"), "金融时报");
  assert.equal(localizeSource("The New York Times", "zh-hans"), "纽约时报");
});

test("pricing switches automatically from founding early-bird to standard after limit", () => {
  const early = getPricingPlans({}, 12);
  assert.equal(early.isFoundingOpen, true);
  assert.equal(early.foundingLeft, 88);
  assert.equal(early.plans.month.price, 6.9);
  assert.equal(early.plans.quarter.price, 12.9);
  assert.equal(early.plans.year.price, 39.9);

  const std = getPricingPlans({}, 100);
  assert.equal(std.isFoundingOpen, false);
  assert.equal(std.plans.quarter.price, 16.9);
  assert.equal(std.plans.year.price, 49.9);
});

test("micro-unit conversion avoids IEEE754 float mismatch for exact 4-decimal USDT matching", () => {
  assert.equal(toMicroUnits("16.9042"), 16_904_200n);
  assert.equal(toMicroUnits("6.9001"), 6_900_100n);
  assert.equal(toMicroUnits("49.9999"), 49_999_900n);
});

test("multilingual Telegram SEO hashtags stay concise and include dynamic entities", () => {
  const tags = buildMultilingualSeoHashtags([
    { source: "Bloomberg", title_en: "OpenAI and Nvidia expand datacenter deal" },
    { source: "Financial Times", title_en: "DeepSeek releases reasoning paper" },
  ]);
  assert.ok(tags.includes("#AINews"));
  assert.ok(tags.includes("#AI资讯"));
  assert.ok(tags.includes("#НовостиИИ"));
  assert.ok(tags.includes("#Bloomberg"));
  assert.ok(tags.includes("#OpenAI"));
  assert.ok(tags.split(" ").length <= 9, "Keep tags <= 9 to avoid Telegram anti-spam penalty");
});

test("magazine formatter splits dense walls of text into airy paragraphs and expandable fold", () => {
  const denseZh =
    "第一句话讲述英伟达最新AI芯片架构的重大突破，性能提升显著。第二句话分析台积电先进封装产能目前极度紧张，交期拉长至六个季度。" +
    "第三句话指出微软与谷歌正在加速自研推理芯片以降低对单一供应商的依赖。第四句话提到华尔街分析师上调了全年资本开支预期至两千亿美元。" +
    "第五句话补充了亚洲供应链在高频基板与散热模组上的最新订单变化。第六句话披露了香港对冲基金在高杠杆半导体ETF上的剧烈回撤情况。" +
    "第七句话引用了业内资深基金经理对本轮算力投资周期可持续性的冷静判断。第八句话总结了未来十二个月企业级AI落地变现的关键考核指标。";

  const paras = splitIntoAiryParagraphs(denseZh, "zh-hans");
  assert.ok(paras.length >= 3, `Expected airy split >= 3 paragraphs, got ${paras.length}`);

  const caption = formatArticleCaptionHtml({
    badge: "💎",
    sourceName: "彭博社",
    pubDate: "2026-12-14 02:30",
    title: "测试Beacon获2000万美元融资",
    bullets: ["【核心事件】测试要点一", "【关键数据】测试要点二"],
    takeawaysLabel: "💡 <b>核心要点</b>",
    lang: "zh-hans",
  });
  assert.ok(caption.includes("<blockquote>"));
  assert.ok(caption.includes("Beacon 获 2000 万"));
  assert.ok(caption.includes("① <b>核心事件</b>｜测试要点一"));

  const longBody = Array(7).fill(denseZh.slice(0, 120)).join("\n\n");
  const page1 = paginateArticleBody({ rawBody: longBody, lang: "zh-hans", sourceName: "彭博社", page: 1 });
  assert.ok(page1.totalPages >= 2, "Long Chinese report should paginate cleanly into >= 2 white-background pages");
  assert.ok(!page1.html.includes("<blockquote expandable>"), "Should NOT trap full report inside pink blockquote");
  assert.ok(page1.html.includes("▎ "), "Chinese lead should use crisp accent bar instead of blurry italic");
  assert.ok(page1.html.includes("1 / "));
  const page2 = paginateArticleBody({ rawBody: longBody, lang: "zh-hans", sourceName: "彭博社", page: 2 });
  assert.equal(page2.page, 2);
  assert.ok(page2.html.includes("2 / "));
});

test("VIP briefing slice enforces News-first (<=3), 1 non-RT celebrity, and 1 practical pick", () => {
  const sample = [
    { id: "n1", category: "news", is_premium: 0, published_at: "2026-12-14T12:00:00Z" },
    { id: "n2", category: "news", is_premium: 1, published_at: "2026-12-14T11:00:00Z" },
    { id: "n3", category: "news", is_premium: 0, published_at: "2026-12-14T10:00:00Z" },
    { id: "n4", category: "news", is_premium: 1, published_at: "2026-12-14T13:00:00Z" },
    { id: "c1", category: "celebrity", title_en: "RT @someone: retweet noise", published_at: "2026-12-14T13:30:00Z" },
    { id: "c2", category: "celebrity", title_en: "Original deep insight on agents", published_at: "2026-12-14T12:30:00Z" },
    { id: "c3", category: "celebrity", title_en: "Older insight", published_at: "2026-12-14T09:00:00Z" },
    { id: "f1", category: "freebies", published_at: "2026-12-14T13:00:00Z" },
    { id: "t1", category: "tools", published_at: "2026-12-14T12:00:00Z" },
  ];
  const slice = curateVipBriefingSlice(sample);
  assert.equal(slice.leadNews.length, 3);
  assert.equal(slice.totalNews, 4);
  assert.equal(slice.leadNews[0].id, "n4", "Newest paywalled news should lead");
  assert.equal(slice.leadNews[1].id, "n2");
  assert.equal(slice.celebPick.id, "c2", "Original post should beat newer RT");
  assert.equal(slice.totalCelebs, 3);
  assert.equal(slice.otherPick.id, "t1", "Top surging tool leads other practical pick");
  assert.equal(slice.totalOthers, 2);
});

test("DND quiet hours default 23:00-07:00 respects user local timezone and toggle", () => {
  const zhUser = { lang: "zh-hans", dnd_enabled: 1, dnd_start_hour: 23, dnd_end_hour: 7, tz_offset: 8 };
  // 15:30 UTC == 23:30 UTC+8 (inside DND)
  assert.equal(isUserInDndWindow(zhUser, new Date("2026-12-14T15:30:00Z")), true);
  // 22:59 UTC == 06:59 UTC+8 (inside DND)
  assert.equal(isUserInDndWindow(zhUser, new Date("2026-12-14T22:59:00Z")), true);
  // 23:00 UTC == 07:00 UTC+8 (wake up, outside DND)
  assert.equal(isUserInDndWindow(zhUser, new Date("2026-12-14T23:00:00Z")), false);
  // 06:00 UTC == 14:00 UTC+8 (daytime, outside DND)
  assert.equal(isUserInDndWindow(zhUser, new Date("2026-12-14T06:00:00Z")), false);

  const offUser = { ...zhUser, dnd_enabled: 0 };
  assert.equal(isUserInDndWindow(offUser, new Date("2026-12-14T15:30:00Z")), false);

  // Custom freely adjusted same-day window: 13:00-15:00 UTC+8
  const customUser = { lang: "zh-hans", dnd_enabled: 1, dnd_start_hour: 13, dnd_end_hour: 15, tz_offset: 8 };
  assert.equal(isUserInDndWindow(customUser, new Date("2026-12-14T05:30:00Z")), true); // 13:30 UTC+8
  assert.equal(isUserInDndWindow(customUser, new Date("2026-12-14T07:05:00Z")), false); // 15:05 UTC+8
});

test("VIP push strictly requires at least 1 new AI News article (never pushes tools/tweets alone)", async () => {
  const onlyToolsAndCelebs = [
    { id: "t1", category: "tools", title_en: "Filament" },
    { id: "c1", category: "celebrity", title_en: "Tweet update" },
    { id: "f1", category: "freebies", title_en: "docmost" },
  ];
  const res = await pushVipRealtimeAlerts({}, onlyToolsAndCelebs);
  assert.equal(res.skippedNoNews, true);
  assert.equal(res.sentVipGroup, 0);
  assert.equal(res.sentVipDms, 0);
});

test("TG-SEO UTC 5-language digest rotation and share deep-link work cleanly", () => {
  assert.equal(pickDigestLangForSlot("00:30"), "zh-hans");
  assert.equal(pickDigestLangForSlot("03:00"), "ja");
  assert.equal(pickDigestLangForSlot("06:00"), "ru");
  assert.equal(pickDigestLangForSlot("12:30"), "en");
  assert.equal(pickDigestLangForSlot("17:30"), "es");
  const shareUrl = buildShareGroupUrl({ TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily" }, "OpenAI launch", "ru");
  assert.ok(shareUrl.startsWith("https://t.me/share/url?url="));
  assert.ok(shareUrl.includes("AINewsRadarDaily"));
});

test("media authority ranking prioritizes premier wire/business outlets over tech blogs", () => {
  const bbg = getSourceAuthorityScore("Bloomberg", true);
  const wsj = getSourceAuthorityScore("Wall Street Journal", true);
  const ft = getSourceAuthorityScore("Financial Times", true);
  const reuters = getSourceAuthorityScore("Reuters", false);
  const nyt = getSourceAuthorityScore("The New York Times", true);
  const wired = getSourceAuthorityScore("Wired AI", true);
  const tc = getSourceAuthorityScore("TechCrunch", false);
  const decoder = getSourceAuthorityScore("THE DECODER", false);
  const hn = getSourceAuthorityScore("Hacker News", false);

  assert.ok(bbg > wsj && wsj > ft && ft > reuters && reuters > nyt);
  assert.ok(nyt > wired && wired > tc && tc > decoder && decoder > hn);
});

test("same-story clustering separates Bloomberg and THE DECODER DeepSeek Flash coverage into lead vs tail", async () => {
  const deepseekBbg = {
    id: "ds-bbg",
    category: "news",
    source: "Bloomberg",
    is_premium: 1,
    published_at: "2026-12-14T16:10:00Z",
    title_en: "DeepSeek Releases AI Upgrade Trained on Nvidia, Huawei Chips",
    title_zh: "DeepSeek发布基于英伟达与华为芯片训练的AI升级模型",
  };
  const deepseekDecoder = {
    id: "ds-dec",
    category: "news",
    source: "THE DECODER",
    is_premium: 0,
    published_at: "2026-12-14T16:15:00Z",
    title_en: "DeepSeek's V4.1-Flash-1214 update speeds up agents with parallel tool calls and expanded computer control",
    title_zh: "DeepSeek V4.1-Flash-1214 更新加快智能体工具调用",
  };
  const koreaReuters = {
    id: "kr-reu",
    category: "news",
    source: "Reuters",
    is_premium: 0,
    published_at: "2026-12-14T16:05:00Z",
    title_en: "South Korea to launch free homegrown AI service taking on foreign rivals",
    title_zh: "韩国推出国家级免费AI服务",
  };
  const ftValuations = {
    id: "ft-hyp",
    category: "news",
    source: "Financial Times",
    is_premium: 1,
    published_at: "2026-12-14T15:55:00Z",
    title_en: "Hyperscaler valuations are not OK",
    title_zh: "美国超大规模云厂商资本开支激增承压",
  };

  assert.equal(areSameStory(deepseekBbg, deepseekDecoder), true);
  assert.equal(areSameStory(deepseekBbg, koreaReuters), false);

  const slice = curateVipBriefingSlice([deepseekDecoder, deepseekBbg, koreaReuters, ftValuations]);
  assert.deepEqual(
    slice.leadNews.map((a) => a.id),
    ["ds-bbg", "ft-hyp", "kr-reu"],
    "VIP top 3 should each be a distinct story led by highest-authority outlet"
  );
  assert.equal(slice.followupNews.length, 1);
  assert.equal(slice.followupNews[0].id, "ds-dec");

  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    DB: {
      prepare: () => ({
        bind: () => ({
          all: async () => ({
            results: [
              { source: "Bloomberg", cnt: 8 },
              { source: "Financial Times", cnt: 10 },
            ],
          }),
        }),
      }),
    },
  };
  const flash = await buildPublicRealtimeFlashMessage(
    mockEnv,
    [deepseekDecoder, deepseekBbg, koreaReuters, ftValuations],
    { lang: "en" }
  );
  assert.deepEqual(
    flash.leadArticles.map((a) => a.id),
    ["ds-bbg", "ft-hyp", "kr-reu"]
  );
  assert.ok(flash.text.includes("DeepSeek Releases AI Upgrade Trained on Nvidia, Huawei Chips"));
  const [topSection, maskedTail = ""] = flash.text.split("More Just-In Reports");
  assert.ok(!topSection.includes("V4.1-Flash-1214"), "Duplicate DECODER DeepSeek headline must NOT sit in top 3");
  assert.ok(maskedTail.includes("THE DECODER"), "Secondary DECODER coverage should move to the masked tail");
});

test("areSameStory keeps distinct stories about the same company separate", () => {
  const launch = {
    id: "oai-1",
    source: "OpenAI",
    published_at: "2026-12-14T12:00:00Z",
    title_en: "OpenAI launches GPT-6.3 reasoning flagship for developers",
  };
  const probe = {
    id: "oai-2",
    source: "Politico",
    published_at: "2026-12-14T14:00:00Z",
    title_en: "OpenAI faces EU antitrust probe over enterprise bundling",
  };
  assert.equal(areSameStory(launch, probe), false);
});

test("multi-outlet story puts highest authority first, distinct stories next, and secondary coverage reversed at tail", () => {
  const bbgA = { id: "bbgA", source: "Bloomberg", is_premium: 1, published_at: "2026-12-14T10:00:00Z", title_en: "Nvidia announces Vera Rubin cluster launch" };
  const reuA = { id: "reuA", source: "Reuters", is_premium: 0, published_at: "2026-12-14T10:15:00Z", title_en: "Nvidia launches Vera Rubin cluster for AI datacenters" };
  const decA = { id: "decA", source: "THE DECODER", is_premium: 0, published_at: "2026-12-14T10:30:00Z", title_en: "Nvidia upgrades AI datacenter stack with Vera Rubin release" };
  const ftB = { id: "ftB", source: "Financial Times", is_premium: 1, published_at: "2026-12-14T09:00:00Z", title_en: "SoftBank faces debt rating review over AI bets" };
  const vergeC = { id: "vergeC", source: "The Verge", is_premium: 0, published_at: "2026-12-14T11:00:00Z", title_en: "Meta WhatsApp service outage disrupts global messaging" };

  const ranked = rankAndDisperseNews([decA, reuA, bbgA, ftB, vergeC]);
  assert.deepEqual(
    ranked.ordered.map((x) => x.id),
    ["bbgA", "ftB", "vergeC", "decA", "reuA"],
    "Expected lead Bloomberg -> distinct FT -> distinct Verge -> tail lowest-to-second-highest [THE DECODER, Reuters]"
  );
});

test("cross-wave anti-repetition suppresses lower-authority echoes but upgrades higher-authority exclusives", () => {
  const bbg = { id: "w1-bbg", source: "Bloomberg", is_premium: 1, published_at: "2026-12-14T10:00:00Z", title_en: "DeepSeek Releases AI Upgrade Trained on Nvidia, Huawei Chips" };
  const dec = { id: "w2-dec", source: "THE DECODER", is_premium: 0, published_at: "2026-12-14T11:00:00Z", title_en: "DeepSeek's V4.1-Flash-1214 update speeds up agents" };

  const wave2Suppressed = rankAndDisperseNews([dec], { recentlyPushed: [bbg] });
  assert.equal(wave2Suppressed.primaryLeads.length, 0, "Lower-authority echo in Wave 2 must not become a new lead");
  assert.equal(wave2Suppressed.followups.length, 1);

  const wave2Upgraded = rankAndDisperseNews([bbg], { recentlyPushed: [dec] });
  assert.deepEqual(
    wave2Upgraded.primaryLeads.map((x) => x.id),
    ["w1-bbg"],
    "Higher-authority Bloomberg report (+25 authority over DECODER) should break through in Wave 2"
  );
});

test("masked VIP teasers and VIP briefings exclusively emit vip_ deep links (never art_)", async () => {
  const articles = [
    { id: "p1", category: "news", source: "Bloomberg", is_premium: 1, published_at: "2026-12-14T16:00:00Z", title_en: "Alpha chips boom" },
    { id: "p2", category: "news", source: "Wall Street Journal", is_premium: 1, published_at: "2026-12-14T15:50:00Z", title_en: "Beta cloud deal" },
    { id: "p3", category: "news", source: "Financial Times", is_premium: 1, published_at: "2026-12-14T15:40:00Z", title_en: "Gamma secret audit" },
    { id: "s1", category: "news", source: "Reuters", is_premium: 0, published_at: "2026-12-14T15:30:00Z", title_en: "Delta policy launch" },
  ];
  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    FREE_PREMIUM_QUOTA: "2",
    FREE_STANDARD_QUOTA: "5",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async all() {
            if (sql.includes("GROUP BY source")) {
              return { results: [{ source: "Bloomberg", cnt: 5 }] };
            }
            if (sql.includes("is_premium = 1")) {
              return { results: articles.filter((a) => a.is_premium === 1) };
            }
            if (sql.includes("is_premium = 0")) {
              return { results: articles.filter((a) => a.is_premium === 0) };
            }
            return { results: [] };
          },
        };
      },
    },
  };

  const digest = await buildPublicDigestMessage(mockEnv, { lang: "en", slotLabel: "Test" });
  const [freePart, maskedPart = ""] = digest.text.split("VIP CLASSIFIED");
  assert.ok(freePart.includes("?start=art_p1"));
  assert.ok(freePart.includes("?start=art_p2"));
  assert.ok(freePart.includes("?start=art_s1"));
  assert.ok(maskedPart.includes("?start=vip_p3"), "Masked VIP teaser must use ?start=vip_<id>");
  assert.ok(!maskedPart.includes("?start=art_"), "Masked VIP section must NEVER contain ?start=art_");

  const slice = curateVipBriefingSlice(articles);
  const vipCard = await buildVipBriefingCard(mockEnv, slice, "en");
  assert.ok(vipCard.text.includes("?start=vip_"), "VIP briefing cards must emit ?start=vip_ links");
  assert.ok(!vipCard.text.includes("?start=art_"), "VIP briefing cards must not emit free art_ links");
  assert.equal(buildVipArticleDeepLink(mockEnv, "abc"), "https://t.me/AINewsRadarxyBot?start=vip_abc");
});

test("isArticleAllowedForFreeUser strictly restricts free reads to live 2+5 briefing or alreadyReadIds", () => {
  const freePremium = [{ id: "fp1" }, { id: "fp2" }];
  const freeStandard = [{ id: "fs1" }, { id: "fs2" }, { id: "fs3" }, { id: "fs4" }, { id: "fs5" }];
  const readIds = new Set(["already1"]);

  assert.equal(isArticleAllowedForFreeUser("fp1", { freePremium, freeStandard, readIds }), true);
  assert.equal(isArticleAllowedForFreeUser("fs5", { freePremium, freeStandard, readIds }), true);
  assert.equal(isArticleAllowedForFreeUser("already1", { freePremium, freeStandard, readIds }), true);
  assert.equal(isArticleAllowedForFreeUser("masked1", { freePremium, freeStandard, readIds }), false);
  assert.equal(isArticleAllowedForFreeUser("", { freePremium, freeStandard, readIds }), false);
});

test("handleTelegramUpdate blocks non-VIP users from vip_ and forged art_ links outside live 2+5 without burning quota", async () => {
  const nowIso = new Date().toISOString();
  const articles = [
    { id: "fp1", category: "news", source: "Bloomberg", is_premium: 1, published_at: nowIso, title_en: "Alpha chips", title_zh: "芯片突破", summary_en: "Alpha chips detail", summary_zh: "芯片突破摘要", bullets_en: "[\"A\"]", bullets_zh: "[\"要点A\"]", body_en: "Body Alpha", body_zh: "正文甲" },
    { id: "fp2", category: "news", source: "Wall Street Journal", is_premium: 1, published_at: nowIso, title_en: "Beta cloud", title_zh: "云端融资", summary_en: "Beta cloud detail", summary_zh: "云端融资摘要", bullets_en: "[\"B\"]", bullets_zh: "[\"要点B\"]", body_en: "Body Beta", body_zh: "正文乙" },
    { id: "masked1", category: "news", source: "Financial Times", is_premium: 1, published_at: "2026-12-14T01:00:00Z", title_en: "Gamma secret", title_zh: "机密审计", summary_en: "Gamma detail", summary_zh: "机密审计摘要", bullets_en: "[\"C\"]", bullets_zh: "[\"要点C\"]", body_en: "Body Gamma", body_zh: "正文丙" },
    { id: "fs1", category: "news", source: "Reuters", is_premium: 0, published_at: nowIso, title_en: "Delta policy", title_zh: "政策动态", summary_en: "Delta detail", summary_zh: "政策动态摘要", bullets_en: "[\"D\"]", bullets_zh: "[\"要点D\"]", body_en: "Body Delta", body_zh: "正文丁" },
  ];
  const dailyReads = [];
  const users = new Map([
    [1001, { user_id: 1001, username: "free", first_name: "Free", lang: "zh-hans", lang_manual: 1, vip_until: null }],
    [2002, { user_id: 2002, username: "vip", first_name: "VIP", lang: "zh-hans", lang_manual: 1, vip_until: "2028-01-01T00:00:00Z" }],
  ]);

  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    const method = String(url).split("/").pop();
    const body = opts?.body ? JSON.parse(opts.body) : {};
    tgCalls.push({ method, body });
    return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length } }), { status: 200 });
  };

  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_BOT_TOKEN: "test-token",
    FREE_PREMIUM_QUOTA: "2",
    FREE_STANDARD_QUOTA: "5",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM users WHERE user_id")) return users.get(this._args[0]) || null;
            if (sql.includes("FROM articles WHERE id")) return articles.find((a) => a.id === this._args[0]) || null;
            if (sql.includes("FROM daily_checkins")) return { streak_days: 1 };
            return null;
          },
          async all() {
            if (sql.includes("FROM daily_reads")) {
              const uid = this._args[0];
              return { results: dailyReads.filter((r) => r.user_id === uid) };
            }
            if (sql.includes("GROUP BY source")) return { results: [{ source: "Bloomberg", cnt: 3 }] };
            if (sql.includes("is_premium = 1")) return { results: articles.filter((a) => a.is_premium === 1) };
            if (sql.includes("is_premium = 0")) return { results: articles.filter((a) => a.is_premium === 0) };
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT OR IGNORE INTO daily_reads")) {
              const [user_id, read_date, article_id, tier] = this._args;
              if (!dailyReads.some((r) => r.user_id === user_id && r.read_date === read_date && r.article_id === article_id)) {
                dailyReads.push({ user_id, read_date, article_id, tier });
              }
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Free user clicking vip_masked1 -> blocked, zero reads recorded
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 1001, type: "private" }, from: { id: 1001, language_code: "zh-hans" }, text: "/start vip_masked1" },
    });
    assert.equal(dailyReads.length, 0);
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("VIP 专属深度情报")));

    // 2. Free user submitting forged art_masked1 (outside live 2+5) -> also blocked, zero reads recorded
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 1001, type: "private" }, from: { id: 1001, language_code: "zh-hans" }, text: "/start art_masked1" },
    });
    assert.equal(dailyReads.length, 0);
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("VIP 专属深度情报")));
    assert.ok(!tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("正文丙")));

    // 3. Free checked-in user opening live free item art_fp1 -> allowed and recorded
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 1001, type: "private" }, from: { id: 1001, language_code: "zh-hans" }, text: "/start art_fp1" },
    });
    assert.equal(dailyReads.length, 1);
    assert.equal(dailyReads[0].article_id, "fp1");
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("正文甲")));

    // 4. VIP user opening vip_masked1 -> allowed
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 2002, type: "private" }, from: { id: 2002, language_code: "zh-hans" }, text: "/start vip_masked1" },
    });
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("正文丙")));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("celebrity X posts render crisp X cards without tofu glyph, 深度正文, or duplicate title+body", async () => {
  assert.equal(localizeSource("\uD835\uDD4F (Twitter) · @Polymarket", "zh-hans"), "X · @Polymarket");

  const card = formatTweetCardHtml({
    xMeta: { name: "Polymarket", handle: "@Polymarket", verified: true, likes: "1.2K", views: "88K" },
    body: "Polymarket: 重大事件：AI 代理代表一名学生成功从大学毕业，完成了所有 22 门课程。",
    pubDate: "2026-12-14T21:20:00Z",
    lang: "zh-hans",
  });
  assert.ok(!card.fullText.includes("\uD835\uDD4F"));
  assert.ok(!card.fullText.includes("深度正文"));
  assert.ok(!card.fullText.includes("FULL REPORT"));
  assert.ok(card.fullText.includes("🗣️ <b>Polymarket</b> ☑️"));
  assert.ok(!card.fullText.includes("Polymarket: 重大事件"));
  assert.equal(card.fullText.split("重大事件：AI 代理代表一名学生").length - 1, 1);

  const tweetRow = {
    id: "tw1",
    category: "celebrity",
    source: "\uD835\uDD4F (Twitter) · @Polymarket",
    is_premium: 0,
    published_at: "2026-12-14T21:20:00Z",
    source_url: "https://x.com/Polymarket/status/123",
    author: JSON.stringify({ name: "Polymarket", handle: "@Polymarket", verified: true }),
    title_en: "Polymarket: AI agent graduated college",
    title_zh: "Polymarket: 重大事件：AI 代理从大学毕业",
    body_en: "Polymarket: Breaking: An AI agent graduated from an accredited US college.",
    body_zh: "Polymarket: 重大事件：AI 代理代表一名学生成功从大学毕业。",
  };

  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    const method = String(url).split("/").pop();
    const body = opts?.body ? JSON.parse(opts.body) : {};
    tgCalls.push({ method, body });
    return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length } }), { status: 200 });
  };
  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_BOT_TOKEN: "test-token",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM users")) {
              return { user_id: 2002, lang: "zh-hans", lang_manual: 1, vip_until: "2028-01-01T00:00:00Z" };
            }
            if (sql.includes("FROM articles WHERE id")) return tweetRow;
            return null;
          },
          async all() {
            return { results: [] };
          },
          async run() {
            return { success: true };
          },
        };
      },
    },
  };
  try {
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 2002, type: "private" }, from: { id: 2002, language_code: "zh-hans" }, text: "/start vip_tw1" },
    });
    assert.equal(tgCalls.length, 1);
    const sent = tgCalls[0].body.text;
    assert.ok(!sent.includes("\uD835\uDD4F"), "No tofu 𝕏 symbol allowed");
    assert.ok(!sent.includes("深度正文"), "Tweets must NEVER render 深度正文 section");
    assert.ok(sent.includes("🗣️ <b>Polymarket</b> ☑️"));
    assert.equal(sent.split("AI 代理代表一名学生").length - 1, 1, "Tweet body must appear only once");
    assert.equal(stripRedundantTweetPrefix("@Polymarket: hello", { name: "Polymarket", handle: "@Polymarket" }), "hello");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("channel copy eliminates legacy group/zero-delay wording and highlights anti-paywall VIP value", () => {
  for (const lang of ["en", "zh-hans", "zh-hant", "ru"]) {
    const pinned = t(lang, "pinnedGroupPanel");
    const welcome = t(lang, "welcomeDm");
    const vipTitle = t(lang, "vipMenuTitle");
    const joinBtn = t(lang, "btnJoinVipGroup");
    const rtNotice = t(lang, "realtimeVipOnlyNotice", { vipBanner: "" });
    const joined = `${pinned}\n${welcome}\n${vipTitle}\n${joinBtn}\n${rtNotice}`;

    assert.ok(!joined.includes("本群"), `${lang} must not mention 本群`);
    assert.ok(!joined.includes("群组"), `${lang} must not mention 群组`);
    assert.ok(!joined.includes("Group Quick Navigation"), `${lang} must not mention Group Quick Navigation`);
    assert.ok(!joined.includes("Private VIP Group"), `${lang} must not mention Private VIP Group`);
    assert.ok(!joined.includes("без задержек"), `${lang} must not make 0-delay claims`);
    assert.ok(!joined.includes("0 延迟"), `${lang} must not make 0-delay claims`);
  }
  assert.ok(t("en", "vipMenuTitle").includes("$1,500+/yr"));
  assert.ok(t("zh-hans", "vipMenuTitle").includes("39 家顶级信源免墙直读"));
});
