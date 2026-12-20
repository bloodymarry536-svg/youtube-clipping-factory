import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.rendering import _audio_graph, fiction_bed_gain


@unittest.skipUnless(shutil.which("ffmpeg"), "requires ffmpeg")
class FictionAudioTest(unittest.TestCase):
    def test_quiet_and_loud_music(self):
        with tempfile.TemporaryDirectory() as folder:
            def tone(name, volume, freq):
                path = Path(folder) / (name + ".wav")
                subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                                f"sine=frequency={freq}:duration=2", "-af", f"volume={volume}", str(path)], check=True)
                return path
            voice = tone("voice", 1, 800)
            gains = []
            for name, level in (("soft", 0.5), ("loud", 2)):
                bed = tone(name, level, 200)
                gain = fiction_bed_gain(voice, bed, 1.5)
                gains.append(gain)
                graph, label = _audio_graph(dict(fiction_disclosure=True, measured_music_gain=gain,
                    narration_end_seconds=1.5, music_outro_swell_seconds=0.3), False, voice, bed, 0, 1)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(voice), "-i", str(bed),
                                "-filter_complex", graph, "-map", label, "-f", "null", "-"], check=True)
            self.assertAlmostEqual(gains[0] / gains[1], 4, delta=0.1)
            with self.assertRaises(ValueError):
                fiction_bed_gain(voice, tone("silent", 0, 200), 1.5)
