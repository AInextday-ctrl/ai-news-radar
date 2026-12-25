import test from "node:test";
import assert from "node:assert/strict";
import vm from "node:vm";

import { getChannelProfile, getPricingPlans, getSourceAuthorityScore, getWorkerTrackMode, isPremiumSource } from "../src/config.js";
import { areSameStory, interleaveBySource, rankAndDisperseNews } from "../src/ranker.js";
import {
  buildLanguageInlineKeyboard,
  buildPersistentKeyboard,
  detectLanguage,
  getLocalizedCommandsForTrack,
  localizeSource,
  maskTitleForTeaser,
  matchKeyboardAction,
  SUPPORTED_LANGS,
  t,
} from "../src/i18n.js";
import {
  buildFinanceBreakingFlashMessage,
  buildFinanceScheduledMessage,
  buildMultilingualSeoHashtags,
  buildPublicDigestMessage,
  buildPublicRealtimeFlashMessage,
  buildShareGroupUrl,
  buildTranslateDeepLink,
  buildVipArticleDeepLink,
  buildVipBriefingCard,
  buildWaveReplyMarkup,
  curateVipBriefingSlice,
  isLowValueCelebrityArticle,
  pickValuableCelebForFlash,
  pushFinanceBreakingFlash,
  pushFinanceScheduledDigest,
  pushFinanceVipAlerts,
  pushPublicRealtimeFlash,
  pushPublicScheduledDigest,
  pushVipMorningCatchup,
  pushVipRealtimeAlerts,
  rankCelebrityFeedArticles,
} from "../src/broadcaster.js";
import { handleTelegramUpdate, isArticleAllowedForFreeUser } from "../src/bot.js";
import worker from "../src/index.js";
import { getTranslateApiKeys, localizeArticlesBatch } from "../src/translator.js";
import { getVisibleHtmlLength, registerBotMenuButton, sendPhoto, sendRichPhotoOrMessage } from "../src/telegram.js";
import { maybePushFinanceDigest, pickDigestLangForSlot, pickFinanceProfileForSlot, runScheduledTasks } from "../src/cron.js";
import { createVipOrder, finalizePaidOrder, toMicroUnits } from "../src/payment.js";
import {
  ensureDualTrackSchema,
  getTodayOrderedBriefing,
  getTodayOrderedFinanceBriefing,
  isUserChannelMirrorEnabled,
  isUserInDndWindow,
} from "../src/db.js";
import {
  formatArticleCaptionHtml,
  formatEvidenceTierTag,
  formatTweetCardHtml,
  paginateArticleBody,
  splitIntoAiryParagraphs,
  stripRedundantTweetPrefix,
} from "../src/formatter.js";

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
    const aiKb = buildPersistentKeyboard(lang, "ai");
    assert.equal(aiKb.is_persistent, true);
    assert.equal(aiKb.keyboard.length, 3, "AI Bot 3x2 functional menu must have exactly 3 rows");
    assert.equal(matchKeyboardAction(aiKb.keyboard[0][0].text), "today");
    assert.equal(matchKeyboardAction(aiKb.keyboard[0][1].text), "lib_ai");
    assert.equal(matchKeyboardAction(aiKb.keyboard[1][0].text), "celebs");
    assert.equal(matchKeyboardAction(aiKb.keyboard[1][1].text), "tools");
    assert.equal(matchKeyboardAction(aiKb.keyboard[2][0].text), "checkin");
    assert.equal(matchKeyboardAction(aiKb.keyboard[2][1].text), "vip");
    assert.ok(!aiKb.keyboard.flat().some((b) => matchKeyboardAction(b.text) === "finance" || matchKeyboardAction(b.text) === "lib_fin"));

    const finKb = buildPersistentKeyboard(lang, "finance");
    assert.equal(finKb.is_persistent, true);
    assert.equal(finKb.keyboard.length, 2, "Finance Bot 2x2 functional menu must have exactly 2 rows");
    assert.equal(matchKeyboardAction(finKb.keyboard[0][0].text), "finance");
    assert.equal(matchKeyboardAction(finKb.keyboard[0][1].text), "lib_fin");
    assert.equal(matchKeyboardAction(finKb.keyboard[1][0].text), "checkin");
    assert.equal(matchKeyboardAction(finKb.keyboard[1][1].text), "vip");
    assert.ok(!finKb.keyboard.flat().some((b) => matchKeyboardAction(b.text) === "today" || matchKeyboardAction(b.text) === "lib_ai" || matchKeyboardAction(b.text) === "tools"));
  }
  // Legacy reply keyboard labels continue resolving cleanly
  assert.equal(matchKeyboardAction("💎 付费墙深度"), "premium");
  assert.equal(matchKeyboardAction("🌐 切换语言"), "lang");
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
  assert.ok(tags.includes("#Bloomberg"));
  assert.ok(tags.includes("#OpenAI"));
  assert.ok(!/[\u4e00-\u9fff]/.test(tags), "Channel hashtags must stay pure English without Chinese characters");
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

  const singlePageZh = Array(7).fill(denseZh.slice(0, 120)).join("\n\n");
  const schemeASingle = paginateArticleBody({ rawBody: singlePageZh, lang: "zh-hans", sourceName: "彭博社", page: 1 });
  assert.equal(schemeASingle.totalPages, 1, "Scheme A fallback (~840 CJK chars) should fit comfortably in 1 single message");
  assert.ok(!schemeASingle.html.includes("<blockquote expandable>"), "Should NOT trap full report inside pink blockquote");
  assert.ok(schemeASingle.html.includes("▎ "), "Chinese lead should use crisp accent bar instead of blurry italic");

  const longBody = Array(32).fill(denseZh.slice(0, 120)).join("\n\n");
  const page1 = paginateArticleBody({ rawBody: longBody, lang: "zh-hans", sourceName: "彭博社", page: 1 });
  assert.ok(page1.totalPages >= 2, "Ultra-long (>3,100 CJK chars) report should paginate cleanly into >= 2 pages");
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
    { id: "c1", category: "celebrity", source: "X · @some_user", title_en: "RT @someone: retweet noise on AI", published_at: "2026-12-14T13:30:00Z" },
    { id: "c2", category: "celebrity", source: "X · @karpathy", title_en: "Original deep insight on AI agents", published_at: "2026-12-14T12:30:00Z" },
    { id: "c3", category: "celebrity", source: "X · @ylecun", title_en: "Older AI insight", published_at: "2026-12-14T09:00:00Z" },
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

test("TG-SEO English-first scheduled slots and share deep-link work cleanly", () => {
  assert.equal(pickDigestLangForSlot("00:30"), "en");
  assert.equal(pickDigestLangForSlot("03:00"), "en");
  assert.equal(pickDigestLangForSlot("06:00"), "en");
  assert.equal(pickDigestLangForSlot("12:30"), "en");
  assert.equal(pickDigestLangForSlot("17:30"), "en");
  assert.ok(!/[\u4e00-\u9fff]/.test(t("en", "btnChannelTranslate")), "English channel translate button must NOT contain Chinese characters");
  assert.ok(!/[\u4e00-\u9fff]/.test(t("en", "chooseLangTitle")), "English language picker header must NOT contain Chinese characters");
  assert.ok(t("en", "btnChannelTranslate").includes("EN ➔ 🤖"));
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
  assert.ok(!flash.text.includes("V4.1-Flash-1214"), "Lower-ranked same-topic DECODER headline must NOT be pushed");
  assert.ok(!flash.text.includes("THE DECODER"), "Same-topic secondary outlet must stay in searchable DB, NOT pushed to channel");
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
  const [freePart, maskedPart = ""] = digest.text.split("MORE BRIEFINGS");
  assert.ok(freePart.includes("?start=art_p1"));
  assert.ok(freePart.includes("?start=art_p2"));
  assert.ok(freePart.includes("?start=art_s1"));
  assert.ok(maskedPart.includes("?start=vip_p3"), "Extended briefing item must use ?start=vip_<id>");
  assert.ok(!maskedPart.includes("?start=art_"), "Extended briefing section must NEVER contain ?start=art_");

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

test("handleTelegramUpdate enforces visible credit confirmation & receipt for non-VIPs while VIPs open directly", async () => {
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
    // 1. Checked-in free user clicking vip_masked1 sees Credit Unlock Confirm Card WITHOUT deducting upfront
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 1001, type: "private" }, from: { id: 1001, language_code: "zh-hans" }, text: "/start vip_masked1" },
    });
    assert.equal(dailyReads.length, 0);
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("确认消耗积分解锁")));
    assert.ok(!tgCalls.some((c) => (c.body.text || "").includes("正文丙")));

    // 2. Confirming unlock:masked1 deducts 2 credits, edits card with receipt, and delivers body
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_u_m1", from: { id: 1001, language_code: "zh-hans" }, data: "unlock:masked1", message: { chat: { id: 1001 }, message_id: 10 } },
    });
    assert.equal(dailyReads.length, 1);
    assert.equal(dailyReads[0].article_id, "masked1");
    assert.ok(tgCalls.some((c) => c.method === "editMessageText" && c.body.text.includes("已扣除 -2 积分") && c.body.text.includes("8/10")));
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("正文丙") && c.body.text.includes("本次消耗 2 积分")));

    // 3. Checked-in user opening art_fp1 -> confirmation card showing 8/10 -> 6/10, then confirming records read
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 1001, type: "private" }, from: { id: 1001, language_code: "zh-hans" }, text: "/start art_fp1" },
    });
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("8/10") && c.body.text.includes("6/10")));
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_u_fp1", from: { id: 1001, language_code: "zh-hans" }, data: "unlock:fp1", message: { chat: { id: 1001 }, message_id: 11 } },
    });
    assert.equal(dailyReads.length, 2);
    assert.equal(dailyReads[1].article_id, "fp1");
    assert.ok(tgCalls.some((c) => c.method === "sendMessage" && c.body.text.includes("正文甲")));

    // 4. VIP user opening vip_masked1 -> allowed directly with 0 confirmation and 0 reads recorded
    const readsBeforeVip = dailyReads.length;
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 2002, type: "private" }, from: { id: 2002, language_code: "zh-hans" }, text: "/start vip_masked1" },
    });
    assert.equal(dailyReads.length, readsBeforeVip);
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

test("dual-track pricing supports single finance pass and exact 30%-off (7折) bundle", () => {
  const finEarly = getPricingPlans({}, 12, "finance");
  assert.equal(finEarly.productLine, "finance");
  assert.equal(finEarly.plans.month.price, 6.9);
  assert.equal(finEarly.plans.quarter.price, 12.9);
  assert.equal(finEarly.plans.year.price, 39.9);

  const bundleEarly = getPricingPlans({}, 12, "bundle");
  assert.equal(bundleEarly.productLine, "bundle");
  assert.equal(bundleEarly.plans.month.price, 9.66);
  assert.equal(bundleEarly.plans.quarter.price, 18.06);
  assert.equal(bundleEarly.plans.year.price, 55.86);

  const bundleStd = getPricingPlans({}, 100, "bundle");
  assert.equal(bundleStd.plans.month.price, 9.66);
  assert.equal(bundleStd.plans.quarter.price, 23.66);
  assert.equal(bundleStd.plans.year.price, 69.86);
});

test("scheduled finance push shows ALL titles without hiding (zero redaction bars) and interleaves outlets", async () => {
  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    DB: {
      prepare: () => ({
        bind: () => ({
          all: async () => ({ results: [{ source: "Bloomberg", cnt: 6 }] }),
        }),
      }),
    },
  };

  const threeFin = [
    { id: "fn_1", category: "finance", source: "Bloomberg", is_premium: 1, published_at: "2026-12-15T13:30:00Z", title_en: "Fed holds rates steady amid stubborn inflation", title_zh: "美联储宣布维持利率不变" },
    { id: "fn_2", category: "finance", source: "Wall Street Journal", is_premium: 1, published_at: "2026-12-15T13:20:00Z", title_en: "Treasury yields spike past 4.5% after CPI release", title_zh: "CPI公布后美债收益率突破4.5%" },
    { id: "fn_3", category: "finance", source: "Financial Times", is_premium: 1, published_at: "2026-12-15T13:10:00Z", title_en: "Bitcoin ETFs see $420M net inflow in Asia session", title_zh: "比特币现货ETF亚洲时段净流入4.2亿美元" },
  ];

  const built3 = await buildFinanceScheduledMessage(mockEnv, threeFin, { lang: "zh-hans", slotLabel: "US Macro" });
  assert.equal(built3.visibleItems.length, 3);
  assert.equal(built3.maskedItems.length, 0);
  assert.ok(!built3.text.includes("░░░░"), "Must NEVER render hidden/redacted bars");
  assert.ok(built3.text.includes("?start=finrt_fn_1"));
  assert.ok(built3.text.includes("?start=finrt_fn_3"));
  assert.ok(!built3.text.includes("?start=fin_"), "Channel push detail links must strictly use finrt_ (VIP only)");

  const eightFin = [
    ...threeFin,
    { id: "fn_4", category: "finance", source: "Reuters", is_premium: 1, published_at: "2026-12-15T13:05:00Z", title_en: "ECB warns on tariff shock to Eurozone factories", title_zh: "欧洲央行警示关税冲击欧元区制造业" },
    { id: "fn_5", category: "finance", source: "CNBC", is_premium: 1, published_at: "2026-12-15T13:00:00Z", title_en: "Nvidia margin outlook lifts Nasdaq premarket futures", title_zh: "英伟达利润率预期提振纳指期货" },
    { id: "fn_6", category: "finance", source: "The New York Times", is_premium: 1, published_at: "2026-12-15T12:50:00Z", title_en: "Japan BOJ signals December bond purchase trim", title_zh: "日本央行释放缩减购债信号" },
    { id: "fn_7", category: "finance", source: "Fortune", is_premium: 1, published_at: "2026-12-15T12:40:00Z", title_en: "Crude oil slips below $68 on OPEC supply forecast", title_zh: "OPEC供应预期令原油跌破68美元" },
    { id: "fn_8", category: "finance", source: "CoinDesk", is_premium: 1, published_at: "2026-12-15T12:30:00Z", title_en: "Ethereum staking queue hits 9-month high", title_zh: "以太坊质押队列创九个月新高" },
  ];

  const built8 = await buildFinanceScheduledMessage(mockEnv, eightFin, { lang: "zh-hans", slotLabel: "US Macro" });
  assert.equal(built8.visibleItems.length, 5, "Should expose top 5 clear titles");
  assert.equal(built8.maskedItems.length, 3, "Items 6..8 should appear in VIP headline section");
  assert.ok(!built8.text.includes("░░░░"), "VIP finance headlines must remain clear & unmasked");
  assert.ok(built8.text.includes("日本央行释放缩减购债信号"), "Item 6 full title must be visible without truncation");
  for (const vis of built8.visibleItems) {
    assert.ok(built8.text.includes(`?start=finrt_${vis.id}`), `Visible finance item ${vis.id} must link with finrt_`);
  }
  for (const msk of built8.maskedItems) {
    assert.ok(built8.text.includes(`?start=finvip_${msk.id}`), `VIP finance item ${msk.id} must link with finvip_`);
  }
});

test("finance articles never trigger unscheduled real-time flashes and honor scheduled slots", async () => {
  const finOnly = [
    { id: "fn_x1", category: "finance", source: "Bloomberg", is_premium: 1, title_en: "Fed minutes", published_at: "2026-12-15T10:00:00Z" },
  ];
  const pubFlash = await pushPublicRealtimeFlash({ TG_PUBLIC_CHAT_ID: "@Test" }, finOnly);
  assert.equal(pubFlash.skipped, "No new news articles");
  const vipAlert = await pushVipRealtimeAlerts({}, finOnly);
  assert.equal(vipAlert.skippedNoNews, true);

  assert.equal(pickFinanceProfileForSlot("13:35").lang, "en");
  assert.equal(pickFinanceProfileForSlot("00:35").lang, "en");
  assert.ok(!/[\u4e00-\u9fff]/.test(pickFinanceProfileForSlot("00:35").label), "Channel slot labels stay clean English");

  const offWindow = await maybePushFinanceDigest(
    { DIGEST_UTC_SLOTS: "00:30", FINANCE_UTC_SLOTS: "00:35,07:35,13:35,19:00,22:45" },
    new Date("2026-12-15T14:15:00Z")
  );
  assert.equal(offWindow.skipped, true);
});

test("finance VIP gate blocks finrt_ for non-Finance-VIP (even AI VIP) and allows checked-in 5/day self-selection", async () => {
  const nowIso = new Date().toISOString();
  const finArts = [1, 2, 3, 4, 5, 6].map((i) => ({
    id: `fn_f${i}`,
    category: "finance",
    source: ["Bloomberg", "Wall Street Journal", "Financial Times", "Reuters", "CNBC", "Fortune"][i - 1],
    is_premium: 1,
    published_at: nowIso,
    title_en: `Macro Headline TokenAlpha${i} Signal ${i}`,
    title_zh: `宏观财经标题 样本甲${i} 号行情动态`,
    summary_en: `Summary finance ${i}`,
    summary_zh: `财经摘要${i}`,
    bullets_en: `["Point ${i}"]`,
    bullets_zh: `["财经要点${i}"]`,
    body_en: `Detailed Finance Body ${i}`,
    body_zh: `财经完整正文第${i}篇`,
  }));

  const dailyReads = [];
  const orders = new Map();
  const users = new Map([
    [3001, { user_id: 3001, lang: "zh-hans", lang_manual: 1, vip_until: "2028-01-01T00:00:00Z", fin_vip_until: null }], // AI VIP only!
    [3002, { user_id: 3002, lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: "2028-01-01T00:00:00Z" }], // Finance VIP
    [3003, { user_id: 3003, lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null }], // Free checked-in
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
    FINANCE_FREE_QUOTA: "5",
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
            if (sql.includes("FROM articles WHERE id")) return finArts.find((a) => a.id === this._args[0]) || null;
            if (sql.includes("FROM daily_checkins")) return { streak_days: 2 };
            if (sql.includes("FROM system_state")) return { value: "0" };
            return null;
          },
          async all() {
            if (sql.includes("FROM daily_reads")) {
              const uid = this._args[0];
              return { results: dailyReads.filter((r) => r.user_id === uid) };
            }
            if (sql.includes("category = 'finance'") && sql.includes("GROUP BY source")) {
              return { results: [{ source: "Bloomberg", cnt: 6 }] };
            }
            if (sql.includes("category = 'finance'")) return { results: finArts };
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT OR IGNORE INTO daily_reads")) {
              const [user_id, read_date, article_id, tier] = this._args;
              dailyReads.push({ user_id, read_date, article_id, tier });
            }
            if (sql.includes("UPDATE users SET vip_until = ?, fin_vip_until = ?")) {
              const [vipUntil, finVipUntil, , uid] = this._args;
              const u = users.get(uid);
              if (u) {
                u.vip_until = vipUntil;
                u.fin_vip_until = finVipUntil;
              }
              return { meta: { changes: 1 } };
            }
            if (sql.includes("UPDATE orders SET status = 'paid'")) {
              return { meta: { changes: 1 } };
            }
            return { success: true, meta: { changes: 1 } };
          },
        };
      },
    },
  };

  try {
    // 1. AI-only VIP clicking finrt_fn_f1 -> sees Finance Credit Unlock Confirm Card (NOT AI-VIP free, consumes 2 pts)
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 3001, type: "private" }, from: { id: 3001, language_code: "zh-hans" }, text: "/start finrt_fn_f1" },
    });
    assert.ok(tgCalls.some((c) => c.body.text?.includes("确认消耗积分解锁") && c.body.text?.includes("-2 积分")));
    assert.ok(!tgCalls.some((c) => c.body.text?.includes("财经完整正文第 1 篇")));

    // 2. Finance VIP clicking finrt_fn_f1 -> opens directly without credit deduction!
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 3002, type: "private" }, from: { id: 3002, language_code: "zh-hans" }, text: "/start finrt_fn_f1" },
    });
    assert.ok(tgCalls.some((c) => c.body.text?.includes("财经完整正文第 1 篇")));

    // 3. Free user /checkin -> strictly scoped to active bot track (AI Bot = today:ai + lib:ai; Finance Bot = today:finance + lib:fin)
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 3003, type: "private" }, from: { id: 3003, language_code: "zh-hans" }, text: "/checkin" },
    });
    const checkinMsg = tgCalls.find((c) => c.method === "sendMessage");
    assert.ok(checkinMsg.body.text.includes("5/5"));
    const cbList = JSON.stringify(checkinMsg.body.reply_markup);
    assert.ok(cbList.includes("today:ai") && cbList.includes("lib:ai:1:latest"));
    assert.ok(!cbList.includes("today:finance") && !cbList.includes("lib:fin:1:latest"), "AI Bot check-in must NOT show Finance buttons");

    tgCalls.length = 0;
    await handleTelegramUpdate({ ...mockEnv, TRACK_MODE: "finance" }, {
      message: { chat: { id: 3003, type: "private" }, from: { id: 3003, language_code: "zh-hans" }, text: "/checkin" },
    });
    const finCheckinReply = tgCalls.map((c) => JSON.stringify(c.body?.reply_markup || {})).join(" ");
    assert.ok(finCheckinReply.includes("lib:fin:1:latest"), "Finance Bot check-in must offer Finance Library");
    assert.ok(!finCheckinReply.includes("today:ai") && !finCheckinReply.includes("lib:ai:1:latest"), "Finance Bot check-in must NOT show AI buttons");

    // 4. Free checked-in user opening fin_fn_f1 -> confirmation -> unlock:fn_f1 -> records tier='finance' & shows receipt
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 3003, type: "private" }, from: { id: 3003, language_code: "zh-hans" }, text: "/start fin_fn_f1" },
    });
    assert.ok(tgCalls.some((c) => JSON.stringify(c.body.reply_markup || {}).includes("unlock:fn_f1")));
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_fin_1", from: { id: 3003, language_code: "zh-hans" }, data: "unlock:fn_f1", message: { chat: { id: 3003 }, message_id: 50 } },
    });
    assert.equal(dailyReads.length, 1);
    assert.equal(dailyReads[0].tier, "finance");
    assert.ok(tgCalls.some((c) => c.body.text?.includes("财经完整正文第 1 篇") && c.body.text?.includes("本次消耗 2 积分")));

    // 5. Finalizing a 'bundle' paid order activates BOTH vip_until and fin_vip_until!
    tgCalls.length = 0;
    await finalizePaidOrder(
      mockEnv,
      { order_id: "ORD1", user_id: 3003, product_line: "bundle", days: 30, network: "base_usdc" },
      "0xabc123",
      "9.6601"
    );
    assert.ok(users.get(3003).vip_until, "Bundle must set vip_until");
    assert.ok(users.get(3003).fin_vip_until, "Bundle must set fin_vip_until");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("channel profile and finance hashtags stay faithful to AI + Global Finance while highlighting zero-KYC USDT", () => {
  const aiProfile = getChannelProfile({ TRACK_MODE: "ai" });
  const finProfile = getChannelProfile({ TRACK_MODE: "finance" });
  for (const profile of [aiProfile, finProfile]) {
    assert.ok(profile.title.length <= 128);
    assert.ok(profile.description.length <= 255);
    assert.ok(profile.shortDescription.length <= 120);
    assert.ok(profile.botDescription.length <= 512);
    assert.ok(!/[\u4e00-\u9fff]/.test(profile.title), "Public channel title must stay pure English without Chinese");
    assert.ok(!/[\u4e00-\u9fff]/.test(profile.description), "Public channel description must stay pure English without Chinese");
    assert.ok(!/[\u4e00-\u9fff]/.test(profile.shortDescription), "Bot short description must stay pure English without Chinese");
    assert.ok(profile.description.includes("USDT"));
  }
  assert.ok(aiProfile.title.includes("AI Tech Radar") && aiProfile.description.includes("Base/TRC20"));
  assert.ok(finProfile.title.includes("Macro & Finance Radar") && finProfile.title.includes("Global Markets"));

  const tags = buildMultilingualSeoHashtags([
    { category: "finance", source: "Bloomberg", title_en: "Fed signals patience on Treasury yields and tariffs" },
    { category: "finance", source: "Financial Times", title_en: "Eurozone GDP growth slows" },
  ]);
  assert.ok(tags.includes("#GlobalFinance"));
  assert.ok(!/[\u4e00-\u9fff]/.test(tags), "Finance hashtags must stay pure English without Chinese");
  assert.ok(tags.includes("#Macro"));
  assert.ok(tags.includes("#Bloomberg"));
  assert.ok(tags.includes("#Fed"));
  assert.ok(!tags.includes("#Bitcoin"), "General macro posts should not force #Bitcoin tag when unmentioned");
  assert.ok(tags.split(" ").length <= 9, "Keep tags <= 9 to avoid Telegram anti-spam penalty");
});

