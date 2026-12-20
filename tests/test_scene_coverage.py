import unittest

from app.niche.drive_fiction_preview import FootageHold, select_candidates


def choose(names, beats, prior_sets=()):
    entries = [dict(id=str(i), name=name + ".mp4", mimeType="video/mp4", size=500)
               for i, name in enumerate(names)]
    return select_candidates(entries, beats, "test", beat_emotions=["fear"] * 4,
                             require_opener_match=True, prior_sets=prior_sets)


class SceneCoverage(unittest.TestCase):
    def test_local_subjects(self):
        self.assertEqual(len(choose(["helicopter", "backfire", "receipt", "lunch"],
                                    ["chopper rises", "engine backfires", "driver receipt", "cash buys lunch"])), 4)

    def test_all_gaps(self):
        with self.assertRaises(FootageHold) as result:
            choose(["sedan", "driver", "pilot", "chase"],
                   ["truck sedan", "driver receipt", "pilot", "wallet lunch"])
        self.assertEqual(result.exception.missing, [1, 2, 4])
        self.assertEqual(result.exception.counts, [0, 0, 1, 0])

    def test_historical_overlap_is_not_missing_footage(self):
        names = ["sedan", "truck", "pilot", "chase"]
        with self.assertRaises(FootageHold) as result:
            choose(names, names, [["0", "1", "2", "3"]])
        self.assertEqual(result.exception.missing, [])
