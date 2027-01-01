"""Gloam. A room in negative. Warm focus moves between fields of pitched noise, glass and static."""
from bank import build
from models import *
from vanta import press
def field(f,partials,r,t,blur=.55,side=.7):
    # Independent, correlated and oppositely phased energy for each radius.
    # The spectrum is written in Hz; the useful energy density stays consistent
    # as the fundamental moves.
    n=len(t)
    bins=np.fft.rfftfreq(n,1/RATE)
    raw=np.zeros((2,len(bins)),dtype=complex)
    for j,(p,a,w) in enumerate(partials):
        center=f*p
        if center>13950:continue
        sig=(center*(2**(w/1200.)-1)+.49)*blur
        low_i,hi_i=np.searchsorted(bins,[center-4*sig,center+4*sig])
        q=bins[low_i:hi_i]
        shape=np.exp(-.5*((q-center)/sig)**2)
        coeff=shape*a/np.sqrt(max(1e-10,np.sum(shape*shape)))
        z=r.random(len(shape))*TAU
        phases=PI*r.uniform(-1.,1.,len(shape))*side
        raw[0,low_i:hi_i]+=coeff*np.exp(1j*(z+phases))
        raw[1,low_i:hi_i]+=coeff*np.exp(1j*(z-phases))
    x=np.fft.irfft(raw,n=n,axis=-1)
    return level(x,-15,-1.3)
def dust(k,seed=119):
    t=taxis(5.94)
    f=hz(k)
    r=rng(seed,k,'hum')
    tck=np.zeros((2,t.size))
    for j in range(770):
        start=r.integers(0,len(t)-50)
        time=r.uniform(.00021,.0063)
        y=t[:min(len(t)-start,sec(time))]
        z=r.uniform(.1,.85)*r.normal(size=len(y))*ramp(y/.00008)*np.exp(-5.4*y/time)
        tck[:,start:start+len(y)]+=pansig(z,r.uniform(-1.,1.))
    # Fine stationary texture and distant bowed overtones. No background recording.
    high_=band(tck,1310,10330)
    reson=excite(high_,[(f*i,g,d)for i,g,d in [(2,.26,.19),(8,1.,.49),(9,.29,.31),(12,.43,.28),(16,.43,.377),(20,.13,.218)] if f*i<14000],.45)
    rain=level(high_,-35,-8)+level(reson,-19,-2)
    layer=band(rain,671,7300)
    y=space(layer,2.39,1.047,381,lowcut=790,hi=6531)+.839*layer
    y*=.56+.129*noise(r,t,1.11)+.094*noise(r,t,6)
    y=eq(y,3261,-2.27)
    return fades(level(y,-14,-1.05),.017,.14)
def atmosphere(k,i):
    f=hz(k)
    r=rng('airlock',i,k)
    t=taxis(5.94)
    # Dark orbit with continuous, slow density changes in the upper octave.
    centre=field(f,[(1,.87,4.7),(2,.59,7.6),(3,.113,12),(4,.16,22),(6,.069,44)],r,t,.961,.28)
    low_=field(f,[(.5,1.,6.4),(1,.57,13),(1.5,.184,8.3),(2,.177,19),(2.5,.072,23)],r,t,.79,.163)
    high_=field(f,[(1,.19,19),(2,.68,24),(4,1,41),(5,.229,18),(6,.31,32),(8,.46,46),(12,.229,68),(16,.113,139)],r,t,.78,.445)
    edge=field(f,[(2,.15,53),(3,.44,136),(4,1.,89),(5,.31,28),(6,.37,231),(8,.47,111),(9,.12,132),
        (10,.26,73),(12,.25,140),(16,.18,73),(20,.23,213),(24,.18,176)],r,t,1.1,.58)
    loose=field(f,[(1,.48,28),(1.5,.39,61),(2,.76,57),(3,.33,12),(4,.483,17),(6,.399,53),
         (7,.37,85),(8,.287,19),(12,.46,60),(18,.337,48),(24,.18,31)],r,t,.837,.664)
    # Controlled drift at the fundamentals and slow contraction of upper modes.
    core=press(centre,.57)
    gravity=press(low_,.43)
    air=press(high_,.37)
    bed=press(loose,.54)
    g=ease(t,(0,.02),(.177,.38),(.557,.81),(1.27,.221),(2.93,.566),(4.371,.331),(5.32,.657),(5.94,.297))
    b=ease(t,(0,.1),(.29,.4),(.82,1.),(1.66,.457),(2.76,.819),(3.52,.31),(4.73,.81),(5.94,.48))
    c=np.clip(.64+.257*noise(r,t,1.11)+.061*noise(r,t,7.2),.18,1.36)
    fric=band(edge,420,6420)*c
    tonic=np.sin(TAU*f*t+1.82*np.sin(TAU*.28*t)+.31*np.cos(TAU*2.84*t))
    if i==0:
        y=core*.787+gravity*.61+bed*.49*b+air*.71*g+.329*fric
        y+=.041*stereo(tonic)
    elif i==1:
        y=core*.441+gravity*.564+bed*.79*b+air*.679*c+.397*fric
        y+=.061*stereo(tonic)
    elif i==2:
        y=core*.577+gravity*.763+bed*.32*g+air*.49*b+.27*fric
        sig=iron(air+fric,6.99,.27,.149)
        anchor=band(sig,410,4980)
        y+=level(anchor,-15)*.44*g+.047*stereo(tonic)
    else:
        y=core*.71+gravity*.461+bed*.64*c+air*.34*b+fric*.211
        y+=level(iron(gravity+bed*.42,8.81,.163,.236),-17)*.559
        y+=.08*stereo(tonic)
    y=keep_center(eq(eq(y,135,-1.91),650,-1.7),1.11,162)
    y=high(y,44)
    y=press(y,.61)
    # A resonant reflection with a slow Doppler smear.
    s=space(y,2.97,1.34,3861,lowcut=217,hi=5140)
    s=wow(s[:,::-1],.57,1.43,256)
    y+=s*.389
    y=wow(y,1.24,.55,161)
    y=low(y,7910)
    out=iron(y,3.96 if i==3 else 2.496,.166,.189)
    out=eq(eq(out,2110,-1.66),3780,1.64,.8)
    return fades(level(keep_center(out,1.03,159),-12.81,-1.21),.018,.16)
def first():
    y={}
    for i in range(4):
        x=atmosphere(60,i)
        y[i]=x[...,:sec(4.83)]
        write(P/'test/veil'/f't{i}.wav',x)
    write(P/'test/veil'/'dust.wav',dust(60))
    comparison('veil',y)
if __name__=='__main__':first()