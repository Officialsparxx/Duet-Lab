"""Blacktop kick designer. Four times oversampled, separate shell, impact, air and drive."""
from pathlib import Path
from dataclasses import dataclass
import numpy as np, json
from scipy import signal as ss
import math
BASE=Path(__file__).parent/'kicks'
R=192000
@dataclass(frozen=True)
class Head:
    name:str
    desc:str
    root:float
    extra:float
    settle:float
    decay:float
    power:float
    shell:float
    click:float
    puff:float
    tone:float
    crunch:float
    skew:float
    trim:float

voices=[
 Head('Pocket','Very short, cushioned thump with a dry contact. For busy 808 runs.',77,37,11,36,1.43,.145,.12,.057,2240,1.48,.04,25),
 Head('Bumper','Wide chest hit with a compact, slightly clipped front.',64,68,7.5,52,1.28,.19,.13,.116,2960,1.78,.12,22),
 Head('Night Ride','Deep and rounded with a long cushion. A good solo downbeat.',49,55,14,93,1.21,.089,.065,.033,1560,1.39,.051,16),
 Head('Box Seat','Hard upper bass and a dry wooden edge. Cuts through sustained subs.',87,57,6,38,1.53,.241,.237,.055,3950,1.31,.169,29),
 Head('Asphalt','Compressed crunch up front. The body stops fast for double hits.',66,128,6,43,1.5,.131,.153,.128,3420,2.64,.098,27),
 Head('Heavy Bag','A full low punch with a short breath of air. No whistle on the tail.',56,56,9.5,63,1.35,.161,.111,.25,1930,1.9,.079,20),
 Head('Pearl','Soft mallet with a warm live shell and short room. For open grooves.',71,38,13,64,1.22,.335,.143,.094,2370,1.049,.091,23),
 Head('Rebound','Clean, bright toe and a tight low note. Leaves space for a long 808.',81,102,5,33,1.38,.095,.226,.071,5450,1.66,.059,27),
 Head('Subway','Deep low knock under a dry felt beater and a little tape fuzz.',52,49,10,70,1.39,.149,.089,.068,1800,2.19,.142,17),
 Head('Overtime','Hard front, broken speaker edge and a dense narrow tail.',72,95,6,47,1.31,.19,.199,.087,4390,2.18,.21,27)]
def filter_(x,hz,kind='lowpass',order=2):
    return ss.sosfilt(ss.butter(order,hz,btype=kind,fs=R,output='sos'),x)
def noise(rng,n,a,b):
    x=filter_(rng.standard_normal(n),(a,b),'bandpass')
    return x/np.std(x)
def render(i,h):
    r=np.random.default_rng(5722+i)
    t=np.arange(round(R*(h.decay*.008+.165)))/R
    ms=t*1000
    def fall(d):return np.exp(-ms/d)
    def rise(d):return -np.expm1(-ms/d)
    def chirp(f,g,a=0):
        return np.sin(a+2*np.pi*(f*t+g*.001*h.settle*rise(h.settle)))
    # Body settles early, with a separate pressure pulse in the first cycle.
    impact=[.16,.222,.109,.19,.282,.125,.086,.331,.12,.185][i]
    phase=2*np.pi*(t*h.root+h.extra*.001*h.settle*rise(h.settle)+impact*rise(.83))
    body=np.sin(phase)*rise(.43)*np.exp(-(ms/h.decay)**h.power)
    body+=.135*chirp(h.root*1.017,h.extra*.36,.2)*rise(3.4)*fall(h.decay*.79)
    # Coupled head modes, inharmonic and rapidly damped.
    shell=np.zeros_like(t)
    for j,(rr,g,tail) in enumerate([(1.589,.68,.81),(2.146,.59,.59),(2.303,.41,.365),(2.656,.24,.68),(3.212,.29,.36),(4.535,.21,.32)]):
        shell+=g*chirp(h.root*rr*r.uniform(.974,1.036),h.extra*.48,r.uniform(-.36,.48))*fall(h.decay*tail)
    shell*=h.shell*rise(.23)
    # Contact and short pressure release have independent lengths.
    n=len(ms)
    fuzz=noise(r,n,600,min(14400,1.64*h.tone))
    hard=noise(r,n,2000,min(14900,2.35*h.tone))
    click=rise(.085)*fall(1.38)*(.47*hard+.78*np.sin(2*np.pi*t*h.tone*.39)*fall(.85)+.65*fuzz)
    click+=.76*rise(.19)*fall(3.5)*np.sin(2*np.pi*t*(536+h.tone*.039))
    air=noise(r,n,305,h.tone)*rise(.44)*fall([5.1,7.8,10,4.5,9,12,10,4,10,6][i])
    dry=body+shell+h.click*click+h.puff*air
    if i==6:
        dry+=.094*chirp(183,5)*fall(76)*rise(.8)
        for lag,g in [(6,.035),(14,-.048),(22,.03),(29,-.02),(35,.019)]:
            dry[192*lag:]+=g*dry[:-192*lag]
    if i==8:
        # The low head masks the beater after clipping. A few short modes
        # and a felt scrape break up the first ten milliseconds.
        tip=.74*noise(r,n,1680,4750)+.49*np.sin(2*np.pi*1123*t+.1)
        tip+=.37*np.sin(2*np.pi*1928*t+.31)+.33*noise(r,n,3430,8400)
        dry+=.32*rise(.085)*fall(4.65)*tip
    if i==9:
        dry+=.137*np.sin(phase*3+.37)*rise(.15)*fall(34)
    # Drive more of the first cycle. Soft curve contracts on the way out.
    drive=h.crunch*(1+.24*fall(11))
    x=np.tanh(drive*dry+h.skew)-np.tanh(h.skew)
    x=filter_(x,h.trim,'highpass',1)
    x=.86*x+.14*filter_(x,1020)
    x=ss.resample_poly(x,1,4,window=('kaiser',10))
    x[:9]*=np.sin(np.linspace(0,np.pi/2,9))**2
    x/=np.max(abs(x))
    # Fade below the useful decay rather than leaving a long subsonic tail.
    last=min(len(x),np.flatnonzero(abs(x)>.0014)[-1]+460)
    x=x[:last].copy()
    x[-625:]*=np.cos(np.linspace(0,np.pi/2,625))**2
    return np.column_stack([x,x])
def main():
    BASE.mkdir(exist_ok=True)
    rows=[]
    for i,h in enumerate(voices):
        x=render(i,h);path=f'{i+1:02} {h.name}.npy'
        np.save(BASE/path,x)
        rows.append(dict(file=path,name=h.name,description=h.desc,category='Kicks',use='kick'))
        print(path,round(len(x)/48),round(10*np.log10(np.mean(x[:4000]**2)),1))
    (BASE/'index.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':main()
