"""9:16 motion layouts. The same designs accept opaque video or paired alpha footage."""
from functools import lru_cache
from math import sin, pi, exp
from pathlib import Path
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

IVORY = "#fff9e8"
INK = "#161511"
ORANGE = "#ff5616"
BLUE = "#1539e4"
LIME = "#e1ff54"
PAPER = "#f1eee5"
WHITE = "#ffffff"
RESAMPLE = Image.Resampling.BICUBIC


def unit(x):
    return max(0., min(1., x))


def ease(x):
    return 1. - (1. - unit(x)) ** 3


def smooth(x):
    x = unit(x)
    return x*x*(3.-2.*x)


def time_curve(t, style):
    if style == "rush":
        return t + .78*sin(2*pi*t)/(2*pi)
    if style == "brake":
        return .38*t+.62*ease(t)
    if style == "flow":
        return .58*t+.42*smooth(t)
    if style == "freeze":
        if t < .33:
            return .52*ease(t/.33)
        return .52+.48*smooth((t-.61)/.39)
    return t


@lru_cache(24)
def font_path(face, cjk):
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    linux = Path("/usr/share/fonts/truetype")
    if cjk:
        options = [os.environ.get("ARESCUT_CJK"), win/"msyhbd.ttc",
                   "/System/Library/Fonts/PingFang.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
                   linux/"wqy/wqy-zenhei.ttc"]
    else:
        options = {
            "poster": [os.environ.get("ARESCUT_DISPLAY"), win/"impact.ttf",
                       "/System/Library/Fonts/Supplemental/Impact.ttf", linux/"dejavu/DejaVuSansCondensed-Bold.ttf"],
            "book": [win/"times.ttf", "/System/Library/Fonts/Times.ttc", linux/"dejavu/DejaVuSerif.ttf"],
            "mono": [win/"consolab.ttf", "/System/Library/Fonts/Menlo.ttc", linux/"dejavu/DejaVuSansMono.ttf"],
            "sans": [win/"arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"],
        }[face] + [os.environ.get("ARESCUT_FONT"), linux/"dejavu/DejaVuSans-Bold.ttf",
                   linux/"liberation2/LiberationSans-Bold.ttf", win/"arialbd.ttf"]
    for path in options:
        if path and Path(path).is_file():
            return str(path)
    raise ValueError("Set ARESCUT_CJK to a Chinese font" if cjk else "Set ARESCUT_FONT to a TTF file")


@lru_cache(128)
def glyphs(text, face, spacing=0):
    cjk = any(ord(c) > 0x2ff for c in text)
    font = ImageFont.truetype(font_path(face, cjk), 210 if face in ("poster", "book") else 103)
    advance = [font.getlength(x) for x in text]
    img = Image.new("L", (int(sum(advance) + len(text)*spacing + 75), font.size*2))
    d = ImageDraw.Draw(img)
    at = 22
    for c, dx in zip(text, advance):
        d.text((at, 0), c, font=font, fill=255)
        at += dx + spacing
    bounds = img.getbbox()
    if bounds is None:
        raise ValueError("Empty text")
    return img.crop(bounds)


def cover(im, size, zoom=1., focus=(.5, .5)):
    w, h = size
    ratio = max(w / im.width, h / im.height)*max(zoom, 1.)
    sw, sh = w / ratio, h / ratio
    x = max(0., min(im.width - sw, im.width*focus[0] - sw/2))
    y = max(0., min(im.height - sh, im.height*focus[1] - sh/2))
    return im.resize((w, h), RESAMPLE, box=(x, y, min(x+sw, im.width), min(y+sh, im.height)))


def matte_paste(dest, im, mask, pos):
    if mask:
        dest.paste(im, pos, mask)
    else:
        dest.paste(im, pos)


