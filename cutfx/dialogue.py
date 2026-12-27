"""Remove long quiet gaps using the same 30 fps clock for picture and sound."""

import json
import math
from pathlib import Path, PureWindowsPath
import tempfile

from arescut.media import FPS, ff, local, probe, run, source
from arescut.render import verify

_VIDEO = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi"}
_RATE = 48000
_BLOCK = _RATE // FPS


def _path(value):
    win = PureWindowsPath(value)
    if (win.drive.startswith("\\\\") or ".." in win.parts or
            any(":" in part for part in win.parts if part != win.anchor)):
        raise ValueError("Use a local path without traversal or network shares")
    path = Path(value).absolute()
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("Linked paths are not allowed")
    return path


def _quiet(path, clock, frames, threshold, minimum):
    filters = (f"{clock},silencedetect=n={threshold}dB:d={minimum},"
               "ametadata=mode=print:file=-")
    data = run([*ff(), "-xerror", *source(path), "-map", "0:a:0", "-af", filters,
                "-f", "null", "-"], timeout=180)
    spans = []
    start = None
    for line in data.decode("utf-8", "replace").splitlines():
        key, _, value = line.partition("=")
        if key == "lavfi.silence_start":
            start = float(value)
        elif key == "lavfi.silence_end" and start is not None:
            spans.append((start, float(value)))
            start = None
    # FFmpeg logs a trailing silence end at EOF but has no next frame for metadata.
    if start is not None:
        spans.append((start, frames / FPS))
    return spans


def _keep(spans, frames, padding):
    keep = []
    cursor = 0
    for start, end in spans:
        # Round into the gap, never into the speech on either side.
        left = math.ceil((start + padding) * FPS) if start > 0 else 0
        right = math.floor((end - padding) * FPS) if end < frames / FPS else frames
        if right <= left:
            continue
        if left > cursor:
            keep.append((cursor, left))
        cursor = right
    if cursor < frames:
        keep.append((cursor, frames))
    if not keep:
        raise ValueError("Entire recording is silent at this threshold. Lower threshold_db.")
    if len(keep) > 120:
        raise ValueError("More than 120 retained segments. Increase min_silence or split the input.")
    return keep


def tighten(path: Path, output: Path, *, threshold_db=-38.0, min_silence=0.55,
            padding=0.12) -> dict:
    """Write edit.mp4 and report.json to a new directory. All times are seconds."""
    for value in (threshold_db, min_silence, padding):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Dialogue parameters must be finite numbers")
    if not -90 <= threshold_db <= -5 or not 0.1 <= min_silence <= 30:
        raise ValueError("Use threshold_db from -90 to -5 and min_silence from 0.1 to 30")
    if not 0 <= padding < min_silence / 2:
        raise ValueError("padding must be nonnegative and less than half min_silence")
    output = _path(output)
    if output.exists():
        raise FileExistsError("Choose a new output directory")
    path = _path(path)
    path = local(path.parent, path.name, _VIDEO)
    info = probe(path)
    if not info.audio:
        raise ValueError("Dialogue editing needs a video with an audio track")
    if not 0.2 <= info.duration <= 600:
        raise ValueError("Use a 0.2 to 600 second clip. Split longer recordings first.")
    if max(info.width, info.height) > 3840 or info.width * info.height > 3840 * 2160:
        raise ValueError("Resize the source to 4K or smaller before editing")
    if abs(probe(path, "audio").duration - info.duration) > 0.25:
        raise ValueError("Source audio and video differ by over 0.25 seconds. Align them first.")

    frames = round(info.duration * FPS)
    samples = frames * _BLOCK
    clock = (f"aresample={_RATE}:async=1:first_pts=0,apad=whole_len={samples},"
             f"atrim=end_sample={samples}")
    silence = _quiet(path, clock, frames, threshold_db, min_silence)
    keep = _keep(silence, frames, padding)
    total = sum(end - start for start, end in keep)
    # Split audio into exactly one video frame per block. Both select filters
    # can then use identical zero-based indices without accumulating drift.
    expr = "+".join(f"between(n,{start},{end - 1})" for start, end in keep)
    width, height = (n + n % 2 for n in (info.width, info.height))
    video = (f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop=1,trim=end_frame={frames},"
             f"select='{expr}',setpts=N/({FPS}*TB),scale={width}:{height},setsar=1")
    audio = f"{clock},asetnsamples=n={_BLOCK}:p=1,aselect='{expr}',asetpts=N/SR/TB"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".arescut-") as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        movie = stage / "edit.mp4"
        run([*ff(), "-xerror", *source(path), "-map", "0:V:0", "-map", "0:a:0",
             "-map_metadata", "-1", "-map_chapters", "-1", "-vf", video, "-af", audio,
             "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-crf", "17",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
             str(movie)], timeout=1800)
        checked = verify(movie, total, (width, height), True)
        sound = probe(movie, "audio")
        if sound.codec != "aac" or abs(sound.duration - total / FPS) > 1 / FPS:
            raise ValueError("Output audio does not match the planned duration")
        report = {
            "source": path.name, "source_frames": frames, "fps": FPS,
            "threshold_db": threshold_db, "min_silence": min_silence, "padding": padding,
            "silence_seconds": [list(pair) for pair in silence],
            "keep_frames": [list(pair) for pair in keep], "end_exclusive": True,
            "frames": total, "seconds": total / FPS, "removed_frames": frames - total,
            "audio_seconds": sound.duration, "output": checked,
        }
        (stage / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                            encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise FileExistsError("Destination appeared during render")
        stage.rename(output)
    return report
