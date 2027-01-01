"""Original ornamental percussion. Run with Python + numpy/scipy.
All excitation, resonances, rooms and effects are generated locally.
"""
from pathlib import Path
import json
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR=48000
TAU=2*np.pi
D=Path(__file__).resolve().parent/'perc'
D.mkdir(exist_ok=True)
R=np.random.default_rng(1743956)

def lines(sec):
    return np.arange(round(sec*SR))/SR

def rms(x):
    return np.sqrt(np.mean(x**2))

def peak(x):
    return np.max(np.abs(x))

def unit(x):
    return x/max(1e-12,peak(x))

def bp(x,lo,hi,order=2):
    return signal.sosfilt(signal.butter(order,[lo,hi],fs=SR,output='sos',btype='bandpass'),x,axis=0)

def lag(x,ms):
    n=int(ms*.001*SR)
    y=np.zeros_like(x)
    y[n:]=x[:len(x)-n]
    return y

def hit(t,a,d):
    return -np.expm1(-1000*t/a)*np.exp(-1000*t/d)

def rough(t,lo,hi,a,d):
    x=bp(R.normal(size=len(t)),lo,hi)
    return x/rms(x)*hit(t,a,d)

def modes(t,tones,on=.14,drop=0,speed=8):
    # Modes can have different initial phase and natural lifetimes.
    phase=TAU*(t+drop*.001*speed*(-np.expm1(-t*1000/speed)))
    v=np.zeros_like(t)
    for part in tones:
        hz,vol,life=part[:3]
        phi=part[3] if len(part)>3 else R.normal(0,.85)
        v+=vol*np.sin(hz*phase+phi)*hit(t,on,life)
    return v

def stereo(x):
    return np.column_stack([x,x])

def pan(x,p):
    return x[:,None]*np.sqrt([1-p,1+p])

def saturate(x,drive=1.7):
    # Limited high-frequency foldback on bright impacts.
    hot=signal.resample_poly(unit(x),4,1,axis=0)
    wave=.82*np.tanh(hot*drive)+.18*hot
    return signal.resample_poly(wave,1,4,axis=0)

def bloom(x,amount,rt60=260,early=4,cut=7800):
    # Short diffuse room plus a few identifiable early wall returns.
    mono=x.mean(axis=1)
    out=x.copy()
    t=lines(rt60/1000)
    for ch in range(2):
        ir=bp(R.normal(size=len(t)),300,cut)
        ir*=hit(t,5,rt60/6.91)
        ir*=.79/np.linalg.norm(ir)
        for ms,g in [(1,.45),(4,.37),(9,.28),(19,.24)]:
            ir[round((ms+R.uniform(-.96,1.8))*SR*.001)]+=R.choice([-1,1])*g
        z=signal.fftconvolve(mono,ir)[:len(x)]
        out[:,ch]+=amount*lag(z,early+ch*.91)
    return out

def collision(t,count,begin,spread,ring,band,tail,focus):
    # PhISEM-inspired exciter: hundreds of grains excite shell resonances.
    inds=((begin+R.gamma(1.8,spread,count))*SR*.001).astype(int)
    inds=inds[inds<len(t)]
    exc=np.zeros_like(t)
    gain=R.choice([-1.,1.],len(inds))*R.uniform(.32,1.2,len(inds))
    gain*=np.exp(-(t[inds]-.001*begin)*1000/tail)
    np.add.at(exc,inds,gain)
    exc=bp(exc,*band)
    y=exc/max(rms(exc),1e-12)
    for hz,q,mix in ring:
        z=signal.lfilter(*signal.iirpeak(hz,q,fs=SR),exc)
        y+=focus*mix*z/max(rms(z),1e-12)
    return y/rms(y)

def shaker():
    t=lines(.24)
    shell=[(4210,4,.5),(7980,8,.83),(12750,9,.77)]
    def grains():
        return collision(t,1940,0,9.1,shell,(3200,18200),71,.9)
    # Mixed common and independent particles keep the transient focused.
    a=grains()
    b=grains()
    c=collision(t,254,22,9.7,shell,(2250,13000),66,.74)
    # Body of the shake with a handful of larger beads audibly trailing it.
    state=R.bit_generator.state
    heavy=collision(t,168,6,12.2,shell,(1400,13700),77,1.27)
    flecks=collision(t,63,.7,6.4,shell,(2870,14200),63,1.07)
    R.bit_generator.state=state
    x=stereo(.65*a+.27*c)+.27*pan(b,.72)+.41*pan(heavy,-.18)+.26*pan(flecks,.16)
    x+=.18*stereo(rough(t,1410,4600,.29,13))
    return bloom(x,.047,160,3,10500)

