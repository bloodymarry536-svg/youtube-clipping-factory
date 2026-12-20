import json
import runpy
import tempfile
import unittest
from pathlib import Path


class WanManifestTests(unittest.TestCase):
    def read(self, rows, version=1):
        worker = Path(__file__).resolve().parents[1] / "kaggle/wan21_t2v_worker.py"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "requests.json"
            path.write_text(json.dumps(dict(requests=rows, version=version)))
            return runpy.run_path(str(worker))["load_requests"](path)

    def setUp(self):
        self.row = dict(filename="a.mp4", story_id="a"*24, beat=1, prompt="Blue car")

    def test_renamed_duplicate(self):
        with self.assertRaises(ValueError):
            self.read([self.row, dict(self.row, filename="b.mp4", prompt=" Blue  car ")])

    def test_distinct_requests(self):
        rows = [self.row, dict(self.row, filename="b.mp4", beat=2)]
        self.assertEqual(self.read(rows), rows)
        self.assertEqual(self.read([]), [])

    def test_invalid(self):
        for row in [None, dict(self.row, prompt=" "), dict(self.row, beat=True),
                    dict(self.row, filename=None), dict(self.row, beat=5)]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.read([row])
        with self.assertRaises(ValueError):
            self.read([], True)
