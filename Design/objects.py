"""Bank of playable attacks. All oscillation and excitation is made from zero.
Each maker receives one pitched note. There is no sequenced MIDI or sampled music.
"""
from models import *
from dataclasses import dataclass

def tidy(x,limit,lowcut=62,highcut=12300):
    y=band(stereo(x),lowcut,highcut)
    y=keep_center(y,min(1,.65*max(1e-8,rms(y.mean(0)))/max(1e-8,rms(ms(y)[1]))),207)
    y=fades(y,.00042,min(limit*.14,.13))
    a=rms(y[0]); b=rms(y[1])
    return norm(y*(np.sqrt(a*b)/np.maximum([a,b],1e-12))[:,None]**.67,-5)
def sigmoid(t,center,spread):return np.exp(-.5*((t-center)/spread)**2)
def fall(t,d):return np.exp(-t/max(.00001,d))
def deltafreq(f):return np.cumsum(f)/RATE*TAU
def normalize(x):return norm(x,-.2)
def modulate(x,*waves):
    t=np.arange(x.shape[-1])/RATE
    s=sum(amp_*np.sin(TAU*freq*t+phase)for amp_,freq,phase in waves)
    return read_at(x,np.arange(t.size)+(s-s[0])*RATE*.001)
def reflections(x,room=0):
    """Individual small stereo rooms. No dry duplication on the reflection taps."""
    y=stereo(x)
    a=[[(.0045,.092,-.91),(.0072,.077,.68),(.0134,-.058,.32),(.0227,.061,-.64)],
       [(.012,.113,.49),(.0217,.091,-.76),(.0313,-.073,-.93),(.045,.052,.91),(.072,.069,.54)],
       [(.00073,.091,.73),(.00102,-.053,-.81),(.0089,.061,.26),(.0098,.047,-.56)]][room]
    z=band(y.mean(0),286,6340)
    return y+sum(pansig(shift(z,dt)*v,p)for dt,v,p in a)
def harmonics(phi,t,partials,decay,stiff=0,tilt=.05,noisephase=0):
    out=np.zeros_like(phi)
    for i,v in enumerate(partials,1):
        if v==0:continue
        out+=v*np.sin(phi*i*np.sqrt(1+stiff*(i*i-1))+noisephase*i**2.15)*fall(t,decay/(1+tilt*(i-1)))
    return out
def body(x,props,amount=.15):
    y=excite(x,props,time=.17)
    return (1-amount)*x+amount*y*rms(x)/max(1.e-10,rms(y))
@dataclass
class Maker:
    name:str
    family:str
    label:str
    seconds:float
    method:object
    nvel:int=2
    roots:tuple=tuple(range(36,85,4))
    params:tuple=()
    loop:tuple=()
    def key(self,m,touch):
        s=Note(m,touch,self.name,self.seconds)
        return tidy(self.method(s,*self.params),self.seconds,min(68,s.f*.45),13400)

class Note:
    def __init__(self,k,v,name,seconds):
        self.k=k;self.v=v;self.f=hz(k);self.t=t=taxis(seconds)
        self.r=rng(name,k,v)
        self.white=self.r.normal(size=t.size)
        self.x=self.v*.52+.48
    def n(self,d,lo=540,hi=6300,a=.0004):
        t=self.t;z=band(self.white,lo,hi)
        return z/(rms(z)+1.e-9)*fall(t,d)*ramp(t/a)
    def phase(self,*events,flutter=.62,detune=0):
        t=self.t
        bend=sum(height*fall(t,d)for height,d in events)
        cents=bend+detune+flutter*(3.5*noise(self.r,t,2.61)+np.sin(TAU*6.7*t+.71)+.58*noise(self.r,t,18.4))
        return deltafreq(self.f*2**(cents/1200))
    def string(self,T=.77,loss=7340,disp=.164,point=.152,neck=.419,
               scrape=.12,hit=1,bend=76,pick=.36,detune=0,flutter=.5):
        t,f,v=self.t,self.f,self.v
        cents=bend*fall(t,.013)+.07*bend*fall(t,.072)+detune+flutter*noise(self.r,t,6)*4
        freq=f*2**(cents/1200)
        d=pick/f
        impulse=np.sin(np.pi*np.minimum(t/d,1))**(1.75+.95*v)
        impulse+=scrape*self.n(.48/f,610,9000,.00018)
        drive=norm(impulse)*hit
        return string_model(drive,freq,T,loss,disp,point,neck,.12,RATE)
    def tilt(self,y,d=1.7):
        return normalize(iron(normalize(y),d,.114,.25,over=2))

