"""Offline N11 prototype. No network, credentials, provider activation or publishing.

A future live adapter must validate authoritative account/period/balance evidence
and use one durable transactional store across all workers. This module does
not obtain or authenticate provider receipts. Never put tokens in the ledger.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
import subprocess
import tempfile

PROVIDERS = {"ltx": 120, "wan": 40}  # estimated reservation budgets; not charges
DAILY_ATTEMPTS = 2
FREE_ACCOUNT_CAP = 300


class Hold(ValueError):
    """No submission should occur."""


@dataclass(frozen=True)
class Snapshot:
    account: str  # stable opaque account fingerprint, not a token
    period: str  # verified provider reset period, not a guessed local date
    free_seconds: int
    observed_at: datetime
    free_only: bool
    window_start: datetime | None = None
    window_end: datetime | None = None


def snapshot_period(start):
    return start.astimezone(timezone.utc).isoformat()


@dataclass(frozen=True)
class Shot:
    story_id: str
    beat: int
    provider: str


def _identity(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{64}", value))


def _shot_key(shot):
    if (shot.provider not in PROVIDERS or not re.fullmatch(r"[a-f0-9]{24}", shot.story_id)
            or type(shot.beat) is not int or not 1 <= shot.beat <= 4):
        raise Hold("invalid shot")
    return f"{shot.story_id}:{shot.beat}"


class ReviewLedger:
    """Same-store concurrency prototype; pending holds survive process restarts."""
    def __init__(self, path):
        self.path = Path(path)
        # The caller must provide a durable isolated location, never Drive/history.
        with sqlite3.connect(self.path) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS owner (id INTEGER PRIMARY KEY CHECK(id=1), account TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS window (id INTEGER PRIMARY KEY CHECK(id=1),
                    start TEXT NOT NULL, end TEXT NOT NULL, observed TEXT NOT NULL, available INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS first_use_readback (
                    attempt TEXT PRIMARY KEY, period TEXT NOT NULL, observed TEXT NOT NULL,
                    free_seconds INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS attempts (
                    key TEXT PRIMARY KEY, period TEXT NOT NULL, shot TEXT NOT NULL,
                    provider TEXT NOT NULL, reserved INTEGER NOT NULL,
                    charged INTEGER, outcome TEXT NOT NULL,
                    UNIQUE(period, shot)
                );
            """)

    def reserve(self, shot, snapshot, *, now=None):
        key = _shot_key(shot)
        now = now or datetime.now(timezone.utc)
        if (not isinstance(snapshot, Snapshot) or snapshot.free_only is not True
                or not _identity(snapshot.account)
                or not isinstance(snapshot.period, str) or not snapshot.period
                or len(snapshot.period) > 128
                or type(snapshot.free_seconds) is not int
                or not 0 <= snapshot.free_seconds <= FREE_ACCOUNT_CAP
                or not isinstance(snapshot.observed_at, datetime)
                or snapshot.observed_at.tzinfo is None or now.tzinfo is None
                or not 0 <= (now - snapshot.observed_at).total_seconds() <= 60):
            raise Hold("unknown, stale or non-free quota")
        start, end = snapshot.window_start, snapshot.window_end
        unstarted = (snapshot.period == "unstarted" and start is None and end is None
                     and snapshot.free_seconds == FREE_ACCOUNT_CAP)
        observed = snapshot_period(snapshot.observed_at)
        if unstarted:
            # HF starts a rolling 24-hour window only when GPU is first used.
            # Reserve a single pending request without inventing a reset time.
            period = "bootstrap:" + observed
        else:
            if (not isinstance(start, datetime) or not isinstance(end, datetime)
                    or start.tzinfo is None or end.tzinfo is None
                    or end - start != timedelta(days=1)
                    or not start <= snapshot.observed_at <= now < end
                    or snapshot.period != snapshot_period(start)):
                raise Hold("unverified or inconsistent reset window")
            period = snapshot.period
            start_key, end_key = snapshot_period(start), snapshot_period(end)
        budget = PROVIDERS[shot.provider]
        attempt = sha256(f"{snapshot.account}|{period}|{key}".encode()).hexdigest()
        with sqlite3.connect(self.path, timeout=10) as db:
            db.execute("BEGIN IMMEDIATE")
            owner = db.execute("SELECT account FROM owner WHERE id=1").fetchone()
            if owner and owner[0] != snapshot.account:
                raise Hold("account switching forbidden")
            if db.execute("SELECT 1 FROM attempts WHERE outcome='pending'").fetchone():
                raise Hold("unreconciled attempt")
            window = db.execute("SELECT start,end,observed,available FROM window WHERE id=1").fetchone()
            available = snapshot.free_seconds
            if unstarted:
                if window and snapshot.observed_at < datetime.fromisoformat(window[1]):
                    raise Hold("unstarted quota contradicts active window")
                if not window and db.execute("SELECT 1 FROM attempts").fetchone():
                    raise Hold("legacy ledger requires reconciliation")
                db.execute("INSERT OR IGNORE INTO owner VALUES(1,?)", (snapshot.account,))
                db.execute("INSERT INTO attempts VALUES(?,?,?,?,?,NULL,'pending')",
                           (attempt, period, key, shot.provider, budget))
                return attempt
            if window:
                old_start, old_end, old_observed, old_available = window
                if snapshot.observed_at <= datetime.fromisoformat(old_observed):
                    raise Hold("replayed or out-of-order balance")
                if start_key == old_start:
                    if end_key != old_end:
                        raise Hold("window relabeling")
                    available = min(available, old_available)
                elif start < datetime.fromisoformat(old_end):
                    raise Hold("overlapping or rolled back reset")
            elif db.execute("SELECT 1 FROM attempts").fetchone():
                raise Hold("legacy ledger requires reconciliation")
            if db.execute("SELECT 1 FROM attempts WHERE period=? AND shot=?",
                          (snapshot.period, key)).fetchone():
                raise Hold("duplicate shot")
            count, total = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(charged),0) FROM attempts WHERE period=?",
                (snapshot.period,)).fetchone()
            if count >= DAILY_ATTEMPTS or budget > min(available, FREE_ACCOUNT_CAP - total):
                raise Hold("daily limit or insufficient quota")
            db.execute("INSERT OR IGNORE INTO owner VALUES(1,?)", (snapshot.account,))
            db.execute("INSERT OR REPLACE INTO window VALUES(1,?,?,?,?)",
                       (start_key, end_key, observed, available - budget))
            db.execute("INSERT INTO attempts VALUES(?,?,?,?,?,NULL,'pending')",
                       (attempt, snapshot.period, key, shot.provider, budget))
        return attempt

    def bind_first_use(self, attempt, snapshot, *, now=None):
        """Bind a pending first-use reservation to a subsequently observed HF window.

        Binding is not a receipt and leaves the attempt pending. A caller must
        authenticate the observations and reconcile the terminal provider outcome.
        """
        now = now or datetime.now(timezone.utc)
        if not isinstance(snapshot, Snapshot) or snapshot.free_only is not True:
            raise Hold("unverified first-use evidence")
        start, end, observed = snapshot.window_start, snapshot.window_end, snapshot.observed_at
        if (not all(isinstance(t, datetime) and t.tzinfo is not None for t in (start,end,observed,now))
                or end-start != timedelta(days=1) or snapshot.period != snapshot_period(start)
                or not start <= observed <= now < end or not 0 <= (now-observed).total_seconds() <= 60
                or type(snapshot.free_seconds) is not int or not 0 <= snapshot.free_seconds < FREE_ACCOUNT_CAP):
            raise Hold("first-use window not established")
        with sqlite3.connect(self.path, timeout=10) as db:
            db.execute("BEGIN IMMEDIATE")
            owner = db.execute("SELECT account FROM owner WHERE id=1").fetchone()
            row = db.execute("SELECT period,reserved,outcome FROM attempts WHERE key=?", (attempt,)).fetchone()
            if not owner or owner[0] != snapshot.account or not row or row[2] != "pending" or not row[0].startswith("bootstrap:"):
                raise Hold("unknown first-use reservation")
            initial = datetime.fromisoformat(row[0].removeprefix("bootstrap:"))
            old = db.execute("SELECT end FROM window WHERE id=1").fetchone()
            if start < initial or (old and start < datetime.fromisoformat(old[0])):
                raise Hold("first-use reset precedes reservation")
            available = min(snapshot.free_seconds, FREE_ACCOUNT_CAP-row[1])
            db.execute("INSERT OR REPLACE INTO window VALUES(1,?,?,?,?)",
                       (snapshot.period,snapshot_period(end),snapshot_period(observed),available))
            db.execute("UPDATE attempts SET period=? WHERE key=?", (snapshot.period,attempt))
            db.execute("INSERT INTO first_use_readback VALUES(?,?,?,?)",
                       (attempt,snapshot.period,snapshot_period(observed),snapshot.free_seconds))

    def settle(self, attempt, *, charged_seconds, final_outcome, verified_receipt,
               verified_post_charge_readback=False):
        """Only accept explicit final quota evidence. Uncertain outcomes stay pending.

        This mock boundary trusts its caller; a live implementation must verify
        receipt provenance and actual provider billing before calling it.
        A first-use observation needs separate confirmation that the matched
        terminal charge was already included in that observation.
        """
        if (verified_receipt is not True or type(charged_seconds) is not int
                or not 0 <= charged_seconds <= FREE_ACCOUNT_CAP
                or final_outcome not in {"completed", "failed"}):
            raise Hold("unverified outcome")
        with sqlite3.connect(self.path, timeout=10) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT outcome,reserved,period FROM attempts WHERE key=?", (attempt,)).fetchone()
            if not row or row[0] != "pending":
                raise Hold("unknown or settled receipt")
            if not db.execute("SELECT 1 FROM window WHERE start=?", (row[2],)).fetchone():
                raise Hold("receipt window missing")
            bound = db.execute("SELECT period,observed,free_seconds FROM first_use_readback WHERE attempt=?",
                               (attempt,)).fetchone()
            if bound:
                window = db.execute("SELECT start,observed FROM window WHERE id=1").fetchone()
                if (verified_post_charge_readback is not True or tuple(bound[:2]) != tuple(window)
                        or bound[2] > FREE_ACCOUNT_CAP - charged_seconds):
                    raise Hold("first-use charge attribution uncertain")
                db.execute("UPDATE window SET available=? WHERE id=1", (bound[2],))
            else:
                if verified_post_charge_readback is not False:
                    raise Hold("no matched first-use readback")
                db.execute("UPDATE window SET available=MAX(0,available-MAX(0,?-?)) WHERE id=1",
                           (charged_seconds, row[1]))
            db.execute("UPDATE attempts SET charged=?,outcome=? WHERE key=?",
                       (charged_seconds, final_outcome, attempt))


