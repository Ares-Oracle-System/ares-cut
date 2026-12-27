import json
from pathlib import Path
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

from arescut.media import FPS, ff, probe, run, source, tool
from cutfx.plan import make_plan
from cutfx.render import render


class SoundtrackTest(unittest.TestCase):
    def test_clicks_drive_consecutive_transitions_and_aac(self):
        try:
            tool("ffmpeg")
            tool("ffprobe")
        except ValueError:
            self.skipTest("FFmpeg and ffprobe required")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clips = [root / f"{i}.png" for i in range(3)]
            for path, color in zip(clips, ("red", "lime", "blue")):
                Image.new("RGB", (90, 90), color).save(path)

            # Two deliberately off-grid clicks. An even split would give 20 and 40.
            rate = 22050
            cuts = [16, 44]
            pulses = np.zeros(2 * rate, dtype="<i2")
            for frame in cuts:
                pulses[frame * rate // FPS] = 26000
            audio = root / "clicks.wav"
            with wave.open(str(audio), "wb") as wav:
                wav.setparams((1, 2, rate, 0, "NONE", "NONE"))
                wav.writeframes(pulses.tobytes())

            plan = root / "plan.json"
            stats = make_plan(clips, plan, audio=audio, preset="kinetic", ratio="1:1")
            self.assertEqual((stats["timing"], stats["detected_onsets"]), ("onsets", 2))
            shots = json.loads(plan.read_text(encoding="utf-8"))["shots"]
            self.assertEqual([s["frames"] for s in shots], [16, 28, 16])
            self.assertEqual([s["transition"] for s in shots], ["cut", "whip_pan", "zoom_blur"])

            output = root / "out"
            result = render(plan, output, width=180)
            movie = output / "edit.mp4"
            report = json.loads((output / "report.json").read_text(encoding="utf-8"))
            self.assertEqual([item["end_frame"] for item in report["cuts"]], cuts + [60])
            picture, sound = probe(movie), probe(movie, "audio")
            self.assertEqual((result["frames"], picture.frames, sound.codec), (60, 60, "aac"))
            self.assertAlmostEqual(picture.duration, 2.0, delta=0.01)
            self.assertAlmostEqual(sound.duration, picture.duration, delta=1 / FPS)

            # Decode both streams to catch silent muxes and transitions shifting the cuts.
            raw_audio = run([*ff(), *source(movie), "-vn", "-ac", "1", "-ar", str(rate),
                             "-f", "f32le", "pipe:1"])
            samples = np.abs(np.frombuffer(raw_audio, dtype="<f4"))
            raw_video = run([*ff(), *source(movie), "-an", "-vf", "scale=8:8,format=rgb24",
                             "-f", "rawvideo", "pipe:1"])
            colors = np.frombuffer(raw_video, np.uint8).reshape(60, 64, 3).mean(axis=1)
            for i, frame in enumerate(cuts):
                part = samples[i * rate:(i + 1) * rate]
                self.assertGreater(part.max(), 0.05)
                self.assertAlmostEqual(i + part.argmax() / rate, frame / FPS, delta=1 / FPS)
                self.assertGreater(colors[frame, i], 220)
                self.assertGreater(colors[frame + 7, i + 1], 220)
                self.assertGreater(min(colors[frame + 4, i:i + 2]), 25)
