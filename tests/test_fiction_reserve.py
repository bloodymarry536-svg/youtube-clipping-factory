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

    def test_retry_guidance_and_archive_protection(self):
        from app.niche import fiction
        archive = self.bank.with_name("fiction_published.json")
        archive.write_text(json.dumps([dict(title="Already aired", script="An unrelated story")]))
        for bad, expected in [
            (dict(RESERVE, title="Already aired"), "different lead subject"),
            (dict(RESERVE, script="In this fictional GTA story, I run. I hide. I wait. I win."), "Previous count:"),
            (dict(RESERVE, script=RESERVE["script"].replace("traffic.", "traffic " + "again "*14 + ".")), "remove about"),
        ]:
            self.bank.write_text("[]")
            writer = Mock(side_effect=[json.dumps(bad), json.dumps(RESERVE)])
            extra = dict(self.clips[0], name="diver shipwreck.mp4", id="private-clip")
            fiction.generate_fiction_cards(date(2026, 12, 20), self.clips + [extra],
                                           history_path=self.bank, provider=writer)
            self.assertEqual(writer.call_count, 2)
            prompt = writer.call_args.args[0]
            self.assertIn(expected, prompt)
            self.assertIn("Already aired", prompt)
            self.assertNotIn("private-clip", prompt)
            self.assertEqual(len(json.loads(self.bank.read_text())), 1)

    def test_temporary_hold_is_reversible(self):
        import hashlib
        from app.niche import fiction
        def waiting(title, script):
            return dict(title=title, script=script, status="waiting",
                        id=hashlib.sha256(script.encode()).hexdigest()[:24])
        old = dict(waiting(RESERVE["title"], RESERVE["script"]), footage_hold=True)
        script = ("In this fictional GTA mystery, my phone rings in an empty alley just before midnight. "
                           "A stranger whispers that someone has taken my place inside the store. "
                           "I press my face against the window and see the stranger wearing my jacket. "
                           "When I step away from the glass my reflection stays behind to finish the call.")
        fresh = waiting("Fresh story", script)
        self.bank.write_text(json.dumps([fresh, old]))
        day = date(2026, 12, 20)
        self.assertEqual(fiction.reserve_oldest(day, history_path=self.bank)[0].title, fresh["title"])
        self.bank.write_text(json.dumps([old]))
        self.assertEqual(fiction.reserve_oldest(day, history_path=self.bank, footage=self.clips)[0].title, old["title"])
        self.assertNotIn("footage_hold", json.loads(self.bank.read_text())[0])
