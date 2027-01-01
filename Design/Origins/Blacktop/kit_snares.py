"""Backbeats. Original modal and stochastic one-shots, 48 kHz stereo.
No external audio input. Run from this folder with Python, SciPy and NumPy.
"""
from pathlib import Path
import json
import numpy as np
from scipy import signal
from scipy.io import wavfile

OUT = Path(__file__).resolve().parent / 'snares'
OUT.mkdir(exist_ok=True)
SR = 48000
TAU = np.pi * 2

def ms(x):
    return int(round(x * .001 * SR))

def time(length):
    return np.arange(ms(length),dtype=float) / SR

def contour(t, atk, decay):
    return -np.expm1(-t*1000/atk) * np.exp(-t*1000/decay)

def band(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order,[lo,hi],btype='bandpass',fs=SR,output='sos'),x,axis=0)

def unit(x):
    return x / np.sqrt(np.mean(x**2))

def noise(r,t,lo,hi,order=2):
    return unit(band(r.normal(size=t.size),lo,hi,order))

def peak(x):
    return np.max(np.abs(x))

def mono(x):
    return np.repeat(x[:,None],2,axis=1)

def mix(out,x,onset=0,vol=1,pan=0):
    start=ms(onset)
    y=x[:len(out)-start]
    if y.ndim==1:
        y=y[:,None]
    out[start:start+len(y)] += y * (vol*np.sqrt([1-pan,1+pan]))

def saturate(x, drive):
    xx=signal.resample_poly(x,2,1,axis=0)
    xx=np.tanh(xx*drive)
    return signal.resample_poly(xx,1,2,axis=0)

def modal(r,t,base,ratios,gains,taus,detune=.009,phase=.24,drop=.03):
    y=np.zeros_like(t)
    tension=t-drop*.012*np.expm1(-t/.012)
    for mult,amp,tau in zip(ratios,gains,taus):
        f=base*mult*r.uniform(1-detune,1+detune)
        angle=TAU*f*tension+r.normal(scale=phase)
        y+=amp*np.sin(angle)*np.exp(-1000*t/tau)
    return y

def room(r,x,size,level,air=1):
    # Early discrete bounces, followed by dense diffusion that darkens over time.
    if not level:
        return x
    n=len(x)
    t=time(size*1.6)
    center=r.normal(size=len(t))
    data=np.zeros_like(x)
    onset=min(17,3.8+size/43)
    for ch in range(2):
        ir=.57*center+.82*r.normal(size=len(t))
        ir=band(ir,260,9000*air)
        ir=ir*contour(t,8,size/7) + band(ir,310,2650)*contour(t,20,size/5)*.92
        ir/=np.linalg.norm(ir)
        for delay,vol in [(1,.42),(1.75,-.33),(2.19,.32),(3.66,-.19),(5.1,.18)]:
            ir[ms(delay*onset*r.uniform(.77,1.25))]+=vol
        src=.36*x[:,ch]+.64*x.mean(axis=1)
        src=band(src,240,9400*air)
        d=ms(onset)
        data[d:,ch]=signal.fftconvolve(src,ir)[:n-d]
    return x+level*data

def finalize(x,drive,lo,hi,trim=-68):
    x=saturate(x,drive)
    x=band(x,lo,hi)
    # Diminish side energy at the bottom of each drum, preserve the impact in mono.
    side=band((x[:,0]-x[:,1])*.5,290,19500,1)
    x=mono(x.mean(axis=1))+side[:,None]*[1,-1]
    start=max(0,np.argmax(np.max(np.abs(x),axis=1)>.008*peak(x))-3)
    x=x[start:]
    x=x[:np.flatnonzero(np.max(np.abs(x),axis=1)>peak(x)*10**(trim/20))[-1]+ms(5)]
    x[:5]*=np.linspace(0,1,5)[:,None]
    x[-ms(10):]*=np.linspace(1,0,ms(10))[:,None]
    return x/peak(x)

