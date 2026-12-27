"""Build a small, editable cut list. The reference is never a render input."""
import json
from pathlib import Path

import numpy as np

from arescut.media import FPS, ff, local, probe, run, source, tool
from .beats import cut_frames, detect_onsets
from .reference import analyze
from .visual import GRADES, MASKS, TRANSITIONS

VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
IMAGE = {".jpg", ".jpeg", ".webp", ".png"}
AUDIO = {".wav", ".flac", ".m4a", ".mp3"}
RATIOS = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5)}
CURVES = ("linear", "brake", "flow", "rush", "freeze")
PRESETS = {
    "clean": ("cut", "match_dissolve"),
    "kinetic": ("whip_pan", "zoom_blur", "flash", "spin", "prism"),
    "soft": ("light_leak", "match_dissolve", "wipe_left", "luma"),
    "reference": ("cut",),
}


def number(value, low, high, label):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return value


def fields(data, allowed, label):
    if not isinstance(data, dict) or set(data) - set(allowed):
        raise ValueError(f"Unexpected {label} fields. Allowed: {', '.join(allowed)}")


def validate(plan):
    fields(plan, ("version", "ratio", "shots", "audio"), "timeline")
    if type(plan.get("version")) is not int or plan["version"] != 1 or plan.get("ratio") not in tuple(RATIOS):
        raise ValueError("Expected version 1 and a supported ratio")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not 1 <= len(shots) <= 120:
        raise ValueError("Expected 1 to 120 shots")
    total = 0
    for i, shot in enumerate(shots):
        fields(shot, ("file", "frames", "start", "span", "transition", "blend",
                      "grade", "curve", "zoom", "focus", "mask", "background", "layout"), "shot")
        if not isinstance(shot.get("file"), str):
            raise ValueError("Missing shot file")
        frames = number(shot.get("frames"), 2, FPS*120, "frames")
        blend = number(shot.get("blend", 8), 2, 18, "blend")
        if type(frames) is not int or type(blend) is not int:
            raise ValueError("Frame counts must be integers")
        total += frames
        number(shot.get("start", 0), 0, 86400, "start")
        if "span" in shot:
            number(shot["span"], 1/FPS, 120, "span")
        number(shot.get("zoom", 1), 0.5, 3, "zoom")
        focus = shot.get("focus", [0.5, 0.5])
        if not isinstance(focus, list) or len(focus) not in (2, 4):
            raise ValueError("focus expects [x,y] or [x0,y0,x1,y1]")
        for f in focus:
            number(f, 0, 1, "focus")
        if shot.get("grade", "none") not in GRADES or shot.get("curve", "linear") not in CURVES:
            raise ValueError("Unknown grade or curve")
        if shot.get("transition", "cut") not in ("cut", *TRANSITIONS):
            raise ValueError("Unknown transition")
        if not i and shot.get("transition", "cut") != "cut":
            raise ValueError("First shot must start with cut")
        if shot.get("layout", "full") not in ("full", "split", "stack", "pip"):
            raise ValueError("Unknown layout")
        if "mask" in shot:
            m = shot["mask"]
            fields(m, ("shape", "size", "center", "feather", "invert"), "mask")
            if m.get("shape") not in MASKS or type(m.get("invert", False)) is not bool:
                raise ValueError("Invalid mask shape or inversion")
            number(m.get("feather", .025), 0, 1, "feather")
            for k in ("center", "size"):
                if k in m:
                    if not isinstance(m[k], list) or len(m[k]) != 2:
                        raise ValueError(f"Expected two values for {k}")
                    for coord in m[k]:
                        number(coord, 0.001 if k == "size" else 0, 1, k)
    if total > 120 * FPS:
        raise ValueError("Timeline exceeds 120 seconds")
    return total


def relative(path, root, extensions):
    path = Path(path).absolute()
    if not path.is_relative_to(root):
        raise ValueError("Keep media beneath the directory containing the plan")
    name = path.relative_to(root).as_posix()
    local(root, name, extensions)
    return name


def rhythm(audio, seconds):
    raw = run([*ff(), *source(audio), "-t", str(seconds), "-map", "0:a:0",
               "-ac", "1", "-ar", "22050", "-f", "f32le", "pipe:1"])
    return detect_onsets(np.frombuffer(raw, dtype="<f4"), 22050)


