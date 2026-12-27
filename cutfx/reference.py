"""Extract timing and motion estimates from a local, authorized reference clip."""

import math
from numbers import Real
from pathlib import Path, PureWindowsPath

import numpy as np


def _frames(stream):
    size = 64 * 48 * 3
    while data := stream.read(size):
        if len(data) != size:
            raise ValueError("Incomplete reference frame")
        yield np.frombuffer(data, np.uint8).reshape(-1, 3)


def _changes(frames):
    # Only retain two prior thumbnails. The scalar at index i describes the
    # change INTO frame i, so it can be excluded from the new shot's motion.
    scores, pixels, drift = [], [], []
    older = previous = hist = None
    for rgb in frames:
        rgb = rgb.reshape(-1, 3)
        current = rgb.astype(np.float32) / 255
        bins = np.bincount(((rgb >> 4) + [0, 16, 32]).ravel(), minlength=48)
        score = delta = shift = 0.0
        if previous is not None:
            change = current - previous
            delta = float(np.abs(change).mean())
            shift = float(np.abs(change.mean(axis=0)).mean())
            distance = np.abs(bins - hist).sum() / (2 * rgb.size)
            # Gate the histogram term to avoid cuts from minor quantization noise.
            score = min(1.0, 1.15 * delta + .45 * distance * min(1., 8 * delta))
            if older is not None and min(delta, pixels[-1]) > .06:
                if np.abs(current - older).mean() < .2 * min(delta, pixels[-1]):
                    # A one-frame flash returns to essentially the same picture.
                    scores[-1] = pixels[-1] = drift[-1] = score = delta = shift = 0.
        scores.append(score)
        pixels.append(delta)
        drift.append(shift)
        older, previous, hist = previous, current, bins
    if not pixels:
        raise ValueError("No video samples in reference")
    return np.asarray(scores), np.asarray(pixels), np.asarray(drift)


def _rhythm(frames, fps, threshold, min_shot, max_seconds):
    scores, pixels, drift = _changes(frames)
    n = len(scores)
    duration = min(max_seconds, n / fps)
    # A sustained global colour shift suggests a fade. Collapse its full ramp
    # to one edit before seeking isolated hard-cut peaks.
    ramp = (drift >= np.maximum(.008, .7 * pixels)) & (pixels <= .25)
    candidates = {}
    for a, b in np.flatnonzero(np.diff(np.r_[False, ramp, False])).reshape(-1, 2):
        if 3 <= b - a <= 1.5 * fps and drift[a:b].sum() >= threshold * .6:
            candidates[int((a + b) // 2)] = ("fade", float(drift[a:b].sum()))
            scores[a:b] = pixels[a:b] = 0

    peaks = ((scores >= threshold) & (scores > np.r_[0, scores[:-1]]) &
             (scores >= np.r_[scores[1:], 0]))
    radius = max(2, round(fps * .35))
    for i in np.flatnonzero(peaks):
        local = scores[max(0, i - radius):i + radius + 1]
        if scores[i] > 1.5 * np.median(local):
            candidates[int(i)] = ("cut", scores[i])

    # Cooldown includes the first and last shot. Prefer the stronger peak.
    starts = [0]
    for i in sorted(candidates):
        if min(i / fps, duration - i / fps) + 1e-9 < min_shot:
            continue
        if (i - starts[-1]) / fps >= min_shot:
            starts.append(i)
        elif starts[-1] and candidates[i][1] > candidates[starts[-1]][1]:
            starts[-1] = i
    shots = []
    for a, b in zip(starts, starts[1:] + [n]):
        inside = pixels[a + 1:b]
        energy = min(1., float(inside.mean()) * fps / 1.5) if inside.size else 0.
        shots.append({"start": round(a / fps, 6), "end": round(min(b / fps, duration), 6),
                      "motion": round(energy, 4), "transition": candidates[a][0] if a else "cut"})
    return {"duration": round(duration, 6), "shots": shots}


def analyze(path: Path, *, ffmpeg: str, max_seconds=120, fps=12,
            threshold=0.25, min_shot=0.4) -> dict:
    """Sample local video only. Times are seconds to within one sample.

    Each transition enters its shot. Motion is a 0–1 inter-frame change proxy
    that includes subject movement as well as camera movement.
    """
    from arescut.media import pipe, probe, source
    from arescut.plan import VIDEO

    limits = (max_seconds, fps, threshold, min_shot)
    if (any(isinstance(x, bool) or not isinstance(x, Real) or not math.isfinite(x) for x in limits)
            or not .001 <= max_seconds <= 600 or not 1 <= fps <= 60
            or not 0 < threshold <= 1 or min_shot <= 0):
        raise ValueError("Invalid reference duration, sample rate, threshold or minimum shot")
    path = Path(path)
    win = PureWindowsPath(path)
    if (win.drive.startswith("\\\\") or ":" in str(path)[len(win.drive):]
            or path.suffix.lower() not in VIDEO or not path.is_file()
            or PureWindowsPath(path.resolve()).drive.startswith("\\\\")):
        raise ValueError("Expected a local reference video file")
    fps = float(fps)
    # Sampling an extra thumbnail at EOF must not lengthen the edit.
    max_seconds = min(float(max_seconds), probe(path.resolve()).duration)
    filters = f"setpts=PTS-STARTPTS,fps={fps}:eof_action=pass,scale=64:48:flags=area,format=rgb24"
    cmd = [str(ffmpeg), "-nostdin", "-v", "error", "-xerror", "-filter_threads", "2",
           "-threads", "2", "-t", str(max_seconds), *source(path.resolve()),
           "-map", "0:V:0", "-an", "-sn", "-dn", "-vf", filters, "-threads", "1",
           "-frames:v", str(math.ceil(fps * max_seconds)), "-f", "rawvideo", "pipe:1"]
    with pipe(cmd) as stream:
        return _rhythm(_frames(stream), fps, threshold, min_shot, max_seconds)
