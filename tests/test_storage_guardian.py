from datetime import datetime, timezone
import unittest

from app.storage_guardian import Asset, Incoming, plan_rotation


def asset(name, day, size=10, **overrides):
    data = dict(project_owned=True, replaceable_media=True, protected=False, active=False)
    data.update(overrides)
    return Asset(name, datetime(2026, 1, day, tzinfo=timezone.utc), size, **data)


class StorageGuardianTests(unittest.TestCase):
    def setUp(self):
        self.incoming = [Incoming("a" * 64, 5, True), Incoming("b" * 64, 5, True)]
        self.assets = [asset("third", 3), asset("first", 1), asset("second", 2)]

    def plan(self, assets=None, incoming=None, used=95, free=30, hashes=()):
        return plan_rotation(self.assets if assets is None else assets,
                             self.incoming if incoming is None else incoming,
                             project_used=used, account_free=free,
                             cap=100, reserve=20, existing_hashes=hashes)

    def test_oldest_pair(self):
        self.assertEqual(self.plan().evict_ids, ("first", "second"))

    def test_no_rotation_when_space_available(self):
        self.assertEqual(self.plan(used=60).status, "ready")
        self.assertEqual(self.plan(used=60).evict_ids, ())

    def test_protected_and_personal_files_untouched(self):
        protected = [asset("private", 1, project_owned=False),
                     asset("pinned", 1, protected=True),
                     asset("rendering", 1, active=True),
                     asset("source", 1, replaceable_media=False)]
        self.assertEqual(self.plan(assets=protected + self.assets).evict_ids, ("first", "second"))

    def test_duplicate_or_unverified_replacement_blocked(self):
        self.assertEqual(self.plan(hashes=["a" * 64]).status, "blocked")
        self.assertEqual(self.plan(incoming=[Incoming("a" * 64, 5), self.incoming[1]]).status, "blocked")

    def test_only_one_eligible_never_evicts(self):
        result = self.plan(assets=[asset("one", 1)])
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.evict_ids, ())

    def test_insufficient_capacity_never_evicts(self):
        result = self.plan(free=0, incoming=[Incoming("c" * 64, 20, True), Incoming("d" * 64, 20, True)])
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.evict_ids, ())

    def test_invalid_inventory_rejected(self):
        with self.assertRaises(ValueError):
            self.plan(assets=self.assets + [self.assets[0]])