test("admin panel excludes ADMIN_USER_IDS test accounts from all funnel and revenue metrics", async () => {
  const adminUser = { user_id: 9001, lang: "zh-hans", lang_manual: 1, vip_until: "2028-01-01T00:00:00Z", fin_vip_until: "2028-01-01T00:00:00Z" };
  const realUsers = [
    adminUser,
    { user_id: 4001, lang: "zh-hans", vip_until: "2028-01-01T00:00:00Z", fin_vip_until: null },
    { user_id: 4002, lang: "en", vip_until: null, fin_vip_until: null },
  ];
  const realCheckins = [
    { user_id: 9001, checkin_date: new Date().toISOString().slice(0, 10) },
    { user_id: 4001, checkin_date: new Date().toISOString().slice(0, 10) },
  ];
  const realOrders = [
    { user_id: 9001, status: "paid", base_amount: 9.66, expires_at: "2028-01-01T00:00:00Z" },
    { user_id: 4001, status: "paid", base_amount: 6.9, expires_at: "2028-01-01T00:00:00Z" },
  ];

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
    ADMIN_USER_IDS: "9001,9002",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM users WHERE user_id =")) return realUsers.find((u) => u.user_id === this._args[0]) || null;
            if (sql.includes("FROM users WHERE user_id NOT IN")) {
              const excluded = new Set([this._args[0], this._args[1]]);
              const filtered = realUsers.filter((u) => !excluded.has(u.user_id));
              if (sql.includes("fin_vip_until IS NOT NULL")) return { c: filtered.filter((u) => u.fin_vip_until).length };
              if (sql.includes("vip_until IS NOT NULL")) return { c: filtered.filter((u) => u.vip_until).length };
              return { c: filtered.length };
            }
            if (sql.includes("FROM daily_checkins WHERE user_id NOT IN")) {
              const excluded = new Set([this._args[0], this._args[1]]);
              return { c: realCheckins.filter((c) => !excluded.has(c.user_id)).length };
            }
            if (sql.includes("FROM orders WHERE user_id NOT IN")) {
              const excluded = new Set([this._args[0], this._args[1]]);
              const filtered = realOrders.filter((o) => !excluded.has(o.user_id));
              if (sql.includes("status = 'paid'")) {
                return { c: filtered.length, rev: filtered.reduce((s, o) => s + o.base_amount, 0) };
              }
              return { c: 0 };
            }
            if (sql.includes("FROM articles")) return { c: 10 };
            return null;
          },
          async all() {
            if (sql.includes("GROUP BY u.lang")) {
              return {
                results: [
                  { lang: "zh-hans", users: 1, today_ck: 1 },
                  { lang: "en", users: 1, today_ck: 0 },
                ],
              };
            }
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
      message: { chat: { id: 9001, type: "private" }, from: { id: 9001, language_code: "zh-hans" }, text: "/admin" },
    });
    const sent = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.ok(sent.includes("已自动排除 2 个测试/管理号"), "Header must report excluded admin count");
    assert.ok(sent.includes("真实用户数：<code>2</code>"), "Admin user 9001 must be excluded from user count");
    assert.ok(sent.includes("今日真实签到：<code>1</code>"), "Admin check-in must be excluded");
    assert.ok(sent.includes("AI VIP：<code>1</code>  |  财经 VIP：<code>0</code>"), "Admin VIP must be excluded");
    assert.ok(sent.includes("成交订单：<code>1</code>  |  累计收入：<code>$6.90 USDT</code>"), "Admin order revenue must be excluded");
    assert.ok(sent.includes("zh-hans <code>1</code>(签1) · en <code>1</code>(签0)"));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("localizeArticlesBatch translates all digest headlines in 1 Gemini batch call without tofu headers", async () => {
  const articles = [
    { id: "r1", category: "news", source: "Bloomberg", is_premium: 1, published_at: "2026-12-15T05:50:00Z", title_en: "Cloudflare Signs $8.6 Billion Computing Deal With Top AI Lab" },
    { id: "r2", category: "news", source: "Reuters", is_premium: 0, published_at: "2026-12-15T05:40:00Z", title_en: "CMA orders Meta to allow rival AI agents access to WhatsApp" },
    { id: "r3", category: "news", source: "Financial Times", is_premium: 1, published_at: "2026-12-15T05:30:00Z", title_en: "Perplexity Valued at $35 Billion in New Round" },
  ];

  let geminiCalls = 0;
  const cachedWrites = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    if (String(url).includes("generativelanguage.googleapis.com")) {
      assert.equal(String(url), "https://generativelanguage.googleapis.com/v1/interactions");
      assert.equal(opts?.headers?.["Api-Revision"], "2026-05-20");
      assert.ok(opts?.headers?.["x-goog-api-key"], "Must pass API key via x-goog-api-key header");
      const reqBody = JSON.parse(opts?.body || "{}");
      assert.equal(reqBody.store, false);
      assert.equal(reqBody.response_format?.[0]?.mime_type, "application/json");
      geminiCalls += 1;
      return new Response(
        JSON.stringify({
          status: "completed",
          steps: [
            {
              type: "model_output",
              content: [
                {
                  type: "text",
                  text: "```json\n" + JSON.stringify({
                    r1: "Cloudflare подписала вычислительную сделку на $8,6 млрд",
                    r2: "CMA обязала Meta открыть доступ к WhatsApp конкурентным ИИ-агентам",
                    r3: "Оценка Perplexity достигла $35 млрд в новом раунде",
                  }) + "\n```",
                },
              ],
            },
          ],
        }),
        { status: 200 }
      );
    }
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  };

  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    GEMINI_API_KEY: "test-gemini-key",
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
            if (sql.includes("FROM article_translations")) return { results: [] };
            if (sql.includes("GROUP BY source")) return { results: [{ source: "Bloomberg", cnt: 3 }] };
            if (sql.includes("is_premium = 1")) return { results: articles.filter((a) => a.is_premium === 1) };
            if (sql.includes("is_premium = 0")) return { results: articles.filter((a) => a.is_premium === 0) };
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT INTO article_translations")) {
              cachedWrites.push({ id: this._args[0], lang: this._args[1], title: this._args[2] });
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    const digest = await buildPublicDigestMessage(mockEnv, { lang: "ru", slotLabel: "2026-12-15 · 06:00 UTC" });
    assert.equal(geminiCalls, 1, "All 3 headlines must translate in ONE single Gemini batch request");
    assert.equal(cachedWrites.length, 3, "All 3 translated titles must cache into D1 article_translations");
    assert.ok(!/[\uD835][\uDC00-\uDFFF]/.test(digest.text), "Must NEVER emit fancy math Unicode tofu characters");
    assert.ok(digest.text.includes("📡 <b>AI TECH RADAR</b>"));
    assert.ok(!digest.text.includes("AI &amp; FINANCE RADAR"));
    assert.ok(digest.text.includes("ПЛАТНАЯ ПРЕССА"));
    assert.ok(digest.text.includes("ГЛАВНОЕ В ИИ"));
    assert.ok(digest.text.includes("Cloudflare подписала вычислительную сделку на $8,6 млрд"));
    assert.ok(!digest.text.includes("Cloudflare Signs $8.6 Billion"), "English headline must be translated into Russian");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("getTranslateApiKeys isolates comma-separated TELEGRAM_TRANSLATE_KEY pool and rotates cleanly on 429", async () => {
  assert.deepEqual(
    getTranslateApiKeys({
      TELEGRAM_TRANSLATE_KEY: "key_tg_1, key_tg_2",
      GEMINI_API_KEY: "main_site_key",
    }),
    ["key_tg_1", "key_tg_2"],
    "Dedicated TELEGRAM_TRANSLATE_KEY must isolate completely from main-site GEMINI_API_KEY"
  );
  assert.deepEqual(
    getTranslateApiKeys({ GEMINI_API_KEY: "fallback_1,fallback_2" }),
    ["fallback_1", "fallback_2"]
  );

  const triedKeys = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    assert.equal(String(url), "https://generativelanguage.googleapis.com/v1/interactions");
    const k = opts?.headers?.["x-goog-api-key"] || new URL(String(url)).searchParams.get("key");
    triedKeys.push(k);
    if (k === "key_tg_1") {
      return new Response(JSON.stringify({ error: { code: 429, message: "quota" } }), { status: 429 });
    }
    return new Response(
      JSON.stringify({
        status: "completed",
        steps: [
          {
            type: "model_output",
            content: [{ type: "text", text: JSON.stringify({ x1: "Перевод через второй ключ" }) }],
          },
        ],
      }),
      { status: 200 }
    );
  };

  const mockEnv = {
    TELEGRAM_TRANSLATE_KEY: "key_tg_1,key_tg_2",
    GEMINI_API_KEY: "main_site_key",
    DB: {
      prepare: () => ({
        bind: () => ({
          all: async () => ({ results: [] }),
          run: async () => ({ success: true }),
        }),
      }),
    },
  };

  try {
    const res = await localizeArticlesBatch(mockEnv, [{ id: "x1", title_en: "AI Release" }], "ru");
    assert.deepEqual(triedKeys, ["key_tg_1", "key_tg_2"]);
    assert.ok(!triedKeys.includes("main_site_key"), "Must NEVER fall back to main-site GEMINI_API_KEY");
    assert.equal(res.get("x1")?.title, "Перевод через второй ключ");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("POST /internal/sync parses request JSON body and persists AI + finance items without ReferenceError", async () => {
  const insertedIds = [];
  const mockEnv = {
    SYNC_SECRET: "sync-test-secret",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM system_state")) return null;
            if (sql.includes("FROM articles WHERE id =")) return null;
            return null;
          },
          async all() {
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT INTO articles")) {
              insertedIds.push({ id: this._args[0], category: this._args[1], is_premium: this._args[3] });
            }
            return { success: true };
          },
        };
      },
    },
  };

  const req = new Request("https://ai-news-radar-telegram-bot.example.workers.dev/internal/sync", {
    method: "POST",
    headers: {
      Authorization: "Bearer sync-test-secret",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      skip_realtime_push: true,
      mark_seeded_pushed: true,
      flush_realtime_push: false,
      items: [
        { id: "ai_1", category: "news", source: "Bloomberg", is_paywalled: true, title_en: "AI Chip Boom" },
        { id: "fn_1", category: "finance", source: "Reuters", is_paywalled: false, title_en: "Fed Holds Rates" },
      ],
    }),
  });

  const resp = await worker.fetch(req, mockEnv, { waitUntil() {} });
  assert.equal(resp.status, 200);
  const data = await resp.json();
  assert.equal(data.ok, true);
  assert.equal(data.inserted, 2);
  assert.deepEqual(insertedIds, [
    { id: "ai_1", category: "news", is_premium: 1 },
    { id: "fn_1", category: "finance", is_premium: 1 },
  ]);
});

test("AI and Finance pushes attach distinct track banners, color markers, and safe photo fallbacks", async () => {
  const sampleHtml = '🤖 <b>AI</b> · <a href="https://t.me/AINewsRadarxyBot?start=art_very_long_query_123456">Hello</a> &amp; Co';
  assert.equal(getVisibleHtmlLength(sampleHtml), "🤖 AI · Hello & Co".length);

  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_BOT_TOKEN: "test-token",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    DB: {
      prepare: () => ({
        bind: () => ({ all: async () => ({ results: [] }), first: async () => null, run: async () => ({}) }),
        all: async () => ({ results: [] }),
        first: async () => null,
        run: async () => ({}),
      }),
    },
  };

  const vipCard = await buildVipBriefingCard(
    mockEnv,
    {
      leadNews: [
        {
          id: "ai_lead_1",
          category: "news",
          source: "Bloomberg",
          is_premium: 1,
          title_zh: "OpenAI 拓展海外广告",
          cover_image: "/images/wired_demo.jpg",
          published_at: "2026-12-15T11:00:00Z",
        },
      ],
      totalNews: 4,
      celebPick: null,
      totalCelebs: 0,
      otherPick: null,
      totalOthers: 0,
    },
    "zh-hans"
  );
  assert.ok(vipCard.text.includes("AI 科技 · VIP 焦点速递"));
  assert.ok(vipCard.text.includes("AI 头条资讯"));
  assert.ok(vipCard.text.includes("▰▰▰▰"));
  assert.ok(vipCard.text.includes("🔹 <b>01</b>"));
  assert.equal(vipCard.photoUrl, "https://ainewsradar.xyz/images/tg-banner-ai-v4.jpg");

  const finCard = await buildFinanceScheduledMessage(
    mockEnv,
    [
      {
        id: "fn_1",
        category: "finance",
        source: "Bloomberg",
        is_premium: 1,
        title_zh: "瑞银：英国银行业估值具有吸引力",
        cover_image: "/images/bloomberg_selfie.jpg",
        published_at: "2026-12-15T11:00:00Z",
      },
    ],
    { lang: "zh-hans", slotLabel: "2026-12-15" }
  );
  assert.ok(finCard.text.includes("全球经济财经 · 定时内参"));
  assert.ok(finCard.text.includes("════"));
  assert.ok(finCard.text.includes("🟡 <b>[01]</b>"));
  assert.equal(finCard.photoUrl, "https://ainewsradar.xyz/images/tg-banner-finance-v4.jpg");

  // Verbose EN finance digest with 10 stories must dynamically trim masked lines to stay <= 995 visible chars
  const verboseFin = Array.from({ length: 10 }, (_, i) => ({
    id: `f_${i}`,
    category: "finance",
    source: "Bloomberg",
    is_premium: 1,
    title_en: `Global Macro Market Briefing Story Number ${i} Covering Central Bank Rates And Equities`,
    published_at: "2026-12-15T11:30:00Z",
  }));
  const finEn = await buildFinanceScheduledMessage(mockEnv, verboseFin, { lang: "en", slotLabel: "2026-12-15" });
  assert.ok(getVisibleHtmlLength(finEn.text) <= 995, "Verbose EN digest must fit native sendPhoto caption limit");

  // Verify sendRichPhotoOrMessage falls back cleanly from broken primary image -> fallback banner
  const calls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    const method = String(url).split("/").pop();
    const body = JSON.parse(opts.body);
    calls.push({ method, photo: body.photo });
    if (body.photo === "https://broken.example/404.jpg") {
      return new Response(JSON.stringify({ ok: false, description: "Bad Request: failed to get HTTP URL content" }), { status: 400 });
    }
    return new Response(JSON.stringify({ ok: true, result: { message_id: 777 } }), { status: 200 });
  };
  try {
    const res = await sendRichPhotoOrMessage(mockEnv, 1001, vipCard.text, {
      photoUrl: "https://broken.example/404.jpg",
      fallbackPhotoUrl: "https://ainewsradar.xyz/images/tg-banner-ai-v4.jpg",
    });
    assert.equal(res.ok, true);
    assert.deepEqual(calls, [
      { method: "sendPhoto", photo: "https://broken.example/404.jpg" },
      { method: "sendPhoto", photo: "https://ainewsradar.xyz/images/tg-banner-ai-v4.jpg" },
    ]);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("channel posts emit track-aware translate links and support 1-click DM translation + picker fallback", async () => {
  const nowIso = new Date().toISOString();
  const sampleArts = [
    {
      id: "ai_tr_1",
      category: "news",
      source: "Bloomberg",
      is_premium: 1,
      published_at: nowIso,
      title_en: "Anthropic Expands Compute Cluster Across Europe",
      title_zh: "Anthropic 扩大欧洲算力集群",
    },
    {
      id: "fn_tr_1",
      category: "finance",
      source: "Financial Times",
      is_premium: 1,
      published_at: nowIso,
      title_en: "ECB Signals Cautious Rate Path Ahead of GDP Data",
      title_zh: "欧洲央行暗示谨慎利率路径",
    },
  ];

  const users = new Map([
    [5001, { user_id: 5001, username: "u_zh", first_name: "Z", lang: "zh-hans", lang_manual: 1, pending_article_id: null }],
    [5002, { user_id: 5002, username: "u_en", first_name: "E", lang: "en", lang_manual: 1, pending_article_id: null }],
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
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_BOT_TOKEN: "test-token",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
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
            if (sql.includes("FROM article_translations")) return null;
            if (sql.includes("FROM daily_checkins")) return { streak_days: 1 };
            if (sql.includes("FROM system_state")) return { value: "0" };
            return null;
          },
          async all() {
            if (sql.includes("FROM article_translations")) return { results: [] };
            if (sql.includes("category = 'finance'")) return { results: sampleArts.filter((a) => a.category === "finance") };
            if (sql.includes("category = 'news'")) return { results: sampleArts.filter((a) => a.category === "news") };
            if (sql.includes("FROM daily_reads")) return { results: [] };
            return { results: [] };
          },
          async run() {
            if (sql.includes("UPDATE users SET pending_article_id = ?")) {
              const [pid, , uid] = this._args;
              const u = users.get(uid);
              if (u) u.pending_article_id = pid;
            }
            if (sql.includes("UPDATE users SET lang = ?, lang_manual = 1")) {
              const [newLang, , uid] = this._args;
              const u = users.get(uid);
              if (u) {
                u.lang = newLang;
                u.lang_manual = 1;
              }
            }
            return { success: true, meta: { changes: 1 } };
          },
        };
      },
    },
  };

  try {
    // 1. All 3 channel card builders expose track-specific ?start=tr_<track>_<lang> buttons
    assert.equal(
      buildTranslateDeepLink(mockEnv, "fin", "en"),
      "https://t.me/AINewsRadarxyBot?start=tr_fin_en"
    );
    const finDigest = await buildFinanceScheduledMessage(mockEnv, sampleArts, { lang: "en", slotLabel: "US Open" });
    const aiDigest = await buildPublicDigestMessage(mockEnv, { lang: "ru", slotLabel: "06:00 UTC" });
    const aiFlash = await buildPublicRealtimeFlashMessage(mockEnv, sampleArts, { lang: "en" });
    assert.ok(JSON.stringify(finDigest.replyMarkup).includes("?start=tr_fin_en"));
    assert.ok(JSON.stringify(aiDigest.replyMarkup).includes("?start=tr_ai_ru"));
    assert.ok(JSON.stringify(aiFlash.replyMarkup).includes("?start=tr_flash_en"));

    // 2. Non-English user tapping ?start=tr_fin_en gets instant Finance DM translation in 0 extra clicks
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 5001, type: "private" }, from: { id: 5001, language_code: "zh-hans" }, text: "/start tr_fin_en" },
    });
    const zhOut = tgCalls.find((c) => c.method === "sendPhoto" || c.method === "sendMessage");
    const zhCaption = zhOut?.body?.caption || zhOut?.body?.text || "";
    assert.ok(zhCaption.includes("已自动为您翻译为"));
    assert.ok(zhCaption.includes("欧洲央行暗示谨慎利率路径"));
    assert.ok(JSON.stringify(zhOut?.body?.reply_markup || {}).includes("menu:lang:fin"));

    // 3. Same-language user tapping ?start=tr_fin_en picks language, then receives Finance DM (not AI)
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 5002, type: "private" }, from: { id: 5002, language_code: "en" }, text: "/start tr_fin_en" },
    });
    assert.equal(users.get(5002).pending_article_id, "__tr_fin__");
    assert.ok(tgCalls.some((c) => c.body?.text?.includes("Choose your preferred language")));

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: {
        id: "cb_tr_pick",
        from: { id: 5002, language_code: "en" },
        data: "lang:zh-hans",
      },
    });
    assert.equal(users.get(5002).lang, "zh-hans");
    assert.equal(users.get(5002).pending_article_id, null);
    assert.ok(
      tgCalls.some((c) => (c.body?.caption || c.body?.text || "").includes("经济财经精选")),
      "Picking target language from finance translate flow must open Finance DM briefing"
    );
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("un-checked-in user /start & /today are gated behind check-in credits (no auto-dump of 7 AI items)", async () => {
  const nowIso = new Date().toISOString();
  const sampleNews = [
    { id: "pt_1", category: "news", source: "Bloomberg", is_premium: 1, published_at: nowIso, title_en: "Alpha Chips", title_zh: "芯片新突破", body_zh: "正文内容甲" },
    { id: "pt_2", category: "news", source: "Financial Times", is_premium: 1, published_at: nowIso, title_en: "Beta Cloud", title_zh: "云端大单", body_zh: "正文内容乙" },
  ];
  const users = new Map([
    [6001, { user_id: 6001, username: "newbie", first_name: "N", lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null, pending_article_id: null }],
  ]);
  const checkins = new Set();
  const dailyReads = [];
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
    DAILY_CHECKIN_POINTS: "10",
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
            if (sql.includes("FROM daily_checkins")) return checkins.has(this._args[0]) ? { streak_days: 1 } : null;
            if (sql.includes("FROM articles WHERE id")) return sampleNews.find((a) => a.id === this._args[0]) || null;
            return null;
          },
          async all() {
            if (sql.includes("FROM daily_reads")) return { results: dailyReads.filter((r) => r.user_id === this._args[0]) };
            if (sql.includes("is_premium = 1")) return { results: sampleNews };
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT OR IGNORE INTO daily_checkins")) checkins.add(this._args[0]);
            if (sql.includes("INSERT OR IGNORE INTO daily_reads")) {
              const [user_id, read_date, article_id, tier] = this._args;
              dailyReads.push({ user_id, read_date, article_id, tier });
            }
            if (sql.includes("UPDATE users SET pending_article_id")) {
              const [pid, , uid] = this._args;
              const u = users.get(uid);
              if (u) u.pending_article_id = pid;
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Bare /start BEFORE check-in -> sends welcome + 0-credit check-in gate, NEVER dumps AI briefing
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 6001, type: "private" }, from: { id: 6001, language_code: "zh-hans" }, text: "/start" },
    });
    assert.ok(tgCalls.some((c) => (c.body.text || "").includes("当前积分余额：0 积分")));
    assert.ok(!tgCalls.some((c) => (c.body.caption || c.body.text || "").includes("芯片新突破")));

    // 2. /today BEFORE check-in -> gated behind 0 credits
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 6001, type: "private" }, from: { id: 6001, language_code: "zh-hans" }, text: "/today" },
    });
    assert.ok(tgCalls.some((c) => (c.body.text || "").includes("当前积分余额：0 积分")));
    assert.ok(!tgCalls.some((c) => (c.body.caption || c.body.text || "").includes("芯片新突破")));

    // 3. After /checkin -> receives +10 credits, then /today shows briefing with credit balance
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 6001, type: "private" }, from: { id: 6001, language_code: "zh-hans" }, text: "/checkin" },
    });
    assert.ok(tgCalls.some((c) => (c.body.text || "").includes("+10 积分")));

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 6001, type: "private" }, from: { id: 6001, language_code: "zh-hans" }, text: "/today" },
    });
    assert.ok(tgCalls.some((c) => (c.body.caption || c.body.text || "").includes("芯片新突破")));
    assert.ok(tgCalls.some((c) => (c.body.caption || c.body.text || "").includes("10/10")));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("source interleaving prevents clumping identical outlets across unrelated stories while preserving same-story authority", () => {
  const stories = [
    { id: "b1", source: "Bloomberg", is_premium: 1, published_at: "2026-12-16T08:00:00Z", title_en: "Alpha robotics factory opens in Austin" },
    { id: "b2", source: "Bloomberg", is_premium: 1, published_at: "2026-12-16T07:55:00Z", title_en: "Quantum encryption milestone reached in Zurich" },
    { id: "b3", source: "Bloomberg", is_premium: 1, published_at: "2026-12-16T07:50:00Z", title_en: "Solar grid batteries cut cloud power bills" },
    { id: "ft1", source: "Financial Times", is_premium: 1, published_at: "2026-12-16T07:45:00Z", title_en: "London biotech raises series C funding" },
    { id: "wsj1", source: "Wall Street Journal", is_premium: 1, published_at: "2026-12-16T07:40:00Z", title_en: "Semiconductor tariff talks resume in Geneva" },
    { id: "nyt1", source: "The New York Times", is_premium: 1, published_at: "2026-12-16T07:35:00Z", title_en: "Medical imaging startup clears FDA trial" },
  ];

  const ranked = rankAndDisperseNews(stories);
  const sources = ranked.primaryLeads.map((a) => a.source);
  for (let i = 1; i < sources.length; i += 1) {
    assert.notEqual(sources[i], sources[i - 1], `Adjacent items ${i - 1} and ${i} must not share source ${sources[i]}`);
  }
  assert.deepEqual(sources.slice(0, 3), ["Bloomberg", "Financial Times", "Wall Street Journal"]);

  const direct = interleaveBySource(stories);
  assert.notEqual(direct[0].source, direct[1].source);
});

