from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess
import unittest

from app.niche.free_video_preflight import Hold, ReviewLedger, Shot, Snapshot, snapshot_period
from app.niche.free_video_shared import SharedReviewLedger

NOW = datetime(2026,12,22,tzinfo=timezone.utc)
REF = "refs/heads/n11-quota-test/local"


def snap(free=40, now=NOW, start=NOW):
    return Snapshot("a"*64,snapshot_period(start),free,now,True,start,start+timedelta(days=1))


def shot(beat=1, provider="wan"):
    return Shot("a"*24,beat,provider)


class Regression(unittest.TestCase):
    def test_replayed_balance_and_delayed_provider_readback(self):
        with TemporaryDirectory() as d:
            ledger = ReviewLedger(Path(d)/"state")
            key = ledger.reserve(shot(),snap(),now=NOW)
            ledger.settle(key,charged_seconds=40,final_outcome="completed",verified_receipt=True)
            for snapshot in (snap(),snap(now=NOW+timedelta(seconds=1))):
                with self.assertRaises(Hold):
                    ledger.reserve(shot(2),snapshot,now=NOW+timedelta(seconds=1))

    def test_relabelled_period_and_fabricated_overlap(self):
        with TemporaryDirectory() as d:
            ledger = ReviewLedger(Path(d)/"state")
            key = ledger.reserve(shot(),snap(300),now=NOW)
            ledger.settle(key,charged_seconds=40,final_outcome="completed",verified_receipt=True)
            later = NOW+timedelta(seconds=1)
            for bad in (replace(snap(300, later),period="p2"),snap(300,later,later),
                        replace(snap(300,later),window_end=later),snap(300,NOW,NOW-timedelta(days=1))):
                with self.assertRaises(Hold):
                    ledger.reserve(shot(),bad,now=later)
            tomorrow = NOW+timedelta(days=1)
            self.assertTrue(ledger.reserve(shot(),snap(300,tomorrow,tomorrow),now=tomorrow))
            self.assertRaises(Hold,ledger.reserve,shot(2),snap(300),now=tomorrow)

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_separate_worker_races_and_interrupted_winner(self):
        def run(cwd,*args,data=None):
            return subprocess.run(["git",*args],cwd=cwd,input=data,capture_output=True,check=True).stdout
        for distinct in (False,True):
            with self.subTest(distinct=distinct), TemporaryDirectory() as d:
                d=Path(d)
                remote=d/"remote"
                run(d,"init","--bare",str(remote))
                seed=d/"seed"
                run(d,"init",str(seed))
                ReviewLedger(seed/"quota.sqlite3")
                run(seed,"add","quota.sqlite3")
                run(seed,"-c","user.name=Test","-c","user.email=test@example.invalid","commit","-m","seed")
                run(seed,"push",str(remote),f"HEAD:{REF}")
                workers=[]
                for name in ("runner1","runner2"):
                    run(d,"clone","--no-checkout",str(remote),name)
                    workers.append(SharedReviewLedger(d/name,REF))
                def attempt(i):
                    try:
                        return workers[i].reserve(shot(i+1 if distinct else 1),snap(),now=NOW)
                    except Hold:
                        return None
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results=list(pool.map(attempt,range(2)))
                self.assertEqual(sum(x is not None for x in results),1)
                winner=next(x for x in results if x)
                restarted=SharedReviewLedger(d/"runner2",REF)
                tomorrow=NOW+timedelta(days=1)
                with self.assertRaises(Hold):
                    restarted.reserve(shot(3),snap(300,tomorrow,tomorrow),now=tomorrow)
                restarted.settle(winner,charged_seconds=40,final_outcome="completed",verified_receipt=True)
                with self.assertRaises(Hold):
                    restarted.reserve(shot(4),snap(now=NOW+timedelta(seconds=1)),now=NOW+timedelta(seconds=1))
                # Transport failure never permits a local fallback.
                with self.assertRaises(Hold):
                    SharedReviewLedger(d/"runner1","refs/heads/n11-quota-test/missing").reserve(shot(),snap(),now=NOW)
