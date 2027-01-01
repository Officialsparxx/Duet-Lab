"""Single-key sound design for transitions and atmospheric accents.
The inputs are real Duet notes. They are not song or stem samples.
"""
from recycle import *
from render import standard
from ateliers import octave
from trial import stats,tests
from listen import analyze_set
from motion import measure

class Flare:
    def __init__(self,n,a,b,phrase,color,group='Transitions'):
        self.title=n;self.main=a;self.ghost=b;self.note=phrase;self.color=color;self.family=group

FX=[
 Flare('Undertow','y00005','x00017','At MIDI 60 the backwards bell crests in about 1.67 seconds. Play lower to stretch the rise.',1),
 Flare('Arc Weld','y00011','x00005','A short metal sweep bends upward and breaks into filings. Use high keys for smaller sparks.',3),
 Flare('Slack Line','y00020','x00014','A ricochet that slows down and bends away. Release early for the first few contacts.',2,'Accents'),
 Flare('Drop Out','x00012','y00039','A tape head runs down over a low impact. Try it on the last hit of a section.',0),
 Flare('White Wall','x00008','x00020','A tight stop at the crest. At MIDI 60 the swell cuts out just before 1.67 seconds.',1),
 Flare('Flash Powder','y00026','x00002','A splash of high fragments with no low thud. Play softly behind an existing crash.',3,'Accents'),
 Flare('Empty Hall','y00006','x00015','A single hard contact followed by a series of broadening reflections.',2,'Accents'),
 Flare('Storm Door','y00034','x00009','A hollow metallic slam over a short centered bass hit. Try a low key for more body.',0,'Accents'),
 Flare('Halation','y00004','y00023','A breath that turns to a cloud of bright overtones above a stable pitch. Let the key hover.',1,'Pads'),
 Flare('Bell Smoke','y00017','y00000','Glass above a distant hammer. Hold to let the attack dissolve into a soft reversed room.',2,'Bells'),
 Flare('Afterimage','y00015','x00016','A blurred foreground drifts over an almost still low center. Hold for the upper grain to travel.',3,'Dark beds'),
 Flare('No Vacancy','y00001','y00003','A slowed room that sinks into the low octave. Leave a gap after each chord.',0,'Textures')]
BUS={
 'NegativeSpace':([0,4,8,10],[
    fx('Doubler2',Voice1_Gain=.86,Voice2_Gain=.828,Voice1_Detune=.435,Voice2_Detune=.59,Voice1_Delay=.179,Voice2_Delay=.293),
    slot('H-Reverb',{'ReverbTime':.621,'Dry/Wet':.645,'Buildup Time':.34,'Reverb Size':.887}),
    fx('J37',Speed=0,Formula=1.,Bias=.5,Saturation=.477,WOW_Depth=.693,Flutter_Depth=.571,Input_Level=.451,Level_Link=0,Output_Level=.511,Noise_Level=0)]),
 'Fireworks':([1,2,5,6],[
    fx('Saphira',Edge_Send=.671,Edge_Return=.641,Warmth_Send=.529,Warmth_Return=.595,Harmonics_Modes=.638),
    fx('MetaFlanger',Delay=.19,Depth=.673,Rate=.572,Mix=.376,FeedBack=.673,Stereo=.797),
    slot('Abbey Road Plates',{'Plate Selector':.667,'Dry/Wet':.492,'BassCut':1.,'Damper':.347,'Treble':.652,'Analog':0})]),
 'TrapDoor':([3,7,9,11],[
    fx('Kramer Tape',Speed=0,Record_Level=.631,Flux=.677,Wow_and_Flutter=.626,Delay_Level=0,Noise=0),
    fx('Enigma',Rate=.46,Depth=.274,Notches=.419,FB_Delay=.649,FB_Decay_Time=.47,Stereo=1.,Mix=.397),
    fx('H-Delay',Analog=0,Sync=0,Delay_Sec=.139,PingPong=1,HiPass=.437,LoPass=.684,LoFi=1,Mix=.244,Feedback=.433)])
}
BUSKEY={i:name for name,(ids,chain)in BUS.items()for i in ids}
CAPTURE=TEMP/'VST-fronts'
def feeder():
    bank={**read(QA/'deck.json'),**read(QA/'contrast.json')}
    runs=[]
    for k in sorted({k for f in FX for k in [f.main,f.ghost]}):
        runs.append((k,local(bank[k]['patch'],MASTERS),note(60,111,3.51,.934,61)))
    run(runs,CAPTURE,'flare-in',threads=2,chunk=7)