def sideeye(s):
    """A palm-mute and a bent upper string have opposite filter gestures."""
    t,f,v,x=s.t,s.f,s.v,s.x
    u=s.string(.98*x,5360+2270*v,.21,.148,.439,.12,.84,48+37*v,.283)
    j=s.string(.65,8120,.39,.083,.239,.095,.92,196,.128,6.)
    q=s.phase((65,.008))
    anchor=harmonics(q,t,[.84,.23,.14,.24,.027,.034],.174*x)
    touch=normalize(u)*.98+.32*normalize(j)+.21*anchor+.033*s.n(.018)
    bark=s.tilt(touch,2.86)
    center=500+min(995,f)*.78
    fw=center+(1760*v+640)*sigmoid(t,.036,.024)+875*v*sigmoid(t,.128,.017)
    nasal=wah(bark,fw,4.18)+.47*wah(bark,fw*1.71,2.76)
    # A very short upper curl lives behind the pick, leaving the tuned voice stable.
    squeak=deltafreq(f*2*(1.0+.31*sigmoid(t,.091,.024)-.095*sigmoid(t,.045,.015)))
    rub=np.sin(squeak+.8*np.sin(3*squeak))*sigmoid(t,.077,.029)*v
    z=pansig(.56*touch+.32*anchor,-.06)+pansig(1.23*nasal,.19)+pansig(.135*rub,.62)
    z*=ramp(t/.0007)*(1-.84*ramp((t-.131)/.094))
    return reflections(z,2)
def poolcue(s):
    """Hard plectrum, ceramic bridge, thin strings breaking into a phased scrape."""
    t,f,v=s.t,s.f,s.v
    p=s.phase((133,.005),(9,.08),flutter=.41)
    wire=s.string(1.39,8610,.11,.245,.346,.28,.74,47,.12)
    bird=s.string(.65,5320,.17,.114,.37,.52,.88,314,.183,8.3)
    x=normalize(wire)+.32*shift(normalize(bird),.0093)
    x+=(.33+.2*v)*harmonics(p,t,[1,-.24,.29,0,.12,.15,.02,-.04,.23,.1,.04],.242,.00012,.28)
    impact=s.n(.009,2810,6486)*.086*v
    mute=1-ramp((t-.086-.05*v)/.064)*.83
    pick=body(s.tilt(x,1.52),[(730,1,.084),(1151,.89,.034),(2377,.53,.03)],.18)
    double=high(shift(bird,.007),650)
    return reflections(mute*(pansig(pick,-.11)+pansig(.31*double+impact,.71)),1)
def slushy(s):
    """A wavetable-like reed through a moving pair of vocal resonances."""
    t,f,v=s.t,s.f,s.v
    p=s.phase((-153,.022),(64,.007))
    a=np.sin(p+.75*np.sin(p)+.71*np.cos(2*p+.61))+.5*np.sin(2*p)
    b=np.sin(p*2.008+2.45*np.sin(p*3.012)*fall(t,.175))
    c=s.tilt((a+.46*b)*ramp(t/.007)*fall(t,.266),4.51)
    o=sigmoid(t,.066,.024);l=sigmoid(t,.191,.054)
    center=(690+1220*o+615*l)*(f/246.)**.29
    z=.34*c+.78*wah(c,center,.92+v*4.4)+.66*wah(c,center*1.55,6.38)
    buzz=deltafreq(f*(3.02+.702*o-.205*l))
    top=np.sin(buzz+1.29*np.sin(buzz*2.))*o
    return reflections(pansig(.31*a*fall(t,.227)+z,-.085)+pansig(.204*top*v,.47),0)
def silktie(s):
    t,f,v=s.t,s.f,s.v
    y=s.string(1.68,3920+v*2920,.13,.292,.392,.057,.7,27,.43)
    ghost=s.string(2.47,6900,.25,.2,.34,.056,.44,36,.34,4.3)
    # Pickups are at different distances from the bridge. The clack is a separate body.
    c=normalize(y+.33*shift(ghost,.005))
    wood=body(s.n(.005,640,8900),[(385,.8,.021),(791,1,.051),(1283,.62,.029),(3280,.64,.018)],.85)
    phase=s.phase((38,.023))
    bodytone=np.sin(phase+.36*np.sin(phase*2))*fall(t,.341)
    swell=ramp((t-.028)/.036)*(1-ramp((t-.11)/.21))
    w=wah(c,380+(1730+v*1630)*(1-ramp(t/.21))**1.5,3.66)
    a=s.tilt(.66*c+.37*bodytone+.8*w+.056*v*wood,2.46)
    b=normalize(shift(wah(ghost,673+swell*889,6.),.021))
    return reflections(pansig(a,.04)+pansig(b*swell*.39,-.54),1)
