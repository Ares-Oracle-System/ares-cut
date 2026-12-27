"""Deterministic frame effects for RGB footage. No files, network or mutable scene state."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

TRANSITIONS = ("whip_pan", "zoom_blur", "light_leak", "luma", "match_dissolve",
               "spin", "wipe_left", "wipe_up", "prism", "flash", "glitch")
MASKS = ("circle", "ellipse", "rect", "rounded_rect", "heart", "diamond",
         "star", "split", "filmstrip")
GRADES = ("teal_orange", "monochrome", "warm_analogue", "glitch",
          "bleach_bypass", "pastel", "noir", "duotone", "vhs", "none")
_LINEAR = Image.Resampling.BILINEAR


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def _mix(a, b, p):
    if p <= 0:
        return a
    if p >= 1:
        return b
    return Image.blend(a, b, p)


def _magnify(frame, scale):
    w, h = frame.size
    crop = 0.5 * (1 - 1 / scale)
    box = (w * crop, h * crop, w * (1 - crop), h * (1 - crop))
    return frame.resize(frame.size, _LINEAR, box)


def _zoom(frame, pulse):
    # Keep a full-size central exposure. Sample the streaks at reduced resolution.
    sharp = _magnify(frame, 1 + pulse * 0.37)
    if pulse < 0.04:
        return sharp
    step = max(frame.size) // 480
    small = frame.reduce(step) if step > 1 else frame
    for i in range(7):
        tap = _magnify(small, 1 + pulse * (0.25 + i * 0.04))
        result = tap if i == 0 else Image.blend(result, tap, 1 / (i + 1))
    if small is not frame:
        result = result.resize(frame.size, _LINEAR)
    return Image.blend(sharp, result, 0.84 * _smooth(pulse))


def _horizontal(frame, radius):
    try:
        return frame.filter(ImageFilter.BoxBlur((radius, 0)))
    except TypeError:
        # Older Pillow builds only accept an isotropic radius.
        width = max(1, round(frame.width / max(1, 2 * radius)))
        return frame.resize((width, frame.height), _LINEAR).resize(frame.size, _LINEAR)


def _rotate(frame, angle):
    # The full destination rectangle must fit inside the rotated source,
    # including the corners of a vertical frame.
    w, h = frame.size
    c, s = math.cos(angle), math.sin(angle)
    zoom = abs(c) + abs(s) * max(w / h, h / w)
    c, s = c / zoom, s / zoom
    matrix = (c, s, (w - c*w - s*h) / 2, -s, c, (h + s*w - c*h) / 2)
    return frame.transform(frame.size, Image.Transform.AFFINE, matrix, _LINEAR)


def _leak(frame, p, pulse):
    # The glow is low frequency. Only its final composite needs full resolution.
    y, x = np.ogrid[0:1:128j, 0:1:128j]
    distance = x + 0.25 * (y - 0.5) - (1.85 * p - 0.45)
    halo = np.exp(-6 * distance**2)
    core = np.exp(-52 * distance**2 - 1.6 * (y - 0.68)**2)
    rgb = (halo[..., None] * (161, 40, 12) + core[..., None] * (94, 170, 75))
    layer = Image.fromarray((pulse * rgb).astype(np.uint8))
    return ImageChops.screen(frame, layer.resize(frame.size, _LINEAR))


def _reveal(field, position, width):
    """Soft leading edge on a normalized position field."""
    z = np.clip((position - field) / width + 0.5, 0, 1)
    return Image.fromarray((255 * z * z * (3 - 2*z)).astype(np.uint8))


def _glitch(frame, power, phase):
    w, h = frame.size
    shift = round(0.018 * w * power)
    r, g, b = frame.split()
    out = Image.merge("RGB", (ImageChops.offset(r, shift), g, ImageChops.offset(b, -shift)))
    for i, start in enumerate((0.13, 0.18, 0.47, 0.71, 0.84)):
        top = int(h * (start + 0.024 * math.sin(i + phase)))
        box = (0, top, w, min(h, top + max(1, round(h * (0.012 + 0.02 * (i % 2))))))
        dx = round(0.082 * w * math.cos(i * 4 + phase) * power)
        out.paste(ImageChops.offset(out.crop(box), dx), box)
    return out


def transition(a, b, progress, style):
    """Blend equal-size RGB frames. Progress is in [0, 1], with exact endpoints.

    match_dissolve holds the most dissimilar luminance regions until the cut.
    It assumes the caller has already aligned the subject in the two shots.
    """
    if a.mode != "RGB" or b.mode != "RGB" or a.size != b.size:
        raise ValueError("Transitions need two equal-size RGB images")
    if style not in TRANSITIONS:
        raise ValueError(f"Unknown transition: {style}")
    if not 0 <= progress <= 1:
        raise ValueError("progress must be between 0 and 1")
    if progress in (0, 1):
        return (a if progress == 0 else b).copy()

    w, h = a.size
    p = _smooth(progress)
    pulse = math.sin(math.pi * progress)**2
    if style == "whip_pan":
        dx = round(w * p)
        frame = Image.new("RGB", a.size)
        frame.paste(a, (-dx, 0))
        frame.paste(b, (w-dx, 0))
        return _horizontal(frame, w * 0.042 * pulse)
    if style in ("wipe_left", "wipe_up"):
        field = np.linspace(1, 0, w if style == "wipe_left" else h, dtype=np.float32)
        field = field[None, :] if style == "wipe_left" else field[:, None]
        matte = _reveal(field, 1.16 * p - 0.08, 0.16)
        return Image.composite(b, a, matte.resize(a.size, _LINEAR))
    if style == "prism":
        y, x = np.ogrid[0:1:256j, 0:1:256j]
        field = 0.79 * x + 0.21 * y
        channels = []
        for src, dst, offset in zip(a.split(), b.split(), (-0.035, 0, 0.035)):
            matte = _reveal(field, 1.2 * p - 0.1 + offset, 0.13)
            channels.append(Image.composite(dst, src, matte.resize(a.size, _LINEAR)))
        return Image.merge("RGB", channels)
    if style == "luma":
        matte = a.convert("L").point([round(255 * _smooth((1.84*p + v/255 - 1) / 0.84))
                                      for v in range(256)])
        return Image.composite(b, a, matte)
    cut = _smooth((progress - 0.3) / 0.4)
    if style == "match_dissolve":
        delta = ImageChops.difference(a.convert("L"), b.convert("L"))
        matte = delta.point([round(255*p + (cut-p)*v) for v in range(256)])
        return Image.composite(b, a, matte)
    if style == "spin":
        left = _rotate(a, math.pi * progress**2) if cut < 1 else a
        right = _rotate(b, -math.pi * (1-progress)**2) if cut > 0 else b
        return _mix(left, right, cut).filter(ImageFilter.BoxBlur(min(w, h) * 0.007 * pulse**3))
    frame = _mix(a, b, cut)
    if style == "zoom_blur":
        return _zoom(frame, pulse)
    if style == "light_leak":
        return _leak(frame, p, pulse)
    if style == "glitch":
        return _glitch(frame, pulse**2, progress * 17)
    return Image.blend(frame, Image.new("RGB", a.size, "#fff7e6"), 0.9 * pulse**6)


def mask(width, height, shape, *, center=(0.5, 0.5), size=(0.7, 0.7),
         feather=0.025, invert=False):
    """Return an L matte. Width and height of the box are canvas fractions.

    circle fits the shorter pixel dimension. split reveals the left of an
    angled divider inside the box. Feather is a fraction of the short edge.
    """
    if not all(type(n) is int and n > 0 for n in (width, height)):
        raise ValueError("Mask dimensions must be positive integers")
    if shape not in MASKS:
        raise ValueError(f"Unknown mask: {shape}")
    if not (len(center) == len(size) == 2 and all(0 <= v <= 1 for v in center)
            and all(0 < v <= 1 for v in size) and 0 <= feather <= 1):
        raise ValueError("center, size and feather must be normalized, size must be positive")

    w, h = max(1, round(width * size[0])), max(1, round(height * size[1]))
    if shape == "circle":
        w = h = min(w, h)
    x = round(width * center[0] - w / 2)
    y = round(height * center[1] - h / 2)
    box = (x, y, x + w - 1, y + h - 1)
    matte = Image.new("L", (width, height))
    draw = ImageDraw.Draw(matte)
    if min(w, h) == 1:
        draw.rectangle(box, 255)
    elif shape in ("circle", "ellipse"):
        draw.ellipse(box, 255)
    elif shape in ("rect", "rounded_rect", "filmstrip"):
        radius = round(min(w, h) * 0.16) if shape == "rounded_rect" else 0
        draw.rounded_rectangle(box, radius, 255)
        if shape == "filmstrip" and min(w, h) >= 16:
            for side in (0.042, 0.902):
                for n in range(8):
                    x0, y0 = x + round(side*w), y + round((n+0.25)*h/8)
                    draw.rectangle((x0, y0, x0 + round(w*0.056), y0 + round(h/16)), 0)
    else:
        if shape == "split":
            outline = [(0, 0), (0.67, 0), (0.33, 1), (0, 1)]
        elif shape == "diamond":
            outline = [(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)]
        elif shape == "star":
            angles = np.arange(10) * math.pi / 5 - math.pi / 2
            radii = np.resize([1.0, 0.46], 10)
            outline = np.column_stack((radii * np.cos(angles), radii * np.sin(angles)))
        else:
            t = np.linspace(0, 2 * math.pi, 180)
            outline = np.column_stack((16 * np.sin(t)**3, -13 * np.cos(t) + 5 * np.cos(2*t)
                                       + 2 * np.cos(3*t) + np.cos(4*t)))
        points = np.asarray(outline)
        points = (points - points.min(axis=0)) / np.ptp(points, axis=0)
        draw.polygon([(x + round(i*(w-1)), y + round(j*(h-1))) for i, j in points], 255)
    if feather:
        matte = matte.filter(ImageFilter.GaussianBlur(feather * min(width, height)))
    return ImageOps.invert(matte) if invert else matte


# Black, shadow, lower mid, upper mid, highlight, white control points.
_CURVES = {
    "teal_orange": ((2, 18, 24), (21, 44, 55), (94, 105, 112),
                    (179, 160, 139), (238, 211, 183), (255, 249, 232)),
    "warm_analogue": ((22, 16, 19), (56, 42, 36), (119, 104, 87),
                      (180, 159, 133), (222, 202, 178), (251, 241, 221)),
    "pastel": ((34, 32, 48), (72, 69, 86), (127, 133, 144),
               (185, 186, 187), (227, 220, 216), (255, 249, 245)),
    "duotone": ((13, 8, 41), (48, 27, 92), (151, 54, 119),
                (222, 91, 84), (255, 163, 97), (255, 240, 185)),
}


@lru_cache(maxsize=len(_CURVES))
def _lut(style):
    return np.rint([np.interp(np.arange(256), (0, 40, 100, 155, 210, 255), channel)
                    for channel in zip(*_CURVES[style])]).astype(int).ravel().tolist()


def grade(image, style):
    """Return a new RGB frame. Glitch and VHS grades are static, repeatable looks."""
    if image.mode != "RGB":
        raise ValueError("Grading needs an RGB image")
    if style not in GRADES:
        raise ValueError(f"Unknown grade: {style}")
    if style == "none":
        return image.copy()
    if style == "glitch":
        return _glitch(image, 1, 0)
    if style == "vhs":
        w, h = image.size
        r, g, b = _horizontal(image, w * 0.0018).split()
        offset = max(1, round(w * 0.003))
        soft = Image.merge("RGB", (ImageChops.offset(r, offset), g, ImageChops.offset(b, -offset)))
        rows = Image.new("L", (1, h))
        rows.putdata([232 if y % 3 == 1 else 255 for y in range(h)])
        return ImageChops.multiply(soft, rows.resize(image.size, Image.Resampling.NEAREST).convert("RGB"))
    if style in ("teal_orange", "warm_analogue"):
        return image.point(_lut(style))
    gray = image.convert("L")
    if style in ("noir", "bleach_bypass"):
        contrast = gray.point([max(0, min(255, round(1.55*(v-128)+128))) for v in range(256)])
        mono = contrast.convert("RGB")
        return mono if style == "noir" else Image.blend(image, mono, 0.57)
    mono = gray.convert("RGB")
    if style == "monochrome":
        return mono
    base = mono if style == "duotone" else Image.blend(image, mono, 0.23)
    return base.point(_lut(style))
