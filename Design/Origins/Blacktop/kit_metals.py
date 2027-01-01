"""Original 48 kHz metal one-shots. Run with Python, numpy, scipy.
Circuit inspiration: Werner, Abel & Smith 2014. Plate inspiration: Nguyen & Touzé
2019. The latter is an envelope/modal approximation, not a PDE solver. No samples.
"""
from pathlib import Path
from dataclasses import dataclass
import json
import numpy as np
from scipy.signal import sosfilt, butter, resample_poly, lfilter, iirpeak
from scipy.fft import irfft, next_fast_len
from scipy.io import wavfile

BASE=Path(__file__).parent/'metals'
BASE.mkdir(exist_ok=True)
SR=48000
TAU=2*np.pi
def unit(x):
    return x/max(1e-12,np.sqrt(np.mean(x*x)))
def band(x,low,high,order=3):
    return unit(sosfilt(butter(order,(low,high),fs=SR,btype='bandpass',output='sos'),x))
def env(t,a,d):
    # attack and decay as time constants in seconds
    return (1-np.exp(-t/a))*np.exp(-t/d)
def dc(x,lo=280,hi=18100):
    return sosfilt(butter(3,(lo,hi),fs=SR,btype='bandpass',output='sos'),x,axis=0)
def grit(x,drive):
    # Soft asymmetric clipping with oversampling.
    a=resample_poly(x,4,1,axis=0)
    z=np.tanh(a*drive+.061)-np.tanh(.061)
    return resample_poly(z,1,4,axis=0)
