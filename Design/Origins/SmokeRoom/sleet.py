"""Pitched percussion as particles, resonating metal and a separate granular circuit."""
from models import *
from voices import cloud
from tripwire import prototype
from wiretap import stringtake
def raindrops(key=60,kind=0,dur=5.12):
    # Start with a dense physical spray of individually excited, partly damped modes.
    # Exciters have random timing. These are raw materials for Duet's grain heads.
    f=hz(key)
    r=rng('shatter',kind)
    t=taxis(dur)
    x=np.zeros((2,len(t)))
    m=np.zeros_like(x)
    for j in range(360):
        a,d=r.random(),r.random()
        start=r.integers(0,len(t)-100)
        p=(2*start/len(t)-1)
        harmonic=r.choice([1,1,2,2,3,4,4,5,6,8,8,9,10,12,16,20])
        fo=harmonic*f
        if fo>12100:continue
        f1=fo*2**(r.normal(0,1)*(11 if harmonic<10 else 26)/1200.)
        t60=.08+.95*d**2
        u=t[:min(len(t)-start,sec(t60))]
        mod=2*np.pi*u*f1
        z=np.sin(mod+r.uniform(0,6.2)+.026*np.sin(mod*.93))
        z+=np.sin(2.008*mod+1)*.28+np.sin(3.003*mod+4)*.126
        z*=np.exp(-6.907*u/t60)*ramp(u/(.00027+.017*r.random()))
        z*=r.uniform(.42,.97)*np.clip(2./harmonic,.15,1.)**.72
        portion=pansig(z,r.uniform(-1,1))
        x[:,start:start+len(u)]+=portion
        # Random, bright, very short microimpulses.
        v=r.standard_normal(len(u))
        spark=v*np.exp(-u/.00124)*ramp(u/.00029)
        m[:,start:start+len(u)]+=pansig(spark,r.uniform(-1,1))*d
    s=eq(eq(high(x,510),1222,-2.9),4130,3.1)
    y=level(s,-16)+level(band(m,840,14200),-30,-8)
    grit=level(iron(y,5.,.15,.16),-12.4,-1.33)
    shards=grit+.23*space(grit,.53,1.2,837,lowcut=680,hi=8200)
    return level(fades(shards,.038,.031),-13.3,-1)
def chordless(k,kind=0):
    t=taxis(4.34)
    r=rng('sparks',k,kind)
    x=0.
    for j,p in enumerate([0.,-.89,.81,-.59,.58]):
        cents=noise(r,t,2.14)*2.4+[-1.,7.4,-9.3,11.5,-13.8][j]
        z=TAU*np.cumsum(hz(k)*np.exp2(cents/1200.))/RATE+r.uniform(0,TAU)
        h=noise(r,t,1.2)*.32
        if kind==0:
            w=2.2*np.sin(.992*z+h)+.54*np.sin(3*z+.09)
            sig=(np.sin(z+.217*np.sin(z*2+w))+.317*np.sin(z*4+w)+.31*np.sin(z*2+.6*w))
            sig*=.86+.091*noise(r,t,5)
        elif kind==1:
            w=1.27*np.sin(2.01*z+h)*(.58+.13*noise(r,t,3))
            sig=np.sin(z+.73*np.sin(2*z+w))+.116*np.sin(5*z+w)+.21*np.sin(2*z+.7*w)
            sig+=.46*np.sin(.5*z+np.sin(z*.5)*.866)
        elif kind==2:
            w=np.sin(2*z+.29*np.cos(4*z))*(.3+.29*noise(r,t,.8))
            sig=.76*np.sin(z+.193*np.cos(3*z+w))+.589*np.cos(2.001*z+w)+.36*np.sin(3.994*z+1+w)
            sig+=.259*np.sin(8*z+.75*np.sin(.5*z+w))
        x=x+pansig(sig,p)*(.57 if j else 1.)
    s=level(x,-14,-1)
    lead=iron(grit(s,1810,1.21),[4.9,6.2,2.73][kind],.159,.078)
    gram=level(lead,-14)
    carrier=wah(gram,1774+1590*np.sin(TAU*t*.87+.31),3.3)
    carrier=iron(carrier,7.3,.206,.239)
    s=gram+.417*level(carrier,-14)
    haze=cloud(s,191,.5 if kind==1 else 1,.091)
    h=cloud(s,153,2,.073)
    y=s*.76+.55*haze+.18*high(h,1290)
    y=wow(y,.821,.67,738)
    return fades(level(keep_center(y,1.3,196),-13,-.81),.005,.104)
