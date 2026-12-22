"""Synthetic cross-runner probe. No provider or publishing calls."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import select
import time
import subprocess
import sys
from tempfile import TemporaryDirectory
from datetime import datetime, timedelta, timezone

from app.niche.free_video_preflight import Hold, ReviewLedger, Shot, Snapshot, snapshot_period
from app.niche.free_video_shared import SharedReviewLedger

NOW = datetime(2026,12,22,tzinfo=timezone.utc)
ROOT = Path.cwd()
RUN = os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]
CASES = ("same", "distinct")


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, capture_output=True, check=True, timeout=30).stdout


def ref(case):
    return f"refs/heads/n11-quota-test/{RUN}-{case}"


def seed():
    for case in CASES:
        with TemporaryDirectory() as directory:
            path = Path(directory)/"quota.sqlite3"
            ReviewLedger(path)
            blob = git("hash-object","-w","--stdin",data=path.read_bytes()).strip()
            tree = git("mktree",data=b"100644 blob "+blob+b"\tquota.sqlite3\n").strip()
            commit = git("-c","user.name=N11 test","-c","user.email=n11-test@users.noreply.github.com",
                         "commit-tree",tree.decode(),"-m",f"N11 test seed {RUN} {case}").strip()
            git("push","origin",f"{commit.decode()}:{ref(case)}")


def reserve_child(number, case):
    ledger = SharedReviewLedger(ROOT,ref(case))
    snapshot = Snapshot("a"*64,snapshot_period(NOW),40,NOW,True,NOW,NOW+timedelta(days=1))
    shot = Shot("b"*24,1 if case=="same" else number,"wan")
    try:
        reservation = ledger.reserve(shot,snapshot,now=NOW)
    except Hold:
        print(json.dumps({"fake_calls":0}),flush=True)
    else:
        # The durable write has succeeded. Pause here so the parent can
        # actually terminate this process before it could settle or retry.
        print(json.dumps({"fake_calls":1,"reservation":reservation}),flush=True)
        time.sleep(120)


def worker(number):
    results = {}
    for case in CASES:
        with subprocess.Popen([sys.executable,__file__,"reserve",str(number),case],
                              stdout=subprocess.PIPE,text=True) as child:
            try:
                if not select.select([child.stdout],[],[],90)[0]:
                    raise RuntimeError("reservation child timed out")
                result=json.loads(child.stdout.readline())
                if result["fake_calls"]:
                    child.kill()
                    assert child.wait(timeout=10) == -9
                    result["terminated_after_reservation"]=True
                else:
                    assert child.wait(timeout=10)==0
                results[case]=result
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
    Path(f"n11-worker-{number}.json").write_text(json.dumps(results))


def verify():
    results=[json.loads(Path(f"evidence/worker-{i}/n11-worker-{i}.json").read_text()) for i in (1,2)]
    for case in CASES:
        assert sum(r[case]["fake_calls"] for r in results)==1, (case,results)
        git("fetch","--no-tags","origin",ref(case))
        raw=git("show","FETCH_HEAD:quota.sqlite3")
        with TemporaryDirectory() as d:
            p=Path(d)/"quota.sqlite3"
            p.write_bytes(raw)
            with sqlite3.connect(p) as db:
                rows=db.execute("SELECT key,outcome,reserved FROM attempts").fetchall()
            winner=next(r[case]["reservation"] for r in results if r[case]["fake_calls"])
            assert rows==[(winner,"pending",40)], (case,rows)
            assert any(r[case].get("terminated_after_reservation") is True for r in results)
        # A fresh process must still hold after a synthetic reset.
        ledger=SharedReviewLedger(ROOT,ref(case))
        tomorrow=NOW+timedelta(days=1)
        snap=Snapshot("a"*64,snapshot_period(tomorrow),300,tomorrow,True,
                      tomorrow,tomorrow+timedelta(days=1))
        try:
            ledger.reserve(Shot("b"*24,3,"wan"),snap,now=tomorrow)
        except Hold:
            pass
        else:
            raise AssertionError("pending attempt resent after reset")
        print(f"{case}: one simulated call, winning child killed after reservation, pending state and restart hold verified; {hashlib.sha256(raw).hexdigest()}")


if __name__=="__main__":
    {"seed":seed,"worker":lambda:worker(int(sys.argv[2])),"verify":verify,"reserve":lambda:reserve_child(int(sys.argv[2]),sys.argv[3])}[sys.argv[1]]()
