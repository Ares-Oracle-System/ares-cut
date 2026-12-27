import ctypes as c
import numpy as np
from pathlib import Path
from PIL import Image
from time import perf_counter
i,u,b,z,p,f,s=c.c_int,c.c_uint,c.c_ulonglong,c.c_size_t,c.c_void_p,c.c_float,c.c_char_p
cl=c.WinDLL('OpenCL.dll')
def fn(name,res,*args):
    func=getattr(cl,'cl'+name)
    func.argtypes=args
    func.restype=res
    return func
def ok(num):
    if num:raise RuntimeError(num)
def devices():
    arr=(p*12)()
    n=u()
    ok(fn('GetPlatformIDs',i,u,p,p)(12,arr,c.byref(n)))
    for platform in arr[:n.value]:
        devs=(p*20)()
        if fn('GetDeviceIDs',i,p,b,u,p,p)(platform,4,20,devs,c.byref(n)):continue
        for dev in devs[:n.value]:
            buf=c.create_string_buffer(1000)
            ok(fn('GetDeviceInfo',i,p,u,z,p,p)(dev,0x102B,1000,buf,None))
            yield buf.value.decode(),dev
class GPU:
    def __init__(self,width):
        self.w=width
        self.h=width*16//9
        self.arr=np.empty((self.h,width,4),dtype='uint8')
        self.size=(z*2)(width,self.h)
        name,dev=next((n,d) for n,d in devices() if 'NVIDIA' in n)
        self.dev=p(dev)
        ctx=fn('CreateContext',p,p,u,p,p,p,p)(None,1,c.byref(self.dev),None,None,None)
        self.q=fn('CreateCommandQueue',p,p,p,b,p)(ctx,dev,0,None)
        src='\n'.join(Path(a+'.cl').read_text(encoding='utf-8') for a in ['util','nature','cosmos','cut'])
        self.prg=fn('CreateProgramWithSource',p,p,u,p,p,p)(ctx,1,c.byref(s(src.encode())),None,None)
        rc=fn('BuildProgram',i,p,u,p,s,p,p)(self.prg,0,None,b'-cl-fast-relaxed-math -cl-mad-enable',None,None)
        if rc:
            log=c.create_string_buffer(65536)
            fn('GetProgramBuildInfo',i,p,p,u,z,p,p)(self.prg,dev,0x1183,len(log),log,None)
            raise ValueError(log.value.decode('utf8','replace')[:1600])
        self.k=fn('CreateKernel',p,p,s,p)(self.prg,b'frame',None)
        self.dest=p(fn('CreateBuffer',p,p,b,z,p,p)(ctx,2,self.arr.nbytes,None,None))
        self.set(0,self.dest)
        self.set(1,i(width))
        self.set(2,i(self.h))
        self.submit=fn('EnqueueNDRangeKernel',i,p,p,u,p,p,p,u,p,p)
        self.read=fn('EnqueueReadBuffer',i,p,p,u,z,z,p,u,p,p)
        print(name,width,flush=True)
    def set(self,j,arg):
        ok(fn('SetKernelArg',i,p,u,z,p)(self.k,j,c.sizeof(arg),c.byref(arg)))
    def get(self,t,scene,progress,nextscene=0,blend=0,beat=0):
        for j,arg in enumerate([f(t),i(scene),f(progress),i(nextscene),f(blend),f(beat)],3):self.set(j,arg)
        ok(self.submit(self.q,self.k,2,None,self.size,None,0,None,None))
        ok(self.read(self.q,self.dest,1,0,self.arr.nbytes,self.arr.ctypes.data,0,None,None))
        return Image.fromarray(self.arr).convert('RGB')
if __name__=='__main__':
    g=GPU(360)
    t=perf_counter()
    g.get(0,0,0).save('gpu.jpg')
    print(perf_counter()-t)
