"""Resonant ensemble strikes with staggered attacks and a short synthetic room."""
import numpy as np
from scipy import signal

SR = 48000

def ensemble(root, length, count, width, seed, dark=False):
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR*(length+.56)))/SR
    out = np.zeros((len(t),2))
    def filt(a,lo,hi):
        return signal.sosfilt(signal.butter(2,[lo,hi],fs=SR,btype='bandpass',output='sos'),a)
    # Scale individual harmonics by the resonances of a wooden body.
    def response(hz):
        modes=[(69,14,.86),(141,35,2.3),(215,23,.48),(277,46,.99),(384,71,.88),(551,58,1.31),(850,85,1.21),(1160,165,1.73),(1820,210,.88),(2670,430,.83)]
        return .31+sum(amp*np.exp(-.5*((hz-f)/bw)**2) for f,bw,amp in modes)
    for i in range(count):
        octv=[1,1,2,2,2,4,2,1][i%8]
        f=root*octv*2**(rng.normal(0,14)/1200)
        a=t-rng.uniform(0,.023)-(.048 if i%3==0 else 0)
        u=np.maximum(a,0)
        end=length*rng.uniform(.74,1.02)
        strike=np.exp(-u/.014)
        freq=f*(1+rng.uniform(-.12,.09)*strike+.005*np.sin(2*np.pi*rng.uniform(4.5,6.2)*u+i))
        bend=np.cumsum(freq)/SR*2*np.pi+rng.uniform(-3,3)
        s=np.zeros_like(t)
        contact=rng.uniform(.072,.183)
        for n in range(1,min(40,round(5600/f))):
            weight=response(f*n)*np.sin(np.pi*n*contact)/n**(.98 if dark else .81)
            s+=weight*np.sin(n*bend+.00014*n**2*2*np.pi*f*u+rng.uniform(-.4,.4))
        bow=filt(rng.standard_normal(len(t)),720,4650)
        s+=bow*(.084+.588*strike)
        s*=np.minimum(u/(.024 if dark else .014),1)*(.97+.57*np.exp(-u/.063))*np.exp(-np.maximum(0,u-end)/.031)
        pos=width*rng.uniform(-1,1)
        out+=s[:,None]*np.sqrt([1-pos,1+pos])
    out*=np.interp(t,[0,.041,.077,.099,.123,.23,.26],[.72,.84,1.47,.97,.81,.61,.46])[:,None]
    center=out.mean(1)
    # A short underhand accent on the lower fifth drops out before the held bow.
    t0=2*np.pi*root*(1.493*t+.002*(1-np.exp(-t/.017)))
    snap=(np.sin(t0)+.73*np.sin(t0*1.937))*(1-np.exp(-t/.003))*np.exp(-t/.043)
    out+=snap[:,None]*(1.87 if not dark else 1.26)*np.std(center[:5600])
    # Section accents arrive in two groups, first the violas then the cellos.
    hi=2*np.pi*root*3.999*t
    lo=2*np.pi*root*2.001*t
    scale=np.std(center[:8200])
    upper=(np.sin(hi)+.32*np.sin(2*hi)+.24*np.sin(4*hi+.65)+.18*np.sin(7*hi))
    lower=(np.sin(lo)+.21*np.sin(3*lo)+.19*np.sin(5*lo))
    accents=upper*np.exp(-((t-.089)/.026)**2)*2.93+lower*np.exp(-((t-.183)/.067)**2)*1.44
    out+=accents[:,None]*scale*(.64 if dark else 1)
    for c in range(2):
        room=filt(rng.standard_normal(len(t)),154,3780)*np.exp(-t/(.123 if dark else .069))
        room[:int(SR*.011)]=0
        room/=np.linalg.norm(room)
        out[:,c]+=signal.fftconvolve(center,room)[:len(t)]*(.19 if dark else .054)
    out=np.tanh(out/(np.std(out[:8200])*4.55))
    out=signal.sosfilt(signal.butter(2,2980 if dark else 5490,fs=SR,output='sos'),out,axis=0)
    out[-4096:]*=np.linspace(1,0,4096)[:,None]
    return out

def bank():
    return [
        dict(name='Switchblade',ref='M02',category='Melodic',take='Study',
             note='A clipped C ensemble hit with a fast low accent.',audio=ensemble(65.406391,.223,18,.135,803)),
        dict(name='Valet',ref='M02',category='Melodic',take='Flip',
             note='Bowed C, drawn out and spread across a darker room.',audio=ensemble(65.406391,.321,17,.68,25,True))
    ]
