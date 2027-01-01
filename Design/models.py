from craft import *
import ctypes as ct
from numpy.ctypeslib import ndpointer
inline=ct.CDLL(str(P/'native/instrument.dll'))
buffer=ndpointer(dtype=np.float64,ndim=1,flags=('C_CONTIGUOUS','ALIGNED'))
base=[ct.c_int,ct.c_double]
inline.stringModel.argtypes=base+[buffer,buffer]+[ct.c_double]*6+[buffer,buffer]
inline.wah.argtypes=base+[buffer,buffer,ct.c_double,buffer]
inline.iron.argtypes=base+[buffer]+[ct.c_double]*3+[buffer]
for f in [inline.stringModel,inline.wah,inline.iron]:f.restype=None
def doubles(y):return np.require(y,dtype=np.float64,requirements=('C','A'))
def string_model(drive,freq,t60,loss,disp,bridge,neck,collision,sr=96000):
    assert drive.ndim==1 and drive.shape==freq.shape
    out=np.empty(len(drive));wave=np.empty(len(drive))
    inline.stringModel(drive.size,sr,doubles(drive),doubles(freq),t60,loss,disp,bridge,neck,collision,wave,out)
    return out
def wah(x,freq,q,sr=RATE):
    if x.ndim==2:return np.stack([wah(a,freq,q,sr) for a in x])
    assert x.ndim==1 and x.shape==freq.shape
    out=np.empty(len(x))
    inline.wah(x.size,sr,doubles(x),doubles(freq),q,out)
    return out
def iron(x,drive,bias,sag,sr=RATE,over=2):
    if x.ndim==2:return np.stack([iron(a,drive,bias,sag,sr,over) for a in x])
    y=sg.resample_poly(x,over,1,window=('kaiser',8.5)) if over>1 else x
    out=np.empty(len(y))
    inline.iron(y.size,sr*over,doubles(y),drive,bias,sag,out)
    return sg.resample_poly(out,1,over,window=('kaiser',8.5))[:x.size] if over>1 else out
def grit(x,fc,depth,sr=RATE):
    return x+depth*high(x,fc,1,sr)
def stagger(t,power=.8):
    return np.exp(-np.minimum(t,9.)**power)
def makeir(tuples,n,sr=RATE):
    # tuples = modal frequency, gain, T60 seconds
    t=np.arange(n)/sr
    a=0.
    for f,g,T in tuples:
        a+=g*np.sin(2*PI*f*t)*np.exp(-t*6.907755/T)
    return a/max(1.e-10,np.sqrt(np.sum(a*a)))
def excite(x,tuples,time=.25,sr=RATE):
    ir=makeir(tuples,sec(time,sr),sr)
    if x.ndim==2:ir=ir[None,:]
    return sg.oaconvolve(x,ir,axes=-1)[...,:x.shape[-1]]
def wow(x,speed,depth=.62,seed=234,sr=RATE):
    t=np.arange(x.shape[-1])/sr
    r=rng('transport',seed)
    bend=depth*(4.1*noise(r,t,1.58*speed)+3.8*np.sin(TAU*.94*t*speed)+.97*np.sin(TAU*6.41*t*speed)+noise(r,t,42)*.72)
    up=sg.resample_poly(x,2,1,axis=-1)
    return read_at(up,2*(np.cumsum(2**(bend/1200))-1))
def cabinet(x,model=0):
    f=eq(x,105,2.5,1.5)
    f=eq(eq(f,417,-2.63,.95),864,-1.74,4.3)
    f=eq(eq(f,1488,1.66,2.66),2580,3.04,2.84)
    f=eq(f,3521,-2.94,3.77)
    f=low(eq(f,4142,1.8,2),[5310,4300,7300][model],4)
    refl=f+.098*shift(f,.000644)+.126*shift(f,.0014)-.091*shift(f,.00211)
    return high(refl,69.,2)
def atmo(x,send=.12,room=.39,seed=189,lowcut=287,hi=6030):
    wet=space(x,room,1.25,seed,lowcut=lowcut,hi=hi)
    return stereo(x)+send*wet*rms(x)/max(1.e-9,rms(wet))
def take_normal(x,ref=.27,measure=.125):
    actual=rms(x[...,:sec(measure)])
    return x*(ref/max(1.e-9,actual))