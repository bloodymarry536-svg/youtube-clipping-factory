from pathlib import Path

import yaml


def load_workflow(name):
    return yaml.safe_load(Path(".github/workflows", name).read_text())


def test_writer_and_video_worker_share_lock_and_separate_roles():
    writer = load_workflow("fiction-script-bank.yml")
    video = load_workflow("niche-daily.yml")
    assert writer["concurrency"]["group"] == video["concurrency"]["group"]
    assert writer["concurrency"]["cancel-in-progress"] is False
    job = writer["jobs"]["refill"]
    assert job["env"]["FREE_OPENROUTER_DAILY_CAP"] == "20"
    assert job["env"]["PROVIDER_QUOTA_LEDGER"] == "data/fiction_provider_quota.sqlite3"
    steps = job["steps"]
    restore = next(s for s in steps if s.get("uses", "").startswith("actions/cache/restore@"))
    save = next(s for s in steps if s.get("uses", "").startswith("actions/cache/save@"))
    refill = next(s for s in steps if s.get("id") == "refill")
    assert steps.index(restore) < steps.index(refill) < steps.index(save)
    assert restore["with"]["path"] == save["with"]["path"] == job["env"]["PROVIDER_QUOTA_LEDGER"]
    assert save["if"] == "always()"
    assert "refill_bank(today, footage=writer_inventory())" in refill["run"]
    assert "DRIVE_SERVICE_ACCOUNT_JSON" in refill["env"]
    assert "DRIVE_SERVICE_ACCOUNT_JSON" not in job["env"]
    assert "download(" not in refill["run"]
    assert "YOUTUBE" not in str(job["env"])
    source = Path(".github/workflows/niche-daily.yml").read_text()
    assert "refill_bank(" not in source
    assert source.index("id: fiction_reserve") < source.index("- name: Install system tools")
