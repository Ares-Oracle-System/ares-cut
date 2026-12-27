import unittest

import numpy as np

from cutfx.beats import cut_frames, detect_onsets


class BeatTests(unittest.TestCase):
    def test_click_track(self):
        rate = 16000
        samples = np.zeros(2 * rate, dtype=np.float32)
        samples[rate // 10::rate // 2] = 1
        samples[rate // 5] = 0.4  # Closely spaced echo.
        peaks = detect_onsets(samples, rate)
        np.testing.assert_allclose(peaks, [0.1, 0.6, 1.1, 1.6], atol=0.01)
        self.assertEqual(cut_frames(4, 30, 2, onsets=peaks), [18, 33, 48, 60])

    def test_grid_and_fallback(self):
        self.assertEqual(cut_frames(4, 30, 2, bpm=120, offset=0.1), [18, 33, 48, 60])
        self.assertEqual(detect_onsets(np.zeros(8000), 8000), [])
        self.assertEqual(cut_frames(3, 30, 2, onsets=[]), [20, 40, 60])
        self.assertEqual(cut_frames(1, 29.97, 1), [30])

    def test_reserve_remaining_frames(self):
        ends = cut_frames(4, 30, 2, onsets=[0.4, 1.2, 1.68], min_frames=14, max_frames=16)
        self.assertEqual(ends[-1], 60)
        for size in np.diff([0] + ends):
            self.assertTrue(14 <= size <= 16)

    def test_invalid_inputs(self):
        for args in [(0, 30, 2), (3, 30, 1), (1, 30, 31), (1, 0, 1), (1, 30, np.nan)]:
            with self.assertRaises(ValueError):
                cut_frames(*args)
        for kwargs in ({"bpm": 0}, {"onsets": [np.inf]}, {"offset": np.nan}):
            with self.assertRaises(ValueError):
                cut_frames(2, 30, 2, **kwargs)
        for samples in ([[1, 2]], [np.nan], [np.inf]):
            with self.assertRaises(ValueError):
                detect_onsets(samples, 8000)
