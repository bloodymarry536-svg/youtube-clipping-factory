from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from app.niche.free_video_preflight import Hold, ReviewLedger, Shot
from app.niche.hf_quota_evidence import read_free_quota

NOW = datetime(2026,12,22,12,tzinfo=timezone.utc)


class QuotaEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.api=Mock()
        self.factory=Mock(return_value=self.api)
        self.api.whoami.return_value={"id":"synthetic-user-id","type":"user","isPro":False}

    def evidence(self, remaining=300, reset=None, base=300, paid=0, now=NOW):
        self.api.get_zero_gpu_quota.return_value=SimpleNamespace(
            base=base,remaining=remaining,resets_at=reset,overquota_used=paid)
        return read_free_quota("synthetic-test-token",api_factory=self.factory,clock=lambda:now)

    def test_explicit_identity_and_active_reset(self):
        s=self.evidence(259.9,NOW+timedelta(hours=2))
        self.assertEqual(s.free_seconds,259)
        self.assertEqual(s.window_start,NOW-timedelta(hours=22))
        self.assertEqual(s.window_end,NOW+timedelta(hours=2))
        self.factory.assert_called_once_with(endpoint="https://huggingface.co",token="synthetic-test-token")
        self.assertNotIn("synthetic",repr(s))
        self.assertEqual(self.evidence(paid=None).free_seconds,300)
        with self.assertRaises(Hold):
            read_free_quota("",api_factory=self.factory)

    def test_paid_unknown_and_reset_boundary(self):
        for vals in ({"base":2400},{"paid":1},{"remaining":float("nan")},
                     {"remaining":200},{"reset":NOW},{"reset":NOW.replace(tzinfo=None)},
                     {"reset":NOW+timedelta(days=2)}):
            with self.subTest(vals=vals),self.assertRaises(Hold):
                self.evidence(**vals)
        self.api.whoami.return_value["isPro"]=True
        with self.assertRaises(Hold):self.evidence()

    def test_errors_redacted_and_slow_reads_held(self):
        self.api.get_zero_gpu_quota.side_effect=RuntimeError("synthetic-test-token")
        with self.assertRaises(Hold) as err:
            self.evidence()
        self.assertNotIn("synthetic-test-token",str(err.exception))
        self.api.get_zero_gpu_quota.side_effect=None
        self.api.get_zero_gpu_quota.return_value=SimpleNamespace(base=300,remaining=300,resets_at=None,overquota_used=0)
        with self.assertRaises(Hold):
            read_free_quota("synthetic-test-token",api_factory=self.factory,
                            clock=Mock(side_effect=[NOW,NOW+timedelta(seconds=61)]))

    def test_first_use_bind_and_hold_until_verified_receipt(self):
        with TemporaryDirectory() as d:
            ledger=ReviewLedger(Path(d)/"quota.db")
            initial=self.evidence()
            self.assertEqual(initial.period,"unstarted")
            shot=Shot("a"*24,1,"wan")
            attempt=ledger.reserve(shot,initial,now=NOW)
            with self.assertRaises(Hold):
                ledger.reserve(Shot("a"*24,2,"wan"),initial,now=NOW)
            with self.assertRaises(Hold):
                ledger.settle(attempt,charged_seconds=0,final_outcome="failed",verified_receipt=True)
            start=NOW+timedelta(seconds=2)
            after=start+timedelta(seconds=3)
            reset=start+timedelta(days=1)
            snapshot=self.evidence(255,reset,now=after)
            ledger.bind_first_use(attempt,snapshot,now=after)
            with self.assertRaises(Hold):
                ledger.reserve(Shot("a"*24,2,"wan"),snapshot,now=after)
            with self.assertRaises(Hold):
                ledger.settle(attempt,charged_seconds=45,final_outcome="completed",verified_receipt=False)
            ledger.settle(attempt,charged_seconds=45,final_outcome="completed",verified_receipt=True,
                          verified_post_charge_readback=True)
            later=after+timedelta(seconds=1)
            with self.assertRaises(Hold):
                ledger.reserve(shot,self.evidence(255,reset,now=later),now=later)
            with self.assertRaises(Hold):
                ledger.reserve(Shot("a"*24,2,"wan"),self.evidence(now=later),now=later)
            self.assertTrue(ledger.reserve(Shot("a"*24,2,"wan"),self.evidence(255,reset,now=later),now=later))

    def test_bound_charge_is_counted_once_after_restart(self):
        import sqlite3
        with TemporaryDirectory() as directory:
            path=Path(directory)/"quota.db"
            ledger=ReviewLedger(path)
            attempt=ledger.reserve(Shot("a"*24,1,"wan"),self.evidence(),now=NOW)
            after=NOW+timedelta(seconds=3)
            ledger.bind_first_use(attempt,self.evidence(255,NOW+timedelta(days=1),now=after),now=after)
            ledger=ReviewLedger(path)
            with self.assertRaises(Hold):
                ledger.settle(attempt,charged_seconds=45,final_outcome="completed",verified_receipt=True)
            ledger.settle(attempt,charged_seconds=45,final_outcome="completed",verified_receipt=True,
                          verified_post_charge_readback=True)
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute("SELECT available FROM window").fetchone()[0],255)
            with self.assertRaises(Hold):
                ledger.settle(attempt,charged_seconds=45,final_outcome="completed",verified_receipt=True,
                              verified_post_charge_readback=True)