WAN_SPACE = "https://huggingface.co/spaces/zerogpu-aoti/wan2-2-fp8da-aoti-faster"
WAN_MODEL = "Wan-AI/Wan2.2-I2V-A14B-Diffusers"


def wan_review_plan(shot, *, prompt, reference_bytes, reference_sha256,
                    rights_cleared, external_processing_allowed, seed=42):
    """Build a review-only plan for a four-second shot, never submit it."""
    _shot_key(shot)
    if shot.provider != "wan" or not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 1000:
        raise Hold("invalid Wan prompt")
    if (rights_cleared is not True or external_processing_allowed is not True
            or not isinstance(reference_bytes, bytes) or not 0 < len(reference_bytes) <= 8 * 1024 * 1024
            or not _identity(reference_sha256)
            or sha256(reference_bytes).hexdigest() != reference_sha256):
        raise Hold("missing or uncleared reference")
    if type(seed) is not int or not 0 <= seed <= 2147483647:
        raise Hold("invalid seed")
    # The planned reference is a locally decodable portrait PNG. Full source
    # provenance and authorization remain the caller's responsibility.
    if not reference_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Hold("reference must be a PNG")
    with tempfile.TemporaryDirectory() as directory:
        image = Path(directory)/"reference.png"
        image.write_bytes(reference_bytes)
        try:
            info = json.loads(subprocess.check_output(
                ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                 "-f", "png_pipe", "-i", str(image), "-show_entries",
                 "stream=codec_name,width,height", "-of", "json"], timeout=10))
            tracks = info["streams"]
            if len(tracks) != 1:
                raise Hold("invalid reference")
            w, h = tracks[0]["width"], tracks[0]["height"]
            if (tracks[0]["codec_name"] != "png" or not 480 <= w <= 1080
                    or not 832 <= h <= 1920 or abs(w/h - 9/16) > 0.02):
                raise Hold("reference must be portrait")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror",
                            "-protocol_whitelist", "file", "-f", "png_pipe", "-i", str(image),
                            "-frames:v", "1", "-f", "null", "-"],
                           check=True, capture_output=True, timeout=10)
        except (OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            raise Hold("reference could not be decoded") from exc
    return dict(story_id=shot.story_id, beat=shot.beat, provider="wan", space=WAN_SPACE,
                model=WAN_MODEL, reference_sha256=reference_sha256, prompt=prompt,
                steps=4, duration_seconds=4.0, seed=seed, randomize_seed=False,
                expected_native=[480, 832], crop=[468, 832], export=[1080, 1920],
                budget_estimate=PROVIDERS["wan"], review_required=True,
                rights_approved=False, visual_match_verified=False, publishable=False)


def verify_wan_native(path):
    """Check native portrait geometry, duration, decode and motion before cropping."""
    local = ["-v", "error", "-protocol_whitelist", "file", "-f", "mov", "-i", str(path)]
    info = json.loads(subprocess.check_output(
        ["ffprobe", *local, "-show_entries", "stream=codec_type,width,height,duration,avg_frame_rate",
         "-of", "json"], timeout=15))
    tracks = [t for t in info["streams"] if t.get("codec_type") == "video"]
    if len(tracks) != 1:
        raise Hold("expected one video track")
    t = tracks[0]
    if ((t.get("width"), t.get("height")) != (480, 832)
            or t.get("avg_frame_rate") != "16/1" or not 3.6 <= float(t["duration"]) <= 4.4):
        raise Hold("unexpected native video format")
    buf = subprocess.check_output(
        ["ffmpeg", "-nostdin", "-xerror", *local, "-t", "4.4", "-vf", "fps=4,scale=36:64,format=gray",
         "-frames:v", "18", "-f", "rawvideo", "-"], timeout=20)
    n = 36 * 64
    frames = [buf[i:i+n] for i in range(0, len(buf), n)]
    if any(len(f) != n for f in frames):
        raise Hold("incomplete decoded frame")
    change = [sum(abs(x-y) for x,y in zip(a,b))/n for a,b in zip(frames,frames[1:])]
    if len(frames) < 14 or sum(v > 1 for v in change) < 5 or max(change[-4:]) < 1:
        raise Hold("insufficient motion")
    return float(t["duration"])