class Style:
    def __init__(self, job, width):
        self.job = job
        self.w = width
        self.h = width * 16 // 9
        self.size = (self.w, self.h)
        self.s = self.w / 720
        self.paper = job.template == "paper"
        self.base = self.background(PAPER if self.paper else BLUE)
        self.cream = self.base if self.paper else self.background(IVORY)
        self.shade = Image.new("L", (1, self.h))
        self.shade.putdata([int(145*unit(1 - min(n, self.h-1-n) / (.28*self.h))**1.25)
                            for n in range(self.h)])
        self.shade = self.shade.resize(self.size)
        strip = Image.new("L",(1,self.h))
        strip.putdata([int(45*unit(1-n/(.20*self.h)) + 184*smooth((n/self.h-.51)/.34))
                       for n in range(self.h)])
        self.detail_shade = strip.resize(self.size)

    def background(self, color):
        """A subtle fixed grain and cool spotlight, generated once per canvas."""
        rgb = np.array(Image.new("RGB", (1, 1), color).getpixel((0, 0)), dtype="float32")
        y, x = np.ogrid[-1:1:self.h*1j, -1:1:self.w*1j]
        mask = np.exp(-1.45*(x*x+(y+.15)**2)).astype("float32")
        grain = np.random.default_rng(154).normal(0, 1.8, self.size[::-1]).astype("float32")
        if color == BLUE:
            layer = np.array([7, 22, 162], "float32") + mask[..., None]*np.array([44, 65, 102], "float32")
        else:
            layer = rgb+(mask[..., None]-1)*12.
        return Image.fromarray(np.clip(layer+grain[...,None], 0, 255).astype("uint8"))

    def px(self, n):
        return round(n*self.s)

    def pt(self, *point):
        return tuple(self.px(x) for x in point)

    def text(self, im, text, x, y, height, color, face="sans", maxw=620, align=0,
             spacing=0, stretch=False, reveal=1):
        if not text or reveal <= 0:
            return
        mask = glyphs(text, face, spacing)
        w = maxw if stretch else min(maxw, height*mask.width/mask.height)
        h = height if stretch else w*mask.height/mask.width
        w, h = max(1, self.px(w)), max(1, self.px(h))
        left = self.px(x) - (w//2 if align == 0 else w if align > 0 else 0)
        top = self.px(y)
        mask = mask.resize((w,h), Image.Resampling.LANCZOS)
        if reveal < 1:
            visible = max(1, round(h*reveal))
            mask = mask.crop((0, 0, w, visible))
            top += h-visible
        im.paste(color, (left, top, left+w, top+mask.height), mask)

    def line(self, im, points, color, thick=2):
        ImageDraw.Draw(im).line([self.pt(*p) for p in points], color, max(1,self.px(thick)))

    def plus(self, im, x, y, color, r=9):
        self.line(im, [(x-r,y),(x+r,y)], color, 2)
        self.line(im, [(x,y-r),(x,y+r)], color, 2)

    def mark(self, im, color, accent, n, t):
        # A horizontal film advance, with one advancing locator.
        d=ImageDraw.Draw(im)
        for i in range(3):
            x=44+i*12
            d.polygon([self.pt(x,79),self.pt(x+10,55),self.pt(x+18,55),self.pt(x+8,79)],
                      fill=color if i!=2 else accent)
        self.text(im,self.job.tag,100,59,15,color,"mono",370,-1,spacing=8)
        self.text(im,f"{n+1:02d} / {len(self.job.shots):02d}",674,58,16,color,"mono",145,1,spacing=7)
        duration=sum(c["frames"] for c in self.job.shots[:n])
        total=(duration+t*self.job.shots[n]["frames"])/self.job.frames
        for i in range(57):
            x=47+i*11.15
            h=17 if i%7==0 else 8
            if abs(i-total*56) < .8:
                h=29
            self.line(im,[(x,1197),(x,1197-h)],accent if i<=total*56 else color,2)

    def hero(self, base, data, y, size, shade=True, shift=0, echo=0):
        pic, mask, focus=data
        if not mask:
            raise ValueError("This layout requires a matte")
        ratio = size/max(pic.width,pic.height)
        dim = self.pt(pic.width*ratio,pic.height*ratio)
        pic=pic.resize(dim,RESAMPLE)
        mask=mask.resize(dim,Image.Resampling.BILINEAR)
        x0, y0 = self.px(360+shift)-pic.width//2, self.px(y)-pic.height//2
        if shade:
            # Small contact ellipse keeps the object floating in the same lighting plane.
            shadow=Image.new("L", (max(self.px(545),1),self.px(109)))
            ImageDraw.Draw(shadow).ellipse(self.pt(51,35,495,75),fill=57 if self.paper else 107)
            shadow=shadow.filter(ImageFilter.GaussianBlur(max(1,self.px(18))))
            x,y1=self.px(88),self.px(y+.389*size-55)
            base.paste("#111423",(x,y1,x+shadow.width,y1+shadow.height),shadow)
        if echo>0:
            for step,col in [(2,ORANGE),(1,BLUE)]:
                x=x0-round(step*self.px(50)*echo)
                y1=y0+round(step*self.px(26)*echo)
                base.paste(col,(x,y1,x+pic.width,y1+pic.height),mask)
            small=mask.resize((max(1,pic.width//4),max(1,pic.height//4)))
            stroke=small.filter(ImageFilter.MaxFilter(5)).resize(pic.size,Image.Resampling.BILINEAR)
            base.paste(IVORY,(x0,y0,x0+pic.width,y0+pic.height),stroke)
        base.paste(pic,(x0,y0),mask)

    def product(self, dat, n, shot, t):
        job=self.job
        out=shot["look"]=="outro"
        paper=self.paper
        kick=ease(t/.28)
        empty=not dat[1]
        col=INK if paper else IVORY
        base=self.base.copy()
        if empty:
            base=cover(dat[0],self.size,1.+(.068*t if paper else .16*(1-kick)),dat[2])
            col=IVORY
            base.paste("#09090d",(0,0,self.w,self.h),self.shade)
        if paper:
            self.text(base,job.tag,360,95,17,col,"mono",556,spacing=22)
            self.line(base,[(54,153),(666,153)],col,1)
            self.text(base,job.title,360,195-13*t,122,col,"book",605,spacing=5,reveal=ease(t*5+.3))
            if not empty:
                self.hero(base,dat,668,739+24*t)
            self.text(base,job.slogan,360,1034,37,col,"sans",605,spacing=18)
            self.line(base,[(54,1128),(666,1128)],col,1)
            self.text(base,f"{n+1:02d}",56,1156,26,col,"book",114,-1)
            self.plus(base,659,1166,col)
            return base
        duration=t*shot["frames"]
        headline_h=209 if not empty else 144
        reveal=ease(.56+duration/11)
        if out:
            headline_h*=.80
        self.text(base,job.title,360,(184 if out else 150)-12*t,headline_h,col,"poster",650,
                  spacing=-2,stretch=bool(job.title and 3<=len(job.title)<=7 and job.title.isascii()),reveal=reveal)
        if not empty:
            y=630 if not out else 648
            delta=(1.-kick)*(68 if out else -48)
            scale=(772 if out else 793)+((t-.5)*28)+delta+9*exp(-6*t)*sin(t*23)
            for x in [49,671]:
                for yy in [424,838]:
                    self.plus(base,x,yy,LIME,7)
            self.hero(base,dat,y+sin(pi*t)*(-14)+14*(1-kick),scale)
        self.mark(base,col,LIME,n,t)
        if out:
            self.text(base,job.slogan,360,1016+22*(1-kick),46,col,"sans",610,spacing=10,
                      reveal=ease(t*6))
        else:
            self.text(base,job.slogan,360,1019,39,col,"sans",610,spacing=15,reveal=ease(t*5+.08))
        return base

    def detail(self,data,asset,n,t):
        pic,alpha,focus=data
        if self.paper:
            base=self.base.copy()
            self.text(base,self.job.title,48,71,43,INK,"book",410,-1,spacing=5)
            self.text(base,f"{n+1:02d} / {len(self.job.shots):02d}",671,82,16,INK,"mono",170,1,spacing=12)
            self.line(base,[(48,150),(671,150)],INK,1)
            rect=self.pt(624,782)
            shot=cover(pic,rect,1.01+.055*t,focus)
            pos=self.pt(48,194)
            ImageDraw.Draw(base).rectangle(self.pt(48,194,671,975),fill=INK)
            matte_paste(base,shot,cover(alpha,rect,1.01+.055*t,focus) if alpha else None,pos)
            self.text(base,asset.label,47,1020-7*t,60,INK,"book",623,-1)
            self.text(base,asset.subline,49,1126-7*t,22,INK,"sans",583,-1,spacing=11)
            self.plus(base,660,1145,ORANGE,9)
            return base
        zoom=1. + .08*t + .22*(1-ease(t*3.6))
        base=Image.new("RGB",self.size,"#11100f")
        matte_paste(base,cover(pic,self.size,zoom,focus),cover(alpha,self.size,zoom,focus) if alpha else None,(0,0))
        if asset.label or asset.subline:
            base.paste("#07070a",(0,0,self.w,self.h),self.detail_shade)
        self.mark(base,IVORY,LIME,n,t)
        self.text(base,asset.label,47,919,119,IVORY,"poster",633,-1,spacing=0,reveal=ease(t*5))
        self.text(base,asset.subline,51,1070,27,IVORY,"sans",620,-1,spacing=10,reveal=ease(t*5-.36))
        return base

    def strips(self, data, n, t):
        canvas=Image.new("RGB",self.size,INK)
        lines=[0,403,876,1280]
        for i,(pic,mask,focus) in enumerate(data):
            w,h=self.w,self.px(lines[i+1])-self.px(lines[i])
            rect=(w,h)
            bg=[INK,IVORY,BLUE][i]
            row=Image.new("RGB",rect,bg)
            zoom=1.02+(.15*t if i!=1 else .05*(1.-t))
            if i==1 and mask:
                self.hero(row,(pic,mask,focus),228,573,shade=False,shift=(t-.5)*65)
            else:
                matte_paste(row,cover(pic,rect,zoom,focus),cover(mask,rect,zoom,focus) if mask else None,(0,0))
            color=INK if i==1 and mask else IVORY
            if i == 1 and mask:
                self.text(row,self.job.title,29,34,23,color,"poster",100,-1,spacing=7)
            self.plus(row,674,43,color,10)
            canvas.paste(row,(0,self.px(lines[i])))
        for line in lines[1:-1]:
            self.line(canvas,[(0,line),(720,line)],INK,6)
        return canvas

    def echo(self,dat,n,t):
        base=self.cream.copy()
        col=BLUE
        if dat[1]:
            for k in range(4):
                self.text(base, self.job.title,360,128+k*248-t*44,224,
                          BLUE if k%2==0 else ORANGE,"poster",675,spacing=1,stretch=True)
            self.hero(base,dat,638,728,shade=False,shift=22,echo=.63+.37*sin(pi*t))
        else:
            for k in range(3):
                scale=1.0+.1*k
                pic=cover(dat[0],self.size,scale,dat[2])
                if not k:
                    base=ImageOps.grayscale(pic).convert("RGB")
                else:
                    x=self.px(k*50); z=self.px(k*112)
                    inset=pic.crop((x,z,self.w-x,self.h-z))
                    base.paste(ImageOps.expand(inset,border=self.px(4),fill=IVORY),(x-self.px(4),z-self.px(4)))
            col=IVORY
        self.mark(base,col,ORANGE,n,t)
        return base

    def frame(self, dat, n, shot, t):
        look=shot["look"]
        if look=="triptych":
            return self.strips(dat,n,t)
        if look=="plain":
            return cover(dat[0][0],self.size,1.,dat[0][2])
        if look=="detail":
            return self.detail(dat[0],self.job.assets[shot["sources"][0]["clip"]],n,t)
        if look=="echo":
            return self.echo(dat[0],n,t)
        return self.product(dat[0],n,shot,t)