test("public real-time flash includes 1 high-value AI leader + 1 latest tool, unmasked VIP titles, and strict zero-repeat", async () => {
  const nowIso = "2026-12-16T08:30:00Z";
  const wave = [
    { id: "n1", category: "news", source: "Bloomberg", is_premium: 1, published_at: nowIso, title_en: "OpenAI launches enterprise coding workspace", title_zh: "OpenAI 发布企业级编程工作台", pushed_public: 0 },
    { id: "n2", category: "news", source: "Bloomberg", is_premium: 1, published_at: "2026-12-16T08:25:00Z", title_en: "Anthropic secures sovereign cloud partnership", title_zh: "Anthropic 达成主权云合作", pushed_public: 0 },
    { id: "n3", category: "news", source: "Financial Times", is_premium: 1, published_at: "2026-12-16T08:20:00Z", title_en: "ASML ships high-NA lithography units to Japan", title_zh: "ASML 向日本交付高数值孔径光刻机", pushed_public: 0 },
    { id: "n4", category: "news", source: "Wall Street Journal", is_premium: 1, published_at: "2026-12-16T08:15:00Z", title_en: "Nvidia ramps Rubin wafer allocation at TSMC", title_zh: "英伟达在台积电提升 Rubin 晶圆产能", pushed_public: 0 },
    { id: "n5", category: "news", source: "Reuters", is_premium: 0, published_at: "2026-12-16T08:10:00Z", title_en: "EU drafts compute transparency rules for labs", title_zh: "欧盟起草算力透明度规则", pushed_public: 0 },
    { id: "c_rt", category: "celebrity", source: "@random", author: '{"handle":"@random"}', published_at: nowIso, title_en: "RT @someone: cool!", pushed_public: 0 },
    { id: "c_val", category: "celebrity", source: "@karpathy", author: '{"handle":"@karpathy"}', published_at: "2026-12-16T08:18:00Z", title_en: "Detailed breakdown of reasoning model inference scaling and agent memory benchmarks", title_zh: "推理模型算力缩放与智能体记忆基准深度解析", pushed_public: 0 },
    { id: "t1", category: "tools", source: "GitHub", published_at: nowIso, title_en: "OpenCoder CLI — Local Multi-Agent Refactoring Engine", title_zh: "OpenCoder CLI — 本地多智能体重构引擎", pushed_public: 0 },
    { id: "t2", category: "tools", source: "ProductHunt", published_at: "2026-12-16T08:05:00Z", title_en: "VoiceFlow Studio", pushed_public: 0 },
    { id: "n_old", category: "news", source: "CNBC", is_premium: 0, published_at: nowIso, title_en: "Already pushed breaking item", pushed_public: 1 },
  ];

  const stateStore = new Map();
  const markedPushed = new Set();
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
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_BOT_TOKEN: "test-token",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    DEFAULT_LANG: "zh-hans",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM system_state")) {
              const val = stateStore.get(this._args[0]);
              return val !== undefined ? { value: val } : null;
            }
            return null;
          },
          async all() {
            if (sql.includes("GROUP BY source")) return { results: [{ source: "Bloomberg", cnt: 5 }] };
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT INTO system_state")) {
              stateStore.set(this._args[0], this._args[1]);
            }
            if (sql.includes("UPDATE articles SET pushed_public = 1")) {
              markedPushed.add(String(this._args[0]));
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    const res1 = await pushPublicRealtimeFlash(mockEnv, wave);
    assert.equal(res1.ok, true);
    assert.equal(res1.hasCeleb, true);
    assert.equal(res1.hasTool, true);

    const out = tgCalls[0]?.body?.caption || tgCalls[0]?.body?.text || "";
    assert.ok(!out.includes("Already pushed breaking item"), "Already pushed_public=1 item must be skipped");
    assert.ok(!out.includes("░░░░"), "Real-time VIP titles must NOT be masked with ░░░░");
    assert.ok(out.includes("@karpathy"), "Must select substantive original AI leader insight over RT fluff");
    assert.ok(out.includes("OpenCoder CLI"), "Must include latest AI tool");
    assert.ok(out.includes("另有 +1 条 🔒 仅付费 VIP"), "Extra unpushed items must note paid VIP unlock");
    assert.ok(getVisibleHtmlLength(out) <= 995, "Real-time flash must stay <= 995 visible chars for native sendPhoto");
    assert.ok(markedPushed.has("n1") && markedPushed.has("c_val") && markedPushed.has("t1"));

    // Second wave with exact same items MUST skip completely (strict zero-repeat!)
    const res2 = await pushPublicRealtimeFlash(mockEnv, wave);
    assert.equal(res2.ok, false, "Pushed items must NEVER be pushed a second time");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("finance check-in button uses one-step ?start=checkin_fin, VIP menu shows live credits, and legacy keyboard aliases work", async () => {
  const nowIso = new Date().toISOString();
  const finArts = [
    {
      id: "fn_c1",
      category: "finance",
      source: "Bloomberg",
      is_premium: 1,
      published_at: nowIso,
      title_en: "BOJ Reviews Yield Curve Stance",
      title_zh: "日本央行评估收益率曲线立场",
    },
  ];
  const users = new Map([
    [7001, { user_id: 7001, username: "fin_u1", first_name: "F1", lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null, pending_article_id: null }],
    [7002, { user_id: 7002, username: "fin_u2", first_name: "F2", lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null, pending_article_id: null }],
  ]);
  const checkins = new Set();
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
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_BOT_TOKEN: "test-token",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    DAILY_CHECKIN_POINTS: "10",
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
            if (sql.includes("FROM daily_checkins")) return checkins.has(this._args[0]) ? { streak_days: 1 } : null;
            if (sql.includes("FROM system_state")) return { value: "0" };
            return null;
          },
          async all() {
            if (sql.includes("FROM daily_reads")) return { results: [] };
            if (sql.includes("GROUP BY source")) return { results: [{ source: "Bloomberg", cnt: 3 }] };
            if (sql.includes("category = 'finance'")) return { results: finArts };
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT OR IGNORE INTO daily_checkins")) checkins.add(this._args[0]);
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Finance channel card button links directly to ?start=checkin_fin with credits copy
    const finCard = await buildFinanceScheduledMessage(mockEnv, finArts, { lang: "zh-hans", slotLabel: "Asia Open" });
    const markupStr = JSON.stringify(finCard.replyMarkup);
    assert.ok(markupStr.includes("?start=checkin_fin"), "Finance check-in button must link to ?start=checkin_fin");
    assert.ok(markupStr.includes("签到领积分"), "Finance check-in button label must reflect credits system");
    assert.ok(!markupStr.includes("5篇"), "Must not retain legacy 5篇 label on finance check-in button");

    // 2. Un-checked-in user clicking ?start=checkin_fin checks in (+10 credits) AND opens Finance DM in 1 step
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 7001, type: "private" }, from: { id: 7001, language_code: "zh-hans" }, text: "/start checkin_fin" },
    });
    assert.ok(checkins.has(7001), "checkin_fin must complete daily check-in");
    assert.ok(tgCalls.some((c) => (c.body.text || "").includes("+10 积分")));
    assert.ok(
      tgCalls.some((c) => (c.body.caption || c.body.text || "").includes("日本央行评估收益率曲线立场")),
      "checkin_fin must immediately deliver Finance DM briefing after claiming credits"
    );

    // 3. Un-checked-in user opening /finance gets gated with checkin:fin callback, then 1 tap opens Finance
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 7002, type: "private" }, from: { id: 7002, language_code: "zh-hans" }, text: "/finance" },
    });
    const gateMsg = tgCalls.find((c) => (c.body.text || "").includes("当前积分余额：0 积分"));
    assert.ok(gateMsg, "Un-checked-in /finance must hit 0-credit gate");
    assert.ok(JSON.stringify(gateMsg.body.reply_markup).includes('"checkin:fin"'));

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_fin_ck", from: { id: 7002, language_code: "zh-hans" }, data: "checkin:fin" },
    });
    assert.ok(checkins.has(7002));
    assert.ok(tgCalls.some((c) => (c.body.caption || c.body.text || "").includes("日本央行评估收益率曲线立场")));

    // 4. /vip status badge displays live credits balance (10/10) instead of legacy 2+5
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 7001, type: "private" }, from: { id: 7001, language_code: "zh-hans" }, text: "/vip" },
    });
    const vipText = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.ok(vipText.includes("今日积分余额：<b>10/10</b>"), "VIP status bar must show live credits balance");

    // 5. Legacy reply keyboard labels continue matching cleanly
    assert.equal(matchKeyboardAction("📰 Today 2+5"), "today");
    assert.equal(matchKeyboardAction("📅 每日签到"), "checkin");
    assert.equal(matchKeyboardAction("📅 签到领积分"), "checkin");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("pure news quality_score picks superior report over higher-brand stub, pushes ONLY high-score #1 leads, and retains lower-score/same-topic articles in searchable library", async () => {
  const nowIso = new Date().toISOString();
  const finPool = [
    {
      id: "fn_williams_reuters",
      category: "finance",
      source: "Reuters",
      is_premium: 1,
      quality_score: 91.9,
      quality_grade: "S",
      title_en: "Fed's Williams says some further policy tightening likely in 2027",
      title_zh: "纽约联储主席威廉姆斯称2027年可能进一步收紧政策",
      summary_en: "New York Fed President John Williams cited inflation risks.",
      summary_zh: "纽约联储主席提及通胀风险。",
      published_at: nowIso,
    },
    {
      id: "fn_williams_bbg_watch",
      category: "finance",
      source: "Bloomberg",
      is_premium: 1,
      quality_score: 64.0,
      quality_grade: "B",
      title_en: "Watch Fed's Williams Says More Tightening Needed to Curb Inflation",
      title_zh: "视频：美联储威廉姆斯称需进一步收紧政策抑制通胀",
      summary_en: "Video clip of Williams speaking on policy tightening.",
      summary_zh: "威廉姆斯讲话视频片段。",
      published_at: nowIso,
    },
    {
      id: "fn_williams_wsj",
      category: "finance",
      source: "Wall Street Journal",
      is_premium: 1,
      quality_score: 68.3,
      quality_grade: "A",
      title_en: "New York Fed's Williams: Further Tightening Will Likely Be Appropriate in 2027",
      title_zh: "华尔街日报：威廉姆斯称明年可能适宜进一步收紧",
      summary_en: "Short wire note on Williams tightening remarks.",
      summary_zh: "关于威廉姆斯收紧言论的简讯。",
      published_at: nowIso,
    },
    {
      id: "fn_low_score_stub",
      category: "finance",
      source: "Bloomberg",
      is_premium: 1,
      quality_score: 52.0,
      quality_grade: "B",
      title_en: "Watch Ares Executive Discusses Regional Real Estate Trends",
      title_zh: "视频：Ares 高管讨论区域房地产趋势",
      summary_en: "Short clip without hard numbers.",
      summary_zh: "缺少硬数据的视频简讯。",
      published_at: nowIso,
    },
    {
      id: "fn_rba_ft",
      category: "finance",
      source: "Financial Times",
      is_premium: 1,
      quality_score: 83.4,
      quality_grade: "S",
      title_en: "Australian central bank sells almost half its gold reserves",
      title_zh: "澳洲央行出售近半黄金储备",
      summary_en: "Reserve Bank of Australia offloaded 36 metric tons of gold.",
      summary_zh: "澳洲联储出售36吨黄金。",
      published_at: nowIso,
    },
  ];

  // 1. Same-topic clustering picks Reuters (91.9) over Bloomberg (64.0) & WSJ (68.3)
  const ranked = rankAndDisperseNews(finPool, { minQualityScore: 68, excludeFollowups: true });
  const leadIds = ranked.primaryLeads.map((x) => x.id);
  assert.ok(leadIds.includes("fn_williams_reuters"), "Reuters (91.9) must beat Bloomberg (64.0) & WSJ (68.3) on same topic");
  assert.ok(leadIds.includes("fn_rba_ft"), "High-score distinct topic FT (83.4) must be included");
  assert.ok(!leadIds.includes("fn_williams_bbg_watch"), "Lower-score same-topic Bloomberg Watch must NOT be pushed");
  assert.ok(!leadIds.includes("fn_williams_wsj"), "Lower-score same-topic WSJ must NOT be pushed");
  assert.ok(!leadIds.includes("fn_low_score_stub"), "Below-threshold standalone (52.0 < 68) must NOT be pushed");
  assert.equal(ranked.ordered.length, 2, "excludeFollowups=true must keep ONLY high-score #1 leads");
  assert.ok(ranked.suppressedSameTopic.length >= 2, "Same-topic secondary reports must be tracked cleanly without deletion");
  assert.equal(ranked.belowThresholdLeads.length, 1, "Below-threshold topic must be tracked cleanly without deletion");

  // 2. Scheduled finance broadcast pushes ONLY the 2 high-score winners, while D1 still retains all 5 for /search
  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    const method = String(url).split("/").pop();
    const body = init?.body ? JSON.parse(init.body) : {};
    tgCalls.push({ method, body });
    return { ok: true, json: async () => ({ ok: true, result: { message_id: 901 } }) };
  };

  const mockEnv = {
    TG_BOT_TOKEN: "test-token",
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    FINANCE_MIN_PUSH_SCORE: "68",
    DB: {
      prepare(sql) {
        const s = sql.toLowerCase();
        return {
          _binds: [],
          bind(...args) { this._binds = args; return this; },
          async all() {
            if (s.includes("from articles") && s.includes("like ?")) {
              const kw = String(this._binds[0] || "").replace(/%/g, "").toLowerCase();
              const hits = finPool
                .filter((a) => `${a.title_en} ${a.title_zh} ${a.source}`.toLowerCase().includes(kw))
                .sort((a, b) => Number(b.quality_score || 0) - Number(a.quality_score || 0));
              return { results: hits };
            }
            return { results: [] };
          },
          async first() {
            if (s.includes("from users")) {
              return { user_id: 8001, lang: "zh-hans", fin_vip_until: new Date(Date.now() + 86400000).toISOString() };
            }
            if (s.includes("from articles where id =")) {
              return finPool.find((a) => a.id === this._binds[0]) || null;
            }
            return null;
          },
          async run() { return { success: true }; },
        };
      },
    },
  };

  try {
    const built = await buildFinanceScheduledMessage(mockEnv, finPool, { lang: "zh-hans", slotLabel: "US Open" });
    assert.ok(built, "Must build finance digest for high-score leads");
    assert.equal(built.visibleItems.length, 2, "Only 2 high-score distinct topic winners should be pushed");
    assert.ok(built.text.includes("fn_williams_reuters"), "Reuters #1 lead must appear in channel push");
    assert.ok(built.text.includes("fn_rba_ft"), "FT #1 lead must appear in channel push");
    assert.ok(!built.text.includes("fn_williams_bbg_watch"), "Lower-score same-topic Bloomberg must NOT be pushed");
    assert.ok(!built.text.includes("fn_williams_wsj"), "Lower-score same-topic WSJ must NOT be pushed");
    assert.ok(!built.text.includes("fn_low_score_stub"), "Below-threshold article must NOT be pushed");

    // 3. /search still finds ALL same-topic versions (Reuters + WSJ + Bloomberg) ordered by quality_score DESC!
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 8001, type: "private" }, from: { id: 8001, language_code: "zh-hans" }, text: "/search Williams" },
    });
    const searchMsg = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.ok(searchMsg.includes("fn_williams_reuters"), "Search library must return #1 Reuters report");
    assert.ok(searchMsg.includes("fn_williams_wsj"), "Search library must retain unpushed same-topic WSJ report");
    assert.ok(searchMsg.includes("fn_williams_bbg_watch"), "Search library must retain unpushed same-topic Bloomberg report");
    assert.ok(searchMsg.includes("⭐92"), "Search library must display rounded quality score");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("openArticleForUser delivers full inline_images gallery and playable video (MP4 sendVideo + embed button)", async () => {
  const richArt = {
    id: "fn_rich_media_1",
    category: "finance",
    source: "Financial Times",
    is_premium: 1,
    quality_score: 88.5,
    quality_grade: "S",
    title_en: "ECB Cuts Rates by 25 bps as Eurozone Inflation Eases",
    title_zh: "欧洲央行降息 25 个基点，欧元区通胀回落",
    summary_en: "ECB lowered its deposit rate by 25 bps to 2.5%.",
    summary_zh: "欧洲央行将存款利率下调 25 个基点至 2.5%。",
    bullets_en: JSON.stringify(["Deposit rate cut 25 bps to 2.5%"]),
    bullets_zh: JSON.stringify(["存款利率下调 25 个基点至 2.5%"]),
    body_en: "The European Central Bank cut interest rates by 25 basis points on Thursday.\n\nOfficials cited slower wage growth.",
    body_zh: "欧洲央行周四宣布降息 25 个基点。\n\n官员提及薪资增速放缓。",
    cover_image: "https://ainewsradar.xyz/images/fin_cover1.jpg",
    inline_images: JSON.stringify([
      "https://ainewsradar.xyz/images/fin_chart1.jpg",
      "https://ainewsradar.xyz/images/fin_chart2.jpg",
      "https://ainewsradar.xyz/images/fin_chart3.jpg",
      "https://ainewsradar.xyz/images/fin_chart4.jpg",
      "https://ainewsradar.xyz/images/fin_chart5.jpg",
    ]),
    video_url: "https://cdn.example.com/ecb-press-conference.mp4",
    inline_videos: JSON.stringify([
      { url: "https://cdn.example.com/ecb-press-conference.mp4", type: "mp4", provider: "direct" },
      { url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ", type: "embed", provider: "youtube" },
    ]),
    source_url: "https://www.ft.com/content/test-ecb-rate-cut",
    published_at: new Date().toISOString(),
  };

  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    const method = String(url).split("/").pop();
    const body = init?.body ? JSON.parse(init.body) : {};
    tgCalls.push({ method, body });
    return { ok: true, json: async () => ({ ok: true, result: { message_id: 955 } }) };
  };

  const mockEnv = {
    TG_BOT_TOKEN: "test-token",
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    DB: {
      prepare(sql) {
        const s = sql.toLowerCase();
        return {
          _binds: [],
          bind(...args) { this._binds = args; return this; },
          async first() {
            if (s.includes("from users")) {
              return { user_id: 8002, lang: "zh-hans", fin_vip_until: new Date(Date.now() + 86400000).toISOString() };
            }
            if (s.includes("from articles where id =")) return richArt;
            return null;
          },
          async all() { return { results: [] }; },
          async run() { return { success: true }; },
        };
      },
    },
  };

  try {
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 8002, type: "private" }, from: { id: 8002, language_code: "zh-hans" }, text: "/start finvip_fn_rich_media_1" },
    });
    const mediaGroupCall = tgCalls.find((c) => c.method === "sendMediaGroup");
    assert.ok(mediaGroupCall, "Must send ALL inline images via sendMediaGroup");
    assert.equal(mediaGroupCall.body.media.length, 5, "Must deliver all 5 inline images (not capped at 4)");

    const videoCall = tgCalls.find((c) => c.method === "sendVideo");
    assert.ok(videoCall, "Must send direct playable MP4 via sendVideo");
    assert.equal(videoCall.body.video, "https://cdn.example.com/ecb-press-conference.mp4");

    const bodyMsg = tgCalls.find((c) => c.method === "sendMessage");
    assert.ok(
      JSON.stringify(bodyMsg.body.reply_markup).includes("youtube.com/watch?v=dQw4w9WgXcQ"),
      "Must expose additional playable YouTube embed video button"
    );
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("AI News Library and Finance Library are strictly separated with 1-tap access, in-place sort, and 1-step keyword search", async () => {
  const nowIso = new Date().toISOString();
  const dbArticles = [
    {
      id: "ai_art_1",
      category: "news",
      source: "Bloomberg",
      is_premium: 1,
      quality_score: 88,
      title_en: "OpenAI Unveils Next-Gen Coding Agent",
      title_zh: "OpenAI 发布新一代编程智能体",
      published_at: nowIso,
    },
    {
      id: "fin_art_1",
      category: "finance",
      source: "Reuters",
      is_premium: 1,
      quality_score: 92,
      title_en: "Fed Williams Signals 2027 Tightening",
      title_zh: "美联储威廉姆斯释放 2027 收紧信号",
      published_at: nowIso,
    },
    {
      id: "fin_art_2",
      category: "finance",
      source: "Bloomberg",
      is_premium: 1,
      quality_score: 64,
      title_en: "Watch Fed Williams Inflation Clip",
      title_zh: "视频：美联储威廉姆斯通胀表态",
      published_at: nowIso,
    },
  ];
  const userState = {
    user_id: 9001,
    lang: "zh-hans",
    vip_until: new Date(Date.now() + 86400000).toISOString(),
    fin_vip_until: new Date(Date.now() + 86400000).toISOString(),
    pending_article_id: null,
  };
  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    const method = String(url).split("/").pop();
    const body = init?.body ? JSON.parse(init.body) : {};
    tgCalls.push({ method, body });
    return { ok: true, json: async () => ({ ok: true, result: { message_id: 999 } }) };
  };

  const mockEnv = {
    TG_BOT_TOKEN: "test-token",
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    DB: {
      prepare(sql) {
        const s = sql.toLowerCase();
        return {
          _binds: [],
          bind(...args) { this._binds = args; return this; },
          async first() {
            if (s.includes("from users")) return { ...userState };
            if (s.includes("select count(*) as c from articles where category = 'news'")) {
              return { c: dbArticles.filter((a) => a.category === "news").length };
            }
            if (s.includes("select count(*) as c from articles where category = 'finance'")) {
              return { c: dbArticles.filter((a) => a.category === "finance").length };
            }
            return null;
          },
          async all() {
            if (s.includes("from articles") && s.includes("like ?")) {
              const kw = String(this._binds[0] || "").replace(/%/g, "").toLowerCase();
              const wantFin = s.includes("category = 'finance'");
              const wantAi = s.includes("category = 'news'");
              return {
                results: dbArticles
                  .filter((a) => (!wantFin || a.category === "finance") && (!wantAi || a.category === "news"))
                  .filter((a) => `${a.title_en} ${a.title_zh} ${a.source}`.toLowerCase().includes(kw))
                  .sort((a, b) => Number(b.quality_score || 0) - Number(a.quality_score || 0)),
              };
            }
            if (s.includes("from articles") && s.includes("where category = 'news'")) {
              return { results: dbArticles.filter((a) => a.category === "news") };
            }
            if (s.includes("from articles") && s.includes("where category = 'finance'")) {
              return { results: dbArticles.filter((a) => a.category === "finance") };
            }
            return { results: [] };
          },
          async run() {
            if (s.includes("update users set pending_article_id =")) {
              userState.pending_article_id = this._binds[0];
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Tap persistent keyboard "📚 AI 资讯库" -> shows ONLY AI articles (never finance)
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9001, type: "private" }, from: { id: 9001, language_code: "zh-hans" }, text: "📚 AI 资讯库" },
    });
    const aiLibMsg = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.ok(aiLibMsg.includes("AI 资讯库"), "Must display AI Library header");
    assert.ok(aiLibMsg.includes("ai_art_1"), "AI Library must contain AI article");
    assert.ok(!aiLibMsg.includes("fin_art_1"), "AI Library must NEVER leak finance articles");

    // 2. Tap persistent keyboard "🏛️ 财经资讯库" -> shows ONLY finance articles (including lower-score same-topic!)
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9001, type: "private" }, from: { id: 9001, language_code: "zh-hans" }, text: "🏛️ 财经资讯库" },
    });
    const finLibMsg = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.ok(finLibMsg.includes("经济财经资讯库"), "Must display Finance Library header");
    assert.ok(finLibMsg.includes("fin_art_1") && finLibMsg.includes("fin_art_2"), "Finance Library must show ALL finance versions including lower-score same-topic");
    assert.ok(!finLibMsg.includes("ai_art_1"), "Finance Library must NEVER leak AI articles");

    // 3. 1-step Finance Library search on Finance Worker: tap libsearch:fin -> send plain keyword "威廉姆斯"
    const finMockEnv = { ...mockEnv, TRACK_MODE: "finance" };
    tgCalls.length = 0;
    await handleTelegramUpdate(finMockEnv, {
      callback_query: { id: "cb_sf", from: { id: 9001, language_code: "zh-hans" }, data: "libsearch:fin" },
    });
    assert.equal(userState.pending_article_id, "__search_fin__");

    tgCalls.length = 0;
    await handleTelegramUpdate(finMockEnv, {
      message: { chat: { id: 9001, type: "private" }, from: { id: 9001, language_code: "zh-hans" }, text: "威廉姆斯" },
    });
    const searchRes = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.equal(userState.pending_article_id, null, "Pending search state must clear after searching");
    assert.ok(searchRes.includes("财经资讯库") && searchRes.includes("fin_art_1") && searchRes.includes("fin_art_2"));
    assert.ok(!searchRes.includes("ai_art_1"), "Finance library search must stay strictly scoped to finance");

    // 4. AI Worker must NEVER leak Finance articles even if user explicitly sends a Finance keyword via /search
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9001, type: "private" }, from: { id: 9001, language_code: "zh-hans" }, text: "/search 威廉姆斯" },
    });
    const aiSearchRes = tgCalls.find((c) => c.method === "sendMessage")?.body?.text || "";
    assert.ok(!aiSearchRes.includes("fin_art_1") && !aiSearchRes.includes("fin_art_2"), "AI Worker search must NEVER leak Finance articles");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("real-user reading UX: DM photo cards fit <=1024 chars without English leakage, single-chime reading, pagination keeps video links, and unlocked library re-reads work", async () => {
  const nowIso = new Date().toISOString();
  const longBody = Array.from({ length: 10 }, (_, i) =>
    `第 ${i + 1} 段：欧洲央行在最新货币政策会议上宣布将存款便利利率下调 25 个基点至 2.5%，并表示核心服务通胀已连续三个季度放缓。`
  ).join("\n\n");
  const finArt = {
    id: "fn_ux_1",
    category: "finance",
    source: "Bloomberg",
    is_premium: 1,
    quality_score: 93,
    title_en: "ECB Cuts Rates by 25 bps as Eurozone Inflation Slows",
    title_zh: "欧洲央行降息 25 个基点，欧元区通胀持续放缓",
    summary_en: "ECB lowered deposit rate to 2.5%.",
    summary_zh: "欧洲央行下调利率至 2.5%。",
    bullets_en: JSON.stringify(["Deposit rate cut 25 bps to 2.5%"]),
    bullets_zh: JSON.stringify(["存款利率下调 25 个基点至 2.5%"]),
    body_en: longBody,
    body_zh: longBody,
    cover_image: "https://ainewsradar.xyz/images/fin_ux_cover.jpg",
    inline_images: JSON.stringify(["https://ainewsradar.xyz/images/fin_ux_chart.jpg"]),
    video_url: "https://cdn.example.com/ecb-clip.mp4",
    inline_videos: JSON.stringify([
      { url: "https://cdn.example.com/ecb-clip.mp4", type: "mp4", provider: "direct" },
      { url: "https://www.youtube.com/watch?v=abc123XYZ00", type: "embed", provider: "youtube" },
    ]),
    published_at: nowIso,
  };
  const manyFin = Array.from({ length: 12 }, (_, idx) => ({
    ...finArt,
    id: idx === 0 ? "fn_ux_1" : `fn_ux_${idx + 1}`,
    source: ["Bloomberg", "Wall Street Journal", "Financial Times", "Reuters"][idx % 4],
    title_en: `Distinct Macro Report #${idx + 1} on Central Bank Policy & Yield Curve #${idx + 1}`,
    title_zh: `独立宏观经济报告第 ${idx + 1} 篇：央行利率与国债收益率深度追踪分析`,
  }));

  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    const method = String(url).split("/").pop();
    const body = init?.body ? JSON.parse(init.body) : {};
    tgCalls.push({ method, body });
    return { ok: true, json: async () => ({ ok: true, result: { message_id: 777 } }) };
  };

  let isFinVipFlag = true;
  const unlockedIds = new Set(["fn_ux_1"]);
  const mockEnv = {
    TG_BOT_TOKEN: "test-token",
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    DB: {
      prepare(sql) {
        const s = sql.toLowerCase();
        return {
          _binds: [],
          bind(...args) { this._binds = args; return this; },
          async first() {
            if (s.includes("from users")) {
              return {
                user_id: 9101,
                lang: "zh-hans",
                vip_until: null,
                fin_vip_until: isFinVipFlag ? new Date(Date.now() + 86400000).toISOString() : null,
              };
            }
            if (s.includes("from articles where id =")) return finArt;
            if (s.includes("from daily_checkins")) return { streak_days: 2 };
            return null;
          },
          async all() {
            if (s.includes("from daily_reads")) {
              return { results: [...unlockedIds].map((id) => ({ article_id: id, tier: "finance" })) };
            }
            if (s.includes("from articles") && s.includes("category = 'finance'")) {
              return { results: manyFin };
            }
            return { results: [] };
          },
          async run() { return { success: true }; },
        };
      },
    },
  };

  try {
    // 1. Finance DM card fits <= 1024 visible chars for sendPhoto, zero hardcoded English VIP header, and shows ⭐93
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9101, type: "private" }, from: { id: 9101, language_code: "zh-hans" }, text: "/finance" },
    });
    const photoCall = tgCalls.find((c) => c.method === "sendPhoto");
    assert.ok(photoCall, "Finance DM briefing must render as crisp photo card");
    assert.ok(!photoCall.body.caption.includes("FINANCE VIP FEED"), "Must not leak hardcoded English header in Chinese UI");
    assert.ok(photoCall.body.caption.includes("⭐93"), "Finance DM briefing must display quality score pill");
    assert.ok(getVisibleHtmlLength(photoCall.body.caption) <= 1024, "DM photo caption must stay within Telegram 1024-char limit");

    // 2. Single-chime reading UX: photo chimes once, body/video/media-group are silent; caption includes ⭐93 & reading time
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9101, type: "private" }, from: { id: 9101, language_code: "zh-hans" }, text: "/start finvip_fn_ux_1" },
    });
    const artPhoto = tgCalls.find((c) => c.method === "sendPhoto");
    const artBody = tgCalls.find((c) => c.method === "sendMessage");
    const artVid = tgCalls.find((c) => c.method === "sendVideo");
    const artAlbum = tgCalls.find((c) => c.method === "sendMediaGroup");
    assert.ok(artPhoto.body.caption.includes("⭐93") && artPhoto.body.caption.includes("分钟"), "Article header must show quality score & reading time");
    assert.equal(artBody.body.disable_notification, true, "Body continuation must be silent");
    assert.equal(artVid.body.disable_notification, true, "Video attachment must be silent");
    assert.equal(artAlbum.body.disable_notification, true, "Image gallery attachment must be silent");

    // 3. Flipping to Page 2 via artpage: must preserve playable YouTube video button!
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: {
        id: "cb_p2",
        from: { id: 9101, language_code: "zh-hans" },
        data: "artpage:fn_ux_1:2",
        message: { chat: { id: 9101 }, message_id: 777 },
      },
    });
    const editCall = tgCalls.find((c) => c.method === "editMessageText");
    assert.ok(
      JSON.stringify(editCall.body.reply_markup).includes("youtube.com/watch?v=abc123XYZ00"),
      "Pagination edit must preserve playable video link button"
    );

    // 4. Non-VIP free user re-opening an already-unlocked article via library `finvip_` link succeeds without VIP lockout!
    isFinVipFlag = false;
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9101, type: "private" }, from: { id: 9101, language_code: "zh-hans" }, text: "/start finvip_fn_ux_1" },
    });
    assert.ok(
      tgCalls.some((c) => c.method === "sendPhoto" && c.body.caption.includes("欧洲央行降息")),
      "Already-unlocked credit article must re-open cleanly from library finvip_ link"
    );
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("unified credits unlock ALL News & Finance pushes/archives visibly while Tweets & Tools allow only 1 free sample + strict paid VIP", async () => {
  const nowIso = new Date().toISOString();
  const articles = [
    ...[1, 2, 3, 4, 5, 6].map((i) => ({
      id: `ai_${i}`,
      category: "news",
      source: i % 2 ? "Bloomberg" : "Financial Times",
      is_premium: 1,
      pushed_public: i <= 4 ? 1 : 0,
      quality_score: 96 - i,
      published_at: nowIso,
      title_en: `Headline ${i}`,
      title_zh: `重磅AI资讯标题${i}`,
      summary_en: `Summary ${i}`,
      summary_zh: `摘要${i}`,
      body_en: `Body ${i}`,
      body_zh: `完整正文内容第${i}篇`,
    })),
    {
      id: "fn_rt_1",
      category: "finance",
      source: "Wall Street Journal",
      is_premium: 1,
      pushed_public: 1,
      quality_score: 95,
      published_at: nowIso,
      title_en: "Finance Flash 1",
      title_zh: "频道定时财经快报：美债波动",
      summary_en: "Fin summary",
      summary_zh: "财经摘要",
      body_en: "FINANCE_BODY_1",
      body_zh: "财经完整详文第一篇",
    },
    {
      id: "celeb_1",
      category: "celebrity",
      source: "X · @karpathy",
      author: JSON.stringify({ name: "Andrej Karpathy", handle: "@karpathy" }),
      published_at: nowIso,
      title_en: "Karpathy post 1",
      title_zh: "卡帕西观点1",
      body_zh: "推特自由样板第一条",
    },
    {
      id: "celeb_2",
      category: "celebrity",
      source: "X · @sama",
      author: JSON.stringify({ name: "Sam Altman", handle: "@sama" }),
      published_at: "2026-12-16T01:00:00Z",
      title_en: "Altman post 2",
      title_zh: "奥特曼推文2",
      body_zh: "CELEB_2_SECRET_VIP_ONLY",
    },
    {
      id: "tool_1",
      category: "tools",
      source: "24h Surging · GitHub",
      author: JSON.stringify({ rank: 1, total: 10, sector_en: "Agent", sector_zh: "智能体" }),
      published_at: nowIso,
      title_en: "Top1 Tool",
      title_zh: "第1名收费VIP工具",
      body_zh: "TOOL_1_SECRET_VIP_ONLY",
    },
    {
      id: "tool_10",
      category: "tools",
      source: "24h Surging · GitHub",
      author: JSON.stringify({ rank: 10, total: 10, sector_en: "Agent", sector_zh: "智能体" }),
      published_at: "2026-12-16T00:00:00Z",
      title_en: "Top10 Free Sample Tool",
      title_zh: "第10名唯一免费样板工具",
      body_zh: "TOOL_10_FREE_SAMPLE_BODY",
    },
  ];

  const users = new Map([
    [9501, { user_id: 9501, lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null, pending_article_id: "__search_ai__" }],
    [9503, { user_id: 9503, lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null, pending_article_id: null }],
  ]);
  const checkedInUsers = new Set([9501]);
  const dailyReads = [];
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
    DAILY_CHECKIN_POINTS: "10",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            const s = sql.toLowerCase();
            if (s.includes("from users where user_id")) return users.get(this._args[0]) || null;
            if (s.includes("from articles where id")) return articles.find((a) => a.id === this._args[0]) || null;
            if (s.includes("from daily_checkins")) {
              return checkedInUsers.has(this._args[0]) ? { streak_days: 1 } : null;
            }
            if (s.includes("from system_state")) return { value: "0" };
            return null;
          },
          async all() {
            const s = sql.toLowerCase();
            if (s.includes("from daily_reads")) {
              const uid = this._args[0];
              return { results: dailyReads.filter((r) => r.user_id === uid) };
            }
            if (s.includes("from articles where category = 'celebrity'")) {
              return { results: articles.filter((a) => a.category === "celebrity") };
            }
            if (s.includes("from articles where category = 'tools'")) {
              return { results: articles.filter((a) => a.category === "tools") };
            }
            if (s.includes("category = 'news'") && s.includes("is_premium = 1")) {
              return { results: articles.filter((a) => a.category === "news" && a.is_premium === 1) };
            }
            if (s.includes("category = 'finance'")) {
              return { results: articles.filter((a) => a.category === "finance") };
            }
            return { results: [] };
          },
          async run() {
            const s = sql.toLowerCase();
            if (s.includes("insert or ignore into daily_checkins")) {
              checkedInUsers.add(this._args[0]);
            }
            if (s.includes("insert or ignore into daily_reads")) {
              const [user_id, read_date, article_id, tier] = this._args;
              if (!dailyReads.some((r) => r.user_id === user_id && r.read_date === read_date && r.article_id === article_id)) {
                dailyReads.push({ user_id, read_date, article_id, tier });
              }
            }
            if (s.includes("update users set pending_article_id")) {
              const [pid, , uid] = this._args;
              const u = users.get(uid);
              if (u) u.pending_article_id = pid;
            }
            if (s.includes("update users set lang = ?")) {
              const [nl, , uid] = this._args;
              const u = users.get(uid);
              if (u) u.lang = nl;
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Un-checked-in user tapping channel /start rt_ai_1 -> prompts check-in, then auto-opens Confirm Card upon check-in!
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9503, type: "private" }, from: { id: 9503, language_code: "zh-hans" }, text: "/start rt_ai_1" },
    });
    assert.equal(users.get(9503).pending_article_id, "ai_1");
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("<b>2 积分</b>")));

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_chk_9503", from: { id: 9503, language_code: "zh-hans" }, data: "checkin:ai" },
    });
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("确认消耗积分解锁") && JSON.stringify(c.body?.reply_markup || {}).includes("unlock:ai_1")));

    // 2. Double-clicking unlock:ai_1 deducts ONCE (2 pts), delivers receipt & full body, and re-opening costs 0
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_u1", from: { id: 9503, language_code: "zh-hans" }, data: "unlock:ai_1", message: { chat: { id: 9503 }, message_id: 21 } },
    });
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_u1_dup", from: { id: 9503, language_code: "zh-hans" }, data: "unlock:ai_1", message: { chat: { id: 9503 }, message_id: 21 } },
    });
    assert.equal(dailyReads.filter((r) => r.user_id === 9503).length, 1);
    assert.ok(tgCalls.some((c) => c.method === "editMessageText" && c.body.text.includes("已扣除 -2 积分") && c.body.text.includes("8/10")));
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("完整正文内容第 1 篇") && (c.body?.text || "").includes("本次消耗 2 积分")));

    // Re-opening via /start rt_ai_1 later that day opens directly with 0 credit deduction notice
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9503, type: "private" }, from: { id: 9503, language_code: "zh-hans" }, text: "/start rt_ai_1" },
    });
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("完整正文内容第 1 篇") && (c.body?.text || "").includes("免扣分")));

    // 3. Checked-in user can spend ALL 10 credits flexibly across channel AI & Finance pushes, then blocks at 0/10
    for (const id of ["ai_2", "ai_3", "ai_4", "fn_rt_1"]) {
      await handleTelegramUpdate(mockEnv, {
        callback_query: { id: `cb_${id}`, from: { id: 9501, language_code: "zh-hans" }, data: `unlock:${id}`, message: { chat: { id: 9501 }, message_id: 30 } },
      });
    }
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_5th", from: { id: 9501, language_code: "zh-hans" }, data: "unlock:ai_5", message: { chat: { id: 9501 }, message_id: 31 } },
    });
    assert.equal(dailyReads.filter((r) => r.user_id === 9501).length, 5, "User with 10 credits should unlock full 5 x 2-pt articles");

    // 6th article -> insufficient credits!
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9501, type: "private" }, from: { id: 9501, language_code: "zh-hans" }, text: "/start rt_ai_6" },
    });
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("当前积分不足") && (c.body?.text || "").includes("0/10")));

    // 4. Un-unlocked article pagination (artpage:) must NOT leak body before credit unlock
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_page_lock", from: { id: 9503, language_code: "zh-hans" }, data: "artpage:fn_rt_1:1", message: { chat: { id: 9503 }, message_id: 40 } },
    });
    assert.ok(!tgCalls.some((c) => (c.body?.text || "").includes("财经完整详文第一篇")));
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("确认消耗积分解锁")));

    // 5. Tweets (celebrity #2+ / vip_) & Tools (TOP 1-9 / vip_tool) NEVER allow credit unlock even with 8/10 credits, and omit check-in button!
    for (const payload of ["/start art_celeb_2", "/start vip_celeb_1", "/start art_tool_1", "/start vip_tool_10"]) {
      tgCalls.length = 0;
      await handleTelegramUpdate(mockEnv, {
        message: { chat: { id: 9503, type: "private" }, from: { id: 9503, language_code: "zh-hans" }, text: payload },
      });
      const outJson = JSON.stringify(tgCalls);
      assert.ok(outJson.includes("无法消耗积分解锁"), `Tweets/Tools (${payload}) must strictly require Paid VIP with no credit unlock`);
      assert.ok(!outJson.includes("TOOL_1_SECRET_VIP_ONLY") && !outJson.includes("CELEB_2_SECRET_VIP_ONLY"));
      assert.ok(!outJson.includes('"callback_data":"checkin"'), "VIP-only Tweet/Tool notice must NOT show check-in credit button");
    }

    // Only 1 free tool sample (tool_10 via art_tool_10) & 1 free tweet sample (xfeed:0) work for non-VIPs
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9503, type: "private" }, from: { id: 9503, language_code: "zh-hans" }, text: "/start art_tool_10" },
    });
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("TOOL_10_FREE_SAMPLE_BODY")));

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_xf0", from: { id: 9503, language_code: "zh-hans" }, data: "xfeed:0" },
    });
    assert.ok(tgCalls.some((c) => (c.body?.caption || c.body?.text || "").includes("推特自由样板第一条")));

    // 6. Pending __search_ai__ sentinel cleared silently when switching language
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_lang_search", from: { id: 9501, language_code: "zh-hans" }, data: "lang:en" },
    });
    assert.equal(users.get(9501).pending_article_id, null);
    assert.ok(!tgCalls.some((c) => (c.body?.text || "").includes("未找到该资讯")));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("finance scheduled digest caps ultra-long English titles to fit <= 995 visible chars so native sendPhoto banner always renders", async () => {
  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    TG_BOT_TOKEN: "test-token",
    DB: {
      prepare: () => ({
        bind: () => ({
          all: async () => ({
            results: [
              { source: "Bloomberg", cnt: 24 },
              { source: "Wall Street Journal", cnt: 12 },
              { source: "CNBC", cnt: 9 },
            ],
          }),
        }),
      }),
    },
  };

  const longFin = [1, 2, 3, 4, 5, 6, 7].map((i) => ({
    id: `fn_long_${i}`,
    category: "finance",
    source: ["Bloomberg", "Wall Street Journal", "Financial Times", "Reuters", "CNBC", "Bloomberg", "Fortune"][i - 1],
    is_premium: 1,
    quality_score: 95 - i,
    published_at: "2026-12-16T07:30:00Z",
    title_en: `Extremely Detailed Macroeconomic Market Dispatch Number ${i}: Global Bond Yields Surge Across Major G7 Desk Trading Sessions Amid Sticky Services Inflation`,
  }));

  const built = await buildFinanceScheduledMessage(mockEnv, longFin, {
    lang: "en",
    slotLabel: "London Open & Europe Macro · 欧盘速递 · 07:35 UTC",
  });
  const visLen = getVisibleHtmlLength(built.text);
  assert.ok(visLen <= 995, `Finance digest must fit <= 995 visible chars for sendPhoto (got ${visLen})`);
  assert.equal(built.photoUrl, "https://ainewsradar.xyz/images/tg-banner-finance-v4.jpg");

  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    const method = String(url).split("/").pop();
    tgCalls.push({ method, body: opts?.body ? JSON.parse(opts.body) : {} });
    return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length } }), { status: 200 });
  };
  try {
    const res = await sendRichPhotoOrMessage(mockEnv, "@AINewsRadarDaily", built.text, {
      photoUrl: built.photoUrl,
      reply_markup: built.replyMarkup,
    });
    assert.equal(res.ok, true);
    assert.equal(tgCalls[0]?.method, "sendPhoto", "Must deliver via native sendPhoto, NEVER fallback to text-only");
    assert.equal(tgCalls[0]?.body?.photo, "https://ainewsradar.xyz/images/tg-banner-finance-v4.jpg");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("finance breaking flash enforces Tier-1 wire, >=88 score, <=6h recency, 90m cooldown, and daily cap = 4", async () => {
  const now = new Date("2026-12-16T10:00:00Z");
  const recentIso = "2026-12-16T09:15:00Z";
  const staleIso = "2026-12-15T20:00:00Z";

  const candidateWave = [
    { id: "fb_low", category: "finance", source: "Bloomberg", is_premium: 1, quality_score: 82, published_at: recentIso, title_en: "Sub-threshold 82 score item", title_zh: "低于88分财经报道" },
    { id: "fb_nont1", category: "finance", source: "Semafor", is_premium: 1, quality_score: 94, published_at: recentIso, title_en: "Non-Tier1 94 score item", title_zh: "非一线电讯高分报道" },
    { id: "fb_stale", category: "finance", source: "Bloomberg", is_premium: 1, quality_score: 95, published_at: staleIso, title_en: "Backfilled 14h old Bloomberg report", title_zh: "回补陈旧历史报道" },
    { id: "fb_bbg", category: "finance", source: "Bloomberg", is_premium: 1, quality_score: 93, published_at: recentIso, title_en: "Fed Signals Emergency Swap Line Expansion Across G10", title_zh: "美联储宣布扩大 G10 紧急美元互换额度" },
    { id: "fb_wsj", category: "finance", source: "Wall Street Journal", is_premium: 1, quality_score: 90, published_at: "2026-12-16T09:05:00Z", title_en: "US Treasury Auctions 30Y Bonds at Record Tail Yield", title_zh: "美债 30 年期标售收益率创十年新高尾差" },
  ];

  const stateStore = new Map();
  const markedPushed = new Set();
  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    const method = String(url).split("/").pop();
    tgCalls.push({ method, body: opts?.body ? JSON.parse(opts.body) : {} });
    return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length } }), { status: 200 });
  };

  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    TG_BOT_TOKEN: "test-token",
    DEFAULT_LANG: "zh-hans",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            const s = sql.toLowerCase();
            if (s.includes("from system_state")) {
              const v = stateStore.get(this._args[0]);
              return v !== undefined ? { value: v } : null;
            }
            return null;
          },
          async all() {
            const s = sql.toLowerCase();
            if (s.includes("group by source")) return { results: [{ source: "Bloomberg", cnt: 5 }] };
            return { results: [] };
          },
          async run() {
            const s = sql.toLowerCase();
            if (s.includes("into system_state")) {
              stateStore.set(this._args[0], this._args[1]);
            }
            if (s.includes("update articles set pushed_public = 1")) {
              markedPushed.add(String(this._args[0]));
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Builder keeps ONLY fresh (<=6h), >=88, Tier-1 items via sendPhoto <=995
    const built = await buildFinanceBreakingFlashMessage(mockEnv, candidateWave, { lang: "zh-hans", now });
    assert.ok(built, "Qualifying 88+ Tier-1 breaking news must produce message");
    assert.deepEqual(built.pushedIds, ["fb_bbg", "fb_wsj"]);
    assert.ok(!built.text.includes("低于88分") && !built.text.includes("非一线电讯") && !built.text.includes("回补陈旧"));
    assert.ok(getVisibleHtmlLength(built.text) <= 995, "Breaking finance flash must fit <= 995 visible chars");

    // 2. First breaking push succeeds with sendPhoto and sets cooldown + daily count=1
    const push1 = await pushFinanceBreakingFlash(mockEnv, candidateWave, { now });
    assert.equal(push1.ok, true);
    assert.equal(push1.pushedCount, 2);
    assert.equal(push1.dailyCount, 1);
    assert.equal(tgCalls[0]?.method, "sendPhoto");
    assert.ok(markedPushed.has("fb_bbg") && markedPushed.has("fb_wsj"));

    // 3. Another 95-pt Bloomberg headline 30 mins later is blocked by 90-min cooldown!
    const extraHot = [
      { id: "fb_hot3", category: "finance", source: "Reuters", is_premium: 1, quality_score: 96, published_at: "2026-12-16T10:25:00Z", title_en: "ECB Calls Extraordinary Governing Council Session", title_zh: "欧洲央行紧急召开特别管委会会议" },
    ];
    const blockedCooldown = await pushFinanceBreakingFlash(mockEnv, extraHot, { now: new Date("2026-12-16T10:30:00Z") });
    assert.equal(blockedCooldown.ok, false);
    assert.ok(blockedCooldown.skipped.includes("Cooldown"));

    // 4. After cooldown (95 mins later), flash #2 succeeds; reaching daily cap = 4 blocks #5!
    const push2 = await pushFinanceBreakingFlash(mockEnv, extraHot, { now: new Date("2026-12-16T11:35:00Z") });
    assert.equal(push2.ok, true);
    assert.equal(push2.dailyCount, 2);

    stateStore.set("finance_breaking_daily_count", "2026-12-16:4");
    const blockedCap = await pushFinanceBreakingFlash(mockEnv, [
      { id: "fb_hot4", category: "finance", source: "Financial Times", is_premium: 1, quality_score: 97, published_at: "2026-12-16T14:55:00Z", title_en: "BOJ Intervenes in Yen Spot Market", title_zh: "日本央行入场干预日元汇率" },
    ], { now: new Date("2026-12-16T15:00:00Z") });
    assert.equal(blockedCap.ok, false);
    assert.ok(blockedCap.skipped.includes("Daily cap"));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("sendPhoto automatically falls back to multipart/form-data binary upload when Telegram rejects external image URL", async () => {
  const calls = [];
  const origFetch = globalThis.fetch;
  const fakeJpeg = new Uint8Array(2048);
  fakeJpeg[0] = 0xff;
  fakeJpeg[1] = 0xd8;

  globalThis.fetch = async (url, opts = {}) => {
    const u = String(url);
    if (u.includes("ainewsradar.xyz/images/tg-banner-finance-v4.jpg")) {
      calls.push({ kind: "imgFetch", url: u });
      return new Response(fakeJpeg, { status: 200, headers: { "Content-Type": "image/jpeg" } });
    }
    if (u.includes("/sendPhoto")) {
      const isMultipart = opts.body instanceof FormData;
      calls.push({ kind: isMultipart ? "tgMultipart" : "tgJson", isMultipart });
      if (!isMultipart) {
        return new Response(JSON.stringify({ ok: false, description: "Bad Request: failed to get HTTP URL content" }), { status: 400 });
      }
      return new Response(JSON.stringify({ ok: true, result: { message_id: 888 } }), { status: 200 });
    }
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  };

  try {
    const res = await sendPhoto(
      { TG_BOT_TOKEN: "test-token" },
      "@TestChan",
      "https://ainewsradar.xyz/images/tg-banner-finance-v4.jpg",
      "📈 <b>Finance Banner Test</b>"
    );
    assert.equal(res.ok, true);
    assert.equal(res.result.message_id, 888);
    assert.deepEqual(
      calls.map((c) => c.kind),
      ["tgJson", "imgFetch", "tgMultipart"],
      "Must retry failed URL sendPhoto via direct multipart FormData upload"
    );

    // Verify 403 on primary domain transparently falls back to jsDelivr mirror AND trims token newlines
    calls.length = 0;
    const mirrorJpg = new Uint8Array(2048);
    globalThis.fetch = async (url, opts = {}) => {
      const u = String(url);
      if (u.startsWith("https://api.telegram.org/")) {
        assert.ok(!u.includes("%0A") && !u.includes("\n") && !u.includes("\r"), "Bot token must be trimmed cleanly");
      }
      if (u.includes("ainewsradar.xyz/images/")) {
        return new Response("Forbidden", { status: 403 });
      }
      if (u.includes("cdn.jsdelivr.net/gh/AInextday-ctrl/ai-news-radar@main/public/images/")) {
        return new Response(mirrorJpg, { status: 200, headers: { "Content-Type": "image/jpeg" } });
      }
      if (u.includes("/sendPhoto")) {
        return opts.body instanceof FormData
          ? new Response(JSON.stringify({ ok: true, result: { message_id: 999 } }), { status: 200 })
          : new Response(JSON.stringify({ ok: false, description: "URL blocked" }), { status: 400 });
      }
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    };
    const resMirror = await sendPhoto(
      { TG_BOT_TOKEN: "test-token\r\n" },
      "@TestChan",
      "https://ainewsradar.xyz/images/tg-banner-finance-v4.jpg",
      "📈 <b>Mirror Fallback Test</b>"
    );
    assert.equal(resMirror.ok, true);
    assert.equal(resMirror.result.message_id, 999);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("VIP private realtime & morning catch-up isolate AI vs Finance tracks and deliver Finance cards to fin_vip_until", async () => {
  // Choose 2026-12-16T23:05:00Z -> UTC+8 local hour is 07:05 (morning catchup due, outside 23:00-07:00 DND)
  const now = new Date("2026-12-16T23:05:00Z");
  const nowIso = now.toISOString();
  const articles = [
    { id: "ai_v1", category: "news", source: "Bloomberg", is_premium: 1, quality_score: 90, synced_at: nowIso, published_at: nowIso, title_en: "AI Chip Boom", title_zh: "AI 芯片爆发" },
    { id: "fn_v1", category: "finance", source: "Wall Street Journal", is_premium: 1, quality_score: 92, synced_at: nowIso, published_at: nowIso, title_en: "Fed Liquidity Shift", title_zh: "美联储流动性转向" },
    { id: "fn_low", category: "finance", source: "Nikkei Asia", is_premium: 1, quality_score: 20, synced_at: nowIso, published_at: nowIso, title_en: "Minor regional note", title_zh: "低分财经简讯" },
  ];

  const users = [
    { user_id: 8101, lang: "zh-hans", vip_until: "2028-01-01T00:00:00Z", fin_vip_until: null, realtime_enabled: 1, dnd_enabled: 1, dnd_start_hour: 23, dnd_end_hour: 7, tz_offset: 8, last_morning_digest_date: null },
    { user_id: 8102, lang: "zh-hans", vip_until: null, fin_vip_until: "2028-01-01T00:00:00Z", realtime_enabled: 1, dnd_enabled: 1, dnd_start_hour: 23, dnd_end_hour: 7, tz_offset: 8, last_morning_digest_date: null },
    { user_id: 8103, lang: "zh-hans", vip_until: "2028-01-01T00:00:00Z", fin_vip_until: "2028-01-01T00:00:00Z", realtime_enabled: 1, dnd_enabled: 1, dnd_start_hour: 23, dnd_end_hour: 7, tz_offset: 8, last_morning_digest_date: null },
  ];

  const stateStore = new Map();
  const markedVip = new Set();
  const morningUpdated = new Set();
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
    SITE_BASE_URL: "https://ainewsradar.xyz",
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
            const s = sql.toLowerCase();
            if (s.includes("from system_state")) {
              const v = stateStore.get(this._args[0]);
              return v !== undefined ? { value: v } : null;
            }
            return null;
          },
          async all() {
            const s = sql.toLowerCase();
            if (s.includes("from users") && s.includes("last_morning_digest_date")) {
              return { results: users };
            }
            if (s.includes("from users") && s.includes("fin_vip_until is not null")) {
              return { results: users.filter((u) => Boolean(u.fin_vip_until)) };
            }
            if (s.includes("from users") && s.includes("vip_until is not null")) {
              return { results: users.filter((u) => Boolean(u.vip_until)) };
            }
            if (s.includes("from articles")) {
              return { results: articles };
            }
            return { results: [] };
          },
          async run() {
            const s = sql.toLowerCase();
            if (s.includes("into system_state")) stateStore.set(this._args[0], this._args[1]);
            if (s.includes("update articles set pushed_vip = 1")) markedVip.add(String(this._args[0]));
            if (s.includes("update users set last_morning_digest_date")) morningUpdated.add(this._args[1]);
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Real-time Finance VIP push delivers ONLY to Finance VIP (8102) and Bundle VIP (8103), NEVER AI-only (8101) or low-score fn_low!
    const finAlert = await pushFinanceVipAlerts(mockEnv, articles, { now });
    assert.equal(finAlert.sentVipDms, 2);
    assert.ok(!tgCalls.some((c) => c.body.chat_id === 8101), "AI-only VIP must NOT receive Finance VIP alerts");
    const dm8102 = tgCalls.find((c) => c.body.chat_id === 8102);
    assert.equal(dm8102.method, "sendPhoto");
    assert.equal(dm8102.body.photo, "https://ainewsradar.xyz/images/tg-banner-finance-v4.jpg");
    assert.ok(dm8102.body.caption.includes("美联储流动性转向") && dm8102.body.caption.includes("finvip_fn_v1"));
    assert.ok(!dm8102.body.caption.includes("低分财经简讯"), "Below-68 finance report must be withheld for Library search");
    assert.ok(markedVip.has("fn_v1") && markedVip.has("fn_low"));

    // 2. Morning catch-up delivers track-matched cards (8101=AI only, 8102=Finance only, 8103=Both AI + Finance)
    tgCalls.length = 0;
    const morn = await pushVipMorningCatchup(mockEnv, now);
    assert.equal(morn.sent, 3);
    const sent8101 = tgCalls.filter((c) => c.body.chat_id === 8101);
    const sent8102 = tgCalls.filter((c) => c.body.chat_id === 8102);
    const sent8103 = tgCalls.filter((c) => c.body.chat_id === 8103);
    assert.equal(sent8101.length, 1);
    assert.ok(sent8101[0].body.caption.includes("AI 芯片爆发"));
    assert.equal(sent8102.length, 1);
    assert.ok(sent8102[0].body.caption.includes("美联储流动性转向"));
    assert.equal(sent8103.length, 2, "Dual-bundle VIP must receive both AI and Finance morning catch-up cards");
    assert.ok(morningUpdated.has(8101) && morningUpdated.has(8102) && morningUpdated.has(8103));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("channel wave snapshots translate the exact pushed channel post even after articles are marked pushed_public = 1", async () => {
  const nowIso = new Date().toISOString();
  const articles = [
    {
      id: "fn_wave_1",
      category: "finance",
      source: "Bloomberg",
      is_premium: 1,
      quality_score: 92,
      pushed_public: 0,
      published_at: nowIso,
      title_en: "Fed Signals Patient Rate Cut Path Into Q3",
      title_zh: "美联储释放三季度稳健降息信号",
    },
    {
      id: "fn_wave_2",
      category: "finance",
      source: "Financial Times",
      is_premium: 1,
      quality_score: 88,
      pushed_public: 0,
      published_at: nowIso,
      title_en: "Eurozone Bond Yields Dip After Inflation Miss",
      title_zh: "通胀低于预期后欧元区国债收益率回落",
    },
    {
      id: "ai_flash_lead",
      category: "news",
      source: "Reuters",
      is_premium: 1,
      quality_score: 90,
      pushed_public: 0,
      published_at: nowIso,
      title_en: "DeepSeek Unveils Next-Gen Inference Kernel",
      title_zh: "DeepSeek 发布新一代推理内核",
    },
    {
      id: "ai_celeb_pick",
      category: "celebrity",
      source: "X (@ylecun)",
      author: JSON.stringify({ handle: "@ylecun" }),
      is_premium: 0,
      quality_score: 82,
      pushed_public: 0,
      published_at: nowIso,
      title_en: "World models need structured energy minimization",
      title_zh: "世界模型需要结构化能量最小化",
    },
    {
      id: "ai_tool_pick",
      category: "tools",
      source: "GitHub",
      is_premium: 0,
      quality_score: 85,
      pushed_public: 0,
      published_at: nowIso,
      title_en: "OpenRouter Local Proxy v2 for Edge GPUs",
      title_zh: "面向边缘 GPU 的 OpenRouter 本地代理 v2",
    },
    {
      id: "ai_backlog_other",
      category: "news",
      source: "TechCrunch",
      is_premium: 0,
      quality_score: 75,
      pushed_public: 0,
      published_at: new Date(Date.now() - 10 * 60 * 1000).toISOString(),
      title_en: "Unpushed Older AI Backlog Story",
      title_zh: "未被本条快报推送的积压旧闻",
    },
  ];

  const users = new Map([
    [9101, { user_id: 9101, username: "u_zh", first_name: "Z", lang: "zh-hans", lang_manual: 1, pending_article_id: null }],
    [9102, { user_id: 9102, username: "u_en", first_name: "E", lang: "en", lang_manual: 1, pending_article_id: null }],
  ]);
  const stateStore = new Map();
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
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_BOT_TOKEN: "test-token",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    DEFAULT_LANG: "en",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            const s = sql.toLowerCase();
            if (s.includes("from users where user_id")) return users.get(this._args[0]) || null;
            if (s.includes("from article_translations")) return null;
            if (s.includes("from daily_checkins")) return { streak_days: 1 };
            if (s.includes("from system_state")) {
              const v = stateStore.get(this._args[0]);
              return v !== undefined ? { value: v } : null;
            }
            return null;
          },
          async all() {
            const s = sql.toLowerCase();
            if (s.includes("from article_translations")) return { results: [] };
            if (s.includes("from daily_reads")) return { results: [] };
            if (s.includes("where id in")) {
              const idSet = new Set(this._args.map(String));
              return { results: articles.filter((a) => idSet.has(String(a.id))) };
            }
            if (s.includes("category = 'finance'")) {
              return { results: articles.filter((a) => a.category === "finance" && Number(a.pushed_public || 0) === 0) };
            }
            if (s.includes("category = 'news'")) {
              return { results: articles.filter((a) => a.category === "news" && Number(a.pushed_public || 0) === 0) };
            }
            if (s.includes("category = 'celebrity'")) {
              return { results: articles.filter((a) => a.category === "celebrity" && Number(a.pushed_public || 0) === 0) };
            }
            if (s.includes("category in ('tools'")) {
              return { results: articles.filter((a) => a.category === "tools" && Number(a.pushed_public || 0) === 0) };
            }
            return { results: [] };
          },
          async run() {
            const s = sql.toLowerCase();
            if (s.includes("into system_state")) stateStore.set(this._args[0], this._args[1]);
            if (s.includes("update articles set pushed_public = 1")) {
              const target = articles.find((a) => a.id === this._args[0]);
              if (target) target.pushed_public = 1;
            }
            if (s.includes("update users set pending_article_id = ?")) {
              const [pid, , uid] = this._args;
              const u = users.get(uid);
              if (u) u.pending_article_id = pid;
            }
            if (s.includes("update users set lang = ?, lang_manual = 1")) {
              const [newLang, , uid] = this._args;
              const u = users.get(uid);
              if (u) {
                u.lang = newLang;
                u.lang_manual = 1;
              }
            }
            return { success: true };
          },
        };
      },
    },
  };

  try {
    // 1. Scheduled Finance channel push marks articles pushed_public = 1 and embeds tr_fin_en_<waveId>
    const finPush = await pushFinanceScheduledDigest(mockEnv, "London Open · 欧盘速递", "en");
    assert.equal(finPush.ok, true);
    const finChanMsg = tgCalls[0];
    assert.equal(finChanMsg.body.reply_markup.inline_keyboard[0].length, 1, "Translate button must occupy full-width Row 1");
    assert.ok(finChanMsg.body.reply_markup.inline_keyboard[0][0].text.includes("EN ➔ 🤖"));
    assert.equal(finChanMsg.body.reply_markup.inline_keyboard.length, 3, "Finance channel card must match AI channel 3-row layout");
    assert.ok(!JSON.stringify(finChanMsg.body.reply_markup).includes("vip_bundle"), "Finance channel outer card must NOT clutter with Dual Bundle button");
    const finTrBtnUrl = JSON.stringify(finChanMsg.body.reply_markup).match(/\?start=(tr_fin_en_[A-Za-z0-9]+)/)?.[1];
    assert.ok(finTrBtnUrl, "Finance channel post translate link must include waveId");
    assert.equal(articles[0].pushed_public, 1);
    assert.equal(articles[1].pushed_public, 1);

    // Add a later unpushed finance article that would hijack a non-wave briefing query
    articles.push({
      id: "fn_unpushed_other",
      category: "finance",
      source: "Reuters",
      is_premium: 1,
      quality_score: 79,
      pushed_public: 0,
      published_at: nowIso,
      title_en: "Different Unpushed Finance Story",
      title_zh: "另一条未被推送的财经报道",
    });

    // User 9101 (zh-hans) taps channel translate link -> receives exact channel post in Chinese (NOT fn_unpushed_other!)
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9101, type: "private" }, from: { id: 9101, language_code: "zh-hans" }, text: `/start ${finTrBtnUrl}` },
    });
    const finDm = tgCalls.find((c) => c.method === "sendPhoto" || c.method === "sendMessage");
    const finCaption = finDm?.body?.caption || finDm?.body?.text || "";
    assert.ok(finCaption.includes("美联储释放三季度稳健降息信号") && finCaption.includes("finrt_fn_wave_1"));
    assert.ok(finCaption.includes("通胀低于预期后欧元区国债收益率回落") && finCaption.includes("finrt_fn_wave_2"));
    assert.ok(!finCaption.includes("另一条未被推送的财经报道"), "Wave translation must render exact pushed post, not other unpushed rows");

    // 2. AI Realtime Flash push marks lead news, X celeb, and tool as pushed_public = 1 & embeds tr_flash_en_<waveId>
    tgCalls.length = 0;
    const aiPush = await pushPublicRealtimeFlash(mockEnv, [articles[2], articles[3], articles[4]]);
    assert.equal(aiPush.ok, true);
    const flashChanMsg = tgCalls[0];
    const flashTrBtnUrl = JSON.stringify(flashChanMsg.body.reply_markup).match(/\?start=(tr_flash_en_[A-Za-z0-9]+)/)?.[1];
    assert.ok(flashTrBtnUrl, "AI flash channel post translate link must include waveId");
    const flashWaveId = flashTrBtnUrl.split("_")[3];
    assert.equal(articles[2].pushed_public, 1);
    assert.equal(articles[3].pushed_public, 1);
    assert.equal(articles[4].pushed_public, 1);

    // Same-language user 9102 taps tr_flash_en_<waveId> -> picks zh-hans -> receives exact AI Flash (lead + celeb + tool), NOT ai_backlog_other
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9102, type: "private" }, from: { id: 9102, language_code: "en" }, text: `/start ${flashTrBtnUrl}` },
    });
    assert.equal(users.get(9102).pending_article_id, `__tr_flash_${flashWaveId}__`);

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_wave_zh", from: { id: 9102, language_code: "en" }, data: "lang:zh-hans" },
    });
    const flashDm = tgCalls.find((c) => c.method === "sendPhoto");
    const flashCaption = flashDm?.body?.caption || "";
    assert.ok(flashCaption.includes("DeepSeek 发布新一代推理内核") && flashCaption.includes("rt_ai_flash_lead"));
    assert.ok(flashCaption.includes("世界模型需要结构化能量最小化") && flashCaption.includes("vip_ai_celeb_pick"));
    assert.ok(flashCaption.includes("OpenRouter 本地代理 v2") && flashCaption.includes("vip_ai_tool_pick"));
    assert.ok(!flashCaption.includes("未被本条快报推送的积压旧闻"));
    assert.ok(JSON.stringify(flashDm?.body?.reply_markup || {}).includes(`menu:langw:${flashWaveId}`));

    // Tapping Switch Language on the wave DM re-arms __tr_flash_<waveId>__ cleanly
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_relang_wave", from: { id: 9102, language_code: "zh-hans" }, data: `menu:langw:${flashWaveId}` },
    });
    assert.equal(users.get(9102).pending_article_id, `__tr_flash_${flashWaveId}__`);

    // Un-checked-in user 9103 tapping translate gets translated wave + checkinw:<waveId> button keeping exact wave on check-in
    users.set(9103, { user_id: 9103, username: "u_new", first_name: "N", lang: "es", lang_manual: 1, pending_article_id: null });
    let u9103Checked = false;
    mockEnv.DB = (() => {
      const baseDb = mockEnv.DB;
      return {
        prepare(sql) {
          const st = baseDb.prepare(sql);
          const origFirst = st.first.bind(st);
          const origRun = st.run.bind(st);
          return {
            bind(...args) {
              st.bind(...args);
              return this;
            },
            async first() {
              if (sql.toLowerCase().includes("from daily_checkins")) {
                return u9103Checked ? { streak_days: 1 } : null;
              }
              return origFirst();
            },
            all: () => st.all(),
            async run() {
              if (sql.toLowerCase().includes("into daily_checkins")) u9103Checked = true;
              return origRun();
            },
          };
        },
      };
    })();
    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      message: { chat: { id: 9103, type: "private" }, from: { id: 9103, language_code: "es" }, text: `/start ${flashTrBtnUrl}` },
    });
    const esPreview = tgCalls.find((c) => c.method === "sendPhoto");
    assert.ok(esPreview.body.caption.includes("Traducción 1:1 del canal"));
    assert.ok(JSON.stringify(esPreview.body.reply_markup).includes(`checkinw:${flashWaveId}`));

    tgCalls.length = 0;
    await handleTelegramUpdate(mockEnv, {
      callback_query: { id: "cb_checkin_w", from: { id: 9103, language_code: "es" }, data: `checkinw:${flashWaveId}` },
    });
    const esPostCheckin = tgCalls.find((c) => c.method === "sendPhoto");
    assert.ok(esPostCheckin.body.caption.includes("+10") && esPostCheckin.body.caption.includes("rt_ai_flash_lead"));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("dual-worker split isolates AI (@AINewsRadarDaily) vs Finance (@GlobalMacroRadar) channels, orders, cron, and DM defaults", async () => {
  assert.equal(getWorkerTrackMode({ TRACK_MODE: "ai" }), "ai");
  assert.equal(getWorkerTrackMode({ TRACK_MODE: "finance" }), "finance");
  const aiProf = getChannelProfile({ TRACK_MODE: "ai", SITE_BASE_URL: "https://ainewsradar.xyz" });
  const finProf = getChannelProfile({ TRACK_MODE: "finance", SITE_BASE_URL: "https://ainewsradar.xyz" });
  assert.ok(aiProf.title.includes("AI Tech Radar") && aiProf.avatarUrl.endsWith("/tg-avatar-ai.jpg"));
  assert.ok(finProf.title.includes("Macro & Finance Radar") && finProf.avatarUrl.endsWith("/tg-avatar-finance.jpg"));

  const nowIso = new Date().toISOString();
  const articles = [
    {
      id: "dual_ai_1",
      category: "news",
      source: "Bloomberg",
      is_premium: 1,
      quality_score: 90,
      pushed_public: 0,
      pushed_vip: 0,
      published_at: nowIso,
      synced_at: nowIso,
      title_en: "Anthropic Launches Next Compute Region",
      title_zh: "Anthropic 启用新算力集群",
    },
    {
      id: "dual_fin_1",
      category: "finance",
      source: "Wall Street Journal",
      is_premium: 1,
      quality_score: 93,
      pushed_public: 0,
      pushed_vip: 0,
      published_at: nowIso,
      synced_at: nowIso,
      title_en: "Fed Signals Patient Rate Cut Path Ahead of CPI",
      title_zh: "CPI 前夕美联储释放稳健降息信号",
    },
  ];
  const users = new Map([
    [9501, { user_id: 9501, username: "u9501", first_name: "F", lang: "zh-hans", lang_manual: 1, vip_until: null, fin_vip_until: null, pending_article_id: null }],
  ]);
  const insertedOrders = [];
  const stateStore = new Map();
  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    const method = String(url).split("/").pop();
    const body = opts?.body && typeof opts.body === "string" ? JSON.parse(opts.body) : {};
    tgCalls.push({ url: String(url), method, body });
    return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length } }), { status: 200 });
  };

  function makeDb() {
    return {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            const s = sql.toLowerCase();
            if (s.includes("from users where user_id")) return users.get(this._args[0]) || null;
            if (s.includes("from article_translations")) return null;
            if (s.includes("from daily_checkins")) return null;
            if (s.includes("from system_state")) {
              const v = stateStore.get(this._args[0]);
              return v !== undefined ? { value: v } : null;
            }
            if (s.includes("from articles where id = ?")) {
              return articles.find((a) => a.id === this._args[0]) || null;
            }
            return null;
          },
          async all() {
            const s = sql.toLowerCase();
            if (s.includes("from article_translations") || s.includes("from daily_reads") || s.includes("from orders")) {
              return { results: [] };
            }
            if (s.includes("pragma table_info")) return { results: [] };
            if (s.includes("category = 'finance'")) {
              return { results: articles.filter((a) => a.category === "finance") };
            }
            if (s.includes("category != 'finance'") || s.includes("category = 'news'")) {
              return { results: articles.filter((a) => a.category !== "finance") };
            }
            if (s.includes("from articles")) return { results: articles };
            return { results: [] };
          },
          async run() {
            const s = sql.toLowerCase();
            if (s.includes("insert into orders")) {
              insertedOrders.push({ sql, args: this._args });
            }
            if (s.includes("into system_state")) stateStore.set(this._args[0], this._args[1]);
            return { success: true, meta: { changes: 1 } };
          },
        };
      },
    };
  }

  const aiEnv = {
    TRACK_MODE: "ai",
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    SISTER_CHANNEL_URL: "https://t.me/GlobalMacroRadar",
    SYNC_SECRET: "sync-sec",
    TG_BOT_TOKEN: "ai-tok",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    WALLET_TRC20_ADDRESS: "TTestWallet123",
    DB: makeDb(),
  };
  const finEnv = {
    TRACK_MODE: "finance",
    BOT_USERNAME: "MacroFinanceRadarBot",
    TG_PUBLIC_CHAT_ID: "@GlobalMacroRadar",
    SISTER_CHANNEL_URL: "https://t.me/AINewsRadarDaily",
    SYNC_SECRET: "sync-sec",
    TG_BOT_TOKEN: "fin-tok",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    WALLET_TRC20_ADDRESS: "TTestWallet123",
    DB: makeDb(),
  };

  try {
    // 1. /internal/sync on AI Worker persists all items but NEVER pushes Finance to @AINewsRadarDaily
    tgCalls.length = 0;
    const syncRes = await worker.fetch(
      new Request("https://ai.example/internal/sync", {
        method: "POST",
        headers: { Authorization: "Bearer sync-sec", "Content-Type": "application/json" },
        body: JSON.stringify({ items: articles, flush_realtime_push: true }),
      }),
      aiEnv,
      { waitUntil() {} }
    );
    const syncJson = await syncRes.json();
    assert.equal(syncJson.trackMode, "ai");
    assert.equal(syncJson.financeBreaking, null);
    assert.equal(syncJson.financeHandoffQueued, true);
    assert.ok(stateStore.get("pending_finance_trigger"));
    assert.ok(tgCalls.some((c) => c.url.includes("/botai-tok/") && c.body.chat_id === "@AINewsRadarDaily"));
    assert.ok(!tgCalls.some((c) => c.body.chat_id === "@GlobalMacroRadar"));

    // 2. Finance Worker Cron autonomously consumes pending_finance_trigger via shared D1 (even with separate SYNC_SECRET!)
    tgCalls.length = 0;
    const finCronFromD1 = await runScheduledTasks(finEnv, new Date("2026-12-17T06:00:00Z"));
    assert.equal(finCronFromD1.digestStats?.skipped, true);
    assert.equal(finCronFromD1.financeHandoffStats?.financeBreaking?.ok, true);
    assert.equal(stateStore.get("pending_finance_trigger"), "");
    const finPost = tgCalls.find((c) => c.body.chat_id === "@GlobalMacroRadar");
    assert.ok(finPost && finPost.url.includes("/botfin-tok/"));
    assert.ok((finPost.body.caption || "").includes("https://t.me/MacroFinanceRadarBot?start=finrt_dual_fin_1"));

    // 2b. /internal/trigger-finance direct endpoint still honors Bearer SYNC_SECRET
    tgCalls.length = 0;
    const finTrigRes = await worker.fetch(
      new Request("https://fin.example/internal/trigger-finance", {
        method: "POST",
        headers: { Authorization: "Bearer sync-sec", "Content-Type": "application/json" },
        body: JSON.stringify({ skip_realtime_push: true }),
      }),
      finEnv,
      { waitUntil() {} }
    );
    const finTrigJson = await finTrigRes.json();
    assert.equal(finTrigJson.trackMode, "finance");

    // 3. Bare /start on Finance Bot shows Finance welcome + Finance check-in gate (`checkin:fin`), while tagging orders bot_track='finance'
    tgCalls.length = 0;
    await handleTelegramUpdate(finEnv, {
      message: { chat: { id: 9501, type: "private" }, from: { id: 9501, language_code: "zh-hans" }, text: "/start" },
    });
    assert.ok(tgCalls.some((c) => (c.body?.text || "").includes("全球财经雷达") && (c.body?.text || "").includes("@GlobalMacroRadar")));
    assert.ok(tgCalls.some((c) => JSON.stringify(c.body?.reply_markup || {}).includes("checkin:fin")));

    const ord = await createVipOrder(finEnv, 9501, "quarter", "trc20", "finance");
    assert.ok(ord.orderId);
    assert.equal(insertedOrders[0]?.args[4], "finance");

    // 4. Cron tracks strictly skip opposite channel digests & AUTO_BRANDING_TAG silently updates existing pinned panel once
    const aiCronAtFinSlot = await runScheduledTasks(aiEnv, new Date("2026-12-17T07:35:00Z"));
    assert.equal(aiCronAtFinSlot.financeDigestStats?.skipped, true);

    stateStore.set("pinned_panel_@AINewsRadarDaily", "2");
    tgCalls.length = 0;
    const brandCron = await runScheduledTasks({ ...aiEnv, AUTO_BRANDING_TAG: "v-split-test" }, new Date("2026-12-17T07:36:00Z"));
    assert.equal(brandCron.brandingStats?.ok, true);
    assert.equal(stateStore.get("branding_tag_ai"), "v-split-test");
    assert.ok(tgCalls.some((c) => c.method === "setChatTitle" && c.body.chat_id === "@AINewsRadarDaily"));
    assert.ok(tgCalls.some((c) => c.method === "editMessageText" && c.body.message_id === 2));

    // Re-running same tag is a 0-call no-op
    tgCalls.length = 0;
    const brandCronRepeat = await runScheduledTasks({ ...aiEnv, AUTO_BRANDING_TAG: "v-split-test" }, new Date("2026-12-17T07:37:00Z"));
    assert.equal(brandCronRepeat.brandingStats?.skipped, true);
    assert.equal(tgCalls.filter((c) => c.method === "setChatTitle").length, 0);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("first-tap channel translate enables auto-mirror DM subscription across future flashes & digests with 1-tap toggle", async () => {
  const origFetch = globalThis.fetch;
  const tgCalls = [];
  const stateStore = new Map();
  const articles = [
    {
      id: "fn_m1",
      category: "finance",
      source: "Wall Street Journal",
      title_en: "Fed Signals Patient Rate Path Amid Cooling Services Inflation",
      title_zh: "美联储在服务业通胀降温之际释放耐心降息信号",
      summary_en: "Policymakers noted calmer wage growth.",
      summary_zh: "决策者指出薪资增速趋缓。",
      url: "https://example.com/fn_m1",
      published_at: "2026-12-17T10:00:00Z",
      synced_at: "2026-12-17T10:01:00Z",
      quality_score: 94.2,
      is_premium: 1,
      pushed_public: 0,
      pushed_vip: 0,
    },
    {
      id: "fn_m2",
      category: "finance",
      source: "Bloomberg",
      title_en: "ECB Holds Deposit Rate Steady While Raising 2027 Growth Forecast",
      title_zh: "欧洲央行维持存款利率不变并上调2027年增长预期",
      summary_en: "Eurozone yields slipped after the press conference.",
      summary_zh: "新闻发布会后欧元区国债收益率小幅下行。",
      url: "https://example.com/fn_m2",
      published_at: "2026-12-17T13:00:00Z",
      synced_at: "2026-12-17T13:01:00Z",
      quality_score: 92.8,
      is_premium: 1,
      pushed_public: 0,
      pushed_vip: 0,
    },
    {
      id: "ai_m1",
      category: "news",
      source: "Bloomberg",
      title_en: "Anthropic Expands Enterprise Agent Guardrails With Real-Time Audit Logs",
      title_zh: "Anthropic 扩展企业级 Agent 护栏与实时审计日志",
      summary_en: "Large banks can trace autonomous tool invocations.",
      summary_zh: "大型银行可追踪自主工具调用轨迹。",
      url: "https://example.com/ai_m1",
      published_at: "2026-12-17T12:00:00Z",
      synced_at: "2026-12-17T12:01:00Z",
      quality_score: 93,
      is_premium: 1,
      pushed_public: 0,
      pushed_vip: 0,
    },
  ];
  const users = new Map([
    [
      "9001",
      {
        user_id: "9001",
        username: "reader_cn",
        first_name: "Ming",
        lang: "zh-hans",
        lang_manual: 1,
        vip_until: null,
        fin_vip_until: null,
        ai_mirror_enabled: 0,
        fin_mirror_enabled: 0,
        dnd_enabled: 1,
        dnd_start_hour: 23,
        dnd_end_hour: 7,
        tz_offset: 8,
        pending_article_id: null,
      },
    ],
    [
      "9002",
      {
        user_id: "9002",
        username: "vip_cn",
        first_name: "VIP",
        lang: "zh-hans",
        lang_manual: 1,
        vip_until: "2027-12-30T00:00:00Z",
        fin_vip_until: "2027-12-30T00:00:00Z",
        ai_mirror_enabled: 1,
        fin_mirror_enabled: 1,
        dnd_enabled: 1,
        dnd_start_hour: 23,
        dnd_end_hour: 7,
        tz_offset: 8,
        pending_article_id: null,
      },
    ],
    [
      "9003",
      {
        user_id: "9003",
        username: "reader_en",
        first_name: "Alex",
        lang: "en",
        lang_manual: 1,
        vip_until: null,
        fin_vip_until: null,
        ai_mirror_enabled: 0,
        fin_mirror_enabled: 0,
        dnd_enabled: 1,
        dnd_start_hour: 23,
        dnd_end_hour: 7,
        tz_offset: 0,
        pending_article_id: null,
      },
    ],
  ]);

  let simulatePreMigrationCols = false;
  let sawOneTimeMirrorBackfill = false;

  const mockDb = {
    prepare(sql) {
      let bound = [];
      const stmt = {
        bind(...args) {
          bound = args;
          return stmt;
        },
        async run() {
          const s = sql.toLowerCase();
          if (s.includes("alter table users add column ai_mirror_enabled")) {
            simulatePreMigrationCols = false;
            return { success: true };
          }
          if (s.includes("set ai_mirror_enabled = 1, fin_mirror_enabled = 1")) {
            sawOneTimeMirrorBackfill = true;
            for (const u of users.values()) {
              if (String(u.lang || "en").toLowerCase() !== "en") {
                u.ai_mirror_enabled = 1;
                u.fin_mirror_enabled = 1;
              }
            }
            return { success: true };
          }
          if (s.includes("into system_state") || s.includes("update system_state")) {
            stateStore.set(String(bound[0]), String(bound[1] ?? ""));
          } else if (s.includes("update articles set pushed_public = 1")) {
            const art = articles.find((a) => a.id === String(bound[0]));
            if (art) art.pushed_public = 1;
          } else if (s.includes("update users set fin_mirror_enabled =")) {
            const u = users.get(String(bound[2]));
            if (u) u.fin_mirror_enabled = Number(bound[0]);
          } else if (s.includes("update users set ai_mirror_enabled =")) {
            const u = users.get(String(bound[2]));
            if (u) u.ai_mirror_enabled = Number(bound[0]);
          } else if (s.includes("update users set pending_article_id")) {
            const u = users.get(String(bound[2]));
            if (u) u.pending_article_id = bound[0];
          }
          return { success: true };
        },
        async first() {
          const s = sql.toLowerCase();
          if (s.includes("from system_state")) {
            const k = String(bound[0]);
            return stateStore.has(k) ? { key: k, value: stateStore.get(k) } : null;
          }
          if (s.includes("from users where user_id")) {
            return users.get(String(bound[0])) || null;
          }
          if (s.includes("from daily_checkins")) {
            return null;
          }
          if (s.includes("count(*)") && s.includes("from articles")) {
            return { cnt: 0 };
          }
          return null;
        },
        async all() {
          const s = sql.toLowerCase();
          if (s.includes("pragma table_info(users)")) {
            const baseCols = [
              { name: "user_id" },
              { name: "fin_vip_until" },
              { name: "last_fin_morning_date" },
            ];
            if (!simulatePreMigrationCols) {
              baseCols.push({ name: "ai_mirror_enabled" }, { name: "fin_mirror_enabled" });
            }
            return { results: baseCols };
          }
          if (s.includes("pragma table_info(orders)")) {
            return { results: [{ name: "order_id" }, { name: "bot_track" }] };
          }
          if (s.includes("from articles") && s.includes("id in")) {
            const idSet = new Set(bound.map(String));
            return { results: articles.filter((a) => idSet.has(String(a.id))) };
          }
          if (s.includes("from articles")) {
            return { results: [...articles] };
          }
          if (s.includes("from users") && (s.includes("ai_mirror_enabled") || s.includes("fin_mirror_enabled"))) {
            return { results: [...users.values()] };
          }
          return { results: [] };
        },
      };
      return stmt;
    },
  };

  globalThis.fetch = async (url, init = {}) => {
    const u = String(url);
    if (u.startsWith("https://api.telegram.org/")) {
      const method = u.split("/").pop();
      let body = {};
      if (typeof init.body === "string") {
        body = JSON.parse(init.body);
      }
      tgCalls.push({ method, body });
      return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length + 100 } }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  };

  try {
    const envBase = {
      DB: mockDb,
      TG_BOT_TOKEN: "test-tok",
      DEFAULT_LANG: "en",
      SITE_BASE_URL: "https://ainewsradar.xyz",
    };
    const finEnv = {
      ...envBase,
      TRACK_MODE: "finance",
      TG_BOT_USERNAME: "MacroFinanceRadarBot",
      TG_PUBLIC_CHAT_ID: "@GlobalMacroRadar",
    };
    const aiEnv = {
      ...envBase,
      TRACK_MODE: "ai",
      TG_BOT_USERNAME: "AINewsRadarxyBot",
      TG_PUBLIC_CHAT_ID: "@AINewsRadarDaily",
    };

    // 1. Pre-migration D1 adds mirror columns & enables mirroring once for existing non-EN users
    simulatePreMigrationCols = true;
    await ensureDualTrackSchema(finEnv);
    assert.equal(sawOneTimeMirrorBackfill, true);
    assert.equal(isUserChannelMirrorEnabled(users.get("9001"), "finance"), true);
    assert.equal(isUserChannelMirrorEnabled(users.get("9003"), "finance"), false);

    // Reset 9001 manually to 0 to verify fresh opt-in on first tap of 🌐 EN -> 🤖 Translate
    users.get("9001").fin_mirror_enabled = 0;

    // 2. First Finance Breaking Flash emits snapshot & mirrors to 9002 (not excluded)
    tgCalls.length = 0;
    const flash1 = await pushFinanceBreakingFlash(finEnv, [articles[0]], {
      now: new Date("2026-12-17T10:05:00Z"), // 18:05 UTC+8 (awake)
    });
    assert.equal(flash1.ok, true);
    assert.equal(flash1.mirror.sentMirror, 1); // only 9002 so far
    const chPost = tgCalls.find((c) => c.body.chat_id === "@GlobalMacroRadar");
    const trUrl = JSON.stringify(chPost.body.reply_markup).match(/tr_fin_en_[A-Za-z0-9]+/)?.[0];
    assert.ok(trUrl);
    const waveId = trUrl.replace("tr_fin_en_", "");

    // 3. Free ZH reader 9001 clicks 🌐 Translate once -> turns on fin_mirror_enabled = 1 + shows toggle button
    tgCalls.length = 0;
    await handleTelegramUpdate(finEnv, {
      message: { chat: { id: 9001, type: "private" }, from: { id: 9001, language_code: "zh-hans" }, text: `/start ${trUrl}` },
    });
    assert.equal(users.get("9001").fin_mirror_enabled, 1);
    const manualDm = tgCalls.find((c) => String(c.body.chat_id) === "9001");
    assert.ok(manualDm);
    assert.ok((manualDm.body.caption || "").includes("频道自动转译"));
    assert.ok(JSON.stringify(manualDm.body.reply_markup).includes(`mirror:toggle:fin:${waveId}`));

    // 4. Subsequent Finance Breaking Flash (>90m later) automatically mirrors to 9001 WITHOUT clicking again,
    //    while skipping VIP 9002 when excludeMirrorUserIds contains "9002" (already got VIP alert DM).
    tgCalls.length = 0;
    const flash2 = await pushFinanceBreakingFlash(finEnv, [articles[1]], {
      now: new Date("2026-12-17T13:05:00Z"), // 21:05 UTC+8 (awake)
      excludeMirrorUserIds: ["9002"],
    });
    assert.equal(flash2.ok, true);
    assert.equal(flash2.mirror.sentMirror, 1);
    const autoDm9001 = tgCalls.find((c) => String(c.body.chat_id) === "9001");
    assert.ok(autoDm9001, "Expected 9001 to automatically receive 2nd breaking flash DM");
    assert.equal(autoDm9001.body.disable_notification, true, "Auto-mirror background sync must stay silent");
    assert.ok((autoDm9001.body.caption || "").includes("频道实时转译同步"));
    assert.ok((autoDm9001.body.caption || "").includes("欧洲央行维持存款利率不变"));
    assert.equal(tgCalls.some((c) => String(c.body.chat_id) === "9002"), false);

    // 5. Scheduled AI Digest has no simultaneous VIP DM -> mirrors automatically to BOTH 9001 & 9002!
    tgCalls.length = 0;
    const aiDigest = await pushPublicScheduledDigest(aiEnv, "Asia Open & AI Daily", "en", {
      now: new Date("2026-12-17T12:30:00Z"), // 20:30 UTC+8
    });
    assert.equal(aiDigest.ok, true);
    assert.equal(aiDigest.mirror.sentMirror, 2);
    assert.ok(tgCalls.some((c) => String(c.body.chat_id) === "9001"));
    assert.ok(tgCalls.some((c) => String(c.body.chat_id) === "9002"));
    assert.equal(tgCalls.some((c) => String(c.body.chat_id) === "9003"), false);

    // 6. Tapping mirror:toggle pauses auto-mirror for 9001 & updates inline markup in-place
    tgCalls.length = 0;
    await handleTelegramUpdate(finEnv, {
      callback_query: {
        id: "cb_mirror_off",
        from: { id: 9001, language_code: "zh-hans" },
        message: { chat: { id: 9001, type: "private" }, message_id: 222 },
        data: `mirror:toggle:fin:${waveId}`,
      },
    });
    assert.equal(users.get("9001").fin_mirror_enabled, 0);
    const editKbCall = tgCalls.find((c) => c.method === "editMessageReplyMarkup");
    assert.ok(editKbCall && JSON.stringify(editKbCall.body.reply_markup).includes(t("zh-hans", "btnMirrorOff")));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("dynamic celebrity curation ranks high-value visual & video posts #1 with adaptive card badges and full media", async () => {
  // Adaptive formatTweetCardHtml badges based on real carrier + content
  const vidCard = formatTweetCardHtml({
    xMeta: { name: "Jonson", handle: "@jonson_coder", verified: true, has_video: true, video_url: "https://video.twimg.com/demo.mp4" },
    body: "Live Claude agent debugging workflow walkthrough",
    lang: "zh-hans",
    hasCover: true,
    mediaCount: 1,
  });
  assert.ok(vidCard.headerHtml.includes("🎬 X 视频实测"));

  const albumCard = formatTweetCardHtml({
    xMeta: { name: "Ethan Mollick", handle: "@emollick", verified: true },
    body: "New GPT-6 enterprise study",
    lang: "zh-hans",
    hasCover: true,
    mediaCount: 3,
  });
  assert.ok(albumCard.headerHtml.includes("🖼️ X 多图拆解 (3P)"));

  const sampleArticles = [
    {
      id: "cel_spam",
      category: "celebrity",
      source: "X · @Adi_8xx",
      author: JSON.stringify({ name: "Adi", handle: "@Adi_8xx" }),
      published_at: "2026-12-18T00:20:00Z",
      title_en: "Tung Tung building a house in banana brainrot #ai",
      body_en: "Tung Tung building a house in banana brainrot #ai",
      cover_image: "https://pbs.twimg.com/media/spam.jpg",
      pushed_public: 0,
    },
    {
      id: "cel_text_newest",
      category: "celebrity",
      source: "X · @swyx",
      author: JSON.stringify({ name: "Swyx", handle: "@swyx", likes: "18" }),
      published_at: "2026-12-18T00:15:00Z",
      title_en: "@deepfates yes totally interesting point on live chat",
      body_en: "@deepfates yes totally interesting point on live chat",
      cover_image: "",
      inline_images: "[]",
      pushed_public: 0,
    },
    {
      id: "cel_val_video",
      category: "celebrity",
      source: "X · @builder_ai",
      author: JSON.stringify({
        name: "AI Builder",
        handle: "@builder_ai",
        verified: true,
        video_url: "https://video.twimg.com/amplify_video/99/vid/demo.mp4",
        has_video: true,
        likes: "3.2k",
        views: "420k",
      }),
      published_at: "2026-12-18T00:05:00Z",
      title_en: "Open-source Claude agent benchmark walkthrough with live execution traces",
      title_zh: "开源 Claude Agent 基准实测与实时轨迹回放",
      body_en: "Open-source Claude agent benchmark walkthrough with live execution traces and multi-step memory.",
      body_zh: "开源 Claude Agent 基准实测与实时轨迹回放。",
      cover_image: "https://pbs.twimg.com/amplify_video_thumb/99/thumb.jpg",
      inline_images: JSON.stringify([
        "https://pbs.twimg.com/media/chart2.png",
        "https://pbs.twimg.com/media/chart3.png",
      ]),
      video_url: "https://video.twimg.com/amplify_video/99/vid/demo.mp4",
      source_url: "https://x.com/builder_ai/status/99",
      pushed_public: 0,
    },
  ];

  // Dynamic ranking rejects spam + off-topic VIP @reply fluff and elevates the high-value video/multi-image post
  const ranked = rankCelebrityFeedArticles(sampleArticles);
  assert.equal(ranked.length, 1);
  assert.equal(ranked[0].id, "cel_val_video");

  const extraFiltered = rankCelebrityFeedArticles([
    {
      id: "cel_bad_handle_i",
      category: "celebrity",
      source: "X · @i",
      author: JSON.stringify({ name: "i", handle: "@i", likes: "6.3k", views: "71.5k" }),
      published_at: "2026-12-22T17:56:00Z",
      title_en: "You can access Kling 4.5 and Seedance 2.6 on web",
      body_en: "You can access Kling 4.5 and Seedance 2.6 on web",
    },
    {
      id: "cel_musk_starship",
      category: "celebrity",
      source: "X · @elonmusk",
      author: JSON.stringify({ name: "Elon Musk", handle: "@elonmusk", likes: "11k", views: "586k" }),
      published_at: "2026-12-22T19:30:00Z",
      title_en: "Starship entering the atmosphere",
      body_en: "Starship entering the atmosphere and rocket booster recovery",
    },
    {
      id: "cel_musk_grok_keep",
      category: "celebrity",
      source: "X · @elonmusk",
      author: JSON.stringify({ name: "Elon Musk", handle: "@elonmusk", likes: "14k", views: "600k" }),
      published_at: "2026-12-22T20:00:00Z",
      title_en: "Grok reasoning benchmark improves sharply on coding tasks",
      body_en: "Grok reasoning benchmark improves sharply on coding tasks",
    },
    {
      id: "cel_heygen_ad",
      category: "celebrity",
      source: "X · @HeyGen",
      author: JSON.stringify({ name: "HeyGen", handle: "@HeyGen", likes: "4.9k", views: "73.5k" }),
      published_at: "2026-12-22T17:13:00Z",
      title_en: "Introducing HeyGen Computer with Seedance 2.6 at the lowest price in the market",
      body_en: "Introducing HeyGen Computer. lowest price in the market https://www.heygen.com/?utm_source=x",
    },
  ]);
  assert.deepEqual(extraFiltered.map((x) => x.id), ["cel_musk_grok_keep"]);

  const flashPick = pickValuableCelebForFlash(sampleArticles, new Set());
  assert.equal(flashPick.pick?.id, "cel_val_video");

  const tgCalls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, init = {}) => {
    const method = String(url).split("/").pop();
    const body = typeof init.body === "string" ? JSON.parse(init.body) : {};
    tgCalls.push({ method, body });
    return new Response(JSON.stringify({ ok: true, result: { message_id: tgCalls.length } }), { status: 200 });
  };
  const mockEnv = {
    BOT_USERNAME: "AINewsRadarxyBot",
    SITE_BASE_URL: "https://ainewsradar.xyz",
    TG_BOT_TOKEN: "test-token",
    DEFAULT_LANG: "zh-hans",
    DB: {
      prepare(sql) {
        let bound = [];
        const stmt = {
          bind(...args) {
            bound = args;
            return stmt;
          },
          async first() {
            if (sql.includes("FROM users")) {
              return { user_id: "777", lang: "zh-hans", vip_until: null, fin_vip_until: null };
            }
            return null;
          },
          async all() {
            if (sql.includes("FROM articles WHERE category = 'celebrity'")) {
              return { results: sampleArticles };
            }
            return { results: [] };
          },
          async run() {
            return { success: true };
          },
        };
        return stmt;
      },
    },
  };

  try {
    await handleTelegramUpdate(mockEnv, {
      callback_query: {
        id: "cb_dyn_xf0",
        from: { id: 777, language_code: "zh-hans" },
        message: { chat: { id: 777, type: "private" }, message_id: 10 },
        data: "xfeed:0",
      },
    });
    const vidCall = tgCalls.find((c) => c.method === "sendVideo");
    const albumCall = tgCalls.find((c) => c.method === "sendMediaGroup");
    assert.ok(vidCall && vidCall.body.video.includes("video.twimg.com/amplify_video/99/vid/demo.mp4"));
    assert.ok((vidCall.body.caption || "").includes("🎬 X 视频实测"));
    assert.ok(albumCall && Array.isArray(albumCall.body.media) && albumCall.body.media.length === 2);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("celebrity curation blocks SaaS lead-gen ads, disclosed ads, crypto promos, and promoted low-like videos", () => {
  const saasPromo = {
    id: "promo_rox",
    category: "celebrity",
    source: "X · @ishanmkh",
    author: JSON.stringify({ handle: "@ishanmkh", likes: "123", views: "169.4k", retweets: "32", video_url: "https://video.twimg.com/v.mp4", has_video: true }),
    title_en: "Today, we’re launching @rox_ai: the long-horizon Revenue Agent. Migrate off of Salesforce. Get early access today: http://rox.com/contact",
    body_en: "What happens if you give an AI agent a $1B quota? Today, we’re launching the next generation of @rox_ai: the long-horizon Revenue Agent. Migrate off of Salesforce. Get early access today: http://rox.com/contact",
    published_at: "2026-12-17T19:07:45Z",
  };
  const disclosedAd = {
    id: "ad_post",
    category: "celebrity",
    source: "X · @devbuilder",
    author: JSON.stringify({ handle: "@devbuilder", likes: "400", views: "20k", retweets: "20" }),
    title_en: "Ad: I gave a new coding model one prompt to build a 3D game",
    body_en: "Ad: I gave a new coding model one prompt to build a 3D game in HTML.",
    published_at: "2026-12-17T18:00:00Z",
  };
  const cryptoAgent = {
    id: "crypto_sui",
    category: "celebrity",
    source: "X · @SuiNetwork",
    author: JSON.stringify({ handle: "@SuiNetwork", likes: "109", views: "10.6k" }),
    title_en: "Sui Agent Payments lets blockchain wallets spend on-chain",
    body_en: "Sui Agent Payments for on-chain memecoin settlement.",
    published_at: "2026-12-17T18:10:00Z",
  };
  const paidVideoLowRatio = {
    id: "paid_ratio",
    category: "celebrity",
    source: "X · @randomstartup",
    author: JSON.stringify({ handle: "@randomstartup", likes: "59", views: "282.9k", retweets: "12", video_url: "https://video.twimg.com/p.mp4", has_video: true }),
    title_en: "Introducing Rustify CLI for rewrites",
    body_en: "Drop in a repo. Rewrite slow parts using any AI agent.",
    published_at: "2026-12-17T19:00:00Z",
  };
  const vipRelease = {
    id: "vip_bfl",
    category: "celebrity",
    source: "X · @bfl_ai",
    author: JSON.stringify({ handle: "@bfl_ai", likes: "920", views: "95k", retweets: "140", has_video: true }),
    title_en: "FLUX 3.1 Image and Video weights via FLUX MCP",
    body_en: "FLUX 3.1 Image and Video are now available via FLUX MCP. P.S. Request early access to FLUX Agent.",
    published_at: "2026-12-17T17:00:00Z",
  };

  assert.equal(isLowValueCelebrityArticle(saasPromo), true);
  assert.equal(isLowValueCelebrityArticle(disclosedAd), true);
  assert.equal(isLowValueCelebrityArticle(cryptoAgent), true);
  assert.equal(isLowValueCelebrityArticle(paidVideoLowRatio), true);
  assert.equal(isLowValueCelebrityArticle(vipRelease), false, "Curated frontier AI labs must not be suppressed");

  const limitedOfferAd = {
    id: "offer_dreamina",
    category: "celebrity",
    source: "X · @dreamina_ai",
    author: JSON.stringify({ handle: "@dreamina_ai", likes: "400", views: "20k" }),
    title_en: "Limited-time offer > Seedance 2.6 starts at $0.053/sec",
    body_en: "Turn your ideas into videos. Limited-time offer > Seedance 2.6 starts at $0.053/sec, with up to 14 days free.",
    published_at: "2026-12-19T16:00:00Z",
  };
  const specialOfferAd = {
    id: "offer_kling",
    category: "celebrity",
    source: "X · @Parul_Gautam7",
    author: JSON.stringify({ handle: "@Parul_Gautam7", likes: "250", views: "15k" }),
    title_en: "Special offer until Dec 21, 24:00: 480p generation starts at just $0.02/sec",
    body_en: "Special offer until Dec 21, 24:00: 480p generation starts at just $0.02/sec",
    published_at: "2026-12-19T13:42:00Z",
  };
  const hubsLiAd = {
    id: "hubs_forbes",
    category: "celebrity",
    source: "X · @ForbesBizCncl",
    author: JSON.stringify({ handle: "@ForbesBizCncl", likes: "50", views: "2k" }),
    title_en: "AI bank agent? https://hubs.li/Q04Jdkk90 Written by Amit Gandhi",
    body_en: "When a customer's AI agent contacts your bank, who said yes? https://hubs.li/Q04Jdkk90",
    published_at: "2026-12-18T11:08:00Z",
  };
  const guidedSwitchAd = {
    id: "switch_karri",
    category: "celebrity",
    source: "X · @karri_tweets",
    author: JSON.stringify({ handle: "@karri_tweets", likes: "120", views: "8k" }),
    title_en: "Unlimited orders (+ a guided switch from triple whale, elevar or converge)",
    body_en: "6 new integrations (+ a guided switch from triple whale, elevar or converge)",
    published_at: "2026-12-18T13:32:00Z",
  };
  assert.equal(isLowValueCelebrityArticle(limitedOfferAd), true);
  assert.equal(isLowValueCelebrityArticle(specialOfferAd), true);
  assert.equal(isLowValueCelebrityArticle(hubsLiAd), true);
  assert.equal(isLowValueCelebrityArticle(guidedSwitchAd), true);

  const picked = pickValuableCelebForFlash([saasPromo, disclosedAd, cryptoAgent, paidVideoLowRatio, limitedOfferAd, specialOfferAd, hubsLiAd, guidedSwitchAd, vipRelease]);
  assert.equal(picked.pick?.id, "vip_bfl");
  assert.equal(picked.extraCount, 0);
});

async function signMiniAppInitData(botToken, userObj, startParam = "") {
  const authDate = String(Math.floor(Date.now() / 1000));
  const pairs = [
    ["auth_date", authDate],
    ["query_id", "AAHdF6IQAAAAAN0XohDhrOrc"],
    ...(startParam ? [["start_param", startParam]] : []),
    ["user", JSON.stringify(userObj)],
  ];
  pairs.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const dataCheckString = pairs.map(([k, v]) => `${k}=${v}`).join("\n");
  const enc = new TextEncoder();
  const webAppKey = await crypto.subtle.importKey(
    "raw",
    enc.encode("WebAppData"),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const secretBuf = await crypto.subtle.sign("HMAC", webAppKey, enc.encode(botToken));
  const dataKey = await crypto.subtle.importKey(
    "raw",
    new Uint8Array(secretBuf),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sigBuf = await crypto.subtle.sign("HMAC", dataKey, enc.encode(dataCheckString));
  const hash = [...new Uint8Array(sigBuf)].map((b) => b.toString(16).padStart(2, "0")).join("");
  const qs = new URLSearchParams([...pairs, ["hash", hash]]);
  return qs.toString();
}

test("Mini App Reader API enforces Telegram HMAC initData auth, check-in credits, strict VIP gates, and 15-lang localization across AI & Finance Workers", async () => {
  const users = new Map();
  const checkins = new Set();
  const reads = new Map();
  const articles = new Map([
    [
      "news_prem_1",
      {
        id: "news_prem_1",
        category: "news",
        is_premium: 1,
        source: "Bloomberg",
        quality_score: 92,
        published_at: "2026-12-18T05:00:00Z",
        title_en: "Nvidia Locks TSMC 2nm Capacity for Next-Gen AI Racks",
        title_zh: "英伟达锁定台积电 2nm 下一代 AI 机柜产能",
        summary_en: "Nvidia secured priority wafer capacity at TSMC.",
        summary_zh: "英伟达已锁定台积电 2nm 优先产能配额。",
        bullets_en: JSON.stringify(["【Core】2nm wafer allocation", "【Impact】2027 ramp"]),
        bullets_zh: JSON.stringify(["【核心】锁定 2nm 晶圆配额", "【影响】2027 年放量"]),
        body_en: "First paragraph from Bloomberg detailing wafer volume.\n\nSecond paragraph covering rack cooling architecture.",
        body_zh: "彭博社披露英伟达锁定台积电 2nm 核心晶圆产能。\n\n第二段深入解析新一代机柜液冷架构与供电演进。",
        cover_image: "/images/nvda-2nm.jpg",
        inline_images: JSON.stringify(["https://cdn.example.com/chart1.jpg"]),
        inline_videos: JSON.stringify([{ url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ", type: "embed", title: "Keynote Clip" }]),
        source_url: "https://www.bloomberg.com/news/articles/nvda-2nm",
      },
    ],
    [
      "fin_rep_1",
      {
        id: "fin_rep_1",
        category: "finance",
        is_premium: 1,
        source: "Wall Street Journal",
        quality_score: 91,
        published_at: "2026-12-18T06:00:00Z",
        title_en: "Fed Signals Patient Rate Path as Core Services Ease",
        title_zh: "核心服务通胀放缓 美联储释放耐心利率路径信号",
        body_en: "Federal Reserve officials highlighted steady disinflation.\n\nTreasury yields stabilized across the curve.",
        body_zh: "美联储官员强调核心服务通胀稳步降温。\n\n各期限美债收益率在议息后趋于稳定。",
        cover_image: "https://cdn.example.com/fed.jpg",
        inline_images: "[]",
        inline_videos: "[]",
        source_url: "https://www.wsj.com/economy/fed-path",
      },
    ],
    [
      "celeb_top_1",
      {
        id: "celeb_top_1",
        category: "celebrity",
        is_premium: 1,
        source: "X · @karpathy",
        author: JSON.stringify({ handle: "@karpathy", name: "Andrej Karpathy", verified: true, likes: "12k", views: "800k", video_url: "https://video.twimg.com/top.mp4", has_video: true }),
        published_at: "2026-12-18T07:00:00Z",
        title_en: "New coding agent workflow notes",
        title_zh: "编程智能体工作流新笔记",
        body_en: "Deep breakdown of agentic verification loops.",
        body_zh: "深度拆解智能体验证闭环设计。",
        cover_image: "https://pbs.twimg.com/media/top.jpg",
      },
    ],
    [
      "celeb_vip_2",
      {
        id: "celeb_vip_2",
        category: "celebrity",
        is_premium: 1,
        source: "X · @demishassabis",
        author: JSON.stringify({ handle: "@demishassabis", name: "Demis Hassabis", verified: true, likes: "500", views: "50k", video_url: "https://video.twimg.com/sec.mp4", has_video: true }),
        published_at: "2026-12-17T22:00:00Z",
        title_en: "Secret scientific simulation breakthrough coming soon",
        title_zh: "科学模拟突破即将揭晓全貌",
        body_en: "Full confidential details of the next AlphaFold simulation wave.",
        body_zh: "下一代 AlphaFold 科学模拟波次全量详情。",
        cover_image: "https://pbs.twimg.com/media/sec.jpg",
        inline_images: JSON.stringify(["https://pbs.twimg.com/media/sec2.jpg"]),
      },
    ],
  ]);

  const sharedDb = {
    prepare(sql) {
      return {
        _args: [],
        bind(...args) {
          this._args = args;
          return this;
        },
        async first() {
          if (sql.includes("FROM users WHERE user_id =")) {
            return users.get(String(this._args[0])) || null;
          }
          if (sql.includes("FROM daily_checkins")) {
            const key = `${this._args[0]}:${this._args[1]}`;
            return checkins.has(key) ? { streak_days: 1 } : null;
          }
          return null;
        },
        async all() {
          if (sql.includes("PRAGMA table_info")) {
            return { results: [] };
          }
          if (sql.includes("FROM articles WHERE id IN")) {
            return { results: this._args.map((id) => articles.get(String(id))).filter(Boolean) };
          }
          if (sql.includes("FROM daily_reads")) {
            const list = reads.get(String(this._args[0])) || [];
            return { results: list };
          }
          if (sql.includes("FROM articles WHERE category = 'celebrity'")) {
            return { results: [articles.get("celeb_top_1"), articles.get("celeb_vip_2")] };
          }
          return { results: [] };
        },
        async run() {
          if (sql.includes("INSERT INTO users")) {
            users.set(String(this._args[0]), {
              user_id: this._args[0],
              username: this._args[1],
              first_name: this._args[2],
              lang: this._args[3],
              lang_manual: 0,
              vip_until: null,
              fin_vip_until: null,
            });
          } else if (sql.includes("UPDATE users SET lang = ?, lang_manual = 1")) {
            const u = users.get(String(this._args[2]));
            if (u) {
              u.lang = this._args[0];
              u.lang_manual = 1;
            }
          } else if (sql.includes("INSERT OR IGNORE INTO daily_checkins")) {
            checkins.add(`${this._args[0]}:${this._args[1]}`);
          } else if (sql.includes("INSERT OR IGNORE INTO daily_reads")) {
            const list = reads.get(String(this._args[0])) || [];
            const exists = list.some((r) => r.article_id === String(this._args[2]));
            if (!exists) list.push({ article_id: String(this._args[2]), tier: this._args[3] });
            reads.set(String(this._args[0]), list);
          }
          return { success: true };
        },
      };
    },
  };

  const aiEnv = {
    TRACK_MODE: "ai",
    BOT_USERNAME: "AINewsRadarxyBot",
    TG_BOT_TOKEN: "111:ai_secret_token",
    TG_WEBAPP_SHORT_NAME: "read",
    MINI_APP_BASE_URL: "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev",
    DB: sharedDb,
  };
  const finEnv = {
    TRACK_MODE: "finance",
    BOT_USERNAME: "MacroFinanceRadarBot",
    TG_BOT_TOKEN: "222:fin_secret_token",
    TG_WEBAPP_SHORT_NAME: "read",
    MINI_APP_BASE_URL: "https://macro-finance-radar-bot.ainewsradar.workers.dev",
    DB: sharedDb,
  };

  // 0. Worker-hosted /reader HTML & /reader.js are valid, noindex, and 100% isolated from public marketing site
  const htmlResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/reader?bot=ai&id=news_prem_1"),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(htmlResp.status, 200);
  assert.ok(htmlResp.headers.get("Content-Type")?.includes("text/html"));
  assert.ok(htmlResp.headers.get("X-Robots-Tag")?.includes("noindex"));
  const htmlBody = await htmlResp.text();
  assert.ok(!/ainewsradar\.xyz|ai-radar-news\.web\.app/i.test(htmlBody), "Reader HTML must NEVER reference public website");

  const jsResp = await worker.fetch(
    new Request("https://macro-finance-radar-bot.ainewsradar.workers.dev/reader.js"),
    finEnv,
    { waitUntil() {} }
  );
  assert.equal(jsResp.status, 200);
  assert.ok(jsResp.headers.get("Content-Type")?.includes("javascript"));
  const jsBody = await jsResp.text();
  assert.ok(!/ainewsradar\.xyz|ai-radar-news\.web\.app/i.test(jsBody), "Reader JS must NEVER reference public website");
  assert.doesNotThrow(() => new vm.Script(jsBody), "Served /reader.js must parse cleanly with zero syntax errors");

  const badImgResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/img?p=../secret.jpg"),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(badImgResp.status, 400, "Image proxy must reject path traversal");

  // 1. CORS preflight
  const optResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/article", {
      method: "OPTIONS",
      headers: { Origin: "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev" },
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(optResp.status, 204);
  assert.equal(optResp.headers.get("Access-Control-Allow-Origin"), "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev");

  // 2. Reject missing or cross-bot forged initData
  const unauthResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/article", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ articleId: "news_prem_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(unauthResp.status, 401);

  const freeUserTg = { id: 888001, username: "alice", first_name: "Alice", language_code: "zh-CN" };
  const wrongTokenInitData = await signMiniAppInitData(finEnv.TG_BOT_TOKEN, freeUserTg, "art_news_prem_1");
  const crossTokenResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/article", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: wrongTokenInitData, startParam: "art_news_prem_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(crossTokenResp.status, 401, "Finance bot initData must NEVER verify on AI bot endpoint");

  // 3. Valid AI bot initData -> un-checked-in user sees need_checkin gate without leaking body
  const aiInitData = await signMiniAppInitData(aiEnv.TG_BOT_TOKEN, freeUserTg, "art_news_prem_1");
  const gate1Resp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/article", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, startParam: "art_news_prem_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(gate1Resp.status, 200);
  const gate1 = await gate1Resp.json();
  assert.equal(gate1.unlocked, false);
  assert.equal(gate1.gate?.type, "need_checkin");
  assert.equal(gate1.article?.paragraphs, undefined, "Locked article must NOT leak body paragraphs");
  assert.equal(gate1.lang, "zh-hans");

  // 4. In-reader daily check-in grants +10 credits and advances to confirm_spend gate
  const checkinResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/checkin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, startParam: "art_news_prem_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  const checkinData = await checkinResp.json();
  assert.equal(checkinData.ok, true);
  assert.equal(checkinData.quota.pointsLeft, 10);
  assert.equal(checkinData.gate?.type, "confirm_spend");
  assert.equal(checkinData.gate?.cost, 2);

  // 5. Explicit credit unlock spends 2 pts and returns localized body, gallery, & playable video
  const unlockResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/unlock", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, startParam: "art_news_prem_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  const unlockData = await unlockResp.json();
  assert.equal(unlockData.ok, true);
  assert.equal(unlockData.unlocked, true);
  assert.equal(unlockData.spentCost, 2);
  assert.equal(unlockData.quota.pointsLeft, 8);
  assert.equal(unlockData.article.coverImage, "https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/img?p=images%2Fnvda-2nm.jpg");
  assert.equal(unlockData.article.sourceUrl, undefined, "Mini App article DTO must NOT expose website sourceUrl button");
  assert.equal(unlockData.article.inlineImages.length, 1);
  assert.equal(unlockData.article.videos.length, 1);
  assert.ok(unlockData.article.paragraphs.some((p) => p.includes("2nm")));

  // 6. Language toggle switches to English & re-reads cost 0 pts
  const langResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/lang", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, articleId: "news_prem_1", lang: "en" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  const langData = await langResp.json();
  assert.equal(langData.lang, "en");
  assert.equal(langData.unlocked, true);
  assert.equal(langData.accessReason, "already_read_today");
  assert.ok(langData.article.paragraphs.some((p) => p.includes("Bloomberg detailing")));

  // 7. Strict VIP celebrity #2 blocked for credit unlock (403), whereas #1 free sample & AI VIP open cleanly
  const celebLockedResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/unlock", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, articleId: "celeb_vip_2" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(celebLockedResp.status, 403);

  const celebSampleResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.example.workers.dev/api/webapp/article", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, articleId: "celeb_top_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  const celebSample = await celebSampleResp.json();
  assert.equal(celebSample.unlocked, true);
  assert.equal(celebSample.accessReason, "free_sample");
  assert.equal(celebSample.article.videos[0]?.url, "https://video.twimg.com/top.mp4");

  // 8. Dual-bot Finance Worker track isolation + channel Direct Link Mini App URL check
  const finInitData = await signMiniAppInitData(finEnv.TG_BOT_TOKEN, { id: 888002, first_name: "Bob", language_code: "en" }, "finvip_fin_rep_1");
  users.set("888002", {
    user_id: 888002,
    username: "bob",
    first_name: "Bob",
    lang: "en",
    lang_manual: 1,
    vip_until: new Date(Date.now() + 86400_000).toISOString(),
    fin_vip_until: null,
  });
  const aiVipInFinResp = await worker.fetch(
    new Request("https://macro-finance-radar-bot.example.workers.dev/api/webapp/article", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: finInitData, startParam: "finvip_fin_rep_1" }),
    }),
    finEnv,
    { waitUntil() {} }
  );
  const aiVipInFin = await aiVipInFinResp.json();
  assert.equal(aiVipInFin.unlocked, false, "AI-only VIP must not bypass Finance Worker paywall");
  assert.equal(aiVipInFin.track, "finance");

  // 9. Reading Hall feed: celebrity tab shows only #1 sample unlocked; others redacted behind VIP
  const feedResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/feed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, tab: "celebrity" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(feedResp.status, 200);
  const feed = await feedResp.json();
  assert.equal(feed.tab, "celebrity");
  const sampleItem = feed.items.find((it) => it.id === "celeb_top_1");
  const lockedItem = feed.items.find((it) => it.id === "celeb_vip_2");
  assert.equal(sampleItem?.unlocked, true);
  assert.equal(lockedItem?.unlocked, false);
  assert.equal(lockedItem?.redacted, true);
  assert.ok(!String(lockedItem?.title || "").includes("breakthrough coming soon"), "Locked X post must not leak full title");

  const finFeedResp = await worker.fetch(
    new Request("https://macro-finance-radar-bot.ainewsradar.workers.dev/api/webapp/feed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: "", tab: "finance" }),
    }),
    finEnv,
    { waitUntil() {} }
  );
  assert.equal(finFeedResp.status, 401, "Reading Hall feed must also require valid initData");

  // 10. Channel & DM links stay 0-popup native: no short name => ?start=, no per-article web_app buttons in waves
  assert.equal(buildVipArticleDeepLink({ ...aiEnv, TG_WEBAPP_SHORT_NAME: "" }, "news_prem_1"), "https://t.me/AINewsRadarxyBot?start=vip_news_prem_1");
  const waveMarkup = buildWaveReplyMarkup(finEnv, { lang: "en", fin_mirror_enabled: 1 }, {
    track: "fin",
    waveId: "w1",
    leadIds: ["fin_rep_1"],
  });
  assert.ok(
    !JSON.stringify(waveMarkup).includes("web_app"),
    "Wave reply markup must not contain per-article web_app buttons (avoids repeated ToS popup)"
  );

  // 11. Bot Menu Button registers Reading Hall once per bot
  const menuCalls = [];
  const origFetchMenu = globalThis.fetch;
  globalThis.fetch = async (u, init) => {
    menuCalls.push({ url: String(u), body: init?.body ? JSON.parse(init.body) : {} });
    return { ok: true, json: async () => ({ ok: true, result: true }) };
  };
  try {
    await registerBotMenuButton(finEnv);
  } finally {
    globalThis.fetch = origFetchMenu;
  }
  const menuCall = menuCalls.find((c) => c.url.endsWith("/setChatMenuButton"));
  assert.equal(menuCall?.body.menu_button.type, "web_app");
  assert.equal(
    menuCall?.body.menu_button.web_app.url,
    "https://macro-finance-radar-bot.ainewsradar.workers.dev/reader?bot=finance"
  );

  // 12. Dual Bundle is retired across both Workers, VIP menus, and Reading Hall UI
  assert.ok(!jsBody.includes("gate-bundle-btn"), "Reading Hall JS must not render Dual Bundle button");
  assert.ok(!jsBody.includes("bundleBtn"), "Reading Hall JS must not contain Dual Bundle copy");
  const vipCbCalls = [];
  globalThis.fetch = async (u, init) => {
    vipCbCalls.push({ url: String(u), body: init?.body ? JSON.parse(init.body) : {} });
    return { ok: true, json: async () => ({ ok: true, result: true }) };
  };
  try {
    await handleTelegramUpdate(finEnv, {
      callback_query: {
        id: "cb_no_bundle_fin",
        from: { id: 888002, language_code: "en" },
        message: { chat: { id: 888002, type: "private" }, message_id: 77 },
        data: "vip:track:bundle",
      },
    });
    await handleTelegramUpdate(aiEnv, {
      message: { chat: { id: 888001, type: "private" }, from: { id: 888001, language_code: "en" }, text: "/start vip_bundle" },
    });
  } finally {
    globalThis.fetch = origFetchMenu;
  }
  const finVipEdit = vipCbCalls.find((c) => c.url.endsWith("/editMessageText"));
  assert.ok(finVipEdit, "Legacy vip:track:bundle must safely render standalone VIP menu");
  assert.ok(!JSON.stringify(finVipEdit.body.reply_markup).includes("vip:track:bundle"), "VIP menu must not offer bundle tab");
  assert.ok(JSON.stringify(finVipEdit.body.reply_markup).includes("plan:finance:quarter"), "Finance Worker must redirect legacy bundle tap to Finance plan");
  const aiVipMsg = vipCbCalls.find((c) => c.url.endsWith("/sendMessage"));
  assert.ok(aiVipMsg, "Legacy /start vip_bundle must safely render standalone VIP menu");
  assert.ok(!JSON.stringify(aiVipMsg.body.reply_markup).includes("plan:bundle:"), "AI Worker must not emit bundle checkout callbacks");
  assert.ok(JSON.stringify(aiVipMsg.body.reply_markup).includes("plan:ai:quarter"), "AI Worker must redirect legacy bundle link to AI plan");

  // 13. Strict single-track isolation across Reading Hall tabs, API 403 cross-track blocks, VIP tool badges & bot commands
  assert.ok(htmlBody.includes("/reader.js?v=5"), "Reader HTML must bust cache to reader.js?v=5");
  assert.ok(jsBody.includes("formatCardTime") && jsBody.includes("hall-card-time"), "Reader cards must render localized publication timestamps");
  assert.ok(htmlBody.includes("repeat(3, minmax(0, 1fr))"), "AI Reading Hall tabs must use 3-column grid (no Finance tab)");
  assert.ok(!jsBody.includes("双轨阅读大厅") && !jsBody.includes("READING HALL"), "Reader JS must not use mixed Dual-Track header copy");

  const aiCoercedFeed = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/feed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, tab: "finance" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  const aiCoercedJson = await aiCoercedFeed.json();
  assert.equal(aiCoercedFeed.status, 200);
  assert.equal(aiCoercedJson.tab, "news", "AI Worker feed must coerce tab=finance to news");
  assert.deepEqual(aiCoercedJson.allowedTabs, ["news", "celebrity", "tools"]);

  const finCoercedFeed = await worker.fetch(
    new Request("https://macro-finance-radar-bot.ainewsradar.workers.dev/api/webapp/feed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: finInitData, tab: "tools" }),
    }),
    finEnv,
    { waitUntil() {} }
  );
  const finCoercedJson = await finCoercedFeed.json();
  assert.equal(finCoercedFeed.status, 200);
  assert.equal(finCoercedJson.tab, "finance", "Finance Worker feed must coerce tab=tools to finance");
  assert.deepEqual(finCoercedJson.allowedTabs, ["finance"]);

  const crossArticleInAi = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/article", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiInitData, articleId: "fin_rep_1" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  assert.equal(crossArticleInAi.status, 403, "AI Worker must reject Finance article reads with HTTP 403");

  const crossUnlockInFin = await worker.fetch(
    new Request("https://macro-finance-radar-bot.ainewsradar.workers.dev/api/webapp/unlock", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: finInitData, articleId: "news_prem_1" }),
    }),
    finEnv,
    { waitUntil() {} }
  );
  assert.equal(crossUnlockInFin.status, 403, "Finance Worker must reject AI article unlocks with HTTP 403");

  // Non-VIP celebrity items expose vipUnlocked: false; AI VIP gets vipUnlocked: true
  assert.equal(sampleItem?.vipUnlocked, false);
  assert.equal(lockedItem?.vipUnlocked, false);
  const aiVipInitData = await signMiniAppInitData(aiEnv.TG_BOT_TOKEN, { id: 888002, first_name: "Bob", language_code: "zh-hans" });
  const aiVipFeedResp = await worker.fetch(
    new Request("https://ai-news-radar-telegram-bot.ainewsradar.workers.dev/api/webapp/feed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: aiVipInitData, tab: "celebrity" }),
    }),
    aiEnv,
    { waitUntil() {} }
  );
  const aiVipFeed = await aiVipFeedResp.json();
  assert.ok(aiVipFeed.items.every((it) => it.vipUnlocked === true), "AI VIP must see vipUnlocked=true on celebrity items");

  // Localized command menus are strictly isolated per track
  const aiCmdsEn = getLocalizedCommandsForTrack("ai")[""] || [];
  const finCmdsEn = getLocalizedCommandsForTrack("finance")[""] || [];
  assert.ok(!aiCmdsEn.some((c) => ["finance", "fin_lib", "search_fin"].includes(c.command)), "AI commands must omit Finance commands");
  assert.ok(!finCmdsEn.some((c) => ["today", "ai_lib", "search_ai"].includes(c.command)), "Finance commands must omit AI commands");

  // Bot descriptions & channel copy have no Sister Channel / cross-track mix
  assert.ok(!/sister channel|ai & finance|ai &amp; 财经/i.test(getChannelProfile({ TRACK_MODE: "ai" }).botDescription));
  assert.ok(!/sister channel|ai & finance|ai &amp; 财经/i.test(getChannelProfile({ TRACK_MODE: "finance" }).botDescription));
  assert.ok(!t("zh-hans", "digestHeader", { slotLabel: "2026-12-22" }).includes("财经"));
  assert.ok(!t("zh-hans", "welcomeDm").includes("GlobalMacroRadar"));
  assert.ok(!t("zh-hans", "welcomeFinDm").includes("AINewsRadarDaily"));
  assert.ok(!t("zh-hans", "needCheckinPointsGate", { dailyPoints: 10 }).includes("经济财经"));
  assert.ok(!t("zh-hans", "needCheckinPointsGateFin", { dailyPoints: 10 }).includes("硅谷大 V"));
});

test("paginateArticleBody strips inline EN/ZH image credits, Motley Fool promos and DECODER+ upsells", () => {
  const zhRes = paginateArticleBody({
    rawBody:
      "美联储主席凯文·沃什正明确其政策优先事项。图片来源：美联储官方照片。核心要点：主要指数创下新高。\n\n" +
      "2009年错过了英伟达？这个罕见的信号再次闪现。多年来首次，同样的信号正在闪现。继续阅读 »\n\n" +
      "随后他发表了重要讲话。",
    lang: "zh",
    sourceName: "Financial Times",
    page: 1,
  });
  assert.ok(!zhRes.html.includes("图片来源"), "ZH Telegram body must never keep inline 图片来源");
  assert.ok(!zhRes.html.includes("美联储官方照片"), "ZH Telegram body must strip official photo credit");
  assert.ok(!zhRes.html.includes("错过了英伟达"), "ZH Telegram body must strip Motley Fool Nvidia upsell");
  assert.ok(zhRes.html.includes("核心要点"), "Legitimate editorial prose must be preserved");
  assert.ok(zhRes.html.includes("随后他发表了重要讲话"), "Following paragraph must remain intact");

  const enRes = paginateArticleBody({
    rawBody:
      "Fed Chair Kevin Warsh is making priorities clear. Image source: Official Federal Reserve Photo. Stocks hit highs. [Image Credit: Vanguard]\n\n" +
      "Missed Nvidia in 2009? This Rare Signal Is Flashing Again. Continue »\n\n" +
      "### Keep reading with THE DECODER+\n\nFinish this article and get full access.",
    lang: "en",
    sourceName: "Financial Times",
    page: 1,
  });
  assert.ok(!enRes.html.includes("Image source:"), "EN Telegram body must never keep Image source:");
  assert.ok(!enRes.html.includes("Image Credit:"), "EN Telegram body must never keep [Image Credit:]");
  assert.ok(!enRes.html.includes("Missed Nvidia in 2009"), "EN Telegram body must strip Motley Fool promo");
  assert.ok(!enRes.html.includes("THE DECODER+"), "EN Telegram body must strip DECODER+ paywall upsell");
  assert.ok(enRes.html.includes("Stocks hit highs."), "Legitimate EN prose must remain intact");
});

test("Telegram push cooldowns enforce >=30m hard floor across AI/Finance public & VIP tracks without dropping deferred items", async () => {
  const { getQualityConfig } = await import("../src/config.js");
  // Hard minimum 30-minute floor even if env vars try to push faster
  const clamped = getQualityConfig({
    AI_PUBLIC_FLASH_COOLDOWN_MINS: "5",
    AI_VIP_COOLDOWN_MINS: "10",
    FINANCE_BREAKING_COOLDOWN_MINS: "12",
    FINANCE_VIP_COOLDOWN_MINS: "1",
  });
  assert.equal(clamped.aiPublicFlashCooldownMins, 30);
  assert.equal(clamped.aiVipCooldownMins, 30);
  assert.equal(clamped.financeBreakingCooldownMins, 30);
  assert.equal(clamped.financeVipCooldownMins, 30);

  const defaults = getQualityConfig({});
  assert.equal(defaults.aiPublicFlashCooldownMins, 60);
  assert.equal(defaults.aiVipCooldownMins, 45);
  assert.equal(defaults.financeBreakingCooldownMins, 90);
  assert.equal(defaults.financeVipCooldownMins, 45);

  const now = new Date("2026-12-20T12:00:00Z");
  const tenMinAgo = new Date(now.getTime() - 10 * 60 * 1000).toISOString();
  const stateMap = new Map([
    ["last_ai_public_push_at", tenMinAgo],
    ["last_ai_vip_push_at", tenMinAgo],
    ["last_finance_vip_push_at", tenMinAgo],
  ]);
  const dbUpdates = [];
  const mockEnv = {
    TG_BOT_TOKEN: "123:test",
    TG_PUBLIC_CHAT_ID: "@TestCh",
    TG_VIP_CHAT_ID: "-100999",
    DEFAULT_LANG: "en",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM system_state")) {
              return stateMap.has(this._args[0]) ? { value: stateMap.get(this._args[0]) } : null;
            }
            return null;
          },
          async all() {
            return { results: [] };
          },
          async run() {
            dbUpdates.push({ sql, args: this._args });
            return { success: true };
          },
        };
      },
    },
  };

  const aiArt = { id: "ai_cd_1", category: "news", source: "Bloomberg", title_en: "AI Chip Launch", published_at: now.toISOString(), quality_score: 90 };
  const finArt = { id: "fn_cd_1", category: "finance", source: "Bloomberg", title_en: "Fed Rate Decision", published_at: now.toISOString(), quality_score: 92 };

  const pubRes = await pushPublicRealtimeFlash(mockEnv, [aiArt], { now });
  assert.equal(pubRes.ok, false);
  assert.equal(pubRes.skippedCooldown, true);

  const aiVipRes = await pushVipRealtimeAlerts(mockEnv, [aiArt], { now });
  assert.equal(aiVipRes.skippedCooldown, true);
  assert.equal(aiVipRes.sentVipGroup, 0);

  const finVipRes = await pushFinanceVipAlerts(mockEnv, [finArt], { now });
  assert.equal(finVipRes.skippedCooldown, true);
  assert.equal(finVipRes.sentVipGroup, 0);

  assert.equal(
    dbUpdates.filter((u) => u.sql.includes("UPDATE articles SET pushed_")).length,
    0,
    "Cooldown-deferred articles must NEVER be marked pushed_public/pushed_vip = 1"
  );
});

