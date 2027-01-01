"""Local synthesis utilities shared with the earlier Smoke Room bank."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
from pathlib import Path
from functools import lru_cache
import json, sys, time, hashlib, struct, wave, subprocess as sp
import numpy as np
import scipy.signal as sg
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import PchipInterpolator
from scipy.io import wavfile

P=Path(__file__).resolve().parent
RATE=48000
PI=np.pi
TAU=2*PI
def rng(*labels):
    seed=int.from_bytes(hashlib.sha256(repr(labels).encode()).digest()[:8],'little')
    return np.random.default_rng(seed)
def hz(k):return 440.*2**((k-69)/12)
def sec(t,sr=RATE):return round(sr*t)
def taxis(t,sr=RATE):return np.arange(sec(t,sr))/sr
def db(x):return 20*np.log10(np.maximum(1.e-12,x))
def amp(d):return 10**(d/20.)
def peak(x):return np.max(np.abs(x))
def rms(x,axis=None):return np.sqrt(np.mean(x*x,axis=axis,dtype=np.float64))
def norm(x,d=0):return x*amp(d)/max(1.e-12,peak(x))
def level(x,d,lim=-.8,part=None):
    target=rms(x if part is None else x[...,part])
    return x*min(amp(d)/max(1.e-12,target),amp(lim)/max(1.e-12,peak(x)))
def stats(x):
    return 'pk %5.1f  rms %5.1f  mono %4.1f  LR %5.2f'%(db(peak(x)),db(rms(x)),db(rms(x.mean(0))/max(1e-10,rms(x))), np.corrcoef(x)[0,1])
def pansig(x,p):return x*np.sqrt(np.array([1-p,1+p]))[:,None]
def stereo(x):return np.array([x,x]) if x.ndim==1 else x
def width(x,w):return x.mean(0,keepdims=True)*(1-w)+x*w
def ms(x):return .5*(x[0]+x[1]),.5*(x[0]-x[1])
def keep_center(x,mix=.8,below=145,sr=RATE):
    c,s=ms(x);s=high(s,below,sr=sr)*mix
    return np.stack((c+s,c-s))
def curve(t,*pts):
    a,b=zip(*pts)
    return np.interp(t,a,b)
def ease(t,*pts):
    a,b=zip(*pts)
    return PchipInterpolator(a,b)(np.clip(t,a[0],a[-1]))
def ramp(x):return .5-.5*np.cos(PI*np.clip(x,0,1))
def noise(r,t,hz_):
    u=np.arange(0,t[-1]+1.5/hz_,1/hz_)
    return PchipInterpolator(u,r.normal(0,1,len(u)))(t)
def fades(x,a=.0008,b=.026,sr=RATE):
    y=np.copy(x)
    for n,last in [(min(sec(a,sr),x.shape[-1]),False),(min(sec(b,sr),x.shape[-1]),True)]:
        if n>0:
            z=ramp(np.linspace(0,1,n))
            if last:y[...,-n:]*=z[::-1]
            else:y[...,:n]*=z
    return y
def band(x,lo,hi,n=2,sr=RATE):return sg.sosfilt(sg.butter(n,[lo,hi],btype='bandpass',fs=sr,output='sos'),x,axis=-1)
def high(x,f,n=2,sr=RATE):return sg.sosfilt(sg.butter(n,f,btype='highpass',fs=sr,output='sos'),x,axis=-1)
def low(x,f,n=2,sr=RATE):return sg.sosfilt(sg.butter(n,f,btype='lowpass',fs=sr,output='sos'),x,axis=-1)
def eq(x,f,d,q=.74,sr=RATE):
    w=2*PI*f/sr;al=np.sin(w)/(2*q);cw=-2*np.cos(w);a=10**(d/40.)
    return sg.lfilter([1+al*a,cw,1-al*a],[1+al/a,cw,1-al/a],x,axis=-1)
def shaper(x,amount=1.23,bias=.057,over=3):
    y=sg.resample_poly(x,over,1,axis=-1,window=('kaiser',8.5))
    y=(np.tanh(y*amount+bias)-np.tanh(bias))/amount
    return sg.resample_poly(y,1,over,axis=-1,window=('kaiser',8.5))[...,:x.shape[-1]]
def read_at(x,u):
    if x.ndim==1:return np.interp(u,np.arange(x.size),x,left=0,right=0)
    return np.stack([read_at(row,u) for row in x])
def shift(x,sec_,sr=RATE):
    s=int(round(sec_*sr))
    if s==0:return x
    y=np.zeros_like(x)
    if s>0:y[...,s:]=x[...,:-s]
    else:y[...,:s]=x[...,-s:]
    return y
def space(x,duration,spread=1.,seed=408,sr=RATE,lowcut=200,hi=8100):
    r=rng('mic',seed)
    t=taxis(duration,sr)
    v=r.normal(size=(2,t.size))
    v*=np.exp(-6.1*t/duration)*ramp(t/.023)
    v=band(v,lowcut,hi,sr=sr)
    v/=np.sqrt(np.sum(v*v,axis=1))[:,None]
    return width(sg.oaconvolve(stereo(x),v,axes=-1)[:,:x.shape[-1]],spread)
def wobble(x,amount=1.,seed=341,sr=RATE):
    t=np.arange(x.shape[-1])/sr
    r=rng(seed)
    mod=amount*(.000692*np.sin(TAU*.933*t)+.000148*np.sin(TAU*2.43*t)+.000086*noise(r,t,9))
    return read_at(x,(t+mod-mod[0])*sr)
def save(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x,sr=RATE):
    assert np.isfinite(x).all() and peak(x)<1 and x.ndim in (1,2),(p,peak(x))
    p.parent.mkdir(exist_ok=True,parents=True)
    with wave.open(str(p),'wb') as f:
        f.setframerate(sr);f.setnchannels(1 if x.ndim==1 else x.shape[0]);f.setsampwidth(3)
        y=x.T.astype('d',order='C')*(1<<23)
        r=rng('24',y.size)
        y+=((r.random(y.shape)-r.random(y.shape))*(y!=0))
        b=np.clip(np.rint(y),-(1<<23),(1<<23)-1).astype('<i4')
        f.writeframes(b.view(np.uint8).reshape((-1,4))[:,:3].tobytes())
def load(p):
    rate,y=wavfile.read(p)
    if y.dtype.kind=='i':y=y.astype(float)/2**(8*y.dtype.itemsize-1)
    return rate,stereo(y.T)
def record(folder,name,key,v,rr,y,sr=RATE,trim=0,loop=None):
    """Create a zone. Sustain loops overlap an integer period to stabilize the fundamental."""
    stem=f'{name}/{int(key):03d} {v[0]:03d} {rr+1}.wav'
    write(folder/stem,y,sr)
    z={'file':stem,'root':int(key),'velLo':v[0],'velHi':v[1],'gainDb':round(float(trim),3)}
    if loop:
        a,b,c=loop
        start,xf=sec(a,sr),sec(c,sr)
        target=sec(b,sr)
        # A loop with crossfade advances loopEnd-loopStart-xfade frames.
        period=sr/hz(key)
        ideal=target-start-xf
        delta=round(ideal/period)
        mono=y.mean(axis=0) if y.ndim>1 else y
        def score(n):
            fin=start+xf+round(n*period)
            if fin>y.shape[-1]-400 or fin<start+xf*2:return -999.,fin
            h=mono[start:start+xf]
            tail=mono[fin-xf:fin]
            co=np.dot(h,tail)/max(1.e-10,np.sqrt(np.dot(h,h)*np.dot(tail,tail)))
            return co-.37*abs(db(rms(h)/max(1.e-10,rms(tail))))/6-.13*abs(target-fin)/sr,fin
        good,fin=max(score(n) for n in range(max(1,delta-round(.2*hz(key))),delta+round(.2*hz(key))+1))
        assert good>-10,(name,key)
        z.update(loopStart=start,loopEnd=fin,xfade=xf)
    return z
def mapping(folder,name,zones):
    p=folder/(name+'.duetmap')
    save(p,dict(duetmap=1,name=name,zones=zones))
    return p
