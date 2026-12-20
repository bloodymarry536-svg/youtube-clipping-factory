"""Offline, review-only scene-gap pilot. No publishing or production imports."""
from dataclasses import dataclass
from math import isfinite
from re import fullmatch
from urllib.parse import urlsplit

MAX_QUERIES = 3
MAX_PREVIEWS = 3
MAX_BYTES = 12 * 1024 * 1024


@dataclass(frozen=True)
class Gap:
    key: str
    subject: str
    action: str
    setting: str
    emotion: str
    camera: str
    continuity: str
    seconds: float
    critical: bool = True
    gameplay: bool = True


@dataclass(frozen=True)
class Rights:
    creator: str
    source: str
    asset_id: str
    dated_evidence: str
    download: bool
    storage: bool
    edit: bool
    monetize: bool
    audio: bool
    credit: str

    def eligible(self):
        return (all((self.creator, self.asset_id, self.dated_evidence,
                     self.credit)) and https_allowed(self.source, {"www.pexels.com",
                         "pexels.com"}) and all((self.download, self.storage,
                         self.edit, self.monetize, self.audio)))


def https_allowed(url, hosts):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None, 443))
    except ValueError:
        return False


@dataclass(frozen=True)
class Review:
    gap_key: str
    sha256: str
    start: float
    end: float
    duration: float
    frames: tuple
    subject: bool
    action: bool
    setting: bool
    continuity: bool
    style: bool
    portrait: bool
    watermark_free: bool
    motion: bool
    neighbors_played: bool
    reviewer: str
    notes: str

    def eligible(self, gap):
        times = (self.start, self.end, self.duration, *self.frames)
        return (self.gap_key == gap.key and
                bool(fullmatch(r"[0-9a-f]{64}", self.sha256)) and
                all(isfinite(t) for t in times) and
                0 <= self.start < self.end <= self.duration and
                self.end - self.start >= gap.seconds and
                len(self.frames) >= 3 and
                self.start <= self.frames[0] < self.frames[-1] <= self.end and
                all(a < b for a, b in zip(self.frames, self.frames[1:])) and
                bool(self.reviewer.strip() and self.notes.strip()) and
                all((self.subject, self.action, self.setting, self.continuity,
                     self.style, self.portrait, self.watermark_free, self.motion,
                     self.neighbors_played)))


def search_one(gap, queries, search, *, approved=False, free_calls=None):
    """Injected search only. No network client, download, or paid fallback.
    Caller must supply short generic queries and an independently verified quota.
    """
    if gap.gameplay:
        return [], 0, "authorized gameplay capture required"
    if not approved or not isinstance(free_calls, int) or free_calls < 1:
        return [], 0, "provider approval/free quota missing"
    unique = list(dict.fromkeys(q.strip() for q in queries if q.strip()))
    if any(len(q) > 80 or len(q.split()) > 8 for q in unique):
        raise ValueError("generic short queries only")
    rows, seen, calls = [], set(), 0
    for query in unique[:min(MAX_QUERIES, free_calls)]:
        calls += 1
        try:
            candidates = search(query)
        except (TimeoutError, OSError):
            return rows, calls, "provider unavailable; stop"
        for item in candidates:
            asset = str(item.get("id", ""))
            if asset and asset not in seen:
                seen.add(asset)
                rows.append(item)
            if len(rows) >= MAX_PREVIEWS:
                return rows, calls, "review candidates only"
    return rows, calls, "review candidates only"


def accept(gap, rights, review, seen_hashes):
    """Manual evidence gate, not computer vision. No automatic rights claims."""
    return (rights.eligible() and review.eligible(gap) and
            review.sha256 not in seen_hashes)


def metrics(original_gaps, accepted, verified_new, critical_wrong,
            lost_good, rights_complete, cost):
    if min(original_gaps, accepted, verified_new, critical_wrong, lost_good) < 0:
        raise ValueError("negative count")
    if verified_new > min(original_gaps, accepted) or critical_wrong > accepted:
        raise ValueError("inconsistent count")
    return {
        "new_coverage": verified_new / original_gaps if original_gaps else None,
        "critical_wrong_rate": critical_wrong / accepted if accepted else None,
        "advance": bool(verified_new >= 1 and critical_wrong == 0 and
                        lost_good == 0 and rights_complete and cost == 0),
    }


