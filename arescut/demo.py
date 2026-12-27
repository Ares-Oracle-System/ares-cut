"""A small original kinetic sculpture, rendered locally with a matching matte."""
from contextlib import ExitStack
from functools import lru_cache
import json
from math import cos, pi, sin
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from .media import FPS, ff, pipe
from .render import render

SIZE = 480


@lru_cache(128)
def sphere(radius, color):
    """Orthographic normal field with diffuse shading, two softboxes and rim light."""
    y, x = np.mgrid[-radius:radius, -radius:radius].astype("float32")
    x, y = (x + .5) / radius, (y + .5) / radius
    z = np.sqrt(np.maximum(0, 1 - x*x - y*y))
    light = np.maximum(0, -.48*x - .68*y + .55*z)
    spec = np.maximum(0, -.28*x - .45*y + .848*z) ** 45
    rim = np.maximum(0, x*.85 + y*.34 + z*.38) ** 9
    rgb = np.array(color) * (.27 + .82*light[..., None])
    rgb += (210*spec + 65*rim + 46*(1-z)**3)[..., None]
    alpha = np.clip((1 - np.hypot(x, y))*radius + .5, 0, 1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")), Image.fromarray(
        (alpha*255).astype("uint8"))


def sculpture(shot, t):
    # A closed braid of lacquer and porcelain spheres. Sort on camera-space depth.
    image = Image.new("RGB", (SIZE, SIZE), "#15151d")
    matte = Image.new("L", image.size)
    spin = shot * 1.3 + t * (1.6 if shot == 2 else .86)
    tilt = (.54, 1.08, .72, .32)[shot] + .22*sin(t*pi)
    zoom = (1, 1.64, 1.43, 1)[shot]
    points = []
    for i in range(76):
        u = i*2*pi/76
        a = 2*u + spin
        b = 3*u + spin*1.6
        ring = 123 + 48*cos(b)
        x, y, z = ring*cos(a), ring*sin(a), 57*sin(b)
        y, z = y*cos(tilt)-z*sin(tilt), y*sin(tilt)+z*cos(tilt)
        scale = zoom*830/(830-z)
        r = round((20 + 4*sin(4*u+spin))*scale)
        color = (255, 85, 20) if i < 48 else (249, 240, 207) if i < 68 else (201, 245, 44)
        points.append((z, round(240+x*scale)-r, round(240+y*scale)-r, r, color))
    for _, x, y, r, color in sorted(points):
        rgb, mask = sphere(r, color)
        image.paste(rgb, (x, y), mask)
        matte.paste(255, (x, y, x+2*r, y+2*r), mask)
    return image, matte


def generate(folder):
    media = folder/"media"
    media.mkdir()
    clips = []
    for i, count in enumerate((72, 42, 42, 75)):
        clip = {"file": f"media/{i}.mp4", "matte": f"media/{i}-mask.mp4", "start": 0}
        if i in (1, 2):
            clip.update(label="TURN" if i == 1 else "FLOW", subline="KINETIC STUDY")
        clips.append(clip)
        with ExitStack() as stack:
            streams = []
            for key, fmt in (("file", "rgb24"), ("matte", "gray")):
                cmd = [*ff(), "-f", "rawvideo", "-pix_fmt", fmt, "-s", f"{SIZE}x{SIZE}",
                       "-r", str(FPS), "-i", "pipe:0", "-an", "-c:v", "libx264", "-crf", "14",
                       "-preset", "veryfast", "-pix_fmt", "yuv420p", "-threads", "2", str(folder/clip[key])]
                streams.append(stack.enter_context(pipe(cmd, write=True)))
            for n in range(count):
                for out, frame in zip(streams, sculpture(i, n/(count-1))):
                    out.write(frame.tobytes())
    brief = folder/"brief.json"
    data = {"template": "pulse", "title": "ORBIT", "tag": "ARES CUT   /   01",
            "slogan": "FORM IN MOTION", "clips": clips, "needs": ["subject_cutout"]}
    brief.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return brief


def demo(directory, width=360):
    dest = Path(directory).absolute()
    if dest.exists() or dest.is_symlink():
        raise FileExistsError("Use a new demo directory.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent, prefix=".arescut-") as temp:
        stage = Path(temp)
        brief = generate(stage)
        result = stage/"film"
        report = render(brief, result, width)
        (stage/"media").rename(result/"media")
        brief.rename(result/"brief.json")
        if dest.exists() or dest.is_symlink():
            raise FileExistsError("Destination appeared during demo.")
        result.rename(dest)
    return report
