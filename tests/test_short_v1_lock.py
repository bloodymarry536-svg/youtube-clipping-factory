"""Protect the exact accepted voice, CTA, audio and acquisition implementation."""
import hashlib
import json
from pathlib import Path


def test_short_v1_locked_files():
    root=Path(__file__).resolve().parents[1]
    config=json.loads((root/"docs/short-v1-lock.json").read_text())
    for name,expected in config["locked_git_blob_sha1"].items():
        data=(root/name).read_bytes()
        digest=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        assert digest==expected, f"Locked baseline changed: {name}. Obtain explicit approval and version the baseline."