def tambourine():
    t=lines(.71)
    # Small pairs of slotted discs. Individual attacks fan out in space.
    y=np.zeros((len(t),2))
    for j in range(9):
        partial=R.uniform(.89,1.12)
        fundamental=partial*np.array([2453,3894,5145,6007,7652,8311,10354,12092,14122])
        tones=[(f,g*R.uniform(.4,1),d*R.uniform(.7,1.2)) for f,g,d in zip(
            fundamental,[.11,.13,.15,.21,.16,.21,.2,.13,.1],[32,58,49,33,43,34,25,22,23])]
        voice=modes(t,tones)+.21*rough(t,5400,16750,.05,15)
        start=R.uniform(.08,17)
        weight=R.uniform(.49,1)
        p=R.uniform(-.75,.75)
        y+=weight*pan(lag(voice,start),p)
        y+=weight*pan(lag(voice,start+R.uniform(1,7)),-p)*.53
        y+=weight*pan(lag(voice,start+R.uniform(38,89)),p)*.42
    body=modes(t,[(372,.21,18),(1780,.12,12),(2410,.14,7)])
    y+=stereo(body+.33*rough(t,1200,7900,.12,9))
    return bloom(y,.16,280,8,13000)

def glass():
    t=lines(1.08)
    body=modes(t,[(630,.14,22),(985,.32,46),(1323,.69,116),(1328,.39,106),
                  (2754,.37,74),(2938,.21,48),(4014,.2,53),(6144,.36,28),
                  (6991,.22,30),(7450,.25,23),(8647,.21,11),(11530,.19,10)],.077)
    choke=modes(t,[(540,.32,6),(1607,.44,8),(3239,.19,12)],.065)
    brush=.36*rough(t,2600,12000,.05,4.7)
    ret=lag(modes(t,[(1308,.11,41),(3004,.14,34),(4101,.14,22)])+.09*rough(t,1200,12000,.11,3),28)
    return bloom(stereo(body+choke+brush)+pan(ret,-.52),.23,540,5,10200)

def bell():
    t=lines(1.61)
    # Two bandlimited pulses at D and its fifth, with detuned casting modes.
    def pulse(f):
        return sum(np.sin(TAU*f*t*i)*np.sin(.485*np.pi*i)/i
                   for i in range(1,int(17000/f)))
    gate=.79*hit(t,.27,29)+.5*hit(t,.18,147)
    x=bp((pulse(587.33)+pulse(883.9)*.83)*gate,640,4580)
    x+=modes(t,[(293.665,.16,85),(583.1,.13,144),(882.6,.14,118),(1174.7,.21,86),
                (1493,.22,86),(2332,.12,41),(4188,.08,25),(6219,.08,10)])
    x+=rough(t,750,7700,.1,6)*.21
    a=stereo(x)
    a+=pan(lag(bp(x,680,5100),100),-.64)*.096
    return bloom(a,.18,687,16)

def wood():
    t=lines(.37)
    y=modes(t,[(762,.31,28),(1076,.8,31),(1084,.41,26),(2065,.24,16),(2654,.58,10),
               (5819,.14,8),(7161,.11,6)],.058,.012,3.6)
    y+=.24*rough(t,1800,9300,.06,4.2)
    y+=.17*rough(t,500,3100,.14,16)
    y+=lag(modes(t,[(761,.14,17),(1078,.32,12),(2677,.21,4.2)]),6.8)
    return bloom(stereo(y),.14,192,3,6600)

def lock():
    t=lines(.45)
    # Three spring-loaded rebounds, with each contact progressively smaller.
    case=modes(t,[(498,.31,13),(833,.36,15),(1497,.22,9),(3116,.25,6)])
    movement=stereo(case+.23*rough(t,820,6800,.07,3.4))
    for i,(d,w) in enumerate([(1.1,.83),(4.7,.44),(26,1),(34.1,.48),(57,.32),(82,.164)]):
        q=R.uniform(.945,1.055)
        z=modes(t,[(930*q,.17,3),(1858*q,.26,5),(4244*q,.2,11),
                   (6861*q,.16,8),(9572*q,.17,4)],.051)
        z+=rough(t,3200,13900,.052,4.15)*.39
        movement+=pan(lag(z,d)*w,(-1)**i*R.uniform(.12,.36))
    return bloom(movement+.28*stereo(lag(case,26)),.12,208,4,9500)

