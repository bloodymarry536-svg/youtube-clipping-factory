import json
import unittest

from app.niche.v3_writer_proof import Hold, RUBRIC, run_proof


def pitches():
    return json.dumps({"pitches": [
        {"title": f"Story Title {n}", "genre": g, "premise": f"Premise {n}",
         "protagonist": f"Lead {n}", "goal": f"Goal {n}", "payoff": f"Payoff {n}"}
        for n, g in enumerate(("mystery", "comedy", "adventure"))
    ], "selected": 0})


def draft(title="The Lost Delivery Ticket"):
    return json.dumps({"title": title, "genre": "mystery", "premise": "A lost ticket",
        "protagonist": "Courier", "goal": "Return the ticket",
        "beats": [f"Beat {n}: The courier checks a location and finds a clue. "
                  "The courier asks a friend for help and makes another decision. "
                  "The next location changes because of that decision." for n in range(8)]})


def critique(score=2, flags=None):
    return json.dumps({"scores": {k: score for k in RUBRIC},
                       "feedback": "Improve the lead's goal and cause and effect.",
                       "flags": flags or []})


class V3WriterProofTests(unittest.TestCase):
    def run_fake(self, inputs, prior=(), similar=lambda *_: False):
        prompts = []
        def call(prompt):
            prompts.append(prompt)
            value = inputs[len(prompts)-1]
            if isinstance(value, Exception):
                raise value
            return value
        report = run_proof(call=call, prior=prior, similar=similar)
        return report, prompts

    def test_three_calls_no_rewrite_and_no_publication(self):
        report, prompts = self.run_fake([pitches(), draft(), critique()])
        self.assertEqual(report["status"], "manual_review_ready")
        self.assertEqual(len(prompts), 3)
        self.assertFalse(report["final_critique"]["independent"])
        self.assertFalse(report["publication_eligible"])
        self.assertEqual(report["candidate"]["editorial_review"], "pending")
        self.assertNotIn("selected_pitch", prompts[2])

    def test_rewrite_is_bounded(self):
        report, prompts = self.run_fake([pitches(), draft(), critique(1),
                                         draft("The Ticket Comes Home"), critique()])
        self.assertEqual(len(prompts), 5)
        self.assertEqual(report["status"], "manual_review_ready")
        self.assertEqual(report["candidate"]["title"], "The Ticket Comes Home")

    def test_fatal_flag_overrides_score(self):
        report, prompts = self.run_fake([pitches(), draft(), critique(flags=["arbitrary twist"]),
                                         draft("The Ticket Comes Home"), critique(flags=["no payoff"])])
        self.assertEqual(report["status"], "editorial_hold")
        self.assertEqual(len(prompts), 5)

    def test_historical_duplicate_holds_after_two_calls(self):
        report, prompts = self.run_fake([pitches(), draft()],
                              prior=[{"title":"The Lost Delivery Ticket","script":"old"}])
        self.assertEqual(report["status"], "validation_hold")
        self.assertEqual(len(prompts), 2)
        self.assertIsNone(report["candidate"])

    def test_similar_prior_is_rejected(self):
        report, _ = self.run_fake([pitches(), draft()],
                       prior=[{"title":"Different old title","script":"old"}],
                       similar=lambda *_: True)
        self.assertEqual(report["status"], "validation_hold")

    def test_quota_stops_without_retry(self):
        report, prompts = self.run_fake([pitches(), Hold("quota_hold")])
        self.assertEqual(report["status"], "quota_hold")
        self.assertEqual(len(prompts), 2)

    def test_malformed_critic_not_accepted(self):
        report, prompts = self.run_fake([pitches(), draft(), '{"scores":{}}'])
        self.assertEqual(report["status"], "validation_hold")
        self.assertEqual(len(prompts), 3)
