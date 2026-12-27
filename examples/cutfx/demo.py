"""Generate seven original poster plates and a ten-second silent Ares Cut edit.

Run python examples/cutfx/demo.py NEW_FOLDER. No fonts or media to download.
"""

import argparse
import json
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIZE = (1080, 1920)
INK, PAPER, FIRE, ACID, LILAC = "#141418", "#F5F1E5", "#FF4722", "#DEFA5B", "#BEB0FB"

# Shot lengths include the incoming transition. The fourth shot keeps the
# printed border still and tracks across the artwork behind the aperture.
SHOTS = [
    {"file": "cover.png", "frames": 54, "transition": "cut", "zoom": 1.10,
     "focus": [.5, .5, .51, .49]},
    {"file": "pace.png", "frames": 39, "transition": "whip_pan", "blend": 10,
     "zoom": .88, "focus": [.49, .53, .50, .5]},
    {"file": "focus.png", "frames": 45, "transition": "zoom_blur", "blend": 12,
     "zoom": 1.11, "focus": [.50, .50, .48, .51]},
    {"file": "field.png", "background": "mask.png", "frames": 54,
     "transition": "wipe_up", "blend": 12, "zoom": 1.75,
     "focus": [.50, .50, .31, .67],
     "mask": {"shape": "circle", "center": [.50, .58], "size": [.77, .50], "feather": .002}},
    {"file": "blend.png", "frames": 48, "transition": "prism", "blend": 13,
     "zoom": .89, "focus": [.52, .49, .50, .50]},
    {"file": "end.png", "frames": 60, "transition": "luma", "blend": 14,
     "zoom": .78, "focus": [.50, .53, .50, .50]},
]


