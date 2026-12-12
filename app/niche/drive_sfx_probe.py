"""Read-only SFX catalogue discovery and checksum probe, not a production selector."""
from __future__ import annotations

from collections import defaultdict
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile

import httpx
from .spooky_drive_probe import BASE, children, authenticate_service_account, download

ROOT_ID = "1yB-bQjtZzrHRjUKq2d8bXoow4QcOG0Bi"
FOLDER = "application/vnd.google-apps.folder"
AUDIO = {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave", "audio/mpeg"}
MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_AUDIO_BYTES = 20 * 1024 * 1024


def _bounded_children(client, folder, limit=500):
    rows = []
    for item in children(client, folder):
        rows.append(item)
        if len(rows) > limit:
            raise RuntimeError("SFX folder item limit exceeded")
    return rows


def _unique_named(rows, name, folder=False):
    matches = [e for e in rows if e.get("name") == name and
               (e.get("mimeType") == FOLDER) == folder]
    if len(matches) != 1:
        raise RuntimeError("Missing or ambiguous SFX entry: " + name)
    return matches[0]


def _safe_path(value, *, kit):
    if not isinstance(value, str) or "\\" in value:
        raise ValueError("Invalid SFX catalogue path")
    path = PurePosixPath(value)
    parts = path.parts
    if path.is_absolute() or ".." in parts or (kit and (len(parts) != 3 or parts[0] != "sounds")) or (not kit and len(parts) != 2):
        raise ValueError("Invalid SFX catalogue path")
    category, name = parts[-2:]
    if not re.fullmatch(r"[a-z0-9-]+", category) or not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:wav|mp3)", name, re.I):
        raise ValueError("Invalid SFX category or filename")
    return category, name


def catalogue_rows(kit, starter):
    if kit.get("license") != "CC0-1.0" or not isinstance(kit.get("sounds"), list):
        raise ValueError("Unexpected kit catalogue")
    if starter.get("format_version") != 1 or not isinstance(starter.get("assets"), list):
        raise ValueError("Unexpected starter manifest")
    rows = []
    for source, entries, field in (("wyzowl", kit["sounds"], "file"),
                                   ("starter", starter["assets"], "path")):
        if len(entries) > 1000:
            raise ValueError("SFX catalogue limit exceeded")
        seen = set()
        for entry in entries:
            key = _safe_path(entry.get(field), kit=source == "wyzowl")
            digest = entry.get("sha256")
            if entry.get("category") != key[0] or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest) or key in seen:
                raise ValueError("Invalid or duplicate SFX catalogue entry")
            seen.add(key)
            rows.append(dict(source=source, category=key[0], name=key[1], expected_sha256=digest,
                             metadata=entry, rights_status="review_required"))
    return rows


def match_catalogues(rows, inventory):
    by_key = defaultdict(dict)
    for entry in inventory:
        by_key[(entry["category"], entry["name"])][entry["id"]] = entry
    result = []
    for row in rows:
        matches = list(by_key[(row["category"], row["name"])].values())
        status = "matched" if len(matches) == 1 else "missing" if not matches else "ambiguous"
        result.append(dict(row, status=status, entry=matches[0] if status == "matched" else None,
                           candidate_ids=sorted(e["id"] for e in matches)))
    # A Drive file cannot satisfy different catalogue identities automatically.
    by_id = defaultdict(list)
    for row in result:
        if row["entry"]:
            by_id[row["entry"]["id"]].append(row)
    for group in by_id.values():
        if len(group) > 1:
            for row in group:
                row.update(status="ambiguous", entry=None)
    return result


def _read_json(client, entry, path):
    if not 0 < int(entry.get("size") or 0) <= MAX_METADATA_BYTES:
        raise RuntimeError("SFX metadata size outside limit")
    download(client, entry, path)
    return json.loads(path.read_text(encoding="utf-8"))


def _audio_inventory(client, sounds):
    inventory = []
    for folder in _bounded_children(client, sounds, limit=60):
        if folder.get("mimeType") != FOLDER:
            continue
        for item in _bounded_children(client, folder["id"]):
            if item.get("mimeType") in AUDIO and 0 < int(item.get("size") or 0) <= MAX_AUDIO_BYTES:
                inventory.append(dict(item, category=folder["name"], folder_id=folder["id"]))
                if len(inventory) > 1200:
                    raise RuntimeError("SFX inventory limit exceeded")
    return inventory


def verify_audio(client, row, target):
    entry = row["entry"]
    if entry is None:
        raise RuntimeError("Cannot download unmatched SFX")
    actual = download(client, entry, target)
    if actual != row["expected_sha256"]:
        target.unlink(missing_ok=True)
        raise RuntimeError("SFX SHA-256 differs from catalogue")
    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(target)],
        check=True, capture_output=True, text=True, timeout=20).stdout)
    streams = info.get("streams", [])
    seconds = float(info["format"]["duration"])
    if not streams or any(s["codec_type"] != "audio" for s in streams) or not 0 < seconds <= 120:
        raise RuntimeError("Invalid SFX audio stream or duration")
    return dict(source=row["source"], name=row["name"], drive_id=entry["id"], sha256=actual,
                seconds=seconds, sample_rate=streams[0].get("sample_rate"), file=target.name,
                download_verified=True, rights_approved=False)


def run(out, root=ROOT_ID):
    if root != ROOT_ID:
        raise ValueError("Unapproved SFX root")
    out.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client, tempfile.TemporaryDirectory() as tmp:
        authenticate_service_account(client)
        entries = _bounded_children(client, root)
        sounds = _unique_named(entries, "sounds", folder=True)
        kit = _read_json(client, _unique_named(entries, "sounds.json"), Path(tmp)/"kit.json")
        starter = _read_json(client, _unique_named(entries, "manifest.json"), Path(tmp)/"starter.json")
        inventory = _audio_inventory(client, sounds["id"])
        rows = match_catalogues(catalogue_rows(kit, starter), inventory)
        report = dict(review_only=True, publication=False, root_id=root, inventory_count=len({e["id"] for e in inventory}),
                      sources={}, verified_samples=[])
        for source in ("wyzowl", "starter"):
            group = [row for row in rows if row["source"] == source]
            report["sources"][source] = dict(catalogued=len(group), matched=sum(r["status"]=="matched" for r in group),
                missing=[r["name"] for r in group if r["status"]=="missing"],
                ambiguous=[r["name"] for r in group if r["status"]=="ambiguous"])
        (out/"catalogue.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
        (out/"report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        for source in ("wyzowl", "starter"):
            group = [r for r in rows if r["source"] == source and r["status"]=="matched"]
            if not group:
                raise RuntimeError("No unambiguous SFX from " + source)
            row = min(group, key=lambda r: (int(r["entry"]["size"]), r["name"]))
            target = out / (source + "-sample" + Path(row["name"]).suffix)
            report["verified_samples"].append(verify_audio(client, row, target))
            (out/"report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2), flush=True)
        if any(s["missing"] or s["ambiguous"] for s in report["sources"].values()):
            raise RuntimeError("SFX catalogue contains unresolved entries; inspect report")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    run(args.out, os.environ.get("SFX_DRIVE_ROOT_ID") or ROOT_ID)
