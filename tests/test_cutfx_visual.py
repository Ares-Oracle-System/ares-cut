"""Synthetic frame tests. No user footage or external tools."""

import unittest

import numpy as np
from PIL import Image, ImageOps

from cutfx.visual import GRADES, MASKS, TRANSITIONS, grade, mask, transition


class VisualTests(unittest.TestCase):
    def setUp(self):
        x, y = np.meshgrid(np.arange(95), np.arange(157))
        self.a = Image.fromarray(np.stack([x*2, y, (x+y) % 256], axis=2).astype("uint8"))
        self.b = ImageOps.invert(self.a)

    def test_transitions_are_exact_at_ends_and_do_not_modify_sources(self):
        old = self.a.tobytes(), self.b.tobytes()
        for name in TRANSITIONS:
            with self.subTest(style=name):
                for p in (0, 1):
                    self.assertEqual(transition(self.a, self.b, p, name).tobytes(), old[p])
                mid = transition(self.a, self.b, 0.5, name)
                self.assertEqual((mid.mode, mid.size), ("RGB", self.a.size))
                self.assertNotIn(mid.tobytes(), old)
        self.assertEqual((self.a.tobytes(), self.b.tobytes()), old)

    def test_moving_frames_keep_corners_covered(self):
        for size in ((41, 95), (94, 31), (1, 1)):
            white = Image.new("RGB", size, "white")
            for name in ("whip_pan", "zoom_blur", "spin"):
                for p in (0.05, 0.35, 0.5, 0.66, 0.95):
                    with self.subTest(style=name, size=size, progress=p):
                        frame = transition(white, white, p, name)
                        self.assertGreaterEqual(np.asarray(frame).min(), 253)

    def test_luma_bright_region_reveals_first(self):
        self.a.paste("black", (0, 0, 95, 157))
        self.a.paste("white", (50, 0, 95, 157))
        self.b.paste("red", (0, 0, 95, 157))
        mid = transition(self.a, self.b, 0.5, "luma")
        self.assertEqual(mid.getpixel((10, 10)), (0, 0, 0))
        self.assertEqual(mid.getpixel((80, 10)), (255, 0, 0))

    def test_hard_feathered_and_inverse_masks(self):
        for shape in MASKS:
            with self.subTest(shape=shape):
                self.assertEqual(mask(1, 1, shape, feather=0).getpixel((0, 0)), 255)
                hard = mask(115, 179, shape, feather=0)
                self.assertEqual((hard.mode, hard.size), ("L", (115, 179)))
                self.assertEqual(set(np.unique(hard)), {0, 255})
                soft = mask(115, 179, shape)
                self.assertGreater(len(np.unique(soft)), 2)
                self.assertEqual(mask(115, 179, shape, invert=True).tobytes(),
                                 ImageOps.invert(soft).tobytes())
        circle = mask(100, 200, "circle", center=(0.3, 0.7), size=(0.4, 0.6), feather=0)
        self.assertEqual(circle.getbbox(), (10, 120, 50, 160))

    def test_grades_are_repeatable(self):
        old = self.a.tobytes()
        for name in GRADES:
            with self.subTest(style=name):
                result = grade(self.a, name)
                self.assertEqual((result.mode, result.size), ("RGB", self.a.size))
                self.assertEqual(result.tobytes() == old, name == "none")
                self.assertEqual(result.tobytes(), grade(self.a, name).tobytes())
        self.assertEqual(self.a.tobytes(), old)
        self.assertEqual(np.ptp(np.asarray(grade(self.a, "monochrome")), axis=2).max(), 0)

    def test_bad_inputs(self):
        for value in (-0.1, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                transition(self.a, self.b, value, "spin")
        with self.assertRaises(ValueError):
            transition(self.a, self.b.resize((20, 30)), 0.5, "spin")
        with self.assertRaises(ValueError):
            transition(self.a, self.b, 0, "bad-style")
        with self.assertRaises(ValueError):
            grade(self.a.convert("L"), "monochrome")
        with self.assertRaises(ValueError):
            grade(self.a, "bad-style")
        for args in (dict(size=(0, 0.5)), dict(feather=-1), dict(center=(1.5, 0.2))):
            with self.assertRaises(ValueError):
                mask(20, 30, "circle", **args)
