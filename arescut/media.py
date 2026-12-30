"""Local media input, short shot analysis and bounded sequential decoding."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import threading

import numpy as np
from PIL import Image

FORMATS = {".mp4": "mov", ".m4v": "mov", ".mov": "mov", ".mkv": "matroska",
           ".webm": "matroska", ".avi": "avi", ".wav": "wav", ".m4a": "mov",
           ".mp3": "mp3", ".flac": "flac"}
FPS = 30
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def tool(name):
    path = os.environ.get(name.upper() + "_EXE") or shutil.which(name)
    if not path and name == "ffprobe" and os.environ.get("FFMPEG_EXE"):
        sibling = Path(os.environ["FFMPEG_EXE"])
        path = sibling.with_name("ffprobe" + sibling.suffix)
    if not path or not Path(path).is_file():
        raise ValueError(f"Missing {name}. Set {name.upper()}_EXE or add it to PATH.")
    return str(Path(path).resolve())


def local(root, name, extensions):
    """Only project-relative ordinary files. Reject protocols, traversal and links."""
    if not isinstance(name, str) or not name.strip() or "\0" in name:
        raise ValueError("Expected a relative file path")
    win = PureWindowsPath(name)
    if (win.anchor or ":" in name or ".." in win.parts or win.suffix.lower() not in extensions
            or any(not part.isprintable() or part.endswith((" ", ".")) for part in win.parts)):
        raise ValueError("Unsupported or non-local input")
    root = root.resolve(strict=True)
    f = root
    for part in win.parts:
        f = f / part
        if f.is_symlink() or getattr(f, "is_junction", lambda: False)():
            raise ValueError("Linked media is not allowed")
    if not f.is_file() or not f.resolve().is_relative_to(root):
        raise ValueError(f"Missing local file: {win.name}")
    return f


def source(path):
    return ["-protocol_whitelist", "file", "-f", FORMATS[path.suffix.lower()], "-i", str(path)]


def ff():
    return [tool("ffmpeg"), "-nostdin", "-nostats", "-loglevel", "error",
            "-hide_banner", "-n", "-filter_threads", "2", "-threads", "2"]


def _media_env():
    """Keep the optional planner's credentials out of child media tools."""
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ARESCUT_API_KEY"):
        env.pop(key, None)
    return env


def run(command, timeout=90):
    proc = subprocess.run(command, capture_output=True, timeout=timeout, creationflags=HIDE,
                          env=_media_env())
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf-8", "replace")[-500:] or "Media operation failed")
    return proc.stdout


@dataclass(frozen=True)
class Info:
    width: int
    height: int
    duration: float
    frames: int
    audio: bool
    codec: str
    rate: str


def probe(path, kind="video"):
    keys = "stream=codec_type,codec_name,width,height,duration,nb_frames,avg_frame_rate,sample_aspect_ratio"
    data = json.loads(run([tool("ffprobe"), "-v", "error", "-show_entries",
                           keys + ":stream_disposition=attached_pic:stream_side_data=rotation:format=duration",
                           "-of", "json", *source(path)], timeout=20))
    streams = data.get("streams", [])
    item = next((i for i in streams if i["codec_type"] == kind and
                 not i.get("disposition", {}).get("attached_pic")), None)
    if item is None:
        raise ValueError(f"Missing {kind} stream in {path.name}")
    length = float(item.get("duration") or data.get("format", {}).get("duration") or 0)
    if not math.isfinite(length) or length <= 0:
        raise ValueError(f"Invalid duration: {path.name}")
    w, h = item.get("width", 0), item.get("height", 0)
    sar = item.get("sample_aspect_ratio")
    if sar not in (None, "N/A", "0:1"):
        x, y = map(int, sar.split(":"))
        if x > 0 and y > 0:
            w = round(w * x / y)
    if any(round(i.get("rotation", 0)) % 180 for i in item.get("side_data_list", [])):
        w, h = h, w
    if kind == "video" and (min(w, h) < 2 or max(w, h) > 16384 or max(w, h) > 6 * min(w, h)):
        raise ValueError("Unsupported video geometry")
    return Info(w, h, length, int(item.get("nb_frames", 0)), any(
        i["codec_type"] == "audio" for i in streams), item.get("codec_name", ""), item["avg_frame_rate"])