def bedg(k):
    r=rng(k,73)
    x=stringtake(k,.89,0,1)
    y=stringtake(k,1.,1,1)
    x=np.stack([x,y])
    # Diffuse the short impulse with a reversed, time-varying spectrum.
    t=taxis(4.34)
    f,u,s=sg.stft(x,RATE,nperseg=4096,noverlap=3840)
    surf=gaussian_filter1d(abs(s),8,axis=-1)
    y=[]
    for j in range(2):
        tm=t[::256]
        pos=curve(tm,(0,.021),(.18,.06),(.87,.308),(1.42,.043),(1.97,.86),(2.9,.143),(3.78,.063),(4.34,.23))
        reshaped=np.take(surf[j],np.rint(pos/(u[1]-u[0])).astype(int),axis=-1)
        reshaped/=1.e-8+np.sqrt(np.sum(reshaped**2,axis=0))
        ph=r.random(reshaped.shape)*TAU
        v=sg.istft(reshaped*np.exp(1j*ph),RATE,nperseg=4096,noverlap=3840)[1]
        y.append(np.pad(v,(0,max(0,len(t)-len(v))))[:len(t)])
    z=eq(np.stack(y),851,-2.3,.91)
    z=level(z,-14)
    out=iron(z,4.73,.21,.273)
    return fades(level(keep_center(atmo(out,.241,1.42),.93,380),-13.5,-1.1),.01,.06)
def sources():
    d=P/'test/sleet'
    d.mkdir(exist_ok=True,parents=True)
    paths=[d/n for n in ['sparks.wav','spray.wav','silt.wav','oxide.wav','smear.wav']]
    if not all(p.exists() for p in paths):
        for file,y in zip(paths,[raindrops(),chordless(60,0),chordless(60,1),chordless(60,2),bedg(60)]):write(file,y)
    return paths