def plate(t,rng,lo,hi,count,split=0):
    # Inharmonic modes with unresolved doublets to keep the decay moving.
    n=next_fast_len(len(t)+257,real=True)
    f=rng.uniform(lo,hi,count)
    if split:
        f=np.r_[f,f+rng.uniform(.58*split,1.43*split,count)]
    a=np.exp(1j*rng.uniform(-np.pi,np.pi,len(f)))*rng.lognormal(0,.44,len(f))
    idx=np.rint(f*n/SR).astype(int)
    spectrum=np.zeros(n//2+1,dtype=complex)
    np.add.at(spectrum,idx,a)
    return unit(irfft(spectrum,n=n)[:len(t)])
def pulses(t,rng,tune,scatter,carry=.0):
    # 6 free-running pulses with exact Fourier coefficients. Safe bandwidth
    # for the subsequent drive stage. Mix it with two shaped circuit paths.
    freqs=np.array([205.3,369.6,304.4,522.7,800.,540.])
    x=np.zeros_like(t)
    for f in freqs*tune*(1+rng.normal(0,scatter,len(freqs))):
        # Bandlimited periodic source via oversampled table with linear interpolation.
        n=np.arange(1, int(20500/f)+1)
        d=.4798+rng.uniform(-.01,.01)*min(1,scatter*30)
        tab=np.zeros(4096,dtype=complex)
        tab[n]=np.exp(-1j*np.pi*d*n)*np.sin(np.pi*d*n)/n
        wave=irfft(tab,8192)
        phase=(t*f+rng.random())%1*8192
        i=phase.astype(int)
        x+=wave[i]+(wave[(i+1)%8192]-wave[i])*(phase-i)
    x=unit(x)
    a=unit(lfilter(*iirpeak(7100*tune,3.15,fs=SR),x))
    b=unit(lfilter(*iirpeak(3440*tune,2,fs=SR),x))
    strong=grit(a+.22*b,.5)
    return unit(band(strong,5150*tune,18200)+carry*band(b,2000,5500))
def stick(t,rng,rate=1):
    # rounded tip impact, underside rattle and a short splinter of wood
    a=plate(t,rng,1470*rate,3390*rate,11)
    b=plate(t,rng,3490*rate,6770*rate,19)
    c=band(rng.standard_normal(len(t)),2600,14700)
    return (.54*a*env(t,.00009,.0021)+.84*b*env(t,.00015,.0047)
            +1.16*c*env(t,.000038,.00153))
def save(index,name,cat,desc,role,a,lo,hi,drive):
    z=dc(grit(a,drive),lo,hi)
    z/=np.max(abs(z))
    # Remove only leading digital silence, with guard samples. End smoothly.
    use=np.flatnonzero(abs(z).max(axis=1)>10**(-73/20))
    z=z[max(0,use[0]-6):use[-1]+241]
    fade=min(1300,len(z)//8)
    z[-fade:]*=(.5+.5*np.cos(np.linspace(0,np.pi,fade)))[:,None]
    z[0]=0
    z/=np.max(abs(z))
    assert np.all(np.isfinite(z)) and len(z)>1200 and z.shape[1]==2
    filename=f'{index:02d} {name}.npy'
    np.save(BASE/filename,z)
    return dict(file=filename,category=cat,name=name,description=desc,use=role)

@dataclass(frozen=True)
class Hat:
    label:str
    hint:str
    tau:float
    attack:float
    chop:float
    tune:float
    machine:float
    shell:float
    air:float
    tip:float
    rattle:float
    drive:float
    bottom:float
    top:float
    spread:float
    scatter:float
    loose:float=0
    rebound:float=0

HATS=(
    Hat('Chrome','Six pulse oscillators and a hard bright gate. Start with straight eighths.',
        23,.21,82,1.,1.1,.2,.9,.29,.07,.47,4550,19000,.05,0),
    Hat('Pin','Tiny needle attack. Short tail leaves room for rolls.',
        11,.09,47,1.14,.47,.66,.84,.43,.04,.64,4400,18500,.045,.018),
    Hat('Jet','A polished high edge stays clear over a gritty bass.',
        34,.48,113,1.08,.43,.68,1.13,.43,.09,.49,5100,18100,.18,.012),
    Hat('Bronze','Rounded midrange tick with a low rim underneath.',
        23,.34,88,.92,.29,.8,.34,.76,.26,.56,1690,13000,.17,.018),
    Hat('Tarnish','Loose plates meet twice. Try alternating it with a dry hat.',
        38,.38,143,1.03,.68,.64,.41,.43,.29,.77,2600,14300,.2,.022,1,.0074),
    Hat('Velvet','Soft struck tip with a short dark wash. Good under vocals.',
        45,.67,156,.84,.11,.72,.34,.6,.19,.38,2730,10400,.23,.029),
    Hat('Switch','Sharp hollow contact for accents between hats.',
        16,.11,68,1.04,.12,.47,.38,1.16,.17,.63,1850,17300,.11,.032,.2),
    Hat('Nickel','Bright metallic sizzle with a late edge chatter.',
        49,.42,172,.93,.68,.24,.64,.36,.16,.47,3550,18200,.24,.01,.64,.014),
    Hat('Chrome Open','Long gated six pulse sizzle. Choke it with Chrome.',
        295,3.9,602,1.,1.1,.21,.28,.43,.05,.42,4140,17400,.14,0),
    Hat('Hinge','Half-open plate, small bounce, hard foot choke.',
        142,1.8,186,.96,.41,.76,.46,.42,.26,.46,2480,15800,.18,.024,1,.0097),
    Hat('Silk','Brushed bronze with a soft, quick fade. Tuck it under a vocal.',
        124,3.1,370,.92,.065,.94,.17,.48,.12,.31,2550,11600,.29,.026,.075),
    Hat('Basement','Darker open brass with a woody tip and loose lower plate.',
        182,1.2,576,.84,.19,.91,.35,.9,.36,.52,1650,13400,.28,.02,.92,.0145),
    Hat('Sparks','Aggressive loose edge with a sharp heel stop.',
        195,2.62,365,1.01,.74,.51,.62,.37,.27,.83,2540,16700,.19,.029,1,.0124),
)
def makehat(i,p):
    opened=i>8
    rng=np.random.default_rng(6543+i)
    t=np.arange(round((p.chop*.001+.026)*SR))/SR
    def wool(a,b):return band(rng.standard_normal(len(t)),a,b)
    def voice():
        scale=p.tune
        ring=plate(t,rng,4330*scale,8130*scale,140,22)
        edge=plate(t,rng,7840*scale,11650*scale,167,24)
        low=plate(t,rng,1520*scale,4010*scale,49,14)
        bright=wool(9680*scale,19300)
        cha=wool(3670*scale,10800*scale)
        d=p.tau*.001
        a=p.attack*.001
        u=env(t,a,d)
        if p.rebound:
            u+=.56*env(np.maximum(0,t-p.rebound),.00016,d*.6)
        sizzle=pulses(t,rng,scale,p.scatter,.025)
        under=p.shell*(.76*ring+.44*edge+.46*cha)*env(t,a*1.3,d*1.07)
        thin=p.air*(.85*bright+.25*edge)*env(t,a*.77,d*.91)
        dark=p.rattle*low*env(t,a*.45,d*.72)
        # Non-periodic, successively closer collisions of loose hats.
        fleck=np.zeros_like(t)
        if p.loose>0:
            q=.002
            while q<t[-1]:
                fleck+=rng.uniform(.24,.72)*env(np.maximum(0,t-q),.00012,.0038)
                q+=rng.uniform(.005,.024)
        loose=p.loose*fleck*(.35*low+cha+.33*ring)*env(t,.0005,1.28*d)
        if opened:
            # The two plates drift in and out of contact before choking.
            tilt=np.sin(TAU*rng.uniform(5,12)*t+rng.random()*TAU)
            flutter=np.sin(TAU*rng.uniform(22,38)*t)
            under*=1+.095*tilt+.051*flutter
            thin*=1-.08*tilt-.044*flutter
            dark*=1+.19*tilt
            if i==9:
                u*=1-.28*np.clip((t-.13)/.033,0,1)
            if i==11:
                # The brushed excitation fades before the lower plate stops.
                under=p.shell*((.74*ring+.4*cha)*env(t,.0038,.128)
                               +.21*edge*env(t,.0017,.048))
                thin*=np.exp(-t/.039)
                dark*=1.3
        return (p.machine*sizzle*u+under+thin+dark+loose+p.tip*stick(t,rng,p.tune))
    # Mid carries impact and the full metal. A second plate adds only edge width.
    mid,side=voice(),voice()
    mid*=1+.036*np.sin(TAU*rng.uniform(6,12)*t+.1)
    side*=p.spread*(1-np.exp(-t/.007))
    cutoff=p.chop*.001
    choke=max(.004,min(.042,.135*cutoff))
    gate=.5+.5*np.cos(np.pi*np.clip((t-cutoff+choke)/choke,0,1))
    mid*=gate
    side*=gate
    if i in [10,13]:
        foot=env(np.maximum(t-cutoff+.004,0),.0002,.0036)
        mid+=foot*(.196*plate(t,rng,2250,5440,35)+.143*wool(2400,10900))
    z=np.column_stack((mid+side,mid-side))
    return save(i,p.label,'Open Hats' if opened else 'Hats',p.hint,
        'open' if opened else 'closed',z,p.bottom,p.top,p.drive)

def render():
    rows=[makehat(i,p) for i,p in enumerate(HATS,1)]
    rows.extend(cymbals())
    (BASE/'index.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    auditions(rows)

def auditions(rows):
    def hit(row):
        return np.load(BASE/row['file'])
    def write(name,clips):
        z=np.vstack(clips)
        wavfile.write(BASE/(name+'.wav'),SR,np.round(1850000000*z/np.max(abs(z))).astype(np.int32))
    def play(seq,step):
        x=np.zeros((round((len(seq)+.2)*step*SR),2))
        for j,(row,g) in enumerate(seq):
            y=hit(row)
            start=round(j*step*SR)
            n=min(len(y),len(x)-start)
            x[start:start+n]+=g*y[:n]
        return x
    write('closed',[play([(r,g) for r in rows[:8] for g in [1,.56,.83,.42]],.155)])
    write('rolls',[play([(r,g) for r in rows[:8] for g in [1,.6,.87,.56,.75,.65,.42,.68,.98,.55,.74,.62]],.067)])
    write('open',[play([(r,1.) for r in rows[8:13]],1.05)])
    for j,r in enumerate(rows[13:]):
        write(f'plate{j}',[hit(r)])
@dataclass(frozen=True)
class Disc:
    name:str
    hint:str
    pitch:float
    tau:float
    bands:tuple[float,...]
    tip:float
    bell:float
    wash:float
    width:float
    bend:float
    rough:float
    swell:float
    head:float
    drive:float
    role:str='crash'
DISCS=(
    Disc('Beacon','Bright brass crash with a diffuse tail. Drop it on a hook.',
          1,.735,(.18,.29,.23,.41,.67,.61,.52,.39,.18),1.03,.015,1.,.48,.46,.51,.65,.98,.44),
    Disc('Night Rain','Dark hammered crash. Wide moving tail over sparse passages.',
          .87,.865,(.22,.35,.24,.46,.75,.58,.44,.28,.12),1.04,.019,.92,.55,.57,.7,.95,.98,.45),
    Disc('Flash','Thin splash with a fast metallic bloom and a short cutoff.',
          1.17,.346,(.22,.38,.32,.45,.71,.61,.39,.29,.14),1.18,.08,1.,.37,.74,.57,.43,1.06,.47),
    Disc('Arc','Two filtered pulse paths and an acoustic edge for fills.',
          .98,.235,(.17,.2,.21,.27,.38,.29,.26,.16,.08),.75,.04,.65,.23,.32,.39,.19,1.1,.65),
    Disc('Overpass','Defined ride tip. Subdued bronze tail for syncopated eighths.',
          .95,.68,(.107,.206,.179,.243,.325,.24,.22,.15,.101),2.4,.146,.59,.38,.34,.31,.95,1.14,.42,'ride'),
    Disc('Halo','Ride bell. Dry mallet attack with a long glassy ring.',
          1.13,.71,(.11,.14,.17,.19,.25,.21,.16,.14,.095),2.02,.31,.47,.31,.27,.21,1.13,.95,.39,'ride'),
)
# frequency boundaries, mode density, rise and damping multipliers
BANDS=[
    (235,435,6,.005,.68),(450,826,10,.009,.81),(832,1660,24,.012,.76),
    (1720,3020,59,.018,.74),(3120,4850,105,.024,.85),(4970,6780,129,.033,.96),
    (6880,9510,174,.048,1.),(9520,12230,194,.061,.89),(12350,16430,201,.069,.64)]
def disc(i,p):
    # Synthetic modal plate. Low modes excite first. The clustered high modes
    # collect energy over the following tens of milliseconds. Strike location
    # balances the durable bell components, skin of the plate and initial noise.
    rng=np.random.default_rng(8650+i)
    t=np.arange(int(min(4.35,p.tau*5.42)*SR))/SR
    k=p.pitch
    n=len(t)
    ride=p.role=='ride'
    w=TAU*t
    side=np.zeros(n)
    mid=np.zeros(n)
    ring=np.zeros(n)
    # Avoid static whistling by combining unresolved mode pairs, a shorter
    # collision spray and a common decaying plate wobble.
    sway=3.32*k
    motion=p.bend*(.95*np.sin(w*sway+.85)+.43*np.sin(w*7.7+1.9))*np.exp(-t/(1.57*p.tau))
    common=np.exp(-t/(p.tau*.29))
    def timewarp(y,j):
        # Fractional delay oscillator. Cubic interpolation suppresses
        # artificial high-band gain variation at half-sample offsets.
        from scipy.ndimage import map_coordinates
        stress=.19*p.bend*common*np.sin((72+j*.81)*w)
        offset=(.18+.14*j)*motion+stress
        return map_coordinates(y,[np.arange(n)+offset],order=3,mode='nearest')
    for j,(lo,hi,count,rise,damp) in enumerate(BANDS):
        loose=i in (14,15)
        if loose:
            # Thin plates spread attack energy over many unresolved modes.
            # Dampen the lower rim quickly but retain a cloud of upper partials.
            count=max(35,round(count*(3.8 if j<4 else 5.)))
            damp*=(.29,.32,.42,.72,.93,1.,1.015,1.,.91)[j]
        def pair():
            return plate(t,rng,lo*k,hi*k,count,split=rng.uniform(2.,9.))
        modal=timewarp(pair(),j)
        fine=pair()
        # Aperiodic energy at peak excitation disperses faster than resonance.
        scatter=band(rng.standard_normal(n),lo*k,hi*k)
        tail=p.tau*damp
        h=env(t,rise*p.swell,tail)
        attack=env(t,.00045+.00043*j,.038*p.head)
        pulse=env(t,.0025,.12*p.tau)
        rattling=(1.04+.11*motion*np.cos(j*3.1))*(1+.055*np.cos(w*(11+.44*j)+j))
        spread=.92+.08*np.sin(w*(2.16+.135*j)+.75*j)
        gain=p.wash*p.bands[j]
        body=h*rattling
        texture=(.54+.59*p.rough)*np.exp(-t/(tail*1.25))
        if loose:
            # Keep the lower thud brief and let the high haze outlast
            # individual plate modes, with no hard transition.
            life=(.095,.1,.12,.23,.39,.45,.53,.55,.56)[j]
            modal*=.42+.58*np.exp(-t/life)
            texture=.59+.21*p.rough+.21*np.exp(-t/(tail*.67))
            fine=.78*fine+.43*band(rng.standard_normal(n),lo*k,hi*k)
        mid+=gain*((modal+texture*scatter)*body+.59*attack*scatter+.35*pulse*modal)
        side+=gain*spread*p.width*fine*body
        # Stick-induced ring radiates immediately, most strongly on the ride.
        ring+=p.bands[j]*pair()*env(t,.00032,.023+(j%3)*.004)
    # A concise knock with an irregular, rapidly damped body.
    felt=plate(t,rng,445*k,800*k,5,4.3)
    tip=stick(t,rng,p.head)*1.17
    tip+=(1.17 if ride else .62)*band(rng.standard_normal(n),5600,14900)*env(t,.00016,.0081)
    tip+=(.24 if ride else .48)*felt*env(t,.0002,.016)
    mid+=p.tip*tip+ring*(.39 if not ride else 2.12)
    # Radial modes of a domed bell, split by asymmetry.
    modes=[(618,1,.39),(858,.69,.44),(1212,.46,.32),(1644,.47,.29),
           (2458,.47,.35),(3013,.43,.2),(4389,.35,.14),(5736,.22,.16)]
    for f,g,d in modes:
        freq=f*k*rng.uniform(.985,1.018)
        e=env(t,.00036,d*p.tau*1.29)
        z=p.bell*g*e*(.72*np.sin(w*freq)+.31*np.sin(w*(freq+5.8)))
        mid+=z
        side+=z*rng.uniform(-.11,.11)
    if i==17:
        # Drum-machine cymbal: separate decay for body, upper sizzle and edge.
        u=pulses(t,rng,1.,.008,.04)
        o=plate(t,rng,2880,4040,33,6)
        mid+=u*(.74*env(t,.00042,.044)+.74*env(t,.0038,.17))+.56*o*env(t,.00064,.092)
    # Short room, different reflection times on each side and symmetrical
    # early energy. Keep the direct transient centred.
    z=np.column_stack((mid+side,mid-side))
    for j,delay in enumerate((.0065,.0097,.0182,.0271,.0324,.0418,.0558)):
        step=round(delay*SR)
        z[step:,j%2]+=mid[:-step]*.13*np.exp(-delay/.046)
    z[-int(SR*.12):]*=np.cos(np.linspace(0,np.pi/2,int(SR*.12)))[:,None]**2
    return save(i,p.name,'Cymbals',p.hint,p.role,z,265 if i!=17 else 625,
                15000 if i==15 else 18200,p.drive)
def cymbals():
    return [disc(i,p) for i,p in enumerate(DISCS,14)]
if __name__=='__main__':render()
