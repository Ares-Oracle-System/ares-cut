from engine import GPU,perf_counter,Image,Path,np
import json,sys,time,math,os
from PIL import ImageDraw,ImageFont,ImageOps,ImageFilter
from functools import lru_cache
from contextlib import ExitStack
from arescut.render import encoder,verify
from arescut.look import time_curve
from cutfx.plan import validate
from math import sin,cos,pi,exp
W,H=1080,1920
START=[0,2,5,8,10,12,14,17,19.5,24]
FADE=[.75,.85,.67,.62,.6,.57,.67,.7,0]
times=[.64,3.58,6.4,9.18,10.84,12.9,15.65,18.25]
def sat(x):return max(0.,min(1.,x))
def smooth(x):
 x=sat(x)
 return x*x*(3-2*x)
def ease(x):return 1-(1-sat(x))**3
@lru_cache(48)
def font(name,size):
 return ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/name),size)
@lru_cache(32)
def word(text,face,px,spacing,rgb):
 f=font(face,px)
 a=Image.new('RGBA',(round(f.getlength(text)+px*3+len(text)*spacing),px*3))
 d=ImageDraw.Draw(a);x=px
 for letter in text:
  d.text((int(x),px),letter,font=f,fill=rgb)
  x+=f.getlength(letter)+spacing
 return a.crop(a.getbbox())
