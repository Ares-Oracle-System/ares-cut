"""Reference analysis using synthetic, silent, in-memory images."""

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

from cutfx.reference import _frames, _rhythm, analyze


def _solid(colour):
    return np.full((16, 24, 3), colour, dtype=np.uint8)


def _shots(frames):
    return _rhythm(frames, 12, .32, .4, 120)["shots"]


class ReferenceTests(unittest.TestCase):
    def test_hard_cuts_and_same_histogram(self):
        left = _solid(0)
        left[:, :12] = 255
        frames = [left] * 12 + [255 - left] * 12 + [_solid((255, 0, 0))] * 12
        shots = _shots(frames)
        self.assertEqual([s["start"] for s in shots], [0., 1., 2.])
        self.assertTrue(all(s["motion"] == 0 and s["transition"] == "cut" for s in shots))

    def test_transient_flash_and_motion(self):
        black = _solid(0)
        still = [black] * 6 + [_solid(255)] + [black] * 5
        self.assertEqual(_shots(still), [{"start": 0., "end": 1., "motion": 0., "transition": "cut"}])
        moving = []
        for i in range(12):
            image = black.copy()
            image[:, i:i + 4] = 255
            moving.append(image)
        shots = _shots(moving)
        self.assertEqual(len(shots), 1)
        self.assertTrue(0 < shots[0]["motion"] <= 1)

    def test_gradual_dissolve_marks_incoming_shot(self):
        frames = [_solid(0)] * 9 + [_solid(i) for i in range(40, 255, 40)] + [_solid(255)] * 9
        shots = _shots(frames)
        self.assertEqual([s["transition"] for s in shots], ["cut", "fade"])
        self.assertAlmostEqual(shots[1]["start"], 1., delta=1 / 12)
        self.assertEqual(shots[0]["end"], shots[1]["start"])

    def test_short_gap_and_short_tail(self):
        frames = [_solid(0)] * 9 + [_solid(40)] * 3 + [_solid(255)] * 9 + [_solid(0)] * 3
        self.assertEqual([s["start"] for s in _shots(frames)], [0., 1.])

    def test_invalid_and_remote_inputs(self):
        with self.assertRaises(ValueError):
            _shots([])
        with self.assertRaises(ValueError):
            list(_frames(io.BytesIO(b"short")))
        for option in ({"fps": 0}, {"threshold": float("nan")}, {"min_shot": -1},
                       {"max_seconds": 601}, {"fps": 1000}, {"max_seconds": False}):
            with self.assertRaisesRegex(ValueError, "Invalid reference"):
                analyze(Path("missing.mp4"), ffmpeg="unused", **option)
        for video in ("https://example.invalid/media.mp4", "//untrusted-server/a/media.mp4"):
            with self.assertRaisesRegex(ValueError, "local reference"):
                analyze(Path(video), ffmpeg="unused")

    def test_local_ffmpeg(self):
        ffmpeg = os.environ.get("FFMPEG_EXE") or shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("Set FFMPEG_EXE to run the local decoder test")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "three cuts.mp4"
            command = [ffmpeg, "-v", "error", "-nostdin", "-f", "rawvideo", "-pix_fmt", "rgb24",
                       "-s", "24x16", "-r", "24", "-i", "pipe:0", "-c:v", "mpeg4", "-threads",
                       "1", "-pix_fmt", "yuv420p", str(path)]
            frames = b"".join(_solid(c).tobytes() * 24 for c in ((240, 0, 0), (0, 0, 240), 0))
            subprocess.run(command, input=frames, check=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            result = analyze(path, ffmpeg=ffmpeg)
            self.assertEqual(set(result), {"duration", "shots"})
            self.assertEqual(result["duration"], 3.)
            self.assertEqual([s["start"] for s in result["shots"]], [0., 1., 2.])
            self.assertNotIn(path.name, json.dumps(result, allow_nan=False))
            prefix = analyze(path, ffmpeg=ffmpeg, max_seconds=1.55)
            self.assertEqual(prefix["duration"], 1.55)
            self.assertEqual([s["end"] for s in prefix["shots"]], [1., 1.55])


if __name__ == "__main__":
    unittest.main()