def variant(i,fileA,fileB):
    a=values(role=0,phase=2,attack=6,decay=862,sustain=.75,release=417,cutoff=931,filter=0,res=.147,
       edge=.708,depth=.5,motion=.437,mxWave=5,mxRate=1.641,mxFade=56,lfoRate=.31,sync='1 bar',
       envA=3,envD=356,envS=.069,envR=526,envAmt=.884,dualA=.911,dualB=.859,output=4.8,
       chorus=.082,chorusRate=.42,chorusDepth=.437,delay=.128,delayTime=2,feedback=.251,echoTone=2340,
       reverb=.259,size=.67,damp=.483,preDelay=31,
       grClip=8,grLevel=.888,grRoot=60,grMode=4,grSize=86,grStart=.428,grScan=.371,grSpray=.197,grDrift=6.4,grSpread=.446,
       op1Wave=0,op1Ratio=1.,op1Level=.163,op1Source=2,op1Index=.136,op1Decay=636,op1Sustain=.57,op1Release=477,
       op2Ratio=2.,op2Fine=-4.,op2Source=3,op2Index=.317,op2Decay=317,op2Sustain=.48,
       op3Ratio=5.,op3Fine=2.,op3Decay=372,op3Sustain=.314)
    rhythm(a,[100,74,90,66],division='1/8',depth=.94,smooth=15,gate=51)
    route(a,'Rhythm','Cutoff',.241)
    route(a,'Rhythm','FM index',.13)
    route(a,'LFO 2','Grain start',.24)
    route(a,'Wheel','FM index',.096)
    route(a,'Wheel','Cutoff',.29)
    route(a,'Wheel','FM 1 level',-.087)
    route(a,'Key','Cutoff',.23)
    route(a,'Velocity','Amplitude',.218,2,1,190,0,86,2.44)
    b=values(phase=1,attack=3,decay=1147,sustain=.843,release=367,filter=0,cutoff=2910,envAmt=.65,
       envA=72,envD=501,envS=.12,envR=462,res=.153,mxWave=5,mxRate=1.16,lfoShape=0,sync='1 bar',
       edge=.743,depth=.57,motion=.47,
       grClip=8,grLevel=.586,grRoot=60,grMode=3,grSize=74,grStart=.46,grScan=.57,grSpray=.381,grDrift=15.3,grSpread=.857,
       wtCLevel=.054,wtCWave='Felt',wtCPos=.16,wtCTune=12,wtCStack=2,wtCDetune=11.,wtCPan=.147,wtCSpread=.88)
    rhythm(b,[0,91,0,63,0,86,0,71],division='1/16',depth=.94,smooth=14,gate=52)
    route(b,'Rhythm','Cutoff',.229)
    route(b,'LFO 1','Pan',.35)
    route(b,'LFO 2','C position',.419)
    route(b,'Rhythm','Grain start',.206)
    route(b,'Wheel','Grain level',.31)
    route(b,'Wheel','Amplitude',.52)
    route(b,'Pressure','Cutoff',.196)
    route(b,'Key','Cutoff',.219)
    if i==1:
        a.update(grSize=119,grStart=.194,grScan=.146,grMode=3,op1Level=.147,cutoff=792,envAmt=1.68,
                 envD=362,mx1amt=.296,edge=.773,mx2amt=.077,filter=1,delay=.156,output=4.)
        b.update(grSize=27,grScan=.91,grStart=.227,grLevel=.46,cutoff=2450,edge=.712,wtCLevel=.038)
    if i==2:
        a.update(grSize=166,grStart=.192,grScan=.233,grMode=4,op1Level=.115,cutoff=1219,envAmt=.71,
                 envD=562,mx1amt=.251,edge=.669,mx2amt=.071,filter=0,delay=.158,reverb=.346,release=671)
        b.update(grSize=116,grScan=.31,grStart=.662,grLevel=.657,cutoff=3760,edge=.627,wtCLevel=.039,release=742)
        rhythm(a,[100,79,86,68],division='1/8',depth=.88,smooth=34,gate=65)
        rhythm(b,[6,85,2,69],division='1/16',depth=.92,smooth=31,gate=67)
    if i==3:
        a.update(op1Level=.14,grStart=.18,grSize=68,grScan=.54,envAmt=1.,filter=1,res=.42,attack=4,
            edge=.768,mx1amt=.403,cutoff=876,release=286,delay=.091,reverb=.181)
        b.update(grStart=.74,grSpray=.47,grLevel=.719,grSize=97,grMode=4,wtCLevel=.061,cutoff=1950,
                 grTune=12,mx2amt=.297)
        rhythm(a,[100,78,86,70],division='1/8',depth=.92,gate=42,smooth=17)
        rhythm(b,[0,91,0,67,0,81,0,56],division='1/16',depth=.92,gate=63,smooth=16)
    return patch('Underpass',a,b,'Sparks','Held-key pulse. Wheel brightens the edges. Hold for two clocks exchanging textures. No sequenced pitches. Shape pulse lengths in Rhythm.',grains=[fileA,fileB])
def trials():
    lst=sources()
    pairings=[(4,0),(2,0),(3,0),(1,4)]
    jobs={}
    for i,(a,b) in enumerate(pairings):
        p=variant(i,lst[a],lst[b])
        save(DESIGN/f'sleet{i}.json',p)
        for k in [48,60]:
            jobs[f'v{k}.{i}']=(p,schedule(hold=3.36,tail=1.06,pitch=k,velocity=102,wheel=[(1.74+.018*j,2*j)for j in range(61)]))
    y=host(jobs,'sleet')
    for k in [48,60]:
        comparison('sleet'+str(k),{a:v for a,v in y.items() if a.startswith(f'v{k}')})
if __name__=='__main__':trials()