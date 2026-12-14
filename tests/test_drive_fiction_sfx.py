from pathlib import Path
from unittest.mock import patch

from app.niche.drive_fiction_sfx import prepare_drive_sfx
from app.niche.compose import generate_contextual_sfx


def test_drive_unavailable_is_nonfatal(tmp_path):
    with patch("app.niche.drive_fiction_sfx.authenticate_service_account",
               side_effect=RuntimeError("unavailable")):
        assets, report = prepare_drive_sfx(tmp_path, ["bass_boom", "cash_ching"], "story")
    assert assets == {}
    assert {x["cue"] for x in report["missing"]} == {"bass_boom", "cash_ching"}


def test_no_cues_needs_no_network(tmp_path):
    with patch("app.niche.drive_fiction_sfx.authenticate_service_account") as auth:
        assert prepare_drive_sfx(tmp_path, [], "story")[0] == {}
        auth.assert_not_called()


def test_preferred_drive_effect_and_skip_missing(tmp_path):
    stem = tmp_path / "boom.wav"
    stem.write_bytes(b"fixture")
    with patch("app.niche.compose.contextual_sfx_schedule",
               return_value=[("bass_boom", 0), ("cash_ching", 8)]), \
         patch("app.niche.compose._mix_timed_effects") as mix, \
         patch("app.niche.compose.find_cc0_sfx", return_value=[]):
        generate_contextual_sfx(tmp_path / "out.wav", "story", 12,
                                preferred_assets={"bass_boom": stem}, skip_missing=True)
    assert mix.call_args.args[2] == [(stem, 0)]