test("/internal/sync persists daily Gemini model config to D1 and translator honors auto dynamic chain", async () => {
  const { getGeminiModelChain, resetGeminiModelCacheForTests } = await import("../src/translator.js");
  resetGeminiModelCacheForTests();
  const stateMap = new Map();
  const mockEnv = {
    SYNC_SECRET: "unit-sync-secret",
    GEMINI_MODEL: "auto",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) {
            this._args = args;
            return this;
          },
          async first() {
            if (sql.includes("FROM system_state")) {
              return stateMap.has(this._args[0]) ? { value: stateMap.get(this._args[0]) } : null;
            }
            return null;
          },
          async all() {
            return { results: [] };
          },
          async run() {
            if (sql.includes("system_state")) {
              stateMap.set(this._args[0], this._args[1]);
            }
            return { success: true };
          },
        };
      },
    },
  };

  const req = new Request("https://bot.example/internal/sync", {
    method: "POST",
    headers: {
      Authorization: "Bearer unit-sync-secret",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      items: [],
      gemini_models: {
        checked_at: "2026-12-21T05:00:00Z",
        active_chain: ["gemini-4-flash-lite", "gemini-3.5-flash-lite", "gemini-helium"],
        retired_models: ["gemini-3.1-flash-lite"],
        quota_zero_models: ["gemini-4-neon"],
      },
    }),
  });

  const resp = await worker.fetch(req, mockEnv);
  assert.equal(resp.status, 200);
  const body = await resp.json();
  assert.equal(body.ok, true);
  assert.equal(body.geminiModelsSynced, true);
  assert.ok(stateMap.has("gemini_model_config"));

  const chain = await getGeminiModelChain(mockEnv);
  assert.equal(chain[0], "gemini-4-flash-lite");
  assert.ok(chain.includes("gemini-helium"));
  assert.ok(!chain.includes("gemini-3.1-flash-lite"), "Retired model from D1 must be filtered out");
  assert.ok(!chain.includes("gemini-3-flash-preview"), "Deprecated preview model must be excluded");
  assert.ok(!chain.includes("auto"), "'auto' sentinel must never be passed as a model ID");
  resetGeminiModelCacheForTests();
});

