"""Synthesize a stereo C source. No audio inputs. Run with py -3.14."""
from pathlib import Path
import subprocess as sp
import numpy as np
from scipy.signal import butter,sosfilt,resample_poly
from scipy.ndimage import uniform_filter1d

sr=48000
samples=sr*4
t=np.arange(samples)/sr
root=440*2**(-9/12)
dest=Path(__file__).resolve().parent/'bench'
pi=np.pi
def rms(x):return (x**2).mean()**.5
def balance(x):return x/rms(x)
def filt(x,hz,kind='lowpass',n=2):
    return sosfilt(butter(n,hz,btype=kind,output='sos',fs=sr),x,axis=0)
def band(x,a,b):return filt(x,[a,b],'bandpass')
def delay(x,duration):
    n=round(duration*sr)
    return np.pad(x[:-n],[(n,0)]+[(0,0)]*(x.ndim-1))
def color(x,strength,asym):
    xx=resample_poly(x,3,1,axis=0)*strength
    y=resample_poly(np.tanh(xx+asym)-np.tanh(asym),1,3,axis=0)
    return filt(y,84,'highpass')
def write(name,x):
    sp.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(sr),'-ac','2','-i','pipe:0',
            '-c:a','pcm_s24le',dest/(name+'.wav')],input=np.asarray(x,dtype='<f4').tobytes(),check=True)

def ensemble(seed,sharpness,splay,grit):
    rng=np.random.default_rng(seed)
    u=rng.uniform
    def flutter(rate):
        return balance(filt(rng.normal(size=samples),rate))
    def cycle(f,bright):
        # A separate, band-limited excitation for each member of the section.
        hs=np.arange(1,1+int(13400/f))
        centers=f*hs
        form=np.zeros_like(centers)
        for peak,g,bw in [(520,.56,.32),(1080,.88,.24),(1880,.8,.22),(2980,1.62,.18),(4870,.81,.23)]:
            form+=g*np.exp(-.5*(np.log(centers/(peak*u(.85,1.15)))/bw)**2)
        weights=(.66+form)*np.exp(-centers/10600)*np.exp(rng.normal(0,.27,len(hs)))
        phases=rng.normal(0,.48,len(hs))+.29*np.sin(hs*1.7)
        def make(coefs):
            c=np.zeros(4097,dtype=complex)
            c[hs]=coefs*np.exp(1j*phases)
            a=balance(np.fft.irfft(c))
            return np.append(a,a[0])
        bow=make(weights*(.58+.42*np.cos(hs*u(1.1,2.5))**2)/(hs**bright))
        reed=make(weights*np.sin(pi*hs*u(.18,.41))/hs**(bright+.08))
        return bow,reed
    def read(table,phase):
        pos=(phase%1)*(len(table)-1)
        k=pos.astype(int)
        return table[k]+(table[k+1]-table[k])*(pos-k)
    def group(octave,n,spread,weight,bend):
        mix=np.zeros((samples,2))
        for i in range(n):
            f=root*2.**octave
            bow,reed=cycle(f,u(.8,1.11)-.11*sharpness)
            pan=spread*np.sin(2*pi*(i+.3)/n)
            attack=u(.004,.019)
            onset=u(.001,.017)*splay if i else 0
            age=np.maximum(0,t-onset)
            # Intonation locks on the body of each note. Later vibrato is independent.
            offset=(i/(n-1)-.5)*splay*24
            cents=offset+u(-1.6,1.6)*splay
            cents+=bend*u(.46,1.4)*np.exp(-age/u(.011,.036))
            cents+=u(4,11)*splay*(1-np.exp(-age/.14))*np.sin(2*pi*age*u(4.1,6.3)+u(0,6.28))
            cents+=flutter(13)*1.6+flutter(155)*1.1
            phase=u(0,1)+np.cumsum(f/sr*2**(cents/1200))
            # A rough bow start and nonlinear reed vibration, both pitch locked.
            bristle=balance(band(rng.normal(size=samples),840,6600))
            rasp=np.exp(-age/.051)*.012+.0028
            a=read(bow,phase+bristle*rasp)
            b=read(reed,phase+.003*flutter(37))
            m=.26+.22*flutter(3)+.22*np.exp(-age/.08)
            v=a*(1-m)+m*b+.2*rasp*bristle*a
            v+=bristle*(.086*np.exp(-age/.063)+.015)
            env=(1-np.exp(-age/attack))*(1+.32*np.exp(-age/.094))*(1+.098*flutter(6))
            mix+=(v*env)[:,None]*np.sqrt([1-pan,1+pan])
        return weight*balance(mix)
    x=group(0,9,.86,1,-46)+group(1,6,.93,.48+.18*sharpness,32)+group(-1,5,.42,.4,-16)
    # A stable center voice anchors mono while the outer voices move.
    c=root/sr
    phase=2*pi*(c*np.arange(samples)+.034*np.sin(2*pi*4.62*t))
    anchor=np.sin(phase+.49*np.sin(phase*2))+.32*np.sin(2*phase+.22)+.2*np.sin(phase*4)
    x+=.77*((1-np.exp(-t/.012))*anchor)[:,None]
    dry=balance(x)
    pre=dry+.73*band(dry,740,2870)+.26*band(dry,2800,5100)
    pushed=balance(color(pre,grit,.18))
    y=.58*pushed+.37*dry+.3*band(pushed,920,4800)
    # Time-varying high mids and a brief darker settle on either side of the bite.
    open_=np.exp(-((t-.052)/.05)**2)[:,None]
    y+=band(dry,1650,3680)*(.55*open_+.25)
    y=filt(y,8850,n=4)
    env=np.sqrt(np.maximum(1.e-6,uniform_filter1d((y*y).mean(axis=1),3600)))
    y=y/np.maximum(.33,env[:,None])**.65
    y+=.07*delay(y[:,::-1],.017)+.053*delay(y,.029)
    y=color(y,.82,.04)
    y*=np.minimum(1,(4-t)/.41)[:,None]
    y*=.92/abs(y).max()
    print(seed,round(rms(y),3),round(np.corrcoef(y.T)[0,1],2),flush=True)
    return y
if __name__=='__main__':
    for name,args in [('Slate',(142,.32,.94,.84)),('Blade',(253,.92,1.61,1.6)),('Iris',(724,.61,.72,.58))]:
        write(name,ensemble(*args))