def stick(r,t,pitch=1):
    # Hard tip over wood. Short modal attack followed by a second, softer strike.
    tip=modal(r,t,pitch*780,[1,1.52,2.3,3.12,4.18,6.12],[.46,.6,.51,.34,.26,.13],
              [5.3,6.1,3.8,4.4,2.7,1.9],phase=.5,drop=.05)
    snap=noise(r,t,870,13600)*contour(t,.032,1.8)
    return .6*tip*contour(t,.048,18)+.51*snap

def palm(r,t,f,focus):
    # Individual hand. Resonances of cupped palms plus a broad slap and high finger noise.
    cup=noise(r,t,f*.68,f*1.29,2)
    slap=noise(r,t,f*1.08,min(13200,f*3.7),1)
    edge=noise(r,t,3000,13900)
    broad=.8*cup+focus*.65*slap+.39*focus*edge
    return broad

def cluster(r,kind,root=1100,gap=1.,ring=65,focus=1):
    x=np.zeros((ms(1600),2))
    t=time(180)
    # The last impact is the anchor in the looser designs.
    strokes={
        'machine':[(0,.82,3,.02),(9.65,.76,3.4,-.21),(19.39,.91,3.7,.17),(29.4,1,8,.02)],
        'bark':[(0,1,5,0),(1.8,.6,4,-.14),(9.8,.78,3.8,.22),(17.6,.81,6.4,0)],
        'crowd':[(0,.62,4.5,-.52),(4,.83,5,.2),(6.3,.58,6,.66),(13,1.12,7,-.09),
                 (16.2,.68,6,-.46),(19.9,.47,4,.72),(27.6,.74,6,.24),(34.6,.41,5,-.57),
                 (42.8,.31,6,.27)],
        'drag':[(0,.72,4.2,-.27),(7.5,.57,3.9,.27),(18.7,.73,3.3,-.44),
                (31.1,.79,5.1,.38),(36.5,1,8.2,-.02)],
        'solo':[(0,1,4.5,.01),(1.05,.57,3.55,-.1),(6.43,.28,4.1,.34)],
        'tight':[(0,1,3.9,0),(3.2,.84,3.1,-.15),(10.2,.7,5,.17)]
    }[kind]
    for pos,gain,length,pan in strokes:
        f=root*(1 if kind=='machine' else r.uniform(.77,1.31))
        taps=palm(r,t,f,focus)*contour(t,r.uniform(.037,.12),length)
        fleshy=modal(r,t,f*.53,[1,1.73,2.46],[.38,.31,.21],[10,7,5],
                    phase=.44,drop=.09)*contour(t,.10,12)
        mix(x,taps+fleshy,pos*gap,gain,pan)
    t=time(1200)
    end=strokes[-1][0]*gap
    tail=palm(r,t,root*.94,focus*.74)*contour(t,1.4,ring)
    mix(x,tail,end,.22)
    for pan in [-.92,.92]:
        mix(x,palm(r,t,root*r.uniform(.9,1.25),focus*.68)*contour(t,3.2,ring*.84),end+.5,.112,pan)
    return x

