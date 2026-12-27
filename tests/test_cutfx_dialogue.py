import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from arescut.media import ff, run, source
from cutfx.dialogue import _keep, tighten


class DialogueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.clip = self.root / "test.mkv"
        self.out = self.root / "out"

    def record(self, sound):
        run([*ff(), "-f", "lavfi", "-i",
             "color=black:s=128x72:r=24:d=4,drawbox=color=white:t=fill:enable='gte(t,2)'",
             "-f", "lavfi", "-i", f"aevalsrc='{sound}':s=48000:d=4",
             "-c:v", "libx264", "-threads", "1", "-c:a", "pcm_s16le", str(self.clip)])

    def test_remove_pauses_and_check_sync(self):
        self.record("0.4*(between(t,0.7,1.4)*sin(2*PI*440*t)+between(t,2.4,3.1)*sin(2*PI*880*t))")
        original = self.clip.read_bytes()
        report = tighten(self.clip, self.out)
        self.assertEqual(self.clip.read_bytes(), original)
        self.assertEqual(json.loads((self.out / "report.json").read_text("utf-8")), report)
        self.assertEqual(len(report["silence_seconds"]), 3)
        self.assertEqual(len(report["keep_frames"]), 2)
        self.assertAlmostEqual(report["seconds"], 1.88, delta=4/30)
        self.assertEqual(sum(b - a for a, b in report["keep_frames"]), report["frames"])
        self.assertAlmostEqual(report["audio_seconds"], report["seconds"], delta=1/30)

        # A bright second shot must still coincide with the higher second tone.
        movie = self.out / "edit.mp4"
        gray = run([*ff(), *source(movie), "-an", "-vf", "scale=2:2,format=gray",
                    "-f", "rawvideo", "pipe:1"])
        audio = run([*ff(), *source(movie), "-vn", "-ar", "48000", "-ac", "1",
                     "-f", "f32le", "pipe:1"])
        values = np.frombuffer(audio, "<f4")
        for frame, frequency in ((12, 440), (42, 880)):
            self.assertEqual(gray[4 * frame] > 128, frequency == 880)
            start = frame * 1600
            tone = values[start:start + 4800]
            self.assertEqual(np.argmax(np.abs(np.fft.rfft(tone))) * 10, frequency)
        with self.assertRaises(FileExistsError):
            tighten(self.clip, self.out)

    def test_silence_and_continuous_sound(self):
        self.record("0")
        with self.assertRaisesRegex(ValueError, "silent"):
            tighten(self.clip, self.out)
        self.assertFalse(self.out.exists())
        self.clip = self.root / "continuous.mkv"
        self.record("0.25*sin(2*PI*440*t)")
        report = tighten(self.clip, self.out)
        self.assertEqual(report["keep_frames"], [[0, 120]])
        self.assertEqual(report["removed_frames"], 0)

    def test_limits(self):
        for kwargs in ({"threshold_db": float("nan")}, {"min_silence": 0}, {"padding": 0.3}):
            with self.assertRaises(ValueError):
                tighten(self.clip, self.out, **kwargs)
        with self.assertRaisesRegex(ValueError, "120"):
            _keep([(i + 0.1, i + 0.9) for i in range(120)], 121 * 30, 0.1)
        with self.assertRaises(ValueError):
            tighten("//host/fake.mp4", self.out)