def report_ends(path):
    """Import only frame positions from arescut or cutfx. Ignore all source paths."""
    path = Path(path)
    if path.suffix.lower() != ".json" or path.stat().st_size > 512_000:
        raise ValueError("Expected a local montage report up to 512 KB")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("fps") != FPS:
        raise ValueError("Expected a 30 fps montage report")
    rows = data.get("timeline", data.get("cuts"))
    if not isinstance(rows, list) or not 1 <= len(rows) <= 120:
        raise ValueError("Expected 1 to 120 cuts")
    ends = []
    last = 0
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid cut in report")
        if "timeline" in data:
            if row.get("frame") != last or type(row.get("frames")) is not int:
                raise ValueError("Expected consecutive shots")
            end = last + row["frames"]
        else:
            end = row.get("end_frame")
        if type(end) is not int or not last+2 <= end <= FPS*120:
            raise ValueError("Invalid frame boundary in report")
        ends.append(end)
        last = end
    if data.get("frames", last) != last:
        raise ValueError("Report length mismatch")
    return ends


def make_plan(clips, output, *, reference=None, timing_report=None, audio=None, bpm=None, offset=0.0,
              duration=None, ratio="9:16", preset=None, threshold=0.25):
    output = Path(output).absolute()
    if output.suffix.lower() != ".json":
        raise ValueError("Plan output needs a .json extension")
    if output.exists():
        raise FileExistsError("Choose a new plan name")
    root = output.parent
    names = [relative(path, root, VIDEO | IMAGE) for path in clips]
    if not 1 <= len(names) <= 120:
        raise ValueError("Provide 1 to 120 clips")
    plan = {"version": 1, "ratio": ratio, "shots": []}
    if audio:
        plan["audio"] = relative(audio, root, AUDIO)
    if (reference or timing_report) and (bpm is not None or offset or (reference and timing_report)):
        raise ValueError("Use one timing source at a time")
    if bpm is not None:
        number(bpm, 1, 600, "bpm")
    seconds = number(duration, .4, 120, "duration") if duration is not None else None
    stats = {"inputs": len(names), "detected_onsets": 0}
    if timing_report:
        ends = report_ends(timing_report)
        if seconds is not None:
            ends = [round(end * FPS * seconds / ends[-1]) for end in ends]
        stats["timing"] = "report"
    elif reference:
        if any(Path(reference).samefile(p) for p in clips):
            raise ValueError("Use your own replacement clips, separate from the reference")
        profile = analyze(Path(reference), ffmpeg=tool("ffmpeg"), threshold=threshold)
        ref = profile["shots"]
        if not ref or len(ref) > 120:
            raise ValueError("Reference must contain 1 to 120 shots; use a shorter excerpt")
        seconds = seconds or min(120, profile["duration"])
        ends = [round(s["end"] * FPS * seconds / profile["duration"]) for s in ref]
        ends[-1] = round(seconds * FPS)
        stats["timing"] = "reference"
    else:
        seconds = seconds or (min(probe(Path(audio).resolve(), "audio").duration, 120)
                              if audio else min(120, 2 * len(names)))
        onsets = rhythm(Path(audio).resolve(), seconds) if audio and bpm is None else []
        ends = cut_frames(len(names), FPS, seconds, onsets=onsets, bpm=bpm, offset=offset,
                          min_frames=6, max_frames=FPS*120)
        stats.update(timing="bpm" if bpm else "onsets" if onsets else "even",
                     detected_onsets=len(onsets))
    preset = preset or ("reference" if reference else "clean")
    if preset not in PRESETS or (preset == "reference" and not reference):
        raise ValueError("Select a valid preset")
    previous = 0
    for i, end in enumerate(ends):
        transitions = PRESETS[preset]
        style = transitions[(i-1) % len(transitions)]
        if preset == "reference" and ref[i].get("transition") == "fade":
            style = "match_dissolve"
        shot = {"file": names[i % len(names)], "frames": end - previous,
                "transition": style if i else "cut"}
        if preset == "kinetic":
            shot.update(curve="rush", zoom=1.12)
        elif preset == "soft":
            shot.update(curve="flow", zoom=1.06)
        elif preset == "reference" and ref[i].get("motion", 0) > 0.12:
            shot.update(zoom=1.07)
        plan["shots"].append(shot)
        previous = end
    total = validate(plan)
    with output.open("x", encoding="utf-8") as file:
        json.dump(plan, file, indent=2, ensure_ascii=False, allow_nan=False)
    return dict(stats, frames=total, shots=len(ends), seconds=round(total/FPS, 3),
                used_inputs=min(len(ends), len(names)), plan=output.name)