def snare(r,base,decay,wire,body,crack,color,wash,grit,hi,space,size,
          layer=None,ratio=1.62,grain=0,ring=.32,pan=.4,machine=False,wiretone=0,thwack=.13):
    t=time(1860)
    x=np.zeros((len(t),2))
    sp=base/225
    # Different tensions of the batter and resonant heads, shell overtones and rim.
    batter=modal(r,t,base,[1,ratio,2.14,2.32,2.63,2.91,3.39,4.1,5.23,7.17],
        [1,.53,.31,.21,.14,.16,.12,.093,.075,.044],
        np.array([1,.79,.6,.52,.71,.46,.39,.36,.32,.28])*decay,phase=.21,drop=.085)
    lower=modal(r,t,base*1.055,[1,ratio*1.023,2.18,2.77,3.45,5.02],
        [.17,.31,.18,.14,.12,.07],np.array([.83,1,.72,.58,.42,.27])*decay,
        phase=.91,drop=.025)
    if machine:
        batter=modal(r,t,base,[1,ratio],[1,.73],[decay,decay*.67],detune=.0015,phase=.02,drop=.017)
        lower*=.22
    mix(x,body*(batter*contour(t,.16,1300)+lower*contour(t,.84,840)))
    reson=modal(r,t,base,[2.79,4.17,5.44,6.75,7.21,8.96],[.47,.28,.26,.23,.19,.12],
               np.array([1.22,.88,.62,.44,.45,.36])*decay,phase=.8)
    mix(x,ring*reson*contour(t,.18,460),pan=pan*.09)
    mix(x,stick(r,t,sp**.5),0,crack)
    mix(x,stick(r,t,sp**.5*.79),r.uniform(1.3,3.2),crack*.22,pan)
    # Dense, irregular wire impacts, modulated by both heads.
    # High frequencies die early while the midband rattle continues.
    fuzz=(.66*noise(r,t,1550*color,7600*color)
        +.33*noise(r,t,740*color,2010*color)+.22*noise(r,t,3710*color,5300*color))
    windows=.87+.18*np.cos(TAU*base*t+.35)*np.exp(-1000*t/(decay*1.4))
    windows*=np.clip(1+noise(r,t,80,420)*.13,.5,1.5)
    spat=r.normal(size=len(t))*(r.random(len(t))<(.14*np.exp(-t/.09)+.055))
    chatter=unit(band(spat,900,6100))*.075
    z=fuzz*windows+chatter
    z*=contour(t,.73,wire)
    z+=.59*noise(r,t,5700,14500)*contour(t,.26,wire*.52)
    mix(x,wash*z,.34)
    for s in (-1,1):
        y=noise(r,t,1640,11400)*contour(t,2.2,wire*.88)
        mix(x,y,1.7+r.random(),wash*.233,s*pan)
    if wiretone:
        # Small groups of coupled wires ring and scatter after the strike.
        # Each resonant band gets its own time constant and texture.
        for c in (-1,1):
            cluster_tones=np.zeros_like(t)
            for hz,width,gain,length in [(763,140,.39,1.07),(2117,155,.27,.92),(3200,250,.25,.72),(5450,274,.22,.63)]:
                center=hz*r.uniform(.91,1.09)
                group=noise(r,t,center-width,center+width)
                cluster_tones+=group*gain*contour(t,2.7,wire*1.3*length)
            buzz=np.clip(.92+noise(r,t,180,435)*.18,.3,1.65)
            mix(x,buzz*cluster_tones,1.75+r.random(),wiretone*.82,.76*c)
    if layer:
        kind,f,gap,rel,top,delay,g=layer
        mix(x,cluster(r,kind,f,gap,rel,top),delay,g)
    if grain:
        # Parallel sample-and-hold grit, band limited on return.
        crushed=np.round(np.clip(x,-1,1)*48)/48
        lowfi=np.repeat(crushed[::3],3,axis=0)[:len(x)]
        x+=grain*band(lowfi,450,6500)
    # Parallel short transient branch keeps the front distinct from the sustained ring.
    direct=band(x,465,10100)*np.exp(-t[:,None]/.008)
    return finalize(room(r,x,size,space)+thwack*direct,grit,88,hi)

def clap(r,kind,f,gap,release,tone,drive,space,size,hi=14200):
    x=cluster(r,kind,f,gap,release,tone)
    if kind=='solo':
        t=time(115)
        mix(x,modal(r,t,460,[1,1.53,2.24],[.42,.35,.29],[13,6,8])*contour(t,.27,45))
    if kind=='bark':
        t=time(160)
        mix(x,modal(r,t,307,[1,2.07,3.2],[.67,.47,.15],[28,17,8])*contour(t,.2,220),.5,.73)
    if kind=='crowd':
        mix(x,cluster(r,'solo',740,1.1,release*.7,.54),8.7,.51)
    direct=band(x,620,10900)
    lift=np.exp(-np.arange(len(x))[:,None]/ms(9.6))
    return finalize(room(r,x,size,space)+(.33 if kind=='drag' else .15)*direct*lift,drive,235,hi)

