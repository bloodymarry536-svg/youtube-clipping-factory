import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("drive_storage_smoke", Path(__file__).resolve().parents[1] / "scripts" / "drive_storage_smoke.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DriveCapacityTests(unittest.TestCase):
    def test_accepts_small_upload(self):
        module.check_capacity({"limit": "15000000000", "usage": "2110000000"}, 0, 100)

    def test_rejects_project_cap(self):
        with self.assertRaises(ValueError):
            module.check_capacity({"limit": "15000000000", "usage": "2110000000"}, module.CAP, 1)

    def test_preserves_reserve(self):
        with self.assertRaises(ValueError):
            module.check_capacity({"limit": "15000000000", "usage": "13000000000"}, 0, 1)

    def test_missing_quota_fails_closed(self):
        with self.assertRaises(KeyError):
            module.check_capacity({}, 0, 1)