def blow(x,t,r):
    n=x.shape[1]
    z=np.zeros_like(x)
    for j in range(123):
        size=r.uniform(.074,.427); length=sec(size)
        i=r.integers(0,n-length)
        position=r.uniform(.0,.77)*n
        stretch=r.choice([.5,1.,1.,2.,4.])*(1+.0072*r.normal())
        if j%4==0:stretch*=-1
        y=read_at(x,position+stretch*np.arange(length))
        z[:,i:i+length]+=pansig(y.mean(0)*np.hanning(length),r.uniform(-.973,.973))
    return norm(z)
def trans(i):
    d=FX[i]
    a=norm(audio(CAPTURE/d.main).astype('d'))
    b=norm(audio(CAPTURE/d.ghost).astype('d'))
    t=np.arange(a.shape[1])/RATE;r=rng('outtakes',i)
    fall=lambda dur:np.exp(-t/dur)
    n=r.normal(size=len(t))
    f=hz(60);pitch=lambda freq:np.sin(np.cumsum(freq)*(TAU/RATE))
    if i==0:
        rev=read_at(a,(1.68-t)*RATE)*ramp(t/1.311)
        air=wah(n,480+3511*ramp(t/1.67),3.56)*sigmoid(t,1.48,.247)
        sub=pitch(f*.25+41*fall(.053))*fall(.331)*ramp(t/.008)
        return rev+.19*stereo(norm(air))+shift(.62*stereo(sub)+.251*b*fall(.47),1.66)
    if i==1:
        thread=read_at(a,np.cumsum(.81+1.64*ramp(t/.314)))
        particles=blow(a,t,r)
        z=iron(thread+.473*particles*fall(.847),3.41,.22,.2)
        return z*fall(.4)+.24*high(particles,1614)*sigmoid(t,.529,.276)
    if i==2:
        z=0.
        for j,dt in enumerate([0.,.048,.116,.21,.336,.502,.741,1.087,1.587]):
            bend=2**(.25-.058*j)
            q=read_at(a if j%2==0 else b,(t-dt)*bend*RATE)
            q*=ramp((t-dt)/.002)*np.exp(-np.maximum(0,t-dt)/(.041+j*.0057))
            z+=pansig(q.mean(0)*.812**j,(-1)**j*.711)
        return z
    if i==3:
        head=np.maximum(.007,1.-ramp((t-.068)/.81))
        stop=read_at(a,np.cumsum(head))*fall(.813)
        hit=read_at(b,np.arange(len(t))*.25)*fall(.417)
        return high(stop,46)+.47*hit
    if i==4:
        z=blow(b,t,r)*.29+read_at(a,np.cumsum(.5+ramp(t/1.71)))
        wind=wah(n,238+5666*ramp(t/1.682),2.415)
        return (z+.3*stereo(norm(wind)))*ramp(t/1.644)
    if i==5:
        sig=norm(band(n,2414,9906))
        ix=1.+.536*np.sin(88*t)*fall(.314)
        ticks=octave(blow(a,t,r))*fall(.391)
        return .43*stereo(sig*fall(.371)*ix)+.274*high(ticks,969)+.468*high(b,1692)*fall(.149)
    if i==6:
        unit=a*fall(.173)
        taps=0.
        for j,(dt,p) in enumerate([(.037,-.72),(.092,.82),(.16,-.68),(.274,.61),(.451,-.87),(.682,.67)]):
            taps+=pansig(shift(unit.mean(0),dt)*(.86**j),p)
        atmosphere=sg.oaconvolve(unit,b,axes=-1)[:,:len(t)]
        return unit+.519*taps+.317*norm(atmosphere)*fall(.697)
    if i==7:
        slam=pitch(f*.25+149*fall(.026))*fall(.481)*ramp(t/.0019)
        top=norm(excite(n*fall(.04),[(283,1,.217),(583,.817,.186),(915,.441,.428),(3135,.23,.31)]))
        return .647*stereo(slam)+.373*stereo(top)+.31*read_at(b,np.arange(len(t))*.5)*fall(.179)
    if i==8:
        halo=blow(a,t,r)
        sky=high(space(octave(b),2.744,1.31,24,lowcut=316),623)
        return mist_voice(halo,b,t)*.56+norm(sky)*ramp(t/.419)+.32*a
    if i==9:
        rev=read_at(b,(.71-t)*RATE)*sigmoid(t,.41,.159)
        wash=blow(a,t,r)*.18
        return a*fall(.567)+.374*rev+wash+.23*space(a,.971,1.33)
    if i==10:
        slow=spectral(b,t,len(t),f,0,r)
        backward=blow(a[:,::-1],t,r)
        return low(mist_voice(backward,slow,t)+.137*backward,4714)*ramp(t/.29)
    if i==11:
        mid=read_at(a,np.arange(len(t))*.5)
        trunk=space(read_at(b,np.arange(len(t))*.5),1.67,1.213,64)
        return wow(mid+.54*trunk*ramp(t/.519),.622,1.612,42)
    raise ValueError(i)