def palm():
    t=lines(.79)
    x=modes(t,[(247,.73,77),(393,.53,69),(404,.13,35),(527,.23,36),(672,.31,35),
               (855,.18,33),(1123,.19,22),(1817,.18,13),(3220,.1,7)],.35,.096,17)
    x+=rough(t,220,3300,.19,12)*.16
    skin=.85*stereo(x)
    for d,p,g in [(0,-.08,.18),(.7,.11,.25),(1.65,-.19,.27),(3.7,.16,.16)]:
        skin+=pan(lag(rough(t,1150,8800,.13,8.6),d),p)*g*1.55
    skin+=.19*pan(lag(rough(t,1040,3300,.4,4.2),18),.17)
    return bloom(skin,.15,367,3,8000)

def tom(low):
    t=lines(1.87 if low else 1.18)
    f=73.416 if low else 110
    d=223 if low else 135
    # Inharmonic circular membrane with a short-lived tension excursion.
    amps=[(1,1,d),(1.58,.4,.68*d),(1.61,.14,.78*d),(2.142,.38,.43*d),(2.28,.195,.37*d),
          (2.7,.16,.32*d),(2.92,.115,.26*d),(3.62,.082,.13*d),(3.98,.125,.24*d),
          (4.63,.077,.23*d),(5.7,.065,.14*d),(7.7,.065,.095*d),(9.2,.04,.091*d)]
    x=modes(t,[(r*f,g,l,R.uniform(.1,1.25)) for r,g,l in amps],.43,.168 if low else .133,22)
    x+=modes(t,[(f*1.019,.26,d*.76,.27),(f*.86,.32,d*.42,.1),
                (f*1.89,.17,d*.81,.33),(f*2.69,.06,d*.39,.87)],3.2)
    x+=rough(t,190,1620,.47,19)*.14
    click=modes(t,[(806,.33,8),(1727,.26,6.8),(3214,.16,4.6),(4465,.12,3.1)],.145)
    click+=rough(t,1800,11800,.08,6.15)*(.41 if low else .57)
    snare_wire=lag(rough(t,1850,6870,3,72),7)*(.031 if low else .034)
    y=stereo(x+click+snare_wire)
    return bloom(y,.31 if low else .26,610 if low else 500,6,7300)

def wire():
    t=lines(1.39)
    def tine(freq):
        # Lossy feedback delay excited by a scraped steel tine.
        n=int(round(SR/freq-.5))
        a=np.zeros(n+2)
        a[0]=1
        a[-2:]=-.49
        s=rough(t,690,14010,.06,2.6)
        return unit(bp(signal.lfilter([1],a,s),310,8000))
    w=tine(293.66)
    x=.39*lag(tine(292.9),1.2)
    y=.24*lag(tine(586.5),1.7)
    b=modes(t,[(251,.12,38),(589,.27,88),(1193,.085,76),(2640,.11,40),(3327,.106,21)])
    z=stereo(w+b+.136*rough(t,2700,11950,.055,3.9))+pan(x,.63)+pan(y,-.6)
    z=bp(z,275,4600)
    z+=.3*stereo(modes(t,[(293.66,.72,111,0),(1020,.33,21,0),(183,.44,40,0)]))
    return bloom(z,.29,597,17,6100)

def reverse(x):
    # Exactly 0.4 s to the main impact at 150 BPM, cut tightly at the crest.
    t=lines(.4)
    s=signal.resample(x[:round(.59*SR)],len(t))[::-1]
    a=unit(s)*.49
    phase=TAU*(389*t+600*t**2)
    ex=bp(R.normal(size=(len(t),2)),920,6800)
    tr=ex*.161+stereo(.079*np.sin(phase)+.052*np.sin(phase*1.507))
    a+=tr*(t/.4)[:,None]**2.5
    a*=(np.minimum(1,t/.05))[:,None]
    return a

def brake():
    t=lines(.93)
    x=modes(t,[(147,.54,248),(221,.38,218),(295,.32,241),(349.2,.25,216),
               (444,.17,170),(721,.16,156),(889,.065,134),(1217,.087,92)],.6)
    x+=.12*rough(t,2430,9320,.17,24)+.036*rough(t,1000,7700,.2,220)
    x+=.16*rough(t,250,430,.2,69)
    pop=R.uniform(-1,1,len(t))*(R.random(len(t))<.003)
    x+=.23*bp(pop,830,7300)
    x=np.tanh(x*2.4)
    r=1/(1+np.exp((t-.147)*31))
    phi=np.cumsum(r*(1+.008*np.sin(34*t)))/SR
    v=np.interp(phi-phi[0],t,x)*np.exp(-np.maximum(t-.176,0)*16)
    v+=lag(.074*rough(t,980,8100,.18,8),304)
    out=stereo(v)+.18*pan(lag(bp(v,430,6500),27),.83)
    return bloom(out,.162,500,8,7100)