def choose_window(path, duration, span):
    """Heuristic, not semantic recognition. Penalize black tails, blown frames, hard cuts."""
    if duration < span + 0.18:
        return 0.0
    freq = 6
    raw = run([*ff(), *source(path), "-map", "0:V:0", "-t", "120", "-an", "-sn",
               "-vf", f"fps={freq},scale=72:48:flags=area,format=gray",
               "-f", "rawvideo", "pipe:1"])
    frames = np.frombuffer(raw, dtype="uint8").reshape((-1, 48, 72)).astype("float32")
    n = max(1, int(math.ceil(span * freq)))
    if len(frames) <= n:
        return 0.0
    brightness = frames.mean((1, 2))
    contrast = frames.std((1, 2))
    edges = np.abs(np.diff(frames, axis=2)).mean((1, 2))
    change = np.abs(np.diff(frames, axis=0, prepend=frames[:1])).mean((1, 2))
    score = (np.minimum(contrast, 55) / 55 + np.minimum(edges, 24) / 24 +
             np.minimum(change, 19) / 32 - 6 * ((brightness < 10) | (brightness > 249)) -
             3 * (change > 66))
    start = np.argmax(np.convolve(score, np.ones(n), "valid")) / freq
    return round(float(min(start, duration - span)), 5)


@contextmanager
def pipe(cmd, *, write=False, max_seconds=180):
    # Use the parent's stderr rather than leaving an unread PIPE that could deadlock.
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if write else subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL if write else subprocess.PIPE,
                            creationflags=HIDE, env=_media_env())
    stream = proc.stdin if write else proc.stdout
    expired = threading.Event()

    def stop():
        if proc.poll() is None:
            expired.set()
            proc.kill()

    watchdog = threading.Timer(max_seconds, stop)
    watchdog.daemon = True
    watchdog.start()
    try:
        yield stream
        # Decoders have a hard frame cap. Drain any final buffered bytes and
        # check their exit code too, instead of accepting a truncated input.
        if not write:
            while stream.read(262144):
                pass
        stream.close()
        rc = proc.wait(timeout=50)
        if expired.is_set() or rc != 0:
            raise ValueError("Media operation failed or timed out")
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        if not stream.closed:
            stream.close()


class Reader:
    """Forward sampling with a two-frame cache. No whole-video array in memory."""
    def __init__(self, stack, path, info, width, start, span, matte=False):
        bound = min(2048, int(width * 1.85))
        scale = min(1, bound / max(info.width, info.height))
        self.size = tuple(max(2, round(k * scale)) for k in (info.width, info.height))
        self.mode = "L" if matte else "RGB"
        self.bytes = math.prod(self.size) * (1 if matte else 3)
        self.index = -1
        self.frame = self.prev = None
        self.rate = FPS
        if info.rate and "/" in info.rate:
            a, b = map(int, info.rate.split("/"))
            if b and a / b > 45:
                self.rate = 60
        self.last = max(0, int(round(span * self.rate)) - 1)
        fmt = "gray" if matte else "rgb24"
        vf = f"fps={self.rate},scale={self.size[0]}:{self.size[1]}:flags=bicubic,setsar=1,format={fmt}"
        cmd = [*ff(), "-ss", str(start), *source(path), "-an", "-sn", "-map", "0:V:0",
               "-frames:v", str(self.last+1), "-vf", vf, "-threads", "1", "-f", "rawvideo", "pipe:1"]
        self.stream = stack.enter_context(pipe(cmd))

    def sample(self, progress):
        pos = min(1., max(0., progress)) * self.last
        goal = math.ceil(pos)
        while self.index < goal:
            raw = self.stream.read(self.bytes)
            if len(raw) != self.bytes:
                if not raw and self.frame is not None and self.last - self.index <= 2:
                    return self.frame
                raise ValueError("Truncated video stream")
            self.index += 1
            self.prev, self.frame = self.frame, Image.frombytes(self.mode, self.size, raw)
        if goal != self.index:
            raise ValueError("Sampling must go forward")
        if self.prev is None or goal == pos or goal - pos < .05:
            return self.frame
        if goal - pos > .95:
            return self.prev
        return Image.blend(self.prev, self.frame, pos - (goal - 1))
