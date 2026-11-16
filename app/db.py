import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import settings

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

def connect() -> sqlite3.Connection:
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.database_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db() -> None:
    with connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_url TEXT NOT NULL,
            source_key TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'queued',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            error TEXT,
            result_json TEXT NOT NULL DEFAULT '{}'
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS activity_markers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            timestamp_seconds REAL NOT NULL,
            source TEXT NOT NULL DEFAULT 'user_import',
            created_at TEXT NOT NULL
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS rights_clearance (
            job_id INTEGER PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
            creator_name TEXT NOT NULL,
            evidence_reference TEXT NOT NULL,
            permission_download INTEGER NOT NULL,
            permission_edit INTEGER NOT NULL,
            permission_reupload INTEGER NOT NULL,
            permission_monetize INTEGER NOT NULL,
            confirmed_at TEXT NOT NULL
        )
        """)

def canonical_source_key(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()

def create_job(url: str, clearance: dict[str, Any] | None = None) -> tuple[dict[str, Any], bool]:
    init_db()
    key = canonical_source_key(url)
    now = utc_now()
    with connect() as db:
        existing = db.execute("SELECT * FROM jobs WHERE source_key=?", (key,)).fetchone()
        if existing:
            return dict(existing), False
        cur = db.execute(
            "INSERT INTO jobs(source_url,source_key,status,created_at,updated_at) VALUES(?,?,?,?,?)",
            (url.strip(), key, "queued", now, now),
        )
        job_id = cur.lastrowid
        if clearance:
            db.execute("""
                INSERT INTO rights_clearance(
                    job_id,creator_name,evidence_reference,permission_download,
                    permission_edit,permission_reupload,permission_monetize,confirmed_at
                ) VALUES(?,?,?,?,?,?,?,?)
            """, (
                job_id, clearance["creator_name"].strip(),
                clearance["evidence_reference"].strip(),
                int(bool(clearance["permission_download"])),
                int(bool(clearance["permission_edit"])),
                int(bool(clearance["permission_reupload"])),
                int(bool(clearance["permission_monetize"])), now
            ))
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row), True

def get_rights_clearance(job_id: int) -> dict[str, Any] | None:
    init_db()
    with connect() as db:
        row = db.execute("SELECT * FROM rights_clearance WHERE job_id=?", (job_id,)).fetchone()
    return dict(row) if row else None

def list_jobs(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with connect() as db:
        rows = db.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]

def get_job(job_id: int) -> dict[str, Any] | None:
    init_db()
    with connect() as db:
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return dict(row) if row else None

def claim_next_job() -> dict[str, Any] | None:
    init_db()
    now = utc_now()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
        if not row:
            return None
        db.execute("UPDATE jobs SET status='processing', started_at=?, updated_at=?, error=NULL WHERE id=?",
                   (now, now, row["id"]))
        claimed = db.execute("SELECT * FROM jobs WHERE id=?", (row["id"],)).fetchone()
        return dict(claimed)

def complete_job(job_id: int, result: dict[str, Any]) -> None:
    now = utc_now()
    with connect() as db:
        db.execute("UPDATE jobs SET status='completed', result_json=?, updated_at=?, finished_at=?, error=NULL WHERE id=?",
                   (json.dumps(result), now, now, job_id))

def wait_for_source(job_id: int, result: dict[str, Any]) -> None:
    now = utc_now()
    with connect() as db:
        db.execute("UPDATE jobs SET status='awaiting_source', result_json=?, updated_at=?, error=NULL WHERE id=?",
                   (json.dumps(result), now, job_id))

def fail_job(job_id: int, error: str) -> None:
    now = utc_now()
    with connect() as db:
        db.execute("UPDATE jobs SET status='failed', error=?, updated_at=?, finished_at=? WHERE id=?",
                   (error[:2000], now, now, job_id))

def retry_job(job_id: int) -> bool:
    now = utc_now()
    with connect() as db:
        cur = db.execute("UPDATE jobs SET status='queued', error=NULL, started_at=NULL, finished_at=NULL, updated_at=? WHERE id=? AND status='failed'",
                         (now, job_id))
    return cur.rowcount == 1

def add_activity_markers(job_id: int, timestamps: list[float], source: str = "user_import") -> int:
    now = utc_now()
    valid = [float(t) for t in timestamps if float(t) >= 0]
    with connect() as db:
        row = db.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return 0
        db.executemany("INSERT INTO activity_markers(job_id,timestamp_seconds,source,created_at) VALUES(?,?,?,?)",
                       [(job_id, t, source[:80], now) for t in valid])
    return len(valid)

def get_activity_markers(job_id: int) -> list[float]:
    with connect() as db:
        rows = db.execute("SELECT timestamp_seconds FROM activity_markers WHERE job_id=? ORDER BY timestamp_seconds",
                          (job_id,)).fetchall()
    return [float(r[0]) for r in rows]
