"""Transitions run inside the incoming shot. Durations stay frame exact."""
import math
from PIL import Image, ImageDraw, ImageFilter
from .look import IVORY, INK, LIME, smooth, ease
from .media import FPS


def join(before, now, kind, index, count):
    if before is None or kind == "cut":
        return now
    steps = min(count//2, {"iris": 14, "diagonal": 9, "push": 9,
                            "blades": 15, "fade": 13}[kind])
    if index >= steps:
        return now
    t = (index+1)/(steps+1)
    w, h = now.size
    if kind == "fade":
        # Feather a moving boundary to avoid two overlaid headlines.
        edge = 1.27*smooth(t)-.135
        mask = Image.new("L",(1,h))
        mask.putdata([round(255*smooth((edge-i/h)*4.2+.5)) for i in range(h)])
        return Image.composite(now, before, mask.resize(now.size))
    if kind == "push":
        x = round(w*smooth(t))
        base = Image.new("RGB", now.size)
        base.paste(before, (-x,0))
        base.paste(now,(w-x,0))
        # Directional smear for the few frames of fastest travel.
        return base.filter(ImageFilter.BoxBlur((w*.014*math.sin(t*math.pi), 0)))
    if kind == "diagonal":
        p=1.4*smooth(t) - .38
        top = int(p*w)
        bottom = int((p+.38)*w)
        mask=Image.new("L",now.size)
        d=ImageDraw.Draw(mask)
        d.polygon([(-1,0),(top,0),(bottom,h),(-1,h)],fill=255)
        base=Image.composite(now,before,mask)
        ImageDraw.Draw(base).line([(top,0),(bottom,h)],fill=LIME,width=max(2,int(w*.029)))
        return base
    if kind == "iris":
        # Tilted aperture with a narrow ivory rim.
        base=before.copy()
        radius=smooth(t)*math.hypot(w,h)*.587
        points=[(round(w*.5+radius*math.cos(a*math.pi/4 + t*.62)),
                 round(h*.5+radius*math.sin(a*math.pi/4 + t*.62))) for a in range(8)]
        mask=Image.new("L",now.size)
        ImageDraw.Draw(mask).polygon(points,fill=255)
        base.paste(now,(0,0),mask)
        ImageDraw.Draw(base).line(points+points[:1],fill=IVORY,width=max(1,int(w*.008)))
        return base
    base=before.copy()
    for i,(start,end) in enumerate([(0,403),(403,876),(876,1280)]):
        y1,y2=round(h*start/1280),round(h*end/1280)
        x=round((1-ease((t-i*.155)/.69))*w)
        if i==1:
            x=-x
        base.paste(now.crop((0,y1,w,y2)),(x,y1))
    return base


def caption(image, style, cue, t, shots):
    elapsed = t - cue["start"]
    text=cue["text"]
    shot=next(s for s in reversed(shots) if s["frame"]<=round(t*FPS))
    item=style.job.assets[shot["sources"][0]["clip"]]
    left=not style.paper and shot["look"]=="detail" and item.label and not item.subline
    simple=(shot["look"] in ("cover","outro") and not style.job.slogan and
            shot["sources"][0]["matte"]) or left
    ink=INK if simple and style.paper else IVORY
    band=image.copy()
    y=1066 if simple else 864
    if not simple:
        # A dark backing makes overlaid speech readable on both light and dark footage.
        backing=Image.new("L",image.size)
        ImageDraw.Draw(backing).rounded_rectangle(style.pt(34,y-20,686,y+56),radius=style.px(11),fill=173)
        band.paste("#070709",(0,0,style.w,style.h),backing)
    style.text(band,text,50 if left else 360,y+9*(1-ease(elapsed*8)),32,ink,"sans",
               maxw=610,align=-1 if left else 0,spacing=6,reveal=ease(.75+elapsed*5))
    return band
