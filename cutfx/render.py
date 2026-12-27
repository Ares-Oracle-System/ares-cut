"""Stream two moving shots through a bounded transition, then verify the MP4."""
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile

from PIL import Image, ImageFilter, ImageOps
from arescut.look import time_curve
from arescut.media import FPS, Reader, ff, local, probe, run, source
from arescut.render import encoder, verify
from .plan import AUDIO, IMAGE, RATIOS, VIDEO, validate
from .visual import grade, mask, transition


def fit(image, size, focus, zoom):
    w, h = size
    scale = min(image.width/w, image.height/h) / zoom
    cw, ch = w*scale, h*scale
    x = max(0, min(image.width-cw, focus[0]*image.width-cw/2))
    y = max(0, min(image.height-ch, focus[1]*image.height-ch/2))
    box = (x, y, min(image.width, x+cw), min(image.height, y+ch))
    return image.resize(size, Image.Resampling.BICUBIC, box=box)


def sampler(stack, path, shot, size, seconds):
    if path.suffix.lower() in IMAGE:
        with Image.open(path) as raw:
            if raw.width * raw.height > 40_000_000:
                raise ValueError("Image exceeds 40 MP")
            im = ImageOps.exif_transpose(raw).convert("RGB")
        return lambda t: im
    info = probe(path)
    start = shot.get("start", 0)
    available = info.duration - start
    if available < 1/FPS:
        raise ValueError("Start falls outside the clip")
    span = shot.get("span", min(seconds, available))
    if span > available + .001:
        raise ValueError("Requested span exceeds clip length")
    reader = Reader(stack, path, info, max(size), start, span)
    return reader.sample


def frames_for(root, shot, size, length):
    w, h = size
    layout = shot.get("layout", "full")
    focus = shot.get("focus", [0.5, 0.5])
    z = shot.get("zoom", 1)
    alpha = None
    if "mask" in shot:
        alpha = mask(w, h, **shot["mask"])
    with ExitStack() as stack:
        main = sampler(stack, local(root, shot["file"], VIDEO | IMAGE), shot, size, length/FPS)
        other = None
        if "background" in shot:
            bg = local(root, shot["background"], VIDEO | IMAGE)
            other = sampler(stack, bg, {}, size, length/FPS)
        for i in range(length):
            t = i/(length-1)
            u = time_curve(t, shot.get("curve", "linear"))
            smooth = t*t*(3-2*t)
            point = focus if len(focus) == 2 else [
                a + smooth*(b-a) for a,b in zip(focus[:2], focus[2:])]
            zoom = 1+(z-1)*smooth if z >= 1 else 1/z+(1-1/z)*smooth
            raw = main(u)
            im = fit(raw, size, point, zoom)
            if alpha is not None or layout != "full":
                if other:
                    back_raw = other(u)
                else:
                    back_raw = im.resize((max(w//6, 1), max(h//6, 1))).filter(
                        ImageFilter.GaussianBlur(4))
                bg = fit(back_raw, size, (.5,.5), 1)
                if layout == "pip":
                    inset = (round(w*.38), round(h*.38))
                    tile = im.resize(inset)
                    bg.paste(tile, (round(w*.56), round(h*.065)),
                             alpha.resize(inset) if alpha else None)
                    im = bg
                elif layout in ("split", "stack"):
                    part = (w//2, h) if layout == "split" else (w, h//2)
                    pos = (part[0], 0) if layout == "split" else (0, part[1])
                    im = Image.new("RGB", size)
                    im.paste(fit(raw, part, point, zoom), (0, 0))
                    im.paste(fit(back_raw, part, (.5,.5), 1), pos)
                    if alpha is not None:
                        im = Image.composite(im, bg, alpha)
                else:
                    im = Image.composite(im, bg, alpha)
            yield grade(im, shot.get("grade", "none"))


def overlap(shot):
    if not shot or shot.get("transition", "cut") == "cut":
        return 0
    return min(shot.get("blend", 8), shot["frames"])


def stream(root, shots, size):
    # Consume each decoder to completion. Only the outgoing handles are buffered.
    tail = []
    for index, shot in enumerate(shots):
        count = shot["frames"]
        extra = overlap(shots[index+1]) if index+1 < len(shots) else 0
        for i, im in enumerate(frames_for(root, shot, size, count+extra)):
            if i < len(tail):
                yield transition(tail[i], im, i/(len(tail)-1), shot["transition"])
                tail[i] = None
            elif i < count:
                yield im
            else:
                if i == count:
                    tail = []
                tail.append(im)
        if not extra:
            tail = []


def render(plan_path, output, *, width=540):
    path = Path(plan_path).resolve(strict=True)
    if width not in (180, 360, 540, 720, 1080, 1280, 1920):
        raise ValueError("Unsupported output width")
    if path.stat().st_size > 512_000:
        raise ValueError("Plan too large")
    plan = json.loads(path.read_text(encoding="utf-8-sig"))
    total = validate(plan)
    x, y = RATIOS[plan["ratio"]]
    size = (width, 2*round(width*y/x/2))
    if max(size) > 2400:
        raise ValueError("Please reduce the output width")
    root = path.parent
    audio = local(root, plan["audio"], AUDIO) if "audio" in plan else None
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new output directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".cutfx-") as tmp:
        stage = Path(tmp)/"render"
        stage.mkdir()
        movie = stage/"edit.mp4"
        picture = stage/"picture.mp4" if audio else movie
        with ExitStack() as stack:
            writer = encoder(stack, size, picture)
            for frame in stream(root, plan["shots"], size):
                writer.write(frame.tobytes())
        if audio:
            run([*ff(), *source(picture), *source(audio), "-map", "0:v:0", "-map", "1:a:0",
                 "-c:v", "copy", "-af", "aresample=48000,apad", "-t", str(total/FPS),
                 "-c:a", "aac", "-b:a", "192k", "-map_metadata", "-1",
                 "-movflags", "+faststart", str(movie)], timeout=210)
            sound = probe(movie, "audio")
            if sound.codec != "aac" or abs(sound.duration - total / FPS) > 1 / FPS:
                raise ValueError("Soundtrack duration or codec mismatch")
        report = {"output": verify(movie, total, size, audio is not None),
                  "cuts": [], "fps": FPS, "model_calls": 0}
        if audio:
            report["audio_seconds"] = sound.duration
        frame_number = 0
        for shot in plan["shots"]:
            frame_number += shot["frames"]
            report["cuts"].append({"end_frame": frame_number,
                                   "transition": shot.get("transition", "cut")})
        (stage/"report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Destination appeared during render")
        stage.rename(destination)
    return {"file": "edit.mp4", "shots": len(report["cuts"]), "frames": total,
            "seconds": round(total/FPS, 3), "size": size, "audio": bool(audio)}
