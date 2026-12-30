"""Compile a small agent brief into a bounded, deterministic per-shot edit list."""
from dataclasses import dataclass
import json
import math
from pathlib import Path
from .media import FPS, Info, choose_window, local, probe

VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
VOICE = {".wav", ".mp3", ".flac", ".m4a"}
CUTS = {"cut", "diagonal", "iris", "push", "fade", "blades"}
LOOKS = {"cover", "detail", "triptych", "echo", "outro", "plain"}
CURVES = {"linear", "rush", "brake", "freeze", "flow"}
PRESETS = {
    "pulse": [
        ("cover", "rush", "cut", [0], 54),
        ("detail", "brake", "diagonal", [1], 36),
        ("detail", "rush", "push", [2], 30),
        ("triptych", "flow", "blades", [2, 0, 1], 54),
        ("echo", "freeze", "cut", [3], 42),
        ("outro", "brake", "iris", [3], 66),
    ],
    "paper": [
        ("cover", "flow", "cut", [0], 69),
        ("detail", "linear", "fade", [1], 55),
        ("detail", "flow", "cut", [2], 50),
        ("outro", "flow", "fade", [3], 78),
    ],
}


@dataclass(frozen=True)
class Asset:
    path: Path
    info: Info
    mask: Path | None
    offset: float | None
    limit: float | None
    label: str
    subline: str
    focus: tuple


@dataclass
class Job:
    root: Path
    template: str
    title: str
    tag: str
    slogan: str
    assets: list
    shots: list
    captions: list
    voice: Path | None
    frames: int
    warnings: list
    review: list
    locked: bool = False

    def compact(self):
        """A closed vocabulary only. No titles, paths, labels, transcripts or arbitrary needs."""
        return {"fps": FPS, "template": self.template, "route": "review" if self.review else "local",
                "can_decide": not self.locked and not self.review,
                "clips": [[i, round(a.offset*1000) if a.offset is not None else None,
                           round((a.limit or (a.info.duration-(a.offset or 0)))*1000), int(bool(a.mask))]
                          for i, a in enumerate(self.assets)],
                "timeline": [[s["frame"], s["frames"], [item["clip"] for item in s["sources"]]]
                             for s in self.shots],
                "captions": len(self.captions), "voice": bool(self.voice)}

    def summary(self):
        return {"template": self.template, "fps": FPS, "frames": self.frames,
                "seconds": round(self.frames / FPS, 4), "input_count": len(self.assets),
                "captions": len(self.captions), "audio": "voice" if self.voice else "silent",
                "route": "review" if self.review else "local",
                "review": self.review, "warnings": self.warnings, "timeline": self.shots}


class ReviewRequired(ValueError):
    """A brief requires work the renderer cannot provide. Never pretend it was done."""


def assess(needs, assets, data):
    if not isinstance(needs, list) or not all(isinstance(v, str) for v in needs):
        raise ValueError("needs must be a list of capability names")
    notes = []
    if len(needs) > 24:
        raise ValueError("Too many requirements")
    for need in dict.fromkeys(needs):
        if need == "subject_cutout" and all(a.mask is not None for a in assets):
            continue
        if need == "timed_cuts" and data.get("cut_at"):
            continue
        if need == "subtitles" and data.get("captions"):
            continue
        reasons = {
            "subject_cutout": "Supply matching subject mattes or finish masking in an editor.",
            "timed_cuts": "Provide cut_at times in seconds for every shot end.",
            "subtitles": "Provide timed captions. Speech recognition is not included.",
            "tracking": "Automatic identity tracking through occlusions requires review.",
            "speech_recognition": "Transcribe separately, then supply timed captions.",
            "beat_detection": "Mark beats externally and supply cut_at seconds.",
            "native_template": "Use the authorized template in the editor.",
            "editable_effects": "The renderer bakes transitions and graphic titles into pixels.",
            "original_audio": "This montage mutes source audio. Provide a separate narration track.",
        }
        notes.append({"need": words(need, 64), "reason": reasons.get(need, "Unsupported capability.")})
    return notes


def number(x, lo, hi):
    if type(x) not in (float, int) or not lo <= x <= hi or not math.isfinite(x):
        raise ValueError(f"Number outside {lo}..{hi}")
    return x


def check(data, fields):
    if not isinstance(data, dict) or set(data) - set(fields.split()):
        raise ValueError(f"Expected an object with only these fields: {fields}")


def words(s, limit):
    if not isinstance(s, str) or len(s) > limit or not all(ch.isprintable() or ch == "　" for ch in s):
        raise ValueError(f"Text must be a single line, at most {limit} characters")
    return s.strip()


def asset(root, spec):
    if isinstance(spec, str):
        spec = {"file": spec}
    check(spec, "file matte start length label subline focus")
    file = local(root, spec.get("file"), VIDEO)
    info = probe(file)
    if not 0.2 <= info.duration <= 7200:
        raise ValueError("Each clip must be 0.2 seconds to 2 hours")
    mask = None
    if "matte" in spec:
        mask = local(root, spec["matte"], VIDEO)
        aux = probe(mask)
        if (aux.width, aux.height) != (info.width, info.height) or abs(aux.duration - info.duration) > 1/FPS:
            raise ValueError("Matte size and duration must match its source")
    start = number(spec["start"], 0, info.duration - .2) if "start" in spec else None
    length = number(spec["length"], .2, min(30, info.duration - (start or 0))) if "length" in spec else None
    focus = spec.get("focus", [.5, .5])
    if not isinstance(focus, list) or len(focus) not in (2, 4):
        raise ValueError("focus needs [x,y] or [x,y,end_x,end_y] between 0 and 1")
    return Asset(file, info, mask, start, length, words(spec.get("label", ""), 25),
                 words(spec.get("subline", ""), 36), tuple(number(x, 0, 1) for x in focus))