def type_in(image, text, box, ink, bold=False):
    """Set a tightly tracked display line using Pillow's bundled typeface."""
    try:
        font = ImageFont.load_default(size=300 if bold else 64)
    except TypeError:  # Pillow 10.0
        font = ImageFont.load_default()
    stroke = 13 if bold and getattr(font, "size", 0) == 300 else 0
    glyphs = []
    for char in text:
        if char == " ":
            glyphs.append(Image.new("L", (glyphs[0].height // 4, 1)))
            continue
        tile = Image.new("L", (440, 440))
        ImageDraw.Draw(tile).text((30, 0), char, font=font, fill=255, stroke_width=stroke)
        glyphs.append(tile.crop(tile.getbbox()))
    gap = 11 if stroke else max(1, glyphs[0].height // 6)
    line = Image.new("L", (sum(t.width + gap for t in glyphs), max(t.height for t in glyphs)))
    x = 0
    for glyph in glyphs:
        line.paste(glyph, (x, (line.height - glyph.height) // 2))
        x += glyph.width + gap
    x, y, w, h = box
    image.paste(ink, (x, y, x + w, y + h), line.crop(line.getbbox()).resize((w, h), Image.Resampling.LANCZOS))


def mark(draw, x, y, size, ink):
    for i in (0, .41):
        draw.polygon([(x + size * (u + i), y + size * v)
                      for u, v in [(0, 1), (.32, 0), (.58, 0), (.26, 1)]], fill=ink)


def header(image, n, ink):
    d = ImageDraw.Draw(image)
    mark(d, 114, 176, 44, ink)
    type_in(image, "ARES CUT", (184, 181, 206, 33), ink)
    type_in(image, f"0{n}/04", (843, 181, 123, 33), ink)
    d.line((114, 253, 966, 253), fill=ink, width=3)


def iris(d, x, y, radius, face, edge):
    """Nine curved blades cut from the same two inks."""
    step = 2 * pi / 9
    for k in range(9):
        def curve(offset):
            points = []
            for r in np.linspace(.10, 1., 96):
                angle = k * step + r * 1.2 + offset * step * (1 - .7 * r)
                points.append((x + radius * r * cos(angle), y + radius * r * sin(angle)))
            return points
        back, middle, front = curve(-.2), curve(.12), curve(.76)
        d.polygon(back + middle[::-1], edge)
        d.polygon(middle + front[::-1], face)


def posters():
    image = Image.new("RGB", SIZE, PAPER)
    d = ImageDraw.Draw(image)
    type_in(image, "ARES", (110, 170, 860, 308), INK, True)
    type_in(image, "CUT", (110, 496, 662, 308), INK, True)
    mark(d, 796, 496, 177, FIRE)
    iris(d, 540, 1298, 445, FIRE, INK)
    yield "cover", image

    image = Image.new("RGB", SIZE, INK)
    d = ImageDraw.Draw(image)
    for n in range(17):
        t = n / 16
        x, y = 220 + 635 * t, 547 + 545 * t
        r = 120 + 100 * sin(t * pi)
        d.ellipse((x - r, y - 1.82*r, x + r, y + 1.82*r), INK, ACID, width=14)
    header(image, 1, PAPER)
    type_in(image, "PACE", (114, 1420, 852, 290), ACID, True)
    yield "pace", image

    image = Image.new("RGB", SIZE, FIRE)
    d = ImageDraw.Draw(image)
    header(image, 2, INK)
    type_in(image, "FOCUS", (114, 323, 852, 242), INK, True)
    for n in range(16):
        r = 524 - n * 30
        x, y = 540 - n * 12, 1180 + n * 8
        d.ellipse((x-r, y-r, x+r, y+r), INK if n % 2 == 0 else PAPER)
    d.ellipse((310, 1250, 410, 1350), FIRE)
    yield "focus", image

    image = Image.new("RGB", SIZE, LILAC)
    d = ImageDraw.Draw(image)
    header(image, 3, INK)
    type_in(image, "MASK", (114, 323, 852, 248), INK, True)
    for n in range(3):
        r = 443 + n * 32
        d.ellipse((540-r, 1114-r, 540+r, 1114+r), outline=INK, width=4)
    yield "mask", image

    image = Image.new("RGB", SIZE, INK)
    d = ImageDraw.Draw(image)
    for n in range(26):
        y = n * 98 - 400
        wave = [(x, y + .44*x + 95*sin(x / 146 + n*.20)) for x in range(0, 1090, 6)]
        d.polygon(wave + [(x, v+43) for x, v in reversed(wave)], PAPER)
    d.ellipse((284, 910, 655, 1281), FIRE)
    yield "field", image

    y, x = (v.astype(np.float32) for v in np.ogrid[:1920, :1080])
    rgb = np.full((1920, 1080, 3), (20, 20, 24), dtype=np.float32)
    for cx, cy, color, slope in ((334, 694, (160, 129, 247), -.6),
                                 (675, 942, (246, 44, 12), .7)):
        a, b = x - cx, y - cy
        distance = ((a - slope*b) / 260)**2 + ((b + slope*a) / 462)**2
        rgb += np.exp(-distance**2)[..., None] * color
    image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    header(image, 4, PAPER)
    type_in(image, "BLEND", (114, 1450, 852, 246), PAPER, True)
    yield "blend", image

    image = Image.new("RGB", SIZE, INK)
    iris(ImageDraw.Draw(image), 540, 840, 341, FIRE, PAPER)
    type_in(image, "ARES CUT", (170, 1272, 740, 134), PAPER, True)
    yield "end", image


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(2712)
    for name, image in posters():
        # Monochrome paper grain, identical on repeated runs.
        grain = rng.normal(0, 5, (SIZE[1], SIZE[0], 1)).astype(np.int16)
        pixels = (np.asarray(image) + grain).clip(0, 255).astype(np.uint8)
        Image.fromarray(pixels).save(folder / f"{name}.png", compress_level=1)
    path = folder / "showcase.json"
    path.write_text(json.dumps({"version": 1, "ratio": "9:16", "shots": SHOTS}, indent=2) + "\n",
                    encoding="utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="a new directory for the editable example")
    args = parser.parse_args()
    try:
        print(generate(args.folder))
    except OSError as error:
        parser.error(str(error))
