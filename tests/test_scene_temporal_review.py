import unittest
import json
from pathlib import Path
from app.niche.scene_temporal_review import assess_temporal


def frame(i):
    return dict(t=i/4, subject="pass", pov="pass", action="pass",
                anatomy="pass", branding="pass", ending="pass",
                action_witnessed=i == 4)


class TemporalReviewTests(unittest.TestCase):
    def assess(self, rows=None, **changes):
        args = dict(expected_sha256="a"*64, observed_sha256="a"*64, duration=4,
                    samples=rows if rows is not None else [frame(i) for i in range(16)],
                    anatomy_required=True, branding_required=True,
                    technical_pass=True, subject_screen_status="shortlist_for_review")
        return assess_temporal(**(args | changes))

    def test_positive_sampled_evidence_never_grants_approval(self):
        result = self.assess()
        self.assertEqual(result["status"], "shortlist_for_full_playback")
        self.assertEqual(result["ending_sample_span_seconds"], 3.75)
        for flag in ("full_playback_verified", "visual_match_verified", "rights_approved", "publishable"):
            self.assertFalse(result[flag])

    def test_correct_subject_wrong_action_and_pov(self):
        for field in ("action", "pov"):
            rows = [frame(i) for i in range(16)]
            for r in rows:
                r[field] = "fail"
                if field == "action":
                    r["action_witnessed"] = False
            result = self.assess(rows)
            self.assertEqual(result["status"], "hold")
            self.assertIn("hold_sample_defects", result["holds"])

    def test_broken_hands_and_branding(self):
        for key in ("anatomy", "branding"):
            rows = [frame(i) for i in range(16)]
            rows[7][key] = "fail"
            self.assertIn("hold_sample_defects", self.assess(rows)["holds"])

    def test_missing_ending_and_discontinuous_coverage(self):
        rows = [frame(i) for i in range(16)]
        rows[13]["subject"] = "fail"
        rows[-1]["ending"] = "unknown"
        r = self.assess(rows)
        self.assertIn("hold_ending", r["holds"])
        self.assertIn("hold_insufficient_ending_span", r["holds"])
        self.assertIn("hold_action_unverified", r["holds"])

    def test_technical_and_unverified_subject_hold(self):
        r = self.assess(technical_pass=False, subject_screen_status="hold_unchecked")
        self.assertIn("hold_technical", r["holds"])
        self.assertIn("hold_subject_unverified", r["holds"])

    def test_missing_samples_mutated_hash_out_of_order_and_conflicting_witness(self):
        rows = [frame(i) for i in range(16)]
        rows[4]["action"] = "unknown"
        for args in ({"rows": rows}, {"rows": [frame(i) for i in range(12)]},
                     {"rows": list(reversed([frame(i) for i in range(16)]))},
                     {"observed_sha256": "b"*64}):
            with self.assertRaises(ValueError):
                self.assess(**args)

    def test_optional_cannot_bypass_required_visual_checks(self):
        rows = [frame(i) for i in range(16)]
        for row in rows:
            row["anatomy"] = row["branding"] = "not_applicable"
        self.assertEqual(self.assess(rows)["status"], "hold")
        self.assertEqual(self.assess(rows, anatomy_required=False, branding_required=False)
                         ["status"], "shortlist_for_full_playback")
        rows[4]["pov"] = "not_applicable"
        self.assertEqual(self.assess(rows, anatomy_required=False, branding_required=False)
                         ["status"], "hold")

    def test_no_visible_action_witness_stays_held(self):
        rows = [frame(i) for i in range(16)]
        for row in rows:
            row["action_witnessed"] = False
        self.assertIn("hold_action_unverified", self.assess(rows)["holds"])

    def test_recorded_fixture_evidence_holds_even_if_subject_shortlists(self):
        fixture = Path(__file__).parent/"fixtures"/"n11_temporal_observations.json"
        for case in json.loads(fixture.read_text()):
            with self.subTest(clip=case["filename"]):
                r = assess_temporal(**case["parameters"])
                self.assertEqual(r["holds"],case["expected_holds"])
                args = case["parameters"] | {"subject_screen_status": "shortlist_for_review"}
                r = assess_temporal(**args)
                self.assertEqual(r["status"],"hold")
                self.assertFalse(r["publishable"])

    def test_actual_span_boundary_and_timestamp_bounds(self):
        for first,last,expected in ((0.019,2.481,"hold"),(0,2.499,"hold"),(0,2.5,"shortlist_for_full_playback")):
            rows=[frame(i) for i in range(11)]
            rows[0]["t"]=first
            rows[-1]["t"]=last
            result=self.assess(rows,duration=2.7)
            self.assertEqual(result["status"],expected)
        for bad in (-0.01,float("nan"),0.25):
            rows=[frame(i) for i in range(11)]
            rows[0]["t"]=bad
            with self.assertRaises(ValueError):
                self.assess(rows,duration=2.7)
