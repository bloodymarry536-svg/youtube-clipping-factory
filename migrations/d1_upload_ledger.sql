-- Cloudflare D1 upload ledger schema.
-- Apply only after explicit approval and verification of the Cloudflare Free account.
CREATE TABLE IF NOT EXISTS youtube_upload_ledger (
    channel_id TEXT NOT NULL,
    clip_key TEXT NOT NULL,
    quota_day TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'succeeded')),
    video_id TEXT,
    attempted_at TEXT NOT NULL,
    completed_at TEXT,
    PRIMARY KEY (channel_id, clip_key)
);

CREATE INDEX IF NOT EXISTS idx_youtube_upload_ledger_quota
    ON youtube_upload_ledger(channel_id, quota_day);

CREATE INDEX IF NOT EXISTS idx_youtube_upload_ledger_pending
    ON youtube_upload_ledger(channel_id, status, attempted_at);