def mist_voice(x,y,t):
    return low(.427*space(x,1.472,1.213,34)+.216*space(y,1.73,1.194,67)+.36*y,6925)
def baked():
    feeder()
    for name,(ids,chain) in BUS.items():
        dry=[]
        for i in ids:
            z=norm(fades(band(trans(i),32,12147),.0008,.241),-9.)
            dry.append(z)
            raw=RAW/FX[i].title/'060-0.npy'; raw.parent.mkdir(exist_ok=True,parents=True)
            np.save(raw,z.astype('f'))
        pre=.314
        padded=[np.pad(x,((0,0),(sec(pre),sec(.389))))for x in dry]
        out,stats_=render_rack(name,chain,padded)
        readings=[]
        for i,a,y in zip(ids,dry,out):
            y=y[:,sec(pre):]
            rel=rms(y[:,:a.shape[1]]-a)/rms(a)
            assert .0009<rel<18 and .0001<peak(y)<8 and np.isfinite(y).all()
            readings.append(rel)
            file=PROCESSED/name/FX[i].title/'060-0.npy'
            file.parent.mkdir(exist_ok=True,parents=True)
            np.save(file,y.astype('f'))
            length=[3.47,2.431,3.16,2.246,1.671,2.38,3.388,2.974,4.633,3.641,4.628,4.319][i]
            a=np.pad(a,((0,0),(0,y.shape[-1]-a.shape[-1])))
            ratio=[.431,.47,.38,.37,.522,.451,.619,.295,.649,.421,.572,.42][i]
            mix=a*(1-ratio)+ratio*y*rms(a)/rms(y)
            if i in (0,3,7):mix+=low(a,115)*.326
            z=keep_center(mix,1.14,163)[:,:sec(length)]
            mid,edge=ms(z)
            edge*=min(1.,.697*rms(mid)/max(1.e-9,rms(edge)))
            z=np.array([mid+edge,mid-edge])
            z*=np.array([1/max(rms(side),1.e-9) for side in z])[:,None]
            z=keep_center(z,1.,186)
            z=norm(fades(z,.0006,.037 if i==4 else .193),-1.216)
            write(MASTERS/('Wildcards/Light/'+FX[i].title+'.wav'),z)
        save(QA/'rack'/name/'print.json',dict(takes=len(ids),deltaMedian=float(np.median(readings)),latency=stats_['latency']))
        print('printed',name,len(ids),flush=True)

