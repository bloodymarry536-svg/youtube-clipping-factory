"""Persistent, content-addressed index for local and approved Drive media.

This module is intentionally not wired into the locked production pipeline. SHA-256
is the content identity; filesystem metadata is only a cheap diagnostic hint. Rights
and visual review remain per-location/provenance decisions and fail closed.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from PIL import Image

from app.drive_media import eligible_media
from app.niche.broll_catalogue import probe_clip
from app.niche.checkpoints import file_digest
from app.niche.local_visual_director import _concepts
from app.niche.visual_review import samples, signatures, near_duplicate

log = logging.getLogger(__name__)
SCHEMA = 2
MAX_SHORTLIST = 12
MAX_DRIVE_DOWNLOADS = 3
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _new_index():
    return {"schema": SCHEMA, "records": {}}


def _cached_signatures(record):
    """Decode color-aware signatures. Old hash-only records are resampled once."""
    try:
        return [(int(value, 16), Image.frombytes("RGB", (16, 16), bytes.fromhex(color)))
                for value, color in record.get("frame_signatures", [])]
    except (ValueError, TypeError):
        return []


def _valid_record(digest, record):
    if not _SHA256.fullmatch(digest) or not isinstance(record, dict):
        return False
    if record.get("sha256") != digest or not isinstance(record.get("locations"), list):
        return False
    if not isinstance(record.get("review"), dict) or not isinstance(record.get("usage"), list):
        return False
    for location in record["locations"]:
        if not isinstance(location, dict) or location.get("kind") not in {"local", "drive"}:
            return False
        if location.get("rights_status") not in {"unverified", "approved", "excluded"}:
            return False
    return True


def _valid_index(data):
    return (isinstance(data, dict) and data.get("schema") == SCHEMA
            and isinstance(data.get("records"), dict)
            and all(_valid_record(k, v) for k, v in data["records"].items()))


class UnifiedMediaIndex:
    """One atomic JSON catalogue, keyed by exact content SHA-256."""

    def __init__(self, path):
        self.path = Path(path)
        self.data = self.load()
        self.analysis_counts = {"ffprobe": 0, "frames": 0, "near_duplicate_pairs": 0}

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if _valid_index(data):
                return data
            log.warning("Invalid unified media index; starting with empty cache")
        except (OSError, ValueError, TypeError):
            if self.path.exists():
                log.warning("Unreadable unified media index; starting with empty cache")
        return _new_index()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent,
                                             prefix=self.path.name + ".", suffix=".tmp",
                                             delete=False) as stream:
                temp_name = stream.name
                json.dump(self.data, stream, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.path)
            temp_name = None
            try:
                fd = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except OSError:
                # Some platforms/filesystems do not support directory fsync.
                pass
        finally:
            if temp_name:
                Path(temp_name).unlink(missing_ok=True)

    def _record(self, digest):
        return self.data["records"].setdefault(digest, {
            "sha256": digest, "description": None, "concepts": [],
            "duration_s": None, "width": None, "height": None,
            "has_audio": None, "frame_signatures": [], "action_windows": [],
            "review": {"status": "pending", "description": None, "concepts": [],
                       "action_windows": [], "reviewer": None, "reviewed_at": None},
            "locations": [], "usage": [],
        })

    @staticmethod
    def _stat_hint(path):
        stat = path.stat()
        return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}

    def refresh_local(self, paths):
        """Refresh locations; hash every file, probing only unseen content hashes."""
        touched = set()
        for raw in paths:
            path = Path(raw)
            if path.is_symlink() or not path.is_file():
                continue
            try:
                hint = self._stat_hint(path)
                digest = file_digest(path)
            except OSError:
                continue
            for old_digest, old in self.data["records"].items():
                if old_digest != digest:
                    old["locations"] = [x for x in old["locations"] if not (x.get("kind") == "local" and x.get("path") == str(path.resolve()))]
            record = self._record(digest)
            locations = record["locations"]
            location = next((x for x in locations
                             if x.get("kind") == "local" and x.get("path") == str(path.resolve())), None)
            if location is None:
                location = {"kind": "local", "path": str(path.resolve()),
                            "rights_status": "unverified", "provenance": None}
                locations.append(location)
            location.update(hint)
            touched.add(digest)
            if record.get("duration_s") is None:
                self.analysis_counts["ffprobe"] += 1
                try:
                    props = probe_clip(path)
                except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                    location["rights_status"] = "unverified"
                    continue
                record.update({"duration_s": props["duration_s"], "width": props["width"],
                               "height": props["height"], "has_audio": props["has_audio"]})
                record["codec"] = props.get("codec")
        self.save()
        return len(touched)

    def refresh_drive(self, drive, registry):
        """Merge only eligible inventory entries with explicit human approvals."""
        if not isinstance(registry, dict) or registry.get("schema") != 1:
            raise ValueError("Unsupported Drive review registry")
        approvals = {}
        for row in registry.get("entries", []):
            key = (row.get("provenance_id"), row.get("sha256"))
            if key in approvals:
                raise ValueError("Duplicate Drive review identity")
            approvals[key] = row
        items = drive.inventory()
        for record in self.data["records"].values():
            record["locations"] = [x for x in record["locations"] if x.get("kind") != "drive"]
        added = 0
        for item in items:
            if not eligible_media(item):
                continue
            digest = item.get("sha256Checksum")
            provenance = (item.get("appProperties") or {}).get("provenance_id")
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                continue
            approval = approvals.get((provenance, digest), {})
            # Never turn review metadata into legal approval. Require both explicit
            # human review flags and retain approval on this exact Drive provenance.
            rights = approval.get("status") == "approved" and approval.get("rights_reviewed") is True
            visual = approval.get("status") == "approved" and approval.get("visual_reviewed") is True
            record = self._record(digest)
            existing = next((x for x in record["locations"]
                             if x.get("kind") == "drive" and x.get("id") == item.get("id")), None)
            if existing is None:
                existing = {"kind": "drive", "id": str(item["id"]),
                            "rights_status": "unverified", "provenance": provenance}
                record["locations"].append(existing)
                added += 1
            existing.update({"provenance": provenance, "rights_status":
                             "excluded" if approval.get("excluded") is True else
                             "approved" if rights and visual else "unverified",
                             "item": item})
            if rights and visual and approval.get("excluded") is not True:
                try:
                    self._apply_review(record, approval, reviewer="drive_registry")
                    existing["review"] = dict(record["review"])
                except ValueError:
                    existing["rights_status"] = "unverified"
        self.save()
        return added

    @staticmethod
    def _valid_windows(windows, duration):
        if not isinstance(windows, list):
            return False
        if not windows:
            return True
        if type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0:
            return False
        for window in windows:
            if not isinstance(window, (list, tuple)) or len(window) != 2:
                return False
            start, end = window
            if any(type(v) not in (int, float) or not math.isfinite(v) for v in (start, end)):
                return False
            if not 0 <= start < end <= duration:
                return False
        return True

    @staticmethod
    def _apply_review(record, review, *, reviewer):
        """Apply explicitly supplied human review. This is never called by analysis."""
        concepts = review.get("concepts")
        description = review.get("description")
        windows = review.get("action_windows", [])
        if (review.get("excluded") is True or not isinstance(description, str) or not description.strip()
                or not isinstance(concepts, list) or not concepts
                or not all(isinstance(x, str) for x in concepts)
                or not UnifiedMediaIndex._valid_windows(windows, record.get("duration_s"))):
            raise ValueError("Invalid human media review")
        record["review"] = {"status": "approved", "description": description.strip(),
                            "concepts": sorted(set(concepts)), "action_windows": windows,
                            "reviewer": reviewer, "reviewed_at": time.time()}
        record["description"] = description.strip()
        record["concepts"] = sorted(set(concepts))
        record["action_windows"] = windows

    def review_local(self, path, *, description, concepts, action_windows=(),
                     reviewer, rights_approved=False, excluded=False):
        """Record an operator's review against exact bytes; approval never inferred."""
        path = Path(path)
        digest = file_digest(path)
        record = self._record(digest)
        if excluded or not rights_approved:
            local = next((x for x in record["locations"] if x.get("kind") == "local"
                          and x.get("path") == str(path.resolve())), None)
            if local:
                local["rights_status"] = "excluded" if excluded else "unverified"
                local.pop("review", None)
            self.save()
            return digest
        local = next((x for x in record["locations"] if x.get("kind") == "local"
                      and x.get("path") == str(path.resolve())), None)
        if local is None:
            raise ValueError("Refresh local asset before recording review")
        if record.get("duration_s") is None:
            raise ValueError("Validate media before recording review")
        self._apply_review(record, {"description": description, "concepts": list(concepts),
                                    "action_windows": list(action_windows)}, reviewer=reviewer)
        local["rights_status"] = "approved"
        local["provenance"] = "operator_review"
        local["review"] = dict(record["review"])
        self.save()
        return digest

    @staticmethod
    def _technical_score(record):
        width, height = record.get("width") or 0, record.get("height") or 0
        duration = record.get("duration_s") or 0
        # Favor useful resolution and a practical clip duration; file size is not ranked.
        resolution = min(1.0, (width * height) / (1920 * 1080))
        duration_score = 1.0 if 2 <= duration <= 30 else 0.6 if duration > 0 else 0
        return 0.65 * resolution + 0.35 * duration_score

    def retrieve(self, narration, *, limit=MAX_SHORTLIST, drive=None):
        """Return a relevance-only shortlist (0..12); never fill a quota with bad fits."""
        if type(limit) is not int or not 1 <= limit <= MAX_SHORTLIST:
            raise ValueError("Shortlist limit must be 1..12")
        wanted = _concepts(narration)
        if not wanted:
            return []
        candidates = []
        for digest, record in self.data["records"].items():
            for location in record["locations"]:
                if location.get("rights_status") != "approved" or location.get("kind") == "drive" and drive is None:
                    continue
                review = location.get("review", {})
                if review.get("status") != "approved" or not isinstance(review.get("concepts"), list):
                    continue
                if not self._valid_windows(review.get("action_windows", []), record.get("duration_s")):
                    continue
                matches = wanted & set(review["concepts"])
                if not matches:
                    continue
                usage = len(record.get("usage", []))
                action = 1.0 if review.get("action_windows") else 0.0
                score = (4.0 * len(matches) + 1.5 * action + self._technical_score(record)
                         - min(2.0, usage * 0.1))
                candidates.append((score, digest, record, location, sorted(matches)))
        candidates.sort(key=lambda x: (-x[0], x[1], str(x[3].get("path", x[3].get("id", "")))))
        shortlist = []
        seen = set()
        for candidate in candidates:
            if candidate[1] in seen:
                continue
            seen.add(candidate[1])
            shortlist.append(candidate)
            if len(shortlist) == limit:
                break

        # Expensive frame work happens only for shortlist assets. Analyzed signatures
        # are cached by digest, so warm retrieval performs no frame subprocesses.
        frame_rows = []
        result = []
        attempts = 0
        for score, digest, record, location, matches in shortlist:
            path = None
            temporary = None
            try:
                if location["kind"] == "local":
                    path = Path(location["path"])
                    if path.is_symlink() or not path.is_file() or file_digest(path) != digest:
                        location["rights_status"] = "unverified"
                        continue
                else:
                    item = location.get("item")
                    if drive is None or item is None or attempts >= MAX_DRIVE_DOWNLOADS:
                        continue
                    attempts += 1
                    data = drive.download_verified(item)
                    if hashlib.sha256(data).hexdigest() != digest:
                        continue
                    fd, temporary = tempfile.mkstemp(suffix=".mp4")
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(data)
                    path = Path(temporary)
                props = record if record.get("duration_s") else probe_clip(path)
                if not record.get("duration_s"):
                    self.analysis_counts["ffprobe"] += 1
                    record.update({k: props[k] for k in ("duration_s", "width", "height", "has_audio")})
                sig = _cached_signatures(record)
                if not sig:
                    images = samples(path, props["duration_s"])
                    sig = signatures(images)
                    self.analysis_counts["frames"] += 1
                    record["frame_signatures"] = [[f"{value:016x}", color.tobytes().hex()] for value, color in sig]
                frame_rows.append((digest, sig))
                row = {"sha256": digest, "matches": matches, "score": score, "fresh": False, "kind": location["kind"],
                       "action_windows": location["review"].get("action_windows", [])}
                row.update({"data": data} if location["kind"] == "drive" else {"path": location["path"]})
                result.append(row)
                record["usage"] = (record["usage"] + [{"at": time.time(), "narration_concepts": sorted(wanted)}])[-100:]
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                log.warning("Could not sample shortlisted asset %s", digest[:12])
            finally:
                if temporary:
                    Path(temporary).unlink(missing_ok=True)

        # Compare only the sampled, relevant shortlist; never pairwise-scan the library.
        compared = self.data.setdefault("similarity_comparisons", {})
        warnings = self.data.setdefault("similarity_warnings", {})
        for index, (left, left_signature) in enumerate(frame_rows):
            for right, right_signature in frame_rows[index + 1:]:
                key = ":".join(sorted((left, right)))
                if key in compared or key in warnings:
                    continue
                self.analysis_counts["near_duplicate_pairs"] += 1
                compared[key] = near_duplicate(left_signature, right_signature)
                if compared[key]:
                    warnings[key] = True

        self.data["similarity_comparisons"] = dict(list(compared.items())[-1800:])
        self.save()
        return result
