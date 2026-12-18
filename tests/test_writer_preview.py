import json
from datetime import date

import pytest

from app.niche.writer_preview import run_preview

TODAY = date(2026, 12, 18)
OLD = ("In this fictional GTA story, every parked car turns invisible whenever its owner tells a lie. "
       "A mechanic discovers the rule after a customer denies owing money for repairs. "
       "The mechanic watches an entire parking garage disappear as frightened customers invent excuses. "
       "He finally restores every vehicle by announcing the truth over the garage speakers.")
NEW = ("In this fictional GTA mystery, every elevator stops at a floor that does not exist on Sundays. "
       "A curious janitor steps inside and discovers a crowded station full of silent commuters. "
       "The departure board displays the names of people who missed their appointments during the week. "
       "The janitor escapes by deliberately arriving late for his own shift.")


def bank(tmp_path):
    source = tmp_path / "fiction_history.json"
    source.write_text("[]")
    published = tmp_path / "fiction_published.json"
    published.write_text(json.dumps([{"title": "Invisible garage", "script": OLD}]))
    return source, published


def test_preview_copies_histories_and_keeps_accepted_drafts_out_of_bank(tmp_path):
    source, published = bank(tmp_path)
    before = source.read_bytes(), published.read_bytes()
    replies = iter([{"title": "Invisible garage", "script": OLD},
                    {"title": "Missing elevator floor", "script": NEW}])
    quota = iter([True, False])
    report = run_preview(TODAY, source, provider=lambda _: json.dumps(next(replies)),
                         quota_allows=lambda: next(quota))
    assert (source.read_bytes(), published.read_bytes()) == before
    assert [row["script"] for row in report["candidates"]] == [NEW]
    assert report["slots"][-1]["result"] == "quota_hold"
    assert report["editorial_review"] == "pending"
    assert report["candidates"][0]["writer_rulebook_sha256"] == report["writer_rulebook_sha256"]


def test_preview_has_five_slot_ten_attempt_ceiling(tmp_path):
    source, published = bank(tmp_path)
    calls = []
    def invalid(prompt):
        calls.append(prompt)
        return "{}"
    report = run_preview(TODAY, source, provider=invalid, quota_allows=lambda: True)
    assert len(calls) == 10
    assert len(report["slots"]) == 5
    assert not report["candidates"]
    assert all(slot["result"] == "validation_rejected" for slot in report["slots"])
    assert source.read_text() == "[]"


def test_preview_holds_without_history_or_quota(tmp_path):
    source, published = bank(tmp_path)
    def forbidden(_):
        pytest.fail("Provider must not be called")
    report = run_preview(TODAY, source, provider=forbidden, quota_allows=lambda: False)
    assert report["slots"] == [{"slot": 1, "result": "quota_hold"}]
    published.unlink()
    with pytest.raises(RuntimeError, match="both originality histories"):
        run_preview(TODAY, source, provider=forbidden, quota_allows=lambda: True)