test("isLowValueCelebrityArticle blocks multiline SaaS promo tweets with Try it link across blank lines", async () => {
  const { isLowValueCelebrityArticle } = await import("../src/broadcaster.js");
  assert.equal(
    isLowValueCelebrityArticle({
      category: "celebrity",
      source: "X · @Creatify_AI",
      author: JSON.stringify({ handle: "@Creatify_AI", name: "Creatify", views: "40k", likes: "220" }),
      title_en: "Seedance 2.6 is live on Creatify.",
      body_en:
        "Seedance 2.6 is live on Creatify.\n\n" +
        "ByteDance's most capable video model makes up to 30-second clips in one generation.\n\n" +
        "Try it: https://creatify.ai/tool/ai-tools?modelName=Seedance+2.6",
    }),
    true
  );
  // New promo/off-topic leaks caught in live D1 (@fotor_com, @pictoryai, @Schwarzenegger)
  assert.equal(
    isLowValueCelebrityArticle({
      category: "celebrity",
      source: "X · @fotor_com",
      author: JSON.stringify({ handle: "@fotor_com", name: "Fotor", views: "20k", likes: "120" }),
      title_en: "Seedance 2.6 is now available on Fotor! Take your AI video creation further!",
      body_en: "Seedance 2.6 is now available on Fotor! Take your AI video creation further with Seedance 2.6.",
    }),
    true
  );
  assert.equal(
    isLowValueCelebrityArticle({
      category: "celebrity",
      source: "X · @pictoryai",
      author: JSON.stringify({ handle: "@pictoryai", name: "Pictory", views: "15k", likes: "110" }),
      title_en: "Video creation, right inside your AI workflow!",
      body_en: "Video creation, right inside your AI workflow! With @Pictoryai MCP, turn prompts into videos.",
    }),
    true
  );
  assert.equal(
    isLowValueCelebrityArticle({
      category: "celebrity",
      source: "X · @Schwarzenegger",
      author: JSON.stringify({ handle: "@Schwarzenegger", name: "Arnold", views: "500k", likes: "25k" }),
      title_en: "Before I ever set foot in America, I knew Clint Eastwood.",
      body_en: "Before I ever set foot in America, I knew Clint Eastwood. I was a teenager in Austria lifting weights.",
    }),
    true
  );
});

