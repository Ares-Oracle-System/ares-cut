"""Find audio transients and plan frame-accurate cuts without a tempo model."""

from bisect import bisect_left
import math
from numbers import Integral, Real

import numpy as np


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def detect_onsets(samples, sample_rate, *, min_gap=0.22) -> list[float]:
    """Return prominent spectral-flux peaks in seconds, spaced by min_gap."""
    rate = _finite(sample_rate, "sample_rate")
    gap = _finite(min_gap, "min_gap")
    if rate <= 0 or gap < 0:
        raise ValueError("sample_rate must be positive and min_gap nonnegative")
    x = np.asarray(samples)
    if x.ndim != 1 or x.dtype.kind not in "fiu" or not np.isfinite(x).all():
        raise ValueError("samples must be a finite mono signal")
    if not x.size or x.min() == x.max():
        return []

    # Start with an empty window so a transient at sample zero is detectable.
    width = 2 ** max(4, min(13, round(math.log2(rate) + math.log2(0.032))))
    hop = width // 4
    signal = np.pad(x, (width, width // 2))
    windows = np.lib.stride_tricks.sliding_window_view(signal, width)[::hop]
    taper = np.hanning(width)
    previous = np.zeros(width // 2 + 1)
    flux = np.empty(len(windows))
    # Bound the temporary FFT storage independently of the soundtrack length.
    for start in range(0, len(windows), 256):
        spectra = np.abs(np.fft.rfft(windows[start:start + 256] * taper))
        rise = np.diff(spectra, axis=0, prepend=previous[None, :])
        flux[start:start + len(spectra)] = np.maximum(rise, 0).sum(axis=1)
        previous = spectra[-1].copy()

    peaks = np.flatnonzero((flux[1:-1] > flux[:-2]) &
                           (flux[1:-1] >= flux[2:]) &
                           (flux[1:-1] > flux.max() * 0.015)) + 1
    radius = max(2, round(0.2 * rate / hop))
    selected = []
    for index in peaks:
        nearby = flux[max(0, index - radius):index + radius + 1]
        if flux[index] <= 2 * np.median(nearby):
            continue
        # The rising edge of the Hann window peaks before its centre.
        position = max(0.0, (int(index) - 1.5) * hop / rate)
        if selected and position - selected[-1][0] < gap:
            if flux[index] > selected[-1][1]:
                selected[-1] = (position, flux[index])
        else:
            selected.append((position, flux[index]))
    return [time for time, _ in selected]


def cut_frames(count, fps, duration, *, onsets=None, bpm=None, offset=0.0,
               min_frames=12, max_frames=900) -> list[int]:
    """Return count cumulative end frames, including round(fps * duration).

    Times are in seconds. Explicit BPM overrides detected onsets. Offset shifts
    the grid or onset timestamps. A distant or infeasible beat is skipped.
    """
    for value in (count, min_frames, max_frames):
        if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
            raise ValueError("count and frame limits must be positive integers")
    count, min_frames, max_frames = map(int, (count, min_frames, max_frames))
    fps = _finite(fps, "fps")
    duration = _finite(duration, "duration")
    shift = _finite(offset, "offset") * fps
    if fps <= 0 or duration <= 0 or not math.isfinite(fps * duration + abs(shift)):
        raise ValueError("fps and duration must be positive with finite frame positions")
    total = round(fps * duration)
    if not count * min_frames <= total <= count * max_frames:
        raise ValueError("duration cannot fit all clips within the frame limits")
    if bpm is not None:
        tempo = _finite(bpm, "bpm")
        if tempo <= 0:
            raise ValueError("bpm must be positive")
        period = fps * 60 / tempo
        if not math.isfinite(period) or period <= 0:
            raise ValueError("invalid beat period")
        shift %= period
    else:
        beats = []
        for time in (() if onsets is None else onsets):
            frame = _finite(time, "onset") * fps + shift
            if 0 < frame < total:
                beats.append(round(frame))
        beats.sort()

    spacing = total / count
    tolerance = min(0.4 * spacing, 0.5 * fps)
    ends = []
    previous = 0
    for i in range(1, count):
        # Reserve enough frames for every remaining clip before snapping.
        low = max(previous + min_frames, total - (count - i) * max_frames)
        high = min(previous + max_frames, total - (count - i) * min_frames)
        target = min(high, max(low, i * spacing))
        if bpm is not None and period <= 1:
            candidates = (round(target),)
        elif bpm is not None:
            k = math.floor((target - shift) / period)
            candidates = (round(shift + j * period) for j in (k, k + 1))
        else:
            k = bisect_left(beats, target)
            candidates = beats[max(0, k - 1):k + 1]
        usable = (b for b in candidates if low <= b <= high and abs(b - target) <= tolerance)
        previous = min(usable, key=lambda b: abs(b - target), default=round(target))
        ends.append(previous)
    return ends + [total]