def rim(r,pitch,ratios,decay,crack,tone,space,size,width,hi,drive,wood=False):
    t=time(1200)
    w=modal(r,t,pitch,ratios,[.76,.51,.44,.36,.29,.18,.11],np.array([1,.87,.94,.88,.72,.54,.43])*decay,phase=.42)
    if wood:
        # Electronics-inspired resonant pair, rounded by a saturated envelope stage.
        dual=modal(r,t,455,[1,1667/455],[1,.71],[14.8,8.6],detune=.0012,phase=.09,drop=.006)
        w=.23*w+.43*dual
    else:
        # Stick tip and hoop contact with a quieter shell under the metal.
        shell=modal(r,t,281,[1,1.42,2.1],[.74,.32,.28],[16,13,11],phase=.41)
        w=.68*w+shell
    x=mono(w*contour(t,.081,480))
    mix(x,stick(r,t,tone),vol=crack)
    mix(x,noise(r,t,1400,10100)*contour(t,.06,8),.63,.37 if wood else .58)
    for d,pan in [(5.1,-width),(8.6,width)]:
        mix(x,stick(r,t,tone*.9),d,.128,pan)
    return finalize(room(r,x,size,space),drive,134,hi)

def snap(r):
    x=np.zeros((ms(860),2))
    t=time(290)
    for delay,level,f,pan in [(0,1,1020,-.05),(1.1,.48,930,.16),(9.4,.27,970,.71),(16.2,.16,1150,-.61)]:
        hit=modal(r,t,f,[.58,1,1.56,1.93,2.49,3.46],[.44,.79,.63,.25,.46,.31],
                  [6.3,7.8,6.4,5.4,6.8,3.9],phase=.3,drop=.15)
        touch=noise(r,t,1450,12400)*contour(t,.12,3.8)
        y=hit*contour(t,.095,50)+.63*touch
        mix(x,y,delay,level,pan)
    mix(x,palm(r,t,1760,.77)*contour(t,.09,16),1.8,.123)
    mix(x,noise(r,t,2300,10400)*contour(t,.11,7.3),.62,.26)
    return finalize(room(r,x,220,.15),1.11,320,12200)

