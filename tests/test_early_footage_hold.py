import datetime
import json
import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.niche.fiction import reserve_oldest
from app.niche.fiction_retry import write_hold_batches
import hashlib


class TestFootageHold(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bank = self.root / "bank.json"
        self.rows = []
        for i in range(5):
            script = (f"In this fictional GTA story, a taxi driver notices a strange red suitcase outside garage {i}. "
                      "He follows muddy tracks to a boat at the marina near the quiet eastern end of the city. "
                      "The captain opens a suitcase and reveals the missing keys to the taxi. "
                      "The driver finally realizes his passenger had taken them to keep the engine safe.")
            self.rows.append(dict(script=script, title=f"Taxi {i}", status="waiting",
                                  id=hashlib.sha256(script.encode()).hexdigest()[:24]))
        self.bank.write_text(json.dumps(self.rows))

    def test_early_hold(self):
        before = self.bank.read_bytes()
        with patch("app.niche.drive_fiction_preview.select_candidates",
                   side_effect=RuntimeError("No distinct eligible Drive candidate for beat 2; check")):
            self.assertEqual(reserve_oldest(datetime.date.today(), history_path=self.bank,
                                            footage=[{}]*4, gap_dir=self.root), [])
        self.assertEqual(before, self.bank.read_bytes())
        worker = runpy.run_path("kaggle/wan21_t2v_worker.py")
        batches = [worker["load_requests"](p) for p in sorted(self.root.glob("review-wan-*.json"))]
        self.assertEqual([len(b) for b in batches], [4, 1])
        self.assertTrue(all(r["review_required"] and r["beat"] == 2 for b in batches for r in b))

    def test_dedupe(self):
        write_hold_batches(self.root, self.bank, [(self.rows[0]["id"], 1)] * 5)
        self.assertEqual(len(json.loads((self.root/"review-wan-1.json").read_text())["requests"]), 1)
