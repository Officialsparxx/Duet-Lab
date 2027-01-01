"""Rift. A thick plenum of unstable oscillators laminated with a compressed stereo shadow."""
from models import *
from voices import cloud
@lru_cache(maxsize=640)
def bandtable(mode,upto):
    # Single-cycle tables from hand-set families of harmonics.
    k=np.arange(1,upto+1)
    amp_={0:1./k**.86,1:((k%2)*.88+.12)/k**.83,2:(.44+.54*np.cos(PI*.383*k+.29))/k**.755,
          3:(np.sin(PI*.213*k))/k**.729,4:((k%2==0)*.84+.36)/k**.83}[mode]
    phase={0:k*0,1:k*.217,2:np.sin(k*.73)*1.47,3:k**1.62*.326,4:np.cos(k*1.36)*2.3}[mode]
    spec=amp_*np.exp(1j*phase)
    arr=np.zeros(8192//2+1,complex)
    arr[1:upto+1]=spec*np.minimum(1.,(upto-k+1)/max(1.,.27*upto))
    a=np.fft.irfft(arr,n=8192)
    return np.append(a,a[0])/rms(a)
def table(p,mode,frequency):
    count=max(3,int(min(133,15300/frequency)))
    x=bandtable(mode,count)
    ph=(p-np.floor(p))*8192
    i=ph.astype(int); frac=ph-i
    return x[i]+frac*(x[i+1]-x[i])
def thick(note,kind,force):
    t=taxis(4.85)
    r=rng('oxide',note,kind,force)
    f=hz(note)
    # Distinct beating rates high and low in the stack. Unit of detune: cents.
    layers=[(1.,0,.91,0.,0),(1.,-4.4,.68,-.46,1),(1.,5.7,.71,.47,0),
        (1.,-12.7,.51,-.947,2),(1.,13.6,.51,.947,3),
        (2.,-7.8,.39,-.62,0),(2.,4.9,.4,.62,2),(.5,0,.54,0,1),
        (.5,-4.,.45,-.45,2),(.5,4.7,.44,.45,0),
        (1.,16.7,.36,-.83,4),(1.,-17.9,.38,.84,4)]
    inner,top,bass=0.,0.,0.
    drift=noise(r,t,2.75)
    for j,(ratio,cents,mul,pan,wav) in enumerate(layers):
        fr=f*ratio
        motion=noise(r,t,1.31)
        space_gesture=r.uniform(.8,1.1)
        cents_=cents+motion*2.691+r.uniform(1,4)*np.sin(TAU*r.uniform(3.23,5.5)*t+r.random()*6.28)
        cents_+=drift*1.95+noise(r,t,22)*.51
        bend=(r.uniform(6,27)+force*24)*(1 if j%2 else -1)*np.exp(-t/r.uniform(.016,.079))
        if kind in [2,3]:bend-=r.uniform(14,89)*np.exp(-t/r.uniform(.026,.099))
        phase=np.cumsum(fr/RATE*np.exp2((cents_+bend)/1200.))+r.random()
        u=np.sin(TAU*.47*t+r.uniform(0,TAU))
        if kind==0:
            a=table(phase,wav,fr)
            sig=(a-table(phase+.27+.096*u+.056*motion,0,fr)*.48)
        elif kind==1:
            a=table(phase+.063*np.sin(TAU*phase),2 if ratio>=1 else 0,fr)
            b=table(phase,(wav+2)%5,fr)
            sig=.54*a+b*(.52+.17*motion)
        elif kind==2:
            mix=.4+.26*u+.28*motion
            a=table(phase,wav,fr)
            b=table(phase+.05*np.sin(TAU*phase*2),4,fr)
            sig=(1-mix)*a+mix*b
        else:
            a=table(phase,1,fr)
            lock=.32+.26*motion+.14*np.sin(TAU*2.1*t)
            b=np.sin(TAU*phase+lock*np.sin(2*TAU*phase+1.83*np.sin(TAU*phase)))
            sig=a*.589+b*.84
        env=.849+.11*motion+.072*u
        env*=ramp(t/(r.uniform(.014,.094)*space_gesture))**.59
        y=pansig(sig*env,pan)*mul
        if ratio==.5:bass+=y
        elif ratio==2:top+=y
        else:inner+=y
    brass=level(inner,-12.8,-2)
    top=level(top,-14,-2)
    bass=level(bass,-13,-2)
    # Three unrelated gain envelopes in the same note. No chord or arp.
    if kind==0:
        sh=curve(t,(0,.73),(.12,1.14),(.61,.39),(1.24,.55),(1.8,.91),(2.36,.54),(3.72,.67),(4.85,.46))
    elif kind==1:
        sh=ease(t,(0,.01),(.115,.44),(.48,1.),(.71,.93),(1.42,.44),(2.48,.71),(3.85,.64),(4.85,.44))
    elif kind==2:
        sh=ease(t,(0,1.1),(.43,.076),(.82,.43),(1.7,.64),(2.51,.32),(3.55,.54),(4.85,.53))
    else:
        sh=curve(t,(0,.773),(.24,.51),(.82,.22),(1.9,.49),(3.2,.36),(4.9,.49))
    return t,brass,bass,top*sh
def press(x,strength=.39):
    t=np.arange(x.shape[-1])/RATE
    i=np.arange(0,len(t),96)
    m=np.mean(x*x,axis=0)
    z=np.sqrt(np.interp(t,t[i],gaussian_filter1d(m[i],19)))
    base=np.median(z)
    envelope=(np.clip(z/base,.47,1.77))**-strength
    return x*envelope
def wall(k,kind,force):
    t,b,l,h=thick(k,kind,force)
    r=rng(k,kind,'oxide')
    # Split before saturation. Preserve the center through the midrange nonlinearity.
    mid=b+.27*l
    y=eq(eq(mid,460,-2.76),2530,3.14)
    z=iron(y,[4.4,3.9,6.1,4.8][kind],.255,.231)
    z=level(z,-15,-1.81)
    chip=grit(band(iron(b*.46+h*.9,5.48,.17,.246),1405,9250),2710,.84)
    chip=level(chip,-17,-1.61)
    # moving stripe of higher distortion
    sweep=1650.+1150*np.sin(TAU*(.72*t+.073*noise(r,t,3)))
    form=wah(mid,sweep,3.75)
    edge=iron(form,5.7,.21,.135)
    y=z+.33*l+.351*chip+.76*edge
    if kind==1:
        y=1.07*z+.36*l+.43*chip+.41*edge
        y=eq(eq(y,721,-2.),1220,1.1)
    elif kind==2:
        y=z+.547*l+.44*chip+.47*edge+.23*h
    elif kind==3:
        y=1.09*z+.247*l+.268*chip+.28*edge
    y=press(y)
    y=eq(eq(y,310,-2.1,.93),3490,-1.5,.76)
    # Blend a second side image and a diffused copy of the bow noise
    room=space(high(y,309),1.28,1.23,845,lowcut=369,hi=6800)
    out=y+.164*room
    dly=shift(band(out[::-1],440,4100),.0247)
    out=keep_center(out+.193*dly,1.34,213)
    out=wow(out,1.22,.451,587)
    out=high(out,54,2)
    out=iron(out,2.68+.92*force,.039,.139)
    return fades(level(out,-12.8,-.68),.003,.129)
def check():
    y={}
    for i in range(4):
        x=wall(60,i,.86)
        y[i]=x[...,:sec(3.5)]
        write(P/'test/vanta'/f'raw{i}.wav',x)
    comparison('wall',y,-20)
if __name__=='__main__':check()