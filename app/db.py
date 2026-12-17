import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import settings
from .niche.production_quality import title_fingerprint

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
        CREATE TABLE IF NOT EXISTS provider_status (
            provider_name TEXT PRIMARY KEY,
            capacity_state TEXT NOT NULL,
            capabilities_json TEXT NOT NULL DEFAULT '[]',
            free_only INTEGER NOT NULL DEFAULT 1,
            automatic INTEGER NOT NULL DEFAULT 1,
            checked_at TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT ''
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS job_checkpoints (
            job_id INTEGER PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
            stage TEXT NOT NULL,
            payload_json TEXT NOT NULL DEFAULT '{}',
            provider_name TEXT,
            updated_at TEXT NOT NULL
        )
        """)

        db.execute("""
        CREATE TABLE IF NOT EXISTS live_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            youtube_url TEXT NOT NULL,
            youtube_video_id TEXT NOT NULL,
            creator_name TEXT NOT NULL,
            evidence_reference TEXT NOT NULL,
            ingest_mode TEXT NOT NULL,
            status TEXT NOT NULL,
            ingest_path TEXT,
            stream_key_hash TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        live_columns = {row["name"] for row in db.execute("PRAGMA table_info(live_sessions)").fetchall()}
        if "ingest_path" not in live_columns:
            db.execute("ALTER TABLE live_sessions ADD COLUMN ingest_path TEXT")
        if "stream_key_hash" not in live_columns:
            db.execute("ALTER TABLE live_sessions ADD COLUMN stream_key_hash TEXT")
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
        db.execute("""
        CREATE TABLE IF NOT EXISTS authorized_media (
            job_id INTEGER PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
            relative_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            duration_seconds REAL NOT NULL,
            manifest_json TEXT NOT NULL,
            imported_at TEXT NOT NULL
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS schema_metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)

        db.execute("BEGIN IMMEDIATE")
        try:
            version_row=db.execute(
                "SELECT value FROM schema_metadata WHERE key=?",
                ("youtube_upload_v2",),
            ).fetchone()
            table_exists=db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='youtube_uploads'"
            ).fetchone()
            upload_columns={row["name"] for row in db.execute("PRAGMA table_info(youtube_uploads)").fetchall()} if table_exists else set()
            required={"clip_key","quota_day","status","video_id","attempted_at","completed_at","title_key","updated_at","attempt_count","retryable","error_kind","error"}
            needs_migration=(version_row is None or version_row["value"] != "2" or not required.issubset(upload_columns))

            if needs_migration:
                db.execute("DROP TABLE IF EXISTS youtube_uploads_v2")
                db.execute("""
                CREATE TABLE youtube_uploads_v2 (
                    clip_key TEXT PRIMARY KEY,
                    quota_day TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('pending','succeeded','failed','uncertain')),
                    video_id TEXT,
                    attempted_at TEXT NOT NULL,
                    completed_at TEXT,
                    updated_at TEXT NOT NULL,
                    title_key TEXT,
                    attempt_count INTEGER NOT NULL DEFAULT 1,
                    retryable INTEGER NOT NULL DEFAULT 0,
                    error_kind TEXT,
                    error TEXT
                )
                """)

                if table_exists:
                    source_columns={row["name"] for row in db.execute("PRAGMA table_info(youtube_uploads)").fetchall()}
                    title_key="title_key" if "title_key" in source_columns else "NULL"
                    video_id="video_id" if "video_id" in source_columns else "NULL"
                    completed_at="completed_at" if "completed_at" in source_columns else "NULL"
                    db.execute(f"""
                    INSERT OR IGNORE INTO youtube_uploads_v2 (
                        clip_key, quota_day, status, video_id, attempted_at,
                        completed_at, updated_at, title_key, attempt_count,
                        retryable, error_kind, error
                    )
                    SELECT clip_key, quota_day,
                           CASE WHEN status IN ('pending','succeeded','failed','uncertain') THEN status ELSE 'uncertain' END,
                           {video_id}, attempted_at,
                           {completed_at}, COALESCE({completed_at}, attempted_at),
                           {title_key}, 1, 0, NULL, NULL
                    FROM youtube_uploads
                    """)
                    db.execute("DROP TABLE youtube_uploads")

                db.execute("ALTER TABLE youtube_uploads_v2 RENAME TO youtube_uploads")

            db.execute("CREATE INDEX IF NOT EXISTS idx_youtube_uploads_status_day ON youtube_uploads(status, quota_day)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_youtube_uploads_title_key ON youtube_uploads(title_key)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_youtube_uploads_video_id ON youtube_uploads(video_id)")
            db.execute(
                "INSERT INTO schema_metadata(key,value,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                ("youtube_upload_v2","2",utc_now()),
            )
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise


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

def save_authorized_media(
    job_id: int,
    relative_path: str,
    sha256: str,
    duration_seconds: float,
    manifest: dict[str, Any],
) -> None:
    with connect() as db:
        db.execute("""
            INSERT INTO authorized_media(
                job_id,relative_path,sha256,duration_seconds,manifest_json,imported_at
            ) VALUES(?,?,?,?,?,?)
            ON CONFLICT(job_id) DO UPDATE SET
                relative_path=excluded.relative_path,
                sha256=excluded.sha256,
                duration_seconds=excluded.duration_seconds,
                manifest_json=excluded.manifest_json,
                imported_at=excluded.imported_at
        """, (
            job_id, relative_path, sha256, duration_seconds,
            json.dumps(manifest, sort_keys=True), utc_now(),
        ))

def get_authorized_media(job_id: int) -> dict[str, Any] | None:
    init_db()
    with connect() as db:
        row = db.execute("SELECT * FROM authorized_media WHERE job_id=?", (job_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    result["manifest"] = json.loads(result.pop("manifest_json"))
    return result

def reserve_youtube_upload(clip_key: str, quota_day: str, daily_limit: int, title: str | None = None,
                           *, confirmed_failed_fiction: dict[str, str] | None = None) -> bool:
    """Atomically reserve an identity before an external upload request."""
    init_db()
    now=utc_now()
    title_key=title_fingerprint(title) if title else None
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        existing=db.execute("SELECT clip_key,status,video_id FROM youtube_uploads WHERE clip_key=? OR (? IS NOT NULL AND title_key=?)",(clip_key,title_key,title_key)).fetchall()
        confirmed = confirmed_failed_fiction or {}
        # A caller may only exempt prior, definitively failed attempts of the same
        # fiction identity, never a pending or successful upload or unrelated title.
        base = clip_key.split(":retry:", 1)[0]
        if any(not (clip_key.startswith("fiction:") and clip_key != row["clip_key"]
                    and row["clip_key"].split(":retry:", 1)[0] == base
                    and row["status"] == "failed" and row["video_id"]
                    and confirmed.get(row["clip_key"]) == row["video_id"])
               for row in existing):
            db.execute("ROLLBACK")
            return False
        used=db.execute("SELECT COUNT(*) FROM youtube_uploads WHERE quota_day=?",(quota_day,)).fetchone()[0]
        if used>=daily_limit:
            db.execute("ROLLBACK")
            return False
        db.execute("""
            INSERT INTO youtube_uploads (
                clip_key,quota_day,status,attempted_at,updated_at,title_key,
                attempt_count,retryable,error_kind,error
            ) VALUES (?, ?, 'pending', ?, ?, ?, 1, 0, NULL, NULL)
        """,(clip_key,quota_day,now,now,title_key))
        db.execute("COMMIT")
        return True

def reopen_preupload_reservation(clip_key: str, quota_day: str, daily_limit: int,
                                 *, confirmed_failed_fiction: dict[str, str] | None = None) -> bool:
    """Reopen only a journal-verified pre-upload failure; caller holds journal lock."""
    init_db()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM youtube_uploads WHERE clip_key=?", (clip_key,)).fetchone()
        if (not row or row["status"] != "failed" or row["video_id"] is not None
                or row["error_kind"] not in ("pre_upload_checkpoint_push_failed", "fiction_upload_not_started", "recovered_from_publication_history")):
            db.execute("ROLLBACK")
            return False
        used = db.execute("SELECT COUNT(*) FROM youtube_uploads WHERE quota_day=? AND clip_key!=?",
                          (quota_day, clip_key)).fetchone()[0]
        if used >= daily_limit:
            db.execute("ROLLBACK")
            return False
        matching = db.execute("SELECT clip_key,status,video_id FROM youtube_uploads WHERE title_key=? AND clip_key!=?",
                              (row["title_key"], clip_key)).fetchall() if row["title_key"] else []
        base = clip_key.split(":retry:", 1)[0]
        confirmed = confirmed_failed_fiction or {}
        if any(not (clip_key.startswith("fiction:") and prior["clip_key"].split(":retry:", 1)[0] == base
                    and prior["status"] == "failed" and prior["video_id"]
                    and confirmed.get(prior["clip_key"]) == prior["video_id"]) for prior in matching):
            db.execute("ROLLBACK")
            return False
        now = utc_now()
        db.execute("""UPDATE youtube_uploads SET quota_day=?, status='pending',
                    attempted_at=?, updated_at=?, completed_at=NULL, attempt_count=attempt_count+1,
                    retryable=0, error_kind=NULL, error=NULL WHERE clip_key=?""",
                   (quota_day, now, now, clip_key))
        db.execute("COMMIT")
        return True


def get_youtube_upload(clip_key: str) -> dict[str, Any] | None:
    init_db()
    with connect() as db:
        row=db.execute("SELECT * FROM youtube_uploads WHERE clip_key=?",(clip_key,)).fetchone()
    return dict(row) if row else None

def claim_youtube_upload(clip_key: str) -> bool:
    """Transfer a pending reservation to exactly one upload worker."""
    with connect() as db:
        cursor = db.execute("""
            UPDATE youtube_uploads
            SET status='uncertain', updated_at=?, error_kind='upload_attempt_started'
            WHERE clip_key=? AND status='pending'
        """, (utc_now(), clip_key))
    return cursor.rowcount == 1


def record_upload_video_id(clip_key: str, video_id: str) -> bool:
    """Persist a returned video ID immediately before channel/readback ambiguity."""
    init_db()
    now=utc_now()
    with connect() as db:
        cursor=db.execute("""
            UPDATE youtube_uploads
            SET video_id=?,status='uncertain',updated_at=?,error_kind='video_id_received'
            WHERE clip_key=? AND status IN ('pending','uncertain')
        """,(video_id,now,clip_key))
    return cursor.rowcount==1

def record_youtube_upload_outcome(
    clip_key: str,
    status: str,
    *,
    video_id: str | None = None,
    upload_status: str | None = None,
    error_kind: str | None = None,
    error: str | None = None,
) -> bool:
    """Persist definitive success/failure or unresolved state; exceptions alone do not imply failure."""
    if status not in {"succeeded","failed","uncertain"}:
        return False
    if status == "succeeded" and (
        upload_status not in {"uploaded", "processed"}
        or not isinstance(video_id, str)
        or not video_id
    ):
        return False
    init_db()
    now=utc_now()
    with connect() as db:
        cursor=db.execute("""
            UPDATE youtube_uploads
            SET status=?,video_id=COALESCE(?,video_id),
                completed_at=CASE WHEN ?='succeeded' THEN ? ELSE completed_at END,
                updated_at=?,retryable=0,error_kind=?,error=?
            WHERE clip_key=? AND status IN ('pending','uncertain')
        """,(status,video_id,status,now,now,error_kind,error,clip_key))
    return cursor.rowcount==1

def recover_upload_cache(
    results_path: str | Path, *, history: dict | None = None,
) -> list[dict[str,str|None]]:
    """Recover modern results; recognize legacy oEmbed results only from audited history."""
    path=Path(results_path)
    if not path.is_file():
        return []
    try:
        payload=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError) as exc:
        raise RuntimeError(f"Upload history recovery is unsafe: unreadable publish results: {exc}") from exc
    if not isinstance(payload,list):
        raise RuntimeError("Upload history recovery is unsafe: publish results are not a list")

    recovered=[]
    seen=set()
    for result in payload:
        if not isinstance(result,dict):
            raise RuntimeError("Upload history recovery is unsafe: invalid publish result")
        status=result.get("status")
        clip_key=result.get("clip_key")
        video_id=result.get("video_id")
        quota_day=result.get("quota_day")
        if status not in {"uploaded","succeeded","uncertain","failed"}:
            raise RuntimeError(f"Upload history recovery is unsafe: unknown publish status {status!r}")
        # Old production artifacts had a video ID but no clip key/quota day,
        # and oEmbed did not establish ownership. A known historical upload
        # needs no second reservation: the durable event journal protects it.
        # Never promote such a result to succeeded or guess unknown identities.
        if (history is not None and status in {"uploaded", "succeeded"}
                and result.get("upload_status") == "public_oembed_verified"
                and isinstance(video_id, str) and video_id):
            matches = [
                (entry, audit)
                for entry in history["entries"]
                if entry["status"] in {"pending", "uncertain", "succeeded"}
                and entry.get("visibility") == result.get("visibility")
                for audit in entry.get("uploads", [])
                if isinstance(audit, dict)
                and audit.get("video_id") == video_id
                and audit.get("upload_status") == "public_oembed_verified"
            ]
            if len(matches) == 1:
                entry, audit = matches[0]
                if ((clip_key is None or clip_key == entry["clip_key"])
                        and (quota_day is None or quota_day == audit.get("date"))):
                    recovered.append({
                        "clip_key": entry["clip_key"],
                        "status": "uncertain",
                        "video_id": video_id,
                    })
                    continue
            raise RuntimeError(
                "Upload history recovery is unsafe: legacy oEmbed result "
                "has no unique matching audited publication"
            )
        if not isinstance(clip_key,str) or not clip_key or not isinstance(quota_day,str) or not quota_day:
            raise RuntimeError("Upload history recovery is unsafe: missing clip identity or quota day")
        if clip_key in seen:
            raise RuntimeError(f"Upload history recovery is unsafe: duplicate clip identity {clip_key}")
        seen.add(clip_key)
        if status in {"uploaded","succeeded","uncertain"}:
            if not isinstance(video_id,str) or not video_id:
                raise RuntimeError("Upload history recovery is unsafe: missing clip identity or video ID")
        if status in {"uploaded", "succeeded"} and result.get("upload_status") not in {"uploaded", "processed"}:
            raise RuntimeError(
                "Upload history recovery is unsafe: successful result has no explicit valid upload status"
            )
        if status=="failed":
            continue
        init_db()
        now=utc_now()
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing=db.execute("SELECT 1 FROM youtube_uploads WHERE clip_key=?",(clip_key,)).fetchone()
            if not existing:
                db.execute("""
                    INSERT INTO youtube_uploads (
                        clip_key,quota_day,status,video_id,attempted_at,completed_at,updated_at,
                        title_key,attempt_count,retryable,error_kind,error
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,(
                    clip_key,quota_day,"succeeded" if status in {"uploaded","succeeded"} else "uncertain",
                    video_id,now,None if status=="uncertain" else now,now,None,1,0,
                    "recovered_confirmed" if status in {"uploaded","succeeded"} else "recovered_uncertain",None,
                ))
            db.execute("COMMIT")
        recovered.append({"clip_key":clip_key,"status":status,"video_id":video_id})
    return recovered

def recover_publication_history(history: dict) -> int:
    """Rebuild missing upload reservations from the fail-closed canonical history."""
    init_db()
    recovered=0
    for entry in history["entries"]:
        clip_key=entry["clip_key"]
        row=get_youtube_upload(clip_key)
        if row is None:
            now=utc_now()
            status=entry["status"]
            with connect() as db:
                db.execute("""
                    INSERT INTO youtube_uploads (
                        clip_key,quota_day,status,video_id,attempted_at,completed_at,updated_at,
                        title_key,attempt_count,retryable,error_kind,error
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,(
                    clip_key,entry["quota_day"],status,entry.get("video_id"),now,
                    now if status=="succeeded" else None,now,
                    title_fingerprint(entry["title"]),1,0,
                    "recovered_from_publication_history",entry.get("error"),
                ))
            recovered+=1
            continue
        video_id=entry.get("video_id")
        cached_id=row.get("video_id")
        if video_id and cached_id and video_id != cached_id:
            # Historical grouped entries may contain several independently
            # recorded uploads. Preserve the journal's representative ID.
            audited_ids={u.get("video_id") for u in entry.get("uploads", [])
                         if isinstance(u,dict)}
            if cached_id not in audited_ids or video_id not in audited_ids:
                raise RuntimeError(
                    f"Upload history recovery is unsafe: conflicting video IDs for {clip_key}"
                )
        resolved_id=video_id or cached_id
        # The Git journal is authoritative for confirmed publication. Cached
        # success/failure alone cannot erase or promote protected history.
        if entry["status"] == "succeeded":
            target="succeeded"
        elif entry["status"] == "failed":
            confirmed_failed_video = (
                clip_key.startswith("fiction:") and entry.get("error_kind") == "confirmed_processing_failure"
                and row["status"] in {"failed", "uncertain"} and video_id and video_id == cached_id
            )
            if (row["status"] in {"succeeded","uncertain"} or cached_id) and not confirmed_failed_video:
                raise RuntimeError(
                    f"Upload history recovery is unsafe: conflicting terminal state for {clip_key}"
                )
            target="failed"
        elif row["status"] == "pending" and entry["status"] == "pending" and not resolved_id:
            target="pending"
        else:
            target="uncertain"
        if target != entry["status"] or resolved_id != video_id:
            entry["status"]=target
            entry["video_id"]=resolved_id
            entry["updated_at"]=utc_now()
            if target=="uncertain":
                entry["error_kind"]="cached_upload_requires_readback"
                entry["error"]="Cached upload evidence requires reconciliation; event remains protected."
        if target != row["status"] or resolved_id != cached_id:
            now=utc_now()
            with connect() as db:
                db.execute("""
                    UPDATE youtube_uploads
                    SET status=?,video_id=?,completed_at=CASE WHEN ?='succeeded'
                        THEN COALESCE(completed_at,?) ELSE NULL END,
                        updated_at=?,retryable=0,error_kind=?,error=?
                    WHERE clip_key=?
                """,(target,resolved_id,target,now,now,entry.get("error_kind"),
                     entry.get("error"),clip_key))
    known={entry["clip_key"] for entry in history["entries"]}
    with connect() as db:
        orphaned=[
            row["clip_key"] for row in db.execute(
                "SELECT clip_key FROM youtube_uploads"
            ).fetchall()
            if row["clip_key"] not in known
        ]
    if orphaned:
        raise RuntimeError(
            "Upload ledger contains identities missing from durable publication history; "
            f"manual reconciliation is required before publishing: {', '.join(orphaned[:5])}"
        )
    return recovered

def reconcile_youtube_uploads(callback) -> list[dict[str,str|None]]:
    """Reconcile rows that already have a durable video ID."""
    init_db()
    with connect() as db:
        rows=db.execute("""
            SELECT clip_key,quota_day,status,video_id,attempted_at,updated_at,title_key,
                   attempt_count,error_kind,error
            FROM youtube_uploads
            WHERE status IN ('pending','uncertain') AND video_id IS NOT NULL
        """).fetchall()
    reconciled=[]
    for row in rows:
        result=callback(dict(row))
        if not isinstance(result,dict) or result.get("status") not in {"succeeded","failed","uncertain"}:
            raise RuntimeError(f"Upload reconciliation returned an invalid result for {row['clip_key']}.")
        if not record_youtube_upload_outcome(
            row["clip_key"],result["status"],video_id=result.get("video_id") or row["video_id"],
            upload_status=result.get("upload_status"),
            error_kind=result.get("error_kind"),error=result.get("error")
        ):
            raise RuntimeError(f"Upload reconciliation could not persist the outcome for {row['clip_key']}.")
        reconciled.append({
            "clip_key": row["clip_key"],
            "status": result["status"],
            "video_id": result.get("video_id") or row["video_id"],
            "upload_status": result.get("upload_status"),
        })
    return reconciled

def complete_youtube_upload(clip_key: str, video_id: str, upload_status: str) -> bool:
    return record_youtube_upload_outcome(
        clip_key,
        "succeeded",
        video_id=video_id,
        upload_status=upload_status,
        error_kind="confirmed_publication",
    )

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

def set_job_for_review(job_id: int, result: dict[str, Any]) -> None:
    now = utc_now()
    with connect() as db:
        db.execute(
            "UPDATE jobs SET status='review', result_json=?, updated_at=?, error=NULL WHERE id=?",
            (json.dumps(result), now, job_id),
        )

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


def save_provider_status(
    provider_name: str,
    capacity_state: str,
    capabilities: list[str],
    *,
    free_only: bool = True,
    automatic: bool = True,
    detail: str = "",
    checked_at: str | None = None,
) -> None:
    """Persist an adapter's explicit capacity observation; never infer availability."""
    now = checked_at or utc_now()
    with connect() as db:
        db.execute("""
            INSERT INTO provider_status(
                provider_name,capacity_state,capabilities_json,free_only,automatic,checked_at,detail
            ) VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(provider_name) DO UPDATE SET
                capacity_state=excluded.capacity_state,
                capabilities_json=excluded.capabilities_json,
                free_only=excluded.free_only,
                automatic=excluded.automatic,
                checked_at=excluded.checked_at,
                detail=excluded.detail
        """, (provider_name, capacity_state, json.dumps(sorted(set(capabilities))),
              int(free_only), int(automatic), now, detail[:500]))


def list_provider_statuses() -> list[dict[str, Any]]:
    init_db()
    with connect() as db:
        rows = db.execute("SELECT * FROM provider_status ORDER BY provider_name").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["capabilities"] = json.loads(item.pop("capabilities_json"))
        item["free_only"] = bool(item["free_only"])
        item["automatic"] = bool(item["automatic"])
        result.append(item)
    return result


def set_job_waiting_for_capacity(job_id: int, reason: str) -> bool:
    now = utc_now()
    with connect() as db:
        cur = db.execute("""
            UPDATE jobs SET status='waiting_for_capacity', error=NULL,
                result_json=?, updated_at=?
            WHERE id=? AND status IN ('queued','processing','waiting_for_capacity')
        """, (json.dumps({"reason": reason[:1000]}), now, job_id))
    return cur.rowcount == 1


def save_job_checkpoint(
    job_id: int,
    stage: str,
    payload: dict[str, Any] | None = None,
    provider_name: str | None = None,
) -> None:
    from .provider_controller import can_resume_from_checkpoint

    if not can_resume_from_checkpoint(stage):
        raise ValueError(f"Not a safe resumable checkpoint: {stage}")
    now = utc_now()
    with connect() as db:
        exists = db.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not exists:
            raise ValueError(f"Unknown job id: {job_id}")
        db.execute("""
            INSERT INTO job_checkpoints(job_id,stage,payload_json,provider_name,updated_at)
            VALUES(?,?,?,?,?)
            ON CONFLICT(job_id) DO UPDATE SET
                stage=excluded.stage,
                payload_json=excluded.payload_json,
                provider_name=excluded.provider_name,
                updated_at=excluded.updated_at
        """, (job_id, stage, json.dumps(payload or {}), provider_name, now))


def get_job_checkpoint(job_id: int) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM job_checkpoints WHERE job_id=?", (job_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["payload"] = json.loads(item.pop("payload_json"))
    return item



def create_live_session(youtube_url: str, youtube_video_id: str, creator_name: str,
                        evidence_reference: str, ingest_mode: str) -> dict[str, Any]:
    init_db()
    now = utc_now()
    status = "link_recorded_only" if ingest_mode == "youtube_url_only" else "awaiting_obs_ingest_service"
    with connect() as db:
        cur = db.execute(
            """INSERT INTO live_sessions(
                youtube_url,youtube_video_id,creator_name,evidence_reference,
                ingest_mode,status,created_at,updated_at
            ) VALUES(?,?,?,?,?,?,?,?)""",
            (youtube_url, youtube_video_id, creator_name.strip(), evidence_reference.strip(),
             ingest_mode, status, now, now),
        )
        row = db.execute("SELECT * FROM live_sessions WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_live_sessions(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with connect() as db:
        rows = db.execute("SELECT * FROM live_sessions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]


def set_live_session_stream_key(session_id: int, ingest_path: str, stream_key_hash: str) -> bool:
    now = utc_now()
    with connect() as db:
        cur = db.execute(
            """UPDATE live_sessions SET ingest_path=?, stream_key_hash=?,
               status='obs_credentials_issued', updated_at=? WHERE id=? AND ingest_mode='obs_parallel'""",
            (ingest_path, stream_key_hash, now, session_id),
        )
    return cur.rowcount == 1


def authenticate_live_publisher(ingest_path: str, stream_key_hash: str) -> bool:
    with connect() as db:
        row = db.execute(
            """SELECT id FROM live_sessions WHERE ingest_path=? AND stream_key_hash=?
               AND ingest_mode='obs_parallel'""",
            (ingest_path, stream_key_hash),
        ).fetchone()
    return row is not None
