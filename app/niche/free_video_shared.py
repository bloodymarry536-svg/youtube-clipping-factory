"""Offline Git-backed compare-and-swap prototype for N11 quota coordination.

Only isolated test refs are allowed. A successfully pushed child commit is
required before returning an authorization. No GPU, network provider or
production workflow code is present. Never store credentials or media here.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

from .free_video_preflight import Hold, ReviewLedger


class SharedReviewLedger:
    def __init__(self, checkout, ref):
        if not re.fullmatch(r"refs/heads/n11-quota-test/[a-zA-Z0-9_-]{1,80}", ref):
            raise Hold("only isolated test refs supported")
        self.checkout = Path(checkout)
        self.ref = ref

    def _git(self, *args, data=None):
        try:
            return subprocess.run(["git", *args], cwd=self.checkout, input=data,
                                  capture_output=True, check=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            # A timeout may have committed; never return a reservation or retry.
            raise Hold("shared store unavailable or concurrent/ambiguous update") from exc

    def _transaction(self, method, *args, **kwargs):
        local = "refs/n11-test/" + uuid.uuid4().hex
        try:
            self._git("fetch", "--no-tags", "--no-write-fetch-head", "origin", f"{self.ref}:{local}")
            parent = self._git("rev-parse", local).decode().strip()
            raw = self._git("show", f"{parent}:quota.sqlite3")
            if not raw.startswith(b"SQLite format 3\x00"):
                raise Hold("shared ledger invalid")
            with tempfile.TemporaryDirectory() as d:
                path = Path(d)/"quota.sqlite3"
                path.write_bytes(raw)
                result = getattr(ReviewLedger(path), method)(*args, **kwargs)
                blob = self._git("hash-object", "-w", "--stdin", data=path.read_bytes()).strip()
                tree = self._git("mktree", data=b"100644 blob "+blob+b"\tquota.sqlite3\n").strip()
                child = self._git("-c", "user.name=N11 offline test",
                                  "-c", "user.email=n11-test@users.noreply.github.com",
                                  "commit-tree", tree.decode(), "-p", parent,
                                  "-m", "N11 synthetic quota transition " + uuid.uuid4().hex).decode().strip()
                # A child of an outdated parent cannot fast-forward a divergent ref.
                # The isolated state ref must never be rewound or deleted by a worker.
                self._git("push", "origin", f"{child}:{self.ref}")
                return result
        finally:
            try:
                self._git("update-ref", "-d", local)
            except Hold:
                pass

    def reserve(self, *args, **kwargs):
        return self._transaction("reserve", *args, **kwargs)

    def bind_first_use(self, *args, **kwargs):
        return self._transaction("bind_first_use", *args, **kwargs)

    def settle(self, *args, **kwargs):
        return self._transaction("settle", *args, **kwargs)