def instrument(i):
    d=FX[i]
    from patch import blank,amp,filt,grain,mod,env,halo,op,table,partials,Candidate
    def fxdrive(a):
        mod(a,'Wheel','Cutoff',-.342)
        mod(a,'Velocity','Cutoff',.141)
    a=grain(blank(),d.title,.944,0,0,87,.31,.051,.73,1.7,0,60)
    a.update(edge=.562,depth=.633)
    fxdrive(a)
    amp(a,1,3881,.983,121 if i<8 else 1422)
    filt(a,9911 if i<8 else 5369,.084)
    b=blank(edge=.593,depth=.613)
    gain=.311
    if d.color==0:
        table(b,'C','Pure',.71,0,-24)
        table(b,'D','Hollow',.116,.273,-12,3.3)
        mod(b,'Wheel','D position',.34)
        mod(b,'Wheel','C level',.21)
        amp(b,1,1023,.064,378)
        filt(b,627,.167,.953,79)
        if i==11:amp(b,171,1743,.213,953)
        label='Deep return'
    elif d.color==1:
        partials(b,[.871,.326,.159,.26,.0,.24,.051,.081,.034,.069],.49,.627,.037,0,3.417,-.27)
        mod(b,'Pressure','Add tilt',.341)
        mod(b,'Wheel','Add level',.266)
        amp(b,1291 if i!=8 else 527,821,.056,237)
        filt(b,1569,.222,1.67,452,1364)
        if i==8:amp(b,371,1844,.562,2642)
        if i in (0,4):gain=.163
        if i==4:gain=.055
        label='Bloom'
    elif d.color==2:
        op(b,1,1,.67,(2,842,.24,514),2,.244,0)
        op(b,2,3.49,0.,(1,146,.018,79))
        mod(b,'Wheel','FM index',.27)
        mod(b,'Velocity','Pitch',.23,env(2,69,0,32))
        amp(b,2,431,.019,221)
        filt(b,2271,.161,1.73,142)
        if i==9:amp(b,2,2161,.064,968)
        label='Wound coil'
    elif d.color==3:
        grain(b,'Chalkdust' if i!=10 else 'Umbra',.641,3,.19,107,.354,.281,.78,7,12 if i!=10 else -12)
        mod(b,'Wheel','Grain start',.37)
        mod(b,'Pressure','Grain level',.27)
        amp(b,18,731,0,329)
        filt(b,1861,.212,.563,237,2,kind=2)
        if i==10:
            table(b,'C','Felt',.263,.261,-12,1.82,1,4.72)
            amp(b,171,1361,.742,1747)
            filt(b,1412,.194,1.33,1962,732)
        label='Shards'
    if i==4:b.update(sustain=0,decay=189,attack=374,release=33)
    if i>=8:halo(a,.117,.611,25,.083,4,.234,.113,.132)
    mod(b,'Wheel','Amplitude',.45)
    tags=('rack','resampled',d.family.lower(),BUSKEY[i])
    desc=d.note+' Wheel darkens the print and brings up the second layer.'
    return Candidate(d.title,d.family,desc,a,b,label,gain,1.,tags,'Flares',60,
                     dict(a=d.title,b=label,print=BUSKEY[i],inputs=[d.main,d.ghost]))
def register():
    data={f'e{i:05d}':instrument(i).record() for i in range(len(FX))}
    save(QA/'flares.json',data)
    tests('flares',data,2)
    stats('flares',data,2)
    run([(k,local(c['patch'],MASTERS),standard())for k,c in data.items()],TEMP/'flares','flares',threads=2,chunk=6)
    analyze_set(TEMP/'flares',list(data),'flares',workers=2)
    measure('flares')
if __name__=='__main__':
    if 'print' in sys.argv:baked()
    register()