def flash():
    t=lines(2.27)
    # Spring-loaded impact and pitched splinters of metal scattered in space.
    initial=modes(t,[(89,.61,98),(143,.33,75),(276,.42,64),(381,.37,85),
                     (591,.36,96),(894,.38,81),(1757,.21,40),(3793,.45,19)],.13,.049,29)
    x=stereo(initial+.66*rough(t,570,12500,.24,54))
    x+=stereo(modes(t,[(73.416,.82,196,.2),(110,.42,87,.3)],2.6,.18,45))
    for i in range(45):
        start=min(R.exponential(.105),.55)
        pitch=R.choice([587,880,1318,1760,2350,2793,3520])*R.uniform(.978,1.024)
        f=R.uniform(.13,.33)*np.exp(-start*4)
        u=lines(.64)
        z=modes(u,[(pitch,.8,69),(pitch*1.52,.55,41),(pitch*2.326,.29,44)],.14)
        z+=rough(u,2820,13500,.09,9)*.74
        k=round(start*SR)
        x[k:k+len(z)]+=f*pan(z,R.uniform(-1,1))
    return bloom(x,.41,1460,18,7450)

def finish(x,hp,drive,trim=True):
    a=bp(saturate(x,drive),hp,19200)
    a=unit(a)
    if trim:
        ix=np.flatnonzero(np.max(abs(a),axis=1)>.00014)
        end=min(len(a),ix[-1]+340)
        a=a[:end]
        n=min(650,len(a)//20)
        a[-n:]*=np.linspace(1,0,n)[:,None]**2
    else:
        a[-48:]*=np.linspace(1,0,48)[:,None]
    a[:5]*=np.linspace(0,1,5)[:,None]
    return unit(a)

def build():
    rows=[]
    sounds=[]
    def add(name,use,desc,signal,hp,drive,fx=False,trim=True):
        x=finish(signal,hp,drive,trim)
        n=len(rows)+1
        filename=f'{n:02} {name}.npy'
        assert np.isfinite(x).all() and x.ndim==2 and x.shape[1]==2 and len(desc)<=85
        np.save(D/filename,x)
        rows.append(dict(file=filename,category='FX' if fx else 'Percussion',name=name,description=desc,use=use))
        sounds.append(x)
        pos=np.argmax(abs(x).max(axis=1))/SR
        print(name,round(len(x)/SR,3),'peak ms',round(pos*1000,2),'rms',round(float(20*np.log10(rms(x))),1),'corr',round(float(np.corrcoef(x.T)[0,1]),2))
    add('Sesame','shaker','A dry palmful of fine beads. Tuck behind the hats at low velocity.',shaker(),1530,2.14)
    add('Wrist Flick','tambourine','Nine pairs of loose jingles and a low wooden frame. Accent offbeats.',tambourine(),320,1.86)
    clink=glass()
    add('Cut Glass','glass','Sharp tumbler strike with a quick second contact and a glassy stereo tail.',clink,416,1.63)
    add('Night Market','bell','D5 and a fifth. Pulse oscillators meet a struck metal shell and a short slap.',bell(),259,1.96)
    add('Teak','block','Dry hollow block with a bright rim and a short room reflection.',wood(),457,2.16)
    add('Deadbolt','foley','A spring latch and a pair of quick metallic rebounds. Try after the snare.',lock(),315,2.09)
    add('Heel Slap','hand','Palm-muted high conga with a four-finger crack and a brief skin tone.',palm(),116,2.23)
    add('Lower Deck','tom','D2 floor tom. Long resonant shell and sympathetic drumhead.',tom(True),39,2.15)
    add('Upper Deck','tom','A2 rack tom. Tighter head and a bright stick for descending fills.',tom(False),62,2.12)
    add('Fence Wire','pluck','A steel tine in D with a loose sympathetic string and a dark stereo tail.',wire(),181,1.92)
    add('Backdraft','reverse','Reverse glass swell. Start one beat before the downbeat at 150 BPM.',reverse(clink),300,1.57,True,False)
    add('Brake Light','stop','A dusty D minor stab pitching to a stop with a small mechanical click.',brake(),70,1.52,True)
    add('Aftershock','impact','A broad drum hit scatters metal shards through a long stereo room.',flash(),58,2.06,True)
    (D/'index.json').write_text(json.dumps(rows,indent=2)+'\n')
    for n,seq in enumerate([sounds[:7],sounds[7:]]):
        parts=[np.r_[x,np.zeros((12700,2))] for x in seq]
        mix=signal.resample_poly(np.vstack(parts),1,2,axis=0)
        wavfile.write(D/f'check{n}.wav',24000,np.int16(unit(mix.mean(axis=1))*24300))

if __name__=='__main__':build()
