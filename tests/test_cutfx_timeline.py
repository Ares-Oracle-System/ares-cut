import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from arescut.media import tool, ff, run
from cutfx.plan import make_plan, validate
from cutfx.render import render, stream


class TimelineTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ["red", "green", "blue"]:
            Image.new("RGB", (120, 80), name).save(self.root / (name+".png"))
        self.files = sorted(self.root.glob("*.png"))
        self.plan = self.root/"plan.json"

    def test_beat_plan(self):
        info = make_plan(self.files, self.plan, duration=3.2, bpm=120, preset="kinetic")
        data = json.loads(self.plan.read_text())
        self.assertEqual(info["frames"], 96)
        self.assertEqual([x["frames"] for x in data["shots"]], [30, 30, 36])
        self.assertEqual(data["shots"][1]["transition"], "whip_pan")
        with self.assertRaises(FileExistsError):
            make_plan(self.files, self.plan)

    def test_reuse_frame_boundaries_without_loading_old_clips(self):
        report = self.root / "report.json"
        report.write_text(json.dumps({"fps": 30, "frames": 65, "timeline": [
            {"frame": 0, "frames": 31, "sources": ["missing.mp4"]},
            {"frame": 31, "frames": 34}
        ]}))
        info = make_plan(self.files, self.plan, timing_report=report)
        self.assertEqual((info["frames"], info["used_inputs"]), (65, 2))
        spec = json.loads(self.plan.read_text())
        self.assertEqual([s["frames"] for s in spec["shots"]], [31, 34])
        self.assertNotIn("missing.mp4", self.plan.read_text())
        report.write_text(json.dumps({"fps": 30, "cuts": [
            {"end_frame": 31}, {"end_frame": 65}
        ]}))
        scaled = self.root / "scaled.json"
        make_plan(self.files, scaled, timing_report=report, duration=130 / 30)
        self.assertEqual([s["frames"] for s in json.loads(scaled.read_text())["shots"]], [62, 68])
        report.write_text('{"fps":30,"cuts":[{"end_frame":12},{"end_frame":11}]}')
        with self.assertRaises(ValueError):
            make_plan(self.files, self.root / "bad.json", timing_report=report)

    def test_overlap_budget_and_composites(self):
        shots = [
            dict(file="blue.png", frames=3),
            dict(file="green.png", frames=4, transition="whip_pan", blend=4),
            dict(file="red.png", frames=3, transition="zoom_blur", blend=2,
                 layout="pip", background="blue.png", mask=dict(shape="circle")),
            dict(file="green.png", frames=4, layout="split", background="red.png"),
        ]
        self.assertEqual(validate(dict(version=1, ratio="1:1", shots=shots)), 14)
        frames = list(stream(self.root, shots, (96, 96)))
        self.assertEqual(len(frames), 14)
        self.assertEqual(frames[3].getpixel((20, 20)), (0, 0, 255))
        self.assertEqual(frames[-1].getpixel((80, 32)), (255, 0, 0))
        self.assertEqual(frames[9].getpixel((72, 24)), (255, 0, 0))

    def test_bad_inputs(self):
        for wrong in ({"frames": -5}, {"zoom": float("nan")}, {"filter": "run"},
                      {"mask": {"shape": "star", "size": [0, 1]}}):
            item = dict(file="red.png", frames=12)
            item.update(wrong)
            with self.assertRaises(ValueError):
                validate({"version": 1, "ratio": "1:1", "shots": [item]})
        with self.assertRaises(ValueError):
            list(stream(self.root, [dict(file="../red.png", frames=5)], (90, 90)))

    def test_reference_to_movie(self):
        try:
            tool("ffmpeg")
            tool("ffprobe")
        except ValueError:
            self.skipTest("FFmpeg and ffprobe required")
        reference = self.root/"source.mp4"
        run([*ff(), "-f", "lavfi", "-i", "color=white:s=96x96:r=30:d=0.8",
             "-f", "lavfi", "-i", "color=black:s=96x96:r=30:d=1.1",
             "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0", "-c:v", "libx264", str(reference)])
        make_plan(self.files, self.plan, reference=reference, ratio="16:9")
        spec = json.loads(self.plan.read_text())
        self.assertEqual(len(spec["shots"]), 2)
        self.assertLessEqual(abs(spec["shots"][0]["frames"] - 24), 3)
        self.assertNotIn("source.mp4", self.plan.read_text())
        reference.unlink()
        result = render(self.plan, self.root/"out", width=360)
        self.assertEqual(result["frames"], 57)
        self.assertFalse(result["audio"])
        with self.assertRaises(FileExistsError):
            render(self.plan, self.root/"out", width=360)
