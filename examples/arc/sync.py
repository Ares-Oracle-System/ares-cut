"""Nonmusical, shot-synchronous physical transients and room/air beds. PCM stereo."""
import numpy as np, time,wave,json
from pathlib import Path
s=time.perf_counter()
fs=48000
rng=np.random.default_rng(870)
N=24*fs
buf=np.zeros((N,2))
def sec(d):return np.arange(round(fs*d))/fs
def put(at,a,pan=0):
 pos=round(at*fs)
 p=np.clip(pan,-1,1)
 sig=np.column_stack((a*np.sqrt(.5-.49*p),a*np.sqrt(.5+.49*p)))
 left=max(0,pos)
 right=min(N,pos+len(sig))
 if right>left:buf[left:right]+=sig[left-pos:right-pos]
def noise(n,lo,hi):
 freq=np.fft.rfftfreq(n,1/fs)
 hp=(np.maximum(freq,1)/lo)**4
 lp=(freq/hi)**4
 m=hp/(1+hp)/(1+lp)
 shaped=np.fft.irfft(np.fft.rfft(rng.normal(size=n))*m,n=n)
 return shaped/shaped.std()
def wind(at,dur,lo,hi,level,pan=0):
 t=sec(dur);u=t/dur
 put(at,noise(len(t),lo,hi)*level*np.sin(np.pi*u)**.64*(.84+.13*np.sin(6.4*t+2)+.15*np.cos(2*t)),pan)
def passby(at,dur=1,w=.4,side=1):
 t=sec(dur)
 u=t/dur
 envelope=np.exp(-((u-.63)/np.where(u<.63,.265,.119))**2)*np.sin(np.pi*u)**.4
 for j,(lo,hi) in enumerate([(55,360),(390,1580),(2100,8700)]):
  air=noise(len(t),lo,hi)
  stream=(u+.35*u*(1-u))*len(t)
  flutter=np.interp(stream,np.arange(len(t)),air)
  put(at-.63*dur,flutter*envelope**(1+j*.7)*w*[.48,.24,.075][j],np.tanh(7*(u-.62))*side)
def pressure(at,w=.7,dec=.45):
 t=sec(dec*6)
 phase=2*np.pi*(43*t+4.7*(1-np.exp(-t/.042)))
 impact=np.sin(phase)*np.exp(-t/dec)+.35*noise(len(t),35,110)*np.exp(-t/(.72*dec))
 put(at,impact*w*(1-np.exp(-t*490)))
 t=sec(.34)
 put(at,noise(len(t),110,3000)*np.exp(-t*27)*w*.27*(1-np.exp(-t*2300)))
def click(at,w,pan=0):
 t=sec(.17)
 sig=noise(len(t),1460,9400)*np.exp(-t*214)+noise(len(t),240,480)*np.exp(-t*54)*.8
 put(at,sig*w*(1-np.exp(-t*6100)),pan)
def metal(at,w,pan=0,stretch=1):
 t=sec(2*stretch)
 a=np.zeros_like(t)
 for freq,gain in [(425,.42),(1231,.44),(1483,.3),(2731,.18),(4892,.09),(6563,.07)]:
  a+=np.sin(2*np.pi*freq*t/stretch)*np.exp(-t*(3.6+freq*.0019)/stretch)*gain
 put(at,w*a*(1-np.exp(-t*910)),pan)
def bubble(at,freq,w,pan):
 t=sec(.34)
 x=freq*(t+.5*t**2)+.8*(np.exp(-t*70)-1)
 put(at,w*np.exp(-19*t)*(1-np.exp(-t*450))*np.sin(2*np.pi*x),pan)
# Thin air, wind across dunes and cold wind over the lake.
for j in [-.86,.86]:
 wind(-.9,26,30,123,.046,j)
 wind(1.15,4.43,130,940,.056,j)
 wind(3.95,4.3,270,2640,.025,j)
 wind(7.18,3.25,290,4700,.032,j)
 wind(11.25,3.3,60,292,.121,j)
 wind(13.95,4.0,42,190,.035,j)
 wind(16.74,4.4,90,750,.052,j)
pressure(.064,.93,.6)
metal(.081,.12,.13,1.62)
passby(.7,1.03,.27)
passby(1.63,1.35,.94,-1)
pressure(1.74,.83)
for i in range(240):
 at=rng.uniform(1.4,4.55)
 click(at,rng.uniform(.002,.017),rng.uniform(-1,1))
passby(4.6,1.48,.69,-1)
metal(4.71,.185,-.25,1.08)
pressure(4.72,.71,.51)
# Water impact, displaced droplets, ripples.
passby(7.58,.92,.57)
pressure(7.67,.81,.19)
wind(7.61,.39,1140,6520,.098)
bubble(7.71,380,.4,0)
for i in range(31):
 at=rng.exponential(.38)
 bubble(7.76+at,rng.uniform(720,3644),.114*np.exp(-at*1.46),rng.uniform(-.9,.9))
bubble(8.84,604,.24,.18)
passby(9.63,.83,.78,-1)
metal(9.74,.38,.13,.94)
pressure(9.81,.81,.26)
# Lens diaphragm and small gear teeth speeding up.
for i in range(33):
 u=i/33
 at=9.77+2.07*(1-(1-u)**1.61)
 click(at,.12+.082*np.sin(i*2.39),.72*np.cos(5*u))
 if i%6==0:metal(at,.082*np.cos(i),.64*np.sin(i),.53)
passby(11.75,1.19,.9)
pressure(11.83,1.04,.61)
for i in range(11):passby(11.9+.185*i,.28,.24+.064*(i%3),(-1)**i)
passby(13.68,1.44,.82,-1)
pressure(13.78,1.09,.74)
metal(13.85,.15,.06,1.88)
passby(15.53,1.37,.34)
passby(16.66,1.16,.79,-1)
pressure(16.76,.73,.27)
for a in (17.26,17.76,18.23,18.68):passby(a,.65,.4,1 if a<18 else -1)
passby(19.11,1.01,.81)
pressure(19.24,.91,.43)
click(19.46,.43,.45)
# Film transport finishing with a latch.
for i in range(26):
 u=i/26
 click(19.52+2.01*u,.15+.076*np.sin(17*u),.58*np.cos(7*u))
passby(20.88,1.02,.45)
passby(21.47,.61,.63,-1)
pressure(21.51,1.03,.55)
metal(21.52,.27,0,1.46)
for i in range(8):click(21.5+2*np.arccos(1-2*(i+.5)/8)/np.pi,.086,-.8+i*.21)
passby(22.57,1.65,.20)
for delay,amp in ((.041,.17),(.073,.12),(.156,.081),(.223,.052),(.358,.037)):
 n=int(delay*fs)
 buf[n:]+=amp*buf[:-n,::-1]
buf=np.tanh(buf*1.17)*.96
buf[:1500]*=np.linspace(0,1,1500)[:,None]
buf[-24000:]*=np.linspace(1,0,24000)[:,None]**1.5
with wave.open("kinetics.wav","wb") as f:
 f.setparams((2,2,fs,0,'NONE','NONE'))
 f.writeframes((buf*32767).astype('<i2').tobytes())
print("FX seconds",time.perf_counter()-s,"peak",abs(buf).max())
