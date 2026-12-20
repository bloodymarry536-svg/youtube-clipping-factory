import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from app.niche.fiction_reserve import RESERVE, reserve_available


class ReserveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bank = Path(tmp.name) / "fiction_history.json"
        self.bank.write_text("[]")
        self.clips = [dict(id=str(i), name=name+".mp4", size=1024, mimeType="video/mp4")
                      for i, name in enumerate(["motorcycle highway front", "red supercar convoy",
                                                "hurricane flooded road car", "motorcycle highway rear"])]
        self.writer = Mock(return_value="{}")

    def reserve(self):
        return reserve_available(date(2026, 12, 20), self.clips, history_path=self.bank,
                                 provider=self.writer, allow_writer=True)

    def test_once_only_and_resume(self):
        card = self.reserve()[0]
        self.assertEqual(card.title, RESERVE["title"])
        self.assertEqual(self.reserve()[0].id, card.id)
        self.writer.assert_not_called()
        rows = json.loads(self.bank.read_text())
        rows[0]["status"] = "used"
        self.bank.write_text(json.dumps(rows))
        self.assertEqual(self.reserve(), [])
        self.assertEqual(self.writer.call_count, 2)
        self.assertEqual(json.loads(self.bank.read_text()), rows)

    def test_no_unrelated_filler(self):
        for clip in self.clips:
            clip["name"] = "unknown.mp4"
        self.assertEqual(self.reserve(), [])
        self.assertEqual(self.bank.read_text(), "[]")

    def test_no_writer_on_short_inventory(self):
        self.clips.pop()
        self.assertEqual(self.reserve(), [])
        self.writer.assert_not_called()

    def test_daily_budget(self):
        row = dict(RESERVE, status="used", date="2026-12-20")
        self.bank.write_text(json.dumps([row]*5))
        self.assertEqual(self.reserve(), [])
        self.writer.assert_not_called()

    def test_writer_can_replace_blocked_queue_without_losing_it(self):
        blocked = dict(title="Blocked", status="waiting", id="a"*24,
                       script=("In this fictional GTA story, a cop confiscates my wallet during a stop and drives off laughing. "
                               "I chase the cruiser on foot and spot my ID card taped to his dashboard. "
                               "He brakes hard at a red light and slides the wallet out the window. "
                               "The fine was fake, but the returned cash buys my lunch."))
        self.bank.write_text(json.dumps([blocked]))
        # Force the editorial reserve out of contention by title in archive.
        archive = self.bank.with_name("fiction_published.json")
        archive.write_text(json.dumps([dict(title=RESERVE["title"], script="Older archived story")]))
        draft = dict(RESERVE, title="The Last Dry Road")
        self.writer.return_value = json.dumps(draft)
        self.assertEqual(self.reserve()[0].title, draft["title"])
        self.assertEqual(json.loads(self.bank.read_text())[1], blocked)
