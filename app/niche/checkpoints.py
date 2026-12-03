"""Small local checkpoint store. No AI, network, or background threads.

A hit means matching inputs/version and unchanged files, not factual correctness.
Callers must perform their stage-specific verification before recording success.
Single writer per checkpoint directory; cross-run persistence is not provided here.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class CheckpointStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, stage):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", stage):
            raise ValueError("Invalid checkpoint stage")
        return self.root / (stage + ".json")

    def save(self, stage, *, inputs, version, outputs):
        """Commit only after the caller has successfully validated its outputs."""
        target = self._path(stage)
        if not version:
            raise ValueError("Stage implementation version required")
        files = {}
        for path in outputs:
            path = Path(path).resolve(strict=True)
            if not path.is_file() or path.stat().st_size <= 0:
                raise ValueError("Expected nonempty output file")
            files[str(path)] = file_digest(path)
        if not files:
            raise ValueError("Expected at least one output")
        record = {"schema": 1, "stage": stage, "version": version,
                  "inputs": fingerprint(inputs), "outputs": files}
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                             dir=self.root, delete=False) as stream:
                temp = Path(stream.name)
                json.dump(record, stream, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, target)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return fingerprint(record)

    def load(self, stage, *, inputs, version):
        """Return a record only if the complete local output set still matches."""
        target = self._path(stage)
        try:
            record = json.loads(target.read_text(encoding="utf-8"))
            if (record["schema"] != 1 or record["stage"] != stage
                    or record["version"] != version
                    or record["inputs"] != fingerprint(inputs)):
                return None
            files = record["outputs"]
            if not isinstance(files, dict) or not files:
                return None
            for path, expected in files.items():
                if not Path(path).is_file() or file_digest(path) != expected:
                    return None
            return record
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def invalidate(self, stage):
        """Discard metadata only; never delete a media output."""
        self._path(stage).unlink(missing_ok=True)
