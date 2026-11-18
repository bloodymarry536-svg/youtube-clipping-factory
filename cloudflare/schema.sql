-- Metadata only. Never store source video, audio, transcripts or rendered media here.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  source_url TEXT NOT NULL UNIQUE,
  creator_name TEXT NOT NULL,
  rights_evidence TEXT NOT NULL,
  permission_download INTEGER NOT NULL CHECK (permission_download IN (0, 1)),
  permission_edit INTEGER NOT NULL CHECK (permission_edit IN (0, 1)),
  permission_reupload INTEGER NOT NULL CHECK (permission_reupload IN (0, 1)),
  permission_monetize INTEGER NOT NULL CHECK (permission_monetize IN (0, 1)),
  status TEXT NOT NULL CHECK (status IN ('awaiting_source', 'queued', 'processing', 'review', 'approved', 'rejected', 'failed')),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