test("curateVipBriefingSlice drops low-score stubs and noisy celebrity tweets while enforcing per-user DM cooldown", async () => {
  const { broadcastChannelWaveMirror } = await import("../src/broadcaster.js");
  const slice = curateVipBriefingSlice(
    [
      { id: "low_ft", category: "news", source: "Financial Times", is_premium: 1, quality_score: 27.1, title_en: "Stub valuation" },
      { id: "good_bbg", category: "news", source: "Bloomberg", is_premium: 1, quality_score: 82.0, title_en: "Nvidia unveils next-gen rack architecture" },
      { id: "bad_cel", category: "celebrity", source: "X · @Schwarzenegger", title_en: "Clint Eastwood memory", body_en: "Lifting weights in Austria." },
    ],
    { minQualityScore: 65 }
  );
  assert.deepEqual(slice.leadNews.map((a) => a.id), ["good_bbg"]);
  assert.equal(slice.celebPick, null);

  // Per-user shared DM cooldown prevents mirror DM after recent VIP DM
  const now = new Date("2026-12-23T08:00:00Z");
  const thirtyMinAgo = new Date(now.getTime() - 30 * 60 * 1000).toISOString();
  const mockEnv = {
    TG_BOT_TOKEN: "123:test",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) { this._args = args; return this; },
          async first() {
            if (sql.includes("FROM system_state") && this._args[0] === "dm_last_push_ai_9001") {
              return { value: thirtyMinAgo };
            }
            return null;
          },
          async all() {
            if (sql.includes("FROM users")) {
              return { results: [{ user_id: "9001", lang: "zh-hans", ai_mirror_enabled: 1, dnd_enabled: 0 }] };
            }
            if (sql.includes("FROM articles")) {
              return { results: [{ id: "a1", category: "news", source: "Bloomberg", title_en: "AI Chip News", is_premium: 1 }] };
            }
            return { results: [] };
          },
          async run() { return { success: true }; },
        };
      },
    },
  };
  const mirrorRes = await broadcastChannelWaveMirror(
    mockEnv,
    { waveId: "w_cd", track: "ai", leadIds: ["a1"] },
    { now }
  );
  assert.equal(mirrorRes.sentMirror, 0);
  assert.equal(mirrorRes.skippedMirror, 1);
});