def inspect_preview(url, rights, prior, *, opener=None):
    """Inspect one permitted preview in a temporary directory. Never retain media."""
    import hashlib
    import json
    import subprocess
    import tempfile
    import time
    from pathlib import Path
    from urllib.request import HTTPRedirectHandler, build_opener

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    if not rights.eligible() or not https_allowed(url, {"videos.pexels.com"}):
        raise ValueError("unapproved preview")
    deadline = time.monotonic() + 20
    read_url = opener or build_opener(NoRedirect()).open
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "sample.mp4"
        with read_url(url, timeout=8) as response, path.open("wb") as output:
            while True:
                chunk = response.read(65536)
                if time.monotonic() >= deadline or output.tell() + len(chunk) > MAX_BYTES:
                    raise ValueError("preview budget exceeded")
                if not chunk:
                    break
                output.write(chunk)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in prior:
            raise ValueError("duplicate file")
        flags = ["-v", "error", "-protocol_whitelist", "file", "-f", "mov"]
        info = json.loads(subprocess.check_output(
            ["ffprobe", *flags, "-select_streams", "v:0", "-show_entries",
             "stream=width,height,duration", "-of", "json", str(path)], timeout=5))
        stream = info["streams"][0]
        width, height = stream["width"], stream["height"]
        length = float(stream["duration"])
        if not (540 <= width < height <= 4096 and 3 <= length <= 120):
            raise ValueError("unsuitable portrait preview")
        pixels = subprocess.check_output(
            ["ffmpeg", *flags, "-i", str(path), "-an", "-vf",
             "fps=2,scale=9:8,format=gray", "-frames:v", "16",
             "-f", "rawvideo", "-"], timeout=12)
        signature = []
        for pos in range(0, len(pixels), 72):
            frame = pixels[pos:pos+72]
            signature.append(sum((frame[y*9+x] > frame[y*9+x+1]) << (8*y+x)
                                 for y in range(8) for x in range(8)))
        if len(signature) < 3 or len(set(signature)) < 3:
            raise ValueError("insufficient distinct frames")
        for other in prior.values():
            pairs = list(zip(signature, other))
            if pairs and sum(bin(a ^ b).count("1") for a, b in pairs) <= 5*len(pairs):
                raise ValueError("possible visual duplicate")
        prior[digest] = signature
        return {"sha256": digest, "bytes": path.stat().st_size,
                "seconds": length, "source": rights.source, "asset": rights.asset_id,
                "credit": rights.credit, "status": "manual review required"}


def screen_candidates(beat, required, observations):
    """Compare filename ranking with manually observed cues. Never clear a clip."""
    from re import findall

    def words(value):
        return set(findall(r"[a-z]+", value.lower()))

    terms = set(required)
    if not terms or any(not isinstance(t, str) or not t.strip() for t in terms):
        raise ValueError("explicit visual cues required")
    query = terms | words(" ".join(beat[k] for k in ("subject", "action", "setting")))
    ranked = sorted(observations, key=lambda name: (-len(words(name) & query), name))
    matching = [name for name in ranked if terms.issubset(observations[name])]
    return {"keyword": next((n for n in ranked if words(n) & query), None),
            "review": matching, "status": "inspect sequence" if matching else "hold"}


def storyboard_gaps(story, *, inventory_complete=False):
    """Return review-only critical gaps and unresolved keys in narration order.

    Indexing accepts expanded storyboards. This never authorizes a Wan job.
    Estimates are for planning only. Searches require measured timing.
    """
    sid = story["id"]
    if not isinstance(sid, str) or not fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", sid):
        raise ValueError("Invalid story ID")
    beats = story["beats"]
    if not isinstance(beats, list) or not beats:
        raise ValueError("Missing storyboard")
    gaps, pending = [], []
    for index, beat in enumerate(beats, 1):
        if type(beat["index"]) is not int or beat["index"] != index:
            raise ValueError("Storyboard must have consecutive beat indices")
        key = f"{sid}:{index}"
        fields = ("subject", "action", "setting", "emotion", "camera", "continuity")
        values = [beat.get(field) for field in fields]
        if not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError(f"Incomplete direction for {key}")
        status = beat.get("status", "uncertain")
        if type(beat["critical"]) is not bool or status not in ("covered", "missing", "uncertain"):
            raise ValueError(f"Invalid coverage for {key}")
        if not beat["critical"]:
            continue
        seconds = beat.get("seconds_measured")
        timed = type(seconds) in (int, float) and 0 < seconds <= 165 and isfinite(seconds)
        if status == "missing" and inventory_complete is True and timed:
            gaps.append(Gap(key, *values, seconds))
        elif status != "covered" or not timed or beat.get("playback_verified") is not True:
            pending.append(key)
    return gaps, pending