def defaults(template, count):
    result = []
    for look, curve, fx, ids, frames in PRESETS[template]:
        if look == "triptych" and count < 3:
            continue
        if look == "echo" and count < 2:
            continue
        if look == "detail" and ids[0] >= count:
            continue
        if look == "outro":
            # Include every additional source once, before closing on the last hero.
            for extra in range(3, count-1):
                result.append(dict(look="detail", curve="flow", transition="cut",
                                   clips=[extra], frames=42 if template == "pulse" else 60))
            ids = [count-1]
        result.append(dict(look=look, curve=curve, transition=fx,
                           clips=[min(i, count-1) for i in ids], frames=frames))
    return result


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def read_object(path):
    path = Path(path)
    if (path.suffix.lower() != ".json" or path.is_symlink() or not path.is_file()
            or path.stat().st_size > 256_000):
        raise ValueError("Use a local JSON file up to 256 KB")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    except RecursionError as exc:
        raise ValueError("JSON nesting too deep") from exc


def compile_job(path, *, decision=None):
    data = read_object(path)
    path = Path(path).resolve(strict=True)
    check(data, "template title tag slogan clips shots captions voice needs cut_at")
    if decision is not None:
        edits = decision if isinstance(decision, dict) else read_object(decision)
        check(edits, "shots")
        if "shots" not in edits or "shots" in data or "cut_at" in data:
            raise ValueError("Decision needs shots and a brief without locked shots or cut_at")
        # Keep local files, titles, requirements, voice and captions under the user's control.
        data["shots"] = edits["shots"]
    mode = data.get("template", "pulse")
    if not isinstance(mode, str) or mode not in PRESETS:
        raise ValueError("template must be pulse or paper")
    specs = data.get("clips")
    if not isinstance(specs, list) or not 1 <= len(specs) <= 24:
        raise ValueError("Use 1..24 clips")
    assets = [asset(path.parent, spec) for spec in specs]
    review = assess(data.get("needs", []), assets, data)
    shots, cache, total, warnings = [], {}, 0, []
    if any(a.info.audio for a in assets):
        warnings.append("Original clip audio is muted. Provide a separate voice track if needed.")
    patterns = data.get("shots", defaults(mode, len(assets)))
    if not isinstance(patterns, list) or not 1 <= len(patterns) <= 60:
        raise ValueError("Use 1..60 shots")
    markers = data.get("cut_at", [])
    if "cut_at" in data and (not isinstance(markers, list) or len(markers) != len(patterns)):
        raise ValueError("cut_at needs one end time per shot, including the final duration")
    for index, cut in enumerate(patterns):
        check(cut, "look clips frames transition curve")
        ids = cut.get("clips")
        frames = cut.get("frames")
        if markers:
            frames = round(number(markers[index], 0, 120)*FPS)-total
        look = cut.get("look", "plain")
        transition = cut.get("transition", "cut")
        curve = cut.get("curve", "linear")
        if type(frames) is not int or not 12 <= frames <= 900:
            raise ValueError("Shot length in frames must be 12..900")
        if (not all(isinstance(tag, str) for tag in (look, transition, curve))
                or look not in LOOKS or transition not in CUTS or curve not in CURVES):
            raise ValueError("Unknown layout, transition or speed curve")
        if index == 0 and transition != "cut":
            raise ValueError("Start with a cut")
        if not isinstance(ids, list) or len(ids) != (3 if look == "triptych" else 1):
            raise ValueError("Triptych requires 3 clips, other layouts require 1")
        sources = []
        for i in ids:
            if type(i) is not int or not 0 <= i < len(assets):
                raise ValueError("Invalid zero-based clip index")
            a = assets[i]
            remaining = a.info.duration - (a.offset or 0.)
            span = a.limit or min(remaining, frames / FPS * (1.3 if curve == "rush" else 1.1))
            key = (i, round(span, 5))
            if key not in cache:
                cache[key] = a.offset if a.offset is not None else choose_window(a.path, a.info.duration, span)
            if span < frames / FPS * .5:
                warnings.append(f"Shot {index+1} uses a short source. Inspect slow motion.")
            sources.append({"clip": i, "in": cache[key], "span": round(span, 6), "matte": bool(a.mask)})
        shots.append(dict(frame=total, frames=frames, look=look, curve=curve,
                          transition=transition, sources=sources))
        total += frames
    if total > 120 * FPS:
        raise ValueError("Maximum 120 seconds per brief")
    length = total/FPS
    voice = None
    if "voice" in data:
        voice = local(path.parent, data["voice"], VOICE)
        if probe(voice, "audio").duration > length+.001:
            raise ValueError("Voice exceeds timeline. Extend the shots or trim the recording first.")
    cues, prev = data.get("captions", []), 0
    if not isinstance(cues, list) or len(cues) > 300:
        raise ValueError("Use up to 300 caption cues")
    for cue in cues:
        check(cue, "start end text")
        start = number(cue.get("start"), prev, length)
        prev = number(cue.get("end"), start + .1, length+.00001)
        if not words(cue.get("text"), 48) or "-->" in cue["text"]:
            raise ValueError("Invalid caption text")
        cue["text"] = cue["text"].strip()
    return Job(path.parent, mode, words(data.get("title", ""), 24), words(data.get("tag", ""), 32),
               words(data.get("slogan", ""), 36), assets, shots, cues, voice, total, warnings, review,
               "shots" in data or "cut_at" in data)


def srt_time(seconds):
    seconds, ms = divmod(round(seconds * 1000), 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes // 60:02}:{minutes % 60:02}:{seconds:02},{ms:03}"


def srt(cues):
    return "".join(f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n\n"
                   for i, c in enumerate(cues, 1))