def slotglass(s):
    t,f,v=s.t,s.f,s.v
    ph=s.phase((177,.008),(15,.021),flutter=.08)
    r=s.r
    # Small detuned clusters with their own damping and stereo positions.
    y=0.
    for ratio,g,d,p in [(1,.78,.405,0),(2.004,.2,.648,.1),(3.96,.118,.404,-.12),(4.39,.049,.066,.49),
                         (5.43,.08,.14,-.51),(5.998,.151,.117,.31),(8.143,.061,.092,.59),(9.79,.097,.053,-.25),
                         (13.2,.083,.037,.4),(15.6,.07,.011,-.7),(18.48,.076,.013,.7)]:
        if ratio*f>13500:continue
        strength=(.32+.68*v if ratio>2.2 else 1.)*g
        y+=pansig(strength*np.sin(ph*ratio+r.uniform(-.5,.5))*fall(t,d),p)
    xtal=np.sin(ph*2.002+.83*np.sin(ph*6.03))*sigmoid(t,.113,.067)*v
    tap=.035*s.n(.005,2325,10915)
    return reflections(y*ramp(t/.002)+pansig(xtal*.11+tap,.067),0)
def mothbite(s):
    """Divide and fold, then chew a formant out of the crushed layer."""
    t,f,v=s.t,s.f,s.v
    p=s.phase((258,.019),(-71,.062),flutter=.17)
    mod=np.sin(p*2)*fall(t,.066)
    lead=np.sin(p+2.17*mod+1.08*np.sin(4*p)*v)
    carrier=harmonics(p,t,[1,.31,.08,-.11,.03,.04,-.014],.369)
    crush=np.round(lead*(7.+4*v))/(7.+4*v)
    hold=(np.cumsum((6194+2894*fall(t,.096)+1384*np.sin(t*14))/RATE)).astype(int)
    idx=np.maximum.accumulate(np.where(np.diff(hold,prepend=0)>0,np.arange(len(t)),0))
    wet=band(crush[idx],690,5710)
    y=wah(wet,950+3054*sigmoid(t,.059,.036)+438*sigmoid(t,.22,.074),2.)
    bark=(.47*lead+.38*wet+.45*y)*fall(t,.139+.064*v)
    fire=shift(wet,.024)*sigmoid(t,.196,.036)*.21
    return reflections(pansig(bark+.4*carrier,-.063)+pansig(fire,.73),2)
def cutdiamond(s):
    t,f,v=s.t,s.f,s.v
    p=s.phase((29,.009),flutter=.29)
    mallet=s.n(.012,270,3600+v*3000)
    core=np.sin(p+(.12+v*.24)*np.sin(3*p)*fall(t,.162))*fall(t,.243)
    ring=np.sin(2.001*p+2.2*np.sin(6.21*p)*fall(t,.036))*fall(t,.58)*.25
    coin=np.sin(3.011*p+.5*np.sin(2.002*p))*fall(t,.077)*.34*v
    h=s.n(.03,1880,6620)*ramp(t/.008)
    z=body(.075*mallet+core+ring+coin+.04*h,[(540,1,.073),(2280,.8,.063),(1750,.56,.102)],.105)
    half=np.sin(p*4.01+3*np.sin(p*2.01)*fall(t,.15))*ramp((t-.023)/.021)*fall(t,.15)
    return reflections(pansig(z,-.043)+pansig(half*.24,.71))
def velvetrope(s):
    t,f,v=s.t,s.f,s.v
    key=s.phase((15,.046),flutter=.59)
    a=harmonics(key,t,[1,.24,.19,.32,.05,.115,.08,.037,.02],.54,.00011,.14)
    b=harmonics(s.phase((29,.02),detune=6.9),t,[.59,.32,.19,.158,0,.078,.021,.054],.447,.00001,.23)
    snap=s.string(.19,4480,.1,.21,.27,.5,.53,115,.061)
    y=iron(normalize(.73*a+.35*b+.56*snap),2.8,.29,.34)
    breath=wah(y,641+1242*fall(t,.13)+241*sigmoid(t,.31,.042),4.4)
    center=1.-.79*ramp((t-.154)/.147)
    z=.53*a+.36*y+breath*1.19+.029*s.n(.011)
    return body(reflections(center*(pansig(z,.056)+pansig(b*.42,-.43)),1),
                [(390,.49,.054),(840,.8,.071),(1775,.18,.038)],.134)

PICKS=[
    Maker('Side Eye','Bent plucks','A palm-muted low string under a little sideways squeak.',.87,sideeye),
    Maker('Pool Cue','Picked','Ceramic bridge knock and a wiry second contact.',.96,poolcue),
    Maker('Slushy','Bent plucks','A springy double vowel folds back into a reed.',1.37,slushy),
    Maker('Silk Tie','Picked','A dark clav catches light as its filter closes.',1.41,silktie),
    Maker('Slot Glass','Bells','Tiny resonant shards over a clean glass center.',1.98,slotglass),
    Maker('Moth Bite','Digital','An elastic digital chirp with crushed edges.',1.45,mothbite),
    Maker('Cut Diamond','Keys','A damp mallet with a little high metal bloom.',2.04,cutdiamond),
    Maker('Velvet Rope','Keys','A tape-soft chop with a muted pickup thud.',1.59,velvetrope),
]