test("Schema 1.1 Worker sync rejects blocked records, persists metadata, clusters by event_cluster_id, and formats evidence tags", async () => {
  // 1. formatEvidenceTierTag
  assert.equal(formatEvidenceTierTag("HARD_FACT", "U.S. Treasury", "Financial Times"), "");
  assert.equal(formatEvidenceTierTag("ANALYST_CALL", "Goldman Sachs Asset Management", "Financial Times"), " · GSAM");
  assert.equal(formatEvidenceTierTag("POLICY_GUIDANCE", "Federal Reserve", "Bloomberg"), " · POLICY");
  assert.equal(formatEvidenceTierTag("DEVELOPING_REPORT", "China Commerce Ministry", "NYT"), " · REPORT");
  assert.equal(formatEvidenceTierTag("PRICE_RECAP", "Fortune", "Fortune"), " · RECAP");

  // 2. rankAndDisperseNews clusters by event_cluster_id, isolates singleton_*, and filters blocked/price stubs
  const ranked = rankAndDisperseNews([
    { id: "pce1", category: "finance", source: "Bloomberg", quality_score: 88, event_cluster_id: "us_pce_inflation_202611", title_en: "Core PCE Rises 0.2%", published_at: "2026-12-23T13:30:00Z" },
    { id: "pce2", category: "finance", source: "Reuters", quality_score: 81, event_cluster_id: "us_pce_inflation_202611", title_en: "Fed favored gauge remained elevated", published_at: "2026-12-23T14:20:00Z" },
    { id: "op1", category: "finance", source: "Barron's", quality_score: 53, event_cluster_id: "singleton_op1", title_en: "Why 2027 Is the Year to Buy Bonds Again", published_at: "2026-12-23T15:00:00Z" },
    { id: "op2", category: "finance", source: "Fortune", quality_score: 52, event_cluster_id: "singleton_op2", title_en: "Give my village a share of the AI economy", published_at: "2026-12-23T15:30:00Z" },
    { id: "blk1", category: "finance", source: "Bloomberg", quality_score: 90, summary_mismatch_blocked: true, title_en: "Seychelles vs Pakistan mismatch", published_at: "2026-12-23T16:00:00Z" },
    { id: "slug1", category: "finance", source: "Reuters", quality_score: 85, url_slug_conflict: true, title_en: "cut vs raise conflict", published_at: "2026-12-23T16:10:00Z" },
    { id: "px1", category: "finance", source: "Fortune", quality_score: 30, is_price_stub: 1, title_en: "Current price of Bitcoin", published_at: "2026-12-23T16:20:00Z" },
  ]);
  assert.equal(ranked.primaryLeads.some((a) => ["blk1", "slug1", "px1", "pce2"].includes(a.id)), false);
  assert.ok(ranked.primaryLeads.some((a) => a.id === "pce1"));
  assert.ok(ranked.primaryLeads.some((a) => a.id === "op1"));
  assert.ok(ranked.primaryLeads.some((a) => a.id === "op2"));

  // 3. /internal/sync route drops blocked records and persists Schema 1.1 columns
  const insertedRows = [];
  const mockEnv = {
    SYNC_SECRET: "sec_v11",
    WORKER_TRACK: "finance",
    DB: {
      prepare(sql) {
        return {
          _args: [],
          bind(...args) { this._args = args; return this; },
          async first() { return null; },
          async all() { return { results: [] }; },
          async run() {
            if (sql.includes("INSERT INTO articles")) {
              insertedRows.push({ sql, args: this._args });
            }
            return { success: true };
          },
        };
      },
    },
  };
  const req = new Request("https://worker.test/internal/sync", {
    method: "POST",
    headers: { Authorization: "Bearer sec_v11", "Content-Type": "application/json" },
    body: JSON.stringify({
      mark_seeded_pushed: true,
      items: [
        { id: "fn_bad", category: "finance", source: "Bloomberg", title_en: "Bad mismatch", summary_mismatch_blocked: true },
        { id: "fn_slug", category: "finance", source: "Reuters", title_en: "Slug bad", url_slug_conflict: true },
        {
          id: "fn_good",
          category: "finance",
          source: "Financial Times",
          title_en: "Bank of England to raise rates in February",
          event_cluster_id: "boe_feb_call",
          evidence_tier: "ANALYST_CALL",
          issuer_entity: "Goldman Sachs Asset Management",
          event_time_utc: "2026-12-23T00:00:00Z",
          asset_sentiment: { DXY: 0.2, SPX: -0.1 },
          is_price_stub: false,
          is_opinion_or_video: false,
          quality_score: 73.6,
          quality_grade: "A",
        },
      ],
    }),
  });
  const resp = await worker.fetch(req, mockEnv, {});
  assert.equal(resp.status, 200);
  const data = await resp.json();
  assert.equal(data.inserted, 1);
  assert.equal(insertedRows.length, 1);
  assert.ok(insertedRows[0].sql.includes("event_cluster_id"));
  assert.ok(insertedRows[0].sql.includes("asset_sentiment"));
  assert.ok(insertedRows[0].args.includes("ANALYST_CALL"));
  assert.ok(insertedRows[0].args.includes("Goldman Sachs Asset Management"));
});

test("24h audit promo & low-engagement parity filters block X ads and QR bait", () => {
  assert.equal(isLowValueCelebrityArticle({
    author: "ViggleAI",
    source: "X · @ViggleAI",
    title_en: "Save up to 60% on Viggle annual plans.",
  }), true);
  assert.equal(isLowValueCelebrityArticle({
    author: "OpenArt",
    source: "X · @openart_ai",
    title_en: "OpenArt Global Original Animation Challenge is now online. 16 prizes in total, up to US$28,000.",
  }), true);
  assert.equal(isLowValueCelebrityArticle({
    author: "0xCodila",
    source: "X · @0xCodila",
    title_en: "Send it to Claude now, or delete it forever. qr = full skill",
  }), true);
  assert.equal(isLowValueCelebrityArticle({
    author: "Anadolu Agency",
    source: "X · @anadoluagency",
    title_en: "AI agent virtual wedding report.",
    metrics: { views: "1.6k", likes: 3 },
  }), true);
});