def label(img,text,y,face,px,spacing,alpha=1,rgb='#ffefcf',dy=0,scale=1):
 if alpha<=0:return
 a=word(text,face,px,spacing,rgb)
 if scale!=1:a=a.resize((int(a.width*scale),int(a.height*scale)),Image.Resampling.LANCZOS)
 if alpha<1:
  a=a.copy()
  a.putalpha(a.getchannel('A').point(lambda x:round(x*alpha)))
 img.paste(a,((W-a.width)//2,round(y-a.height/2+dy)),a)
def overlay(im,t,mem):
 if t<1.84:
  k=ease((t-.06)/.46)*(1-smooth((t-1.21)/.35))
  label(im,'一弧万象',820,'STZHONGS.TTF',102,23,k,dy=26*(1-k),scale=.94+t*.044)
  label(im,'A R E S   C U T',943,'consolab.ttf',23,4,k*.84,rgb='#e9ac69')
 if t<18.96:return im
 d=ImageDraw.Draw(im,'RGBA')
 m=ease((t-18.97)/.84);flatten=smooth((t-20.1)/1.52)
 fade=smooth((t-18.98)/.56)
 last=smooth((t-23.42)/.56)
 glow='#efae58'
 hub=940-92*(1-flatten)
 for j in (0,1):
  r=(286+114*j)*m*(1-.27*flatten)
  d.ellipse((540-r,hub-r,540+r,hub+r),outline=(232,173,91,round(168*fade*(1-flatten))),width=2)
 for i in range(96):
  a=i*2*pi/96
  r=245*m
  size=14 if i%8==0 else 5
  d.line((540+r*sin(a),hub+r*cos(a),540+(r+size)*sin(a),hub+(r+size)*cos(a)),fill=(218,175,106,int(210*fade*(1-flatten))),width=2)
 for i in range(8):
  j=smooth((t-20.06)/1.42)
  step=(1-j)*pi/4
  phase=(i-3.5)*step-2.12*(1-smooth((t-18.96)/1.10))
  r=(340+116*(1-m)+112*j/max(.001,step))*m
  x=540+r*sin(phase) if step>.001 else 540+(i-3.5)*112
  y=(1-j)*508+j*1194+r*(1-cos(phase))
  w=int((157*(1-j)+104*j)*m)
  if w<8:continue
  plate=ImageOps.expand(mem[i].resize((w,round(w*16/9)),Image.Resampling.LANCZOS),2,'#c4aa79')
  plate=plate.convert('RGBA').rotate(-math.degrees(phase),Image.Resampling.BICUBIC,expand=True)
  if fade<1:plate.putalpha(plate.getchannel('A').point(lambda x:round(x*fade)))
  im.paste(plate,(int(x-plate.width/2),int(y-plate.height/2)),plate)
 early=fade*(1-smooth((t-20.21)/.5))
 if early>.003:
  label(im,'08',hub-18,'bahnschrift.ttf',146,0,early,'#fff2de')
  label(im,'组动态画面',hub+93,'msyh.ttc',30,5,early,'#ffbf76')
 k=ease((t-20.91)/.84)
 if k>0:
  label(im,'ARES CUT',735,'arialbd.ttf',151,3,k,'#fff9f0',dy=49*(1-k),scale=.88+.12*k)
  label(im,'自动剪辑工作流',907,'msyhbd.ttc',50,18,smooth((t-21.2)/.48),'#ffb85c')
  label(im,'Agent 编排   /   Python 渲染',1430,'msyh.ttc',34,2,smooth((t-21.5)/.52),'#d5ddea')
  if flatten>.94:
   x=round(91+898*smooth((t-21.45)/2.08))
   d.line((x,1074,x,1322),fill='#fff7de',width=4)
   d.polygon([(x-13,1068),(x+13,1068),(x,1085)],fill='#ffeabc')
   for a in range(33):
    b=92+28*a
    d.line((b,1335,b,1351 if a%4==0 else 1342),fill=glow if b<x else '#545267',width=2)
 if last>0:im=Image.blend(im,Image.new('RGB',im.size,'#05070a'),last)
 return im
def sample(g,t,nocards=False):
 j=sum(t>=s for s in START)-1
 dur=START[j+1]-START[j]
 u=(t-START[j])/dur
 phase=sat(1-(START[j+1]-t)/FADE[j]) if FADE[j] else 0.
 pulse=exp(-11*(t%.5))*smooth((t-7)/4)
 return g.get(t,j,time_curve(u,'flow'),j+1,phase,pulse)
def go(test):
 t0=perf_counter()
 g=GPU(540 if test else 1080)
 mem=[sample(g,t).resize((189,336),Image.Resampling.LANCZOS) for t in times]
 plan={'version':1,'ratio':'9:16','shots':[dict(file=f'scene{i}.mp4',frames=round((b-a)*30)) for i,(a,b) in enumerate(zip(START,START[1:]))]}
 total=validate(plan)
 assert total==720
 Path('timing.json').write_text(json.dumps({'starts':START,'transition_seconds':FADE,'fps':30,'frames':total,'titles':['一弧万象','ARES CUT','自动剪辑工作流']},ensure_ascii=False),encoding='utf-8')
 def picture(t):
  im=sample(g,t)
  if im.size[0]!=W:im=im.resize((W,H))
  return overlay(im,t,mem)
 if test:
  img=Image.new('RGB',(1080,960))
  for i,t in enumerate([.76,4.61,8.83,14.96,19.95,20.85,21.51,22.94]):
   im=picture(t)
   img.paste(im.resize((270,480),Image.Resampling.LANCZOS),(270*(i%4),480*(i//4)))
  img.save('comp.jpg',quality=94)
  return
 output=Path('arc-picture.mp4')
 stamps=[]
 with ExitStack() as stack:
  out=encoder(stack,(W,H),output)
  for i in range(total):
   im=picture(i/30)
   out.write(im.tobytes())
   if i%90==0:
    stamps.append([i,round(perf_counter()-t0,3)])
    print('frame',*stamps[-1],flush=True)
 elapsed=perf_counter()-t0
 result=verify(output,total,(W,H),False)
 Path('render.json').write_text(json.dumps(dict(render_sec=elapsed,check_sec=perf_counter()-t0-elapsed,output=result,stamps=stamps)))
 print('DONE',elapsed,result,flush=True)
if __name__=='__main__':go('--test' in sys.argv)