def kit():
    # Parameters: body Hz, head and wire time constants in ms, then impact balance and room.
    specs=[
    ('Switchblade','Fast high crack and a pinched wire tail. Fits stacked hat rolls.',
        [234,28,17,.72,.86,1.22,.61,.98,15400,.065,107],dict(ratio=1.78,ring=.29,wiretone=.28)),
    ('Hard Knock','Low chest hit with a sharp rim and staggered clap.',
        [178,40,33,.86,.91,.92,.63,1.25,12600,.138,189],dict(layer=('tight',1060,.85,37,1.23,3.8,.53),ratio=1.52,ring=.17,thwack=.38)),
    ('Bent Brass','Loose brass ring and bright wires in a wide room.',
        [212,67,57,.83,.66,1.11,.69,.9,13500,.23,438],dict(ratio=1.83,ring=.85,pan=.8,wiretone=.44)),
    ('Paper Money','Short bright snap over a tightly doubled clap.',
        [285,26,24,.54,.7,1.24,.61,1.31,16100,.114,145],dict(layer=('tight',1390,.94,28,1.3,1.82,.74),ratio=1.72,ring=.46)),
    ('Furnace','Dirty midrange and a dark crunchy shell with a low thud.',
        [156,43,51,.91,.86,.73,.65,1.26,7330,.15,265],dict(ratio=1.6,grain=.47,ring=.24,wiretone=.22,thwack=.37)),
    ('Floodlights','Big crash of wires, claps and room. Best with space after the hit.',
        [196,55,72,.88,1.07,1,.72,1.04,13900,.29,748],dict(layer=('crowd',1120,.69,57,.98,2.3,.43),ring=.44,pan=.89,wiretone=.46,thwack=.33)),
    ('Night Bus','Compact machine body with a dry clipped edge.',
        [185,41,38,.88,.31,.98,.63,.925,13000,.029,116],dict(ratio=1.784,ring=.06,machine=True)),
    ('Bleachers','High pitched rim crack with a drag into a loose group clap.',
        [261,36,34,.74,.77,.98,.47,1.14,11900,.194,345],dict(layer=('drag',920,.79,51,.81,1.1,.52),ratio=1.93,ring=.47,thwack=.33))
    ]
    for i,(name,desc,args,kwargs) in enumerate(specs):
        yield name,desc,'Snares','snare',snare(np.random.default_rng(102+i),*args,**kwargs)
    claps=[
    ('Coin Slot','Four short machine claps with a soft electronic tail.',
        ['machine',1005,1,36,.61,1.14,.086,147,11100]),
    ('Turnstile','Bright staggered slap backed by a woody low pop.',
        ['bark',1290,.82,33,1.22,1.175,.124,186]),
    ('Balcony','Loose crowd of hands in a reflective live room.',
        ['crowd',923,.93,69,.88,1.06,.25,470]),
    ('Late Fee','Wide clap that pulls back on the beat. Start slightly early.',
        ['drag',910,.95,51,1.03,1.26,.22,344,9800]),
    ('Bare Palm','A close pair of cupped hands with a fast natural decay.',
        ['solo',990,.91,17,1.06,1.05,.117,123])]
    for i,(name,desc,args) in enumerate(claps):
        yield name,desc,'Claps','clap',clap(np.random.default_rng(521+i),*args)
    yield ('Walnut','Dry woody cross stick. Play against a loose clap.','Rims','rim',
           rim(np.random.default_rng(719),465,[1,1.68,2.1,2.71,3.54,4.17,5.61],14,.73,.85,.081,136,.37,11200,1.36,wood=True))
    yield ('Toll Gate','Thin metal rimshot ringing into two faint wall reflections.','Rims','rim',
           rim(np.random.default_rng(902),855,[1,1.4,2.14,2.72,3.91,4.44,5.49],21,.92,1.26,.175,267,.73,13000,1.14))
    yield 'Half Step','Dry finger snap with a pair of quiet off-centre doubles.','Rims','snap',snap(np.random.default_rng(1339))

def main():
    meta=[]
    preview=[]
    for i,(name,desc,cat,usage,x) in enumerate(kit(),1):
        where=OUT/f'{i:02d} {name}.npy'
        np.save(where,x)
        meta.append(dict(file=where.name,category=cat,name=name,description=desc,use=usage))
        length=len(x)/SR
        a=x[:ms(90)]
        rms=20*np.log10(np.mean(a*a)**.5)
        corr=np.corrcoef(x.T)[0,1]
        freq,power=signal.welch(x.mean(axis=1),SR,nperseg=4096)
        bands=np.array([10*np.log10(power[(freq>=l)&(freq<h)].sum()/power.sum()) for l,h in [(0,120),(120,440),(440,1700),(1700,5200),(5200,13000),(13000,21000)]])
        print(f'{name:14} {length:.2f}s {rms:4.1f}  {corr:.2f}',np.rint(bands).astype(int))
        clip=np.zeros((ms(810),2))
        n=min(len(x),len(clip))
        clip[:n]=x[:n]
        clip[-ms(30):]*=np.linspace(1,0,ms(30))[:,None]
        preview.append(clip)
    (OUT/'index.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    wavfile.write(OUT/'audition.wav',SR,(np.vstack(preview)*1.58e9).astype(np.int32))
if __name__=='__main__':
    main()
