-- AI News Radar Telegram Bot & Paid Subscription D1 Schema
-- Zero-VPS, zero-private-key USDT (TRC20 + Base) subscription control plane

CREATE TABLE IF NOT EXISTS users (
  user_id INTEGER PRIMARY KEY,
  username TEXT DEFAULT '',
  first_name TEXT DEFAULT '',
  lang TEXT NOT NULL DEFAULT 'en',
  lang_manual INTEGER NOT NULL DEFAULT 0,
  vip_until TEXT DEFAULT NULL,
  fin_vip_until TEXT DEFAULT NULL,
  realtime_enabled INTEGER NOT NULL DEFAULT 1,
  dnd_enabled INTEGER NOT NULL DEFAULT 1,
  dnd_start_hour INTEGER NOT NULL DEFAULT 23,
  dnd_end_hour INTEGER NOT NULL DEFAULT 7,
  tz_offset INTEGER DEFAULT NULL,
  last_morning_digest_date TEXT DEFAULT NULL,
  last_fin_morning_date TEXT DEFAULT NULL,
  ai_mirror_enabled INTEGER NOT NULL DEFAULT 0,
  fin_mirror_enabled INTEGER NOT NULL DEFAULT 0,
  last_reminded_day TEXT DEFAULT NULL,
  pending_article_id TEXT DEFAULT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_vip_until ON users(vip_until);

CREATE TABLE IF NOT EXISTS articles (
  id TEXT PRIMARY KEY,
  category TEXT NOT NULL DEFAULT 'news',
  source TEXT NOT NULL DEFAULT '',
  is_premium INTEGER NOT NULL DEFAULT 0,
  title_en TEXT NOT NULL DEFAULT '',
  title_zh TEXT NOT NULL DEFAULT '',
  summary_en TEXT NOT NULL DEFAULT '',
  summary_zh TEXT NOT NULL DEFAULT '',
  bullets_en TEXT NOT NULL DEFAULT '[]',
  bullets_zh TEXT NOT NULL DEFAULT '[]',
  body_en TEXT NOT NULL DEFAULT '',
  body_zh TEXT NOT NULL DEFAULT '',
  cover_image TEXT DEFAULT '',
  inline_images TEXT NOT NULL DEFAULT '[]',
  video_url TEXT DEFAULT '',
  inline_videos TEXT NOT NULL DEFAULT '[]',
  quality_score REAL NOT NULL DEFAULT 0,
  quality_grade TEXT NOT NULL DEFAULT '',
  source_url TEXT DEFAULT '',
  web_url TEXT DEFAULT '',
  author TEXT DEFAULT '',
  published_at TEXT NOT NULL,
  synced_at TEXT NOT NULL,
  pushed_public INTEGER NOT NULL DEFAULT 0,
  pushed_vip INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_articles_cat_pub ON articles(category, is_premium DESC, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_synced ON articles(synced_at DESC);

CREATE TABLE IF NOT EXISTS article_translations (
  article_id TEXT NOT NULL,
  lang TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  bullets TEXT NOT NULL DEFAULT '[]',
  body TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  PRIMARY KEY (article_id, lang)
);

CREATE TABLE IF NOT EXISTS daily_checkins (
  user_id INTEGER NOT NULL,
  checkin_date TEXT NOT NULL,
  streak_days INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  PRIMARY KEY (user_id, checkin_date)
);

CREATE TABLE IF NOT EXISTS daily_reads (
  user_id INTEGER NOT NULL,
  read_date TEXT NOT NULL,
  article_id TEXT NOT NULL,
  tier TEXT NOT NULL DEFAULT 'standard',
  created_at TEXT NOT NULL,
  PRIMARY KEY (user_id, read_date, article_id)
);

CREATE INDEX IF NOT EXISTS idx_daily_reads_user_date ON daily_reads(user_id, read_date, tier);

CREATE TABLE IF NOT EXISTS orders (
  order_id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  plan_code TEXT NOT NULL,
  product_line TEXT NOT NULL DEFAULT 'ai',
  bot_track TEXT NOT NULL DEFAULT 'ai',
  days INTEGER NOT NULL,
  network TEXT NOT NULL,
  base_amount REAL NOT NULL,
  pay_amount TEXT NOT NULL,
  pay_address TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  tx_hash TEXT DEFAULT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  paid_at TEXT DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_status_expires ON orders(status, expires_at);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS used_tx_hashes (
  tx_hash TEXT PRIMARY KEY,
  network TEXT NOT NULL,
  order_id TEXT NOT NULL,
  user_id INTEGER NOT NULL,
  amount TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
