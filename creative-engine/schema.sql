-- GTA NEXT Creative Intelligence Engine — metadata-only D1 schema
-- No raw media, audio, video, transcripts, or secrets belong in this database.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS research_items (
  id TEXT PRIMARY KEY,
  topic TEXT NOT NULL CHECK(length(topic) BETWEEN 1 AND 240),
  source_url TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK(source_type IN ('official_news','public_video_metadata','creator_policy','audience_discussion','channel_analytics','other')),
  publisher_or_creator TEXT,
  published_at TEXT,
  observed_at TEXT NOT NULL,
  summary TEXT NOT NULL CHECK(length(summary) <= 4000),
  creative_observations_json TEXT NOT NULL DEFAULT '[]',
  factual_sources_json TEXT NOT NULL DEFAULT '[]',
  confidence TEXT NOT NULL DEFAULT 'low' CHECK(confidence IN ('low','medium','high')),
  rights_review_status TEXT NOT NULL DEFAULT 'unreviewed' CHECK(rights_review_status IN ('unreviewed','cleared_for_reference_only','cleared_for_specific_use','excluded')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rights_records (
  id TEXT PRIMARY KEY,
  research_item_id TEXT NOT NULL REFERENCES research_items(id) ON DELETE CASCADE,
  rights_holder TEXT,
  permission_evidence_url TEXT,
  download_allowed INTEGER NOT NULL DEFAULT 0 CHECK(download_allowed IN (0,1)),
  edit_allowed INTEGER NOT NULL DEFAULT 0 CHECK(edit_allowed IN (0,1)),
  reupload_allowed INTEGER NOT NULL DEFAULT 0 CHECK(reupload_allowed IN (0,1)),
  monetization_allowed INTEGER NOT NULL DEFAULT 0 CHECK(monetization_allowed IN (0,1)),
  attribution_text TEXT,
  third_party_assets_json TEXT NOT NULL DEFAULT '[]',
  territory TEXT,
  expires_at TEXT,
  reviewer_status TEXT NOT NULL DEFAULT 'unknown' CHECK(reviewer_status IN ('unknown','pending','approved','rejected')),
  reviewer_notes TEXT,
  reviewed_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS creative_patterns (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  objective TEXT NOT NULL CHECK(objective IN ('reach','engagement','subscribers','general')),
  description TEXT NOT NULL CHECK(length(description) <= 3000),
  evidence_count INTEGER NOT NULL DEFAULT 0 CHECK(evidence_count >= 0),
  confidence TEXT NOT NULL DEFAULT 'hypothesis' CHECK(confidence IN ('hypothesis','emerging','supported','retired')),
  example_research_ids_json TEXT NOT NULL DEFAULT '[]',
  last_reviewed_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS video_briefs (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  objective TEXT NOT NULL CHECK(objective IN ('reach','engagement','subscribers')),
  audience TEXT NOT NULL DEFAULT 'English-speaking GTA fans',
  premise TEXT NOT NULL,
  hook TEXT NOT NULL,
  beat_sheet_json TEXT NOT NULL DEFAULT '[]',
  script_text TEXT,
  visual_plan_json TEXT NOT NULL DEFAULT '[]',
  on_screen_text_json TEXT NOT NULL DEFAULT '[]',
  audio_plan_json TEXT NOT NULL DEFAULT '{}',
  call_to_action TEXT,
  rights_status TEXT NOT NULL DEFAULT 'original_assets_only' CHECK(rights_status IN ('original_assets_only','pending_review','approved','blocked')),
  production_status TEXT NOT NULL DEFAULT 'idea' CHECK(production_status IN ('idea','scripted','approved_to_produce','in_production','quality_review','ready_private','published','rejected')),
  target_metrics_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS video_results (
  id TEXT PRIMARY KEY,
  brief_id TEXT REFERENCES video_briefs(id) ON DELETE SET NULL,
  youtube_video_id TEXT,
  objective TEXT NOT NULL CHECK(objective IN ('reach','engagement','subscribers')),
  published_at TEXT,
  measurement_window TEXT NOT NULL CHECK(measurement_window IN ('24h','7d','28d','custom')),
  measured_at TEXT NOT NULL,
  shown_in_feed INTEGER CHECK(shown_in_feed IS NULL OR shown_in_feed >= 0),
  engaged_views INTEGER CHECK(engaged_views IS NULL OR engaged_views >= 0),
  stayed_to_watch_pct REAL CHECK(stayed_to_watch_pct IS NULL OR stayed_to_watch_pct BETWEEN 0 AND 100),
  average_view_duration_seconds REAL CHECK(average_view_duration_seconds IS NULL OR average_view_duration_seconds >= 0),
  average_percentage_viewed REAL CHECK(average_percentage_viewed IS NULL OR average_percentage_viewed >= 0),
  likes INTEGER CHECK(likes IS NULL OR likes >= 0),
  comments INTEGER CHECK(comments IS NULL OR comments >= 0),
  shares INTEGER CHECK(shares IS NULL OR shares >= 0),
  subscribers_gained INTEGER CHECK(subscribers_gained IS NULL OR subscribers_gained >= 0),
  unique_viewers INTEGER CHECK(unique_viewers IS NULL OR unique_viewers >= 0),
  lessons TEXT,
  next_test TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS brand_rules (
  id TEXT PRIMARY KEY,
  version INTEGER NOT NULL UNIQUE CHECK(version > 0),
  name TEXT NOT NULL,
  rules_json TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 0 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_research_topic_observed ON research_items(topic, observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_research_rights_status ON research_items(rights_review_status);
CREATE INDEX IF NOT EXISTS idx_rights_research_item ON rights_records(research_item_id);
CREATE INDEX IF NOT EXISTS idx_patterns_objective_confidence ON creative_patterns(objective, confidence);
CREATE INDEX IF NOT EXISTS idx_briefs_objective_status ON video_briefs(objective, production_status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_results_objective_measured ON video_results(objective, measured_at DESC);
CREATE INDEX IF NOT EXISTS idx_results_youtube_id ON video_results(youtube_video_id);

-- Conservative starter brand rule. Change only through a reviewed versioned update.
INSERT OR IGNORE INTO brand_rules (id, version, name, rules_json, is_active)
VALUES (
  'gta-next-brand-v1',
  1,
  'Hybrid cinematic neon',
  '{"direction":"hybrid cinematic with original neon accents","palette":["deep charcoal","electric cyan","neon magenta","white"],"typography":"bold kinetic headline text; high legibility; mobile-safe margins","motion":"motion-matched cuts; restrained glitch; beat-synchronised reveals","audio":"clear narration; music ducked under speech; purposeful impacts","transitions":"continuous movement, colour continuity, and audio bridges","content_mix":{"reach":1,"engagement":1,"subscribers":1},"publishing_default":"private","quality_priority":"quality"}',
  1
);
