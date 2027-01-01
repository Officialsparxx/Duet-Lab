"""Glottal airflow, vocal-tract resonances, irregular support, spectral and tape processing."""
from craft import *
# Rounded, back, open, forward, nasal and close articulations.
mouth=np.array([[323,779,2190,3180,3840],[485,899,2495,3240,4180],
    [714,1140,2575,3270,3950],[552,1664,2320,2980,4030],
    [270,1150,2050,3030,4070],[306,1889,2590,3260,4380]],float)
def tract(voice,breath,progress,fsize,bright,f0,nasal,sr):
    # Time-varying source-filter model. Respiration is filtered alongside the glottal pulses.
    nper=1536
    f,t,z=sg.stft(voice+breath,sr,nperseg=nper,noverlap=nper-384)
    left=np.interp(t,np.arange(progress.size)/sr,progress)
    centres=(mouth.T @ np.maximum(0,1-abs(np.arange(len(mouth))[:,None]-left)))
    centres*=fsize
    # Trained voices open the jaw to keep F1 from falling below the sung fundamental.
    centres[0]=np.maximum(centres[0],f0*.96)
    centres[1]=np.maximum(centres[1],centres[0]*1.26)
    centres[2]=np.maximum(centres[2],centres[1]*1.19)
    response=0
    for i,(base,g,bw) in enumerate(zip(centres,[1.,.77,.48,.315,.149],[95,114,158,196,344])):
        bw=bw*fsize+min(f0,630)*[.25,.22,.22,.18,.10][i]
        q=((f[:,None]-base)/bw)**2
        response=response+g*(1+bright*i*.4)/(1+3.7*q)**.81
    response+=.019*(1+bright*.75)
    n=np.interp(t,np.arange(nasal.size)/sr,nasal)
    response=(1-.72*n)*response+n*(.82/(1+((f[:,None]-280*fsize)/62)**2))
    response*=1/(1+(f[:,None]/8400)**2)
    y=sg.istft(z*response,sr,nperseg=nper,noverlap=nper-384)[1]
    return y[:voice.size]
def tube(f,t,r,mode,hard,offset,sr=RATE):
    # Every voice has its own entrance, catch, air pressure, vocal size and vibrato.
    slow=noise(r,t,.96);fast=noise(r,t,6.9)
    vib=TAU*r.uniform(4.9,5.95)*t+slow*.77+r.uniform(0,TAU)
    dep=(r.uniform(5.9,18.7)+2.9*slow)*ramp((t-.065)/r.uniform(.15,.63))
    cents=offset+np.sin(vib)*dep+slow*3.65+fast*1.87+noise(r,t,75)*2.1
    cents-=r.uniform(21,88)*np.exp(-t/r.uniform(.024,.076))
    if mode==3:cents+=np.sin(vib*.5)*5.2
    u=(np.cumsum(f*np.exp2(cents/1200))/sr+r.random())%1
    # Analytical derivative of the glottal pulse, with a slow opening and shorter closure.
    op=r.uniform(.39,.499)+.027*np.sin(vib/3+2)
    close=r.uniform(.118,.181)-.041*hard
    q=np.clip(u/op,0.,1.)
    rls=np.clip((u-op)/close,0.,1.)
    src=(np.sin(PI*q)/op-np.sin(PI*rls)/close)
    noise_breath=high(r.normal(size=t.size),620,sr=sr)
    hiss=.082+(.053*(1-hard))+.29*np.exp(-t/.064)
    aspirate=hiss*noise_breath*(.29+.71*(np.sin(.5*PI*q)**2-np.sin(.5*PI*rls)**2))
    bright=.02+.54*hard+r.uniform(-.21,.15)
    # Different mouth opening profiles, anchored in absolute frequency.
    d=r.uniform(.64,1.34)
    if mode==0:
        pg=ease(t,(0,.02),(.27*d,.33),(.67*d,1.99),(1.51*d,1.43),(2.66*d,1.74),(3.99*d,1.22),(6*d,1.59))
    elif mode==1:
        pg=ease(t,(0,1.14),(.13*d,2.37),(.71*d,1.37),(1.67*d,2.1),(2.31*d,1.83),(3.23*d,1.64),(5*d,1.99))
    elif mode==2:
        pg=ease(t,(0,3.11),(.17*d,2.41),(.94*d,.15),(1.49*d,.78),(2.77*d,.64),(4.4*d,1.46),(5.4*d,.5))
    else:
        pg=ease(t,(0,.07),(.18*d,1.27),(.5*d,2.11),(1.91*d,1.82),(2.44*d,2.45),(3.83*d,1.76),(5*d,1.46))
    pg=np.clip(pg+.103*slow+fast*.024,0,3.12)
    s=r.uniform(.915,1.097)*(np.clip(f/193,.45,3.)**.12)
    s*=[1.,.97,1.07,.85][mode]
    nose=r.uniform(.43,.96)*np.exp(-t/[.113,.028,.07,.086][mode])
    y=tract(src,aspirate,pg,s,bright,f,nose,sr)
    y=high(y,max(45.,min(166.,f*.65)))
    flutter=.81+.077*slow+.031*fast+.043*np.sin(vib+.21)
    y=y*flutter*ramp(t/r.uniform(.025,.116))**.59
    return level(y,-14,-2)
def ensemble(note,hard=.75,mode=0,num=12,length=4.34):
    r=rng('witness',note,mode,hard)
    t=taxis(length)
    y=np.zeros((2,t.size))
    sides=np.linspace(-1,1,num)
    angles=r.permutation(np.linspace(-1,1,num))
    for i,side in enumerate(sides):
        octave=(1 if i in [3,7,10] else 0) if mode!=3 else (-1 if i in [0,4,9] else 0)
        if note>=71 and octave>0:octave=0
        f=hz(note)*2.**octave
        z=tube(f,t,r,mode,hard,angles[i]*r.uniform(6.4,14.2))
        lag=r.uniform(0,.084)*(1.11-.73*hard)
        z=shift(z,lag)
        y+=pansig(z,side*.995)*(.46 if octave==1 else .76 if octave==-1 else 1)
    y=width(y,1.31)
    y/=rms(y)
    y+=shift(width(y[::-1],1.68),.0215)*.114
    y=keep_center(y,1.01,121)
    return fades(y,.005,.155)
def cloud(x,seed=21,lift=1,hold=.11):
    """Diffuse a moving spectrum using decorrelated random phase at a different register."""
    g=rng(seed)
    f,t,z=sg.stft(x.mean(0),RATE,nperseg=4096,noverlap=3840)
    surface=gaussian_filter1d(np.abs(z),hold/(t[1]-t[0]),axis=1)
    if lift!=1:
        surface=np.stack([np.interp(f/lift,f,v) for v in surface.T],axis=1)
    y=[]
    for i in range(2):
        ph=g.uniform(-PI,PI,z.shape)
        _,channel=sg.istft(surface*np.exp(1j*ph),RATE,nperseg=4096,noverlap=3840)
        y.append(channel[:x.shape[1]])
    y=band(np.stack(y),260,7450)
    return fades(level(y,-15,-1),.12,.2)
def treated(x,note,mode=0):
    y=eq(eq(x,281,-2.1,.775),2580,1.31,.82)
    y=level(y,-13.6,-1)
    sat=shaper(y,1.46 if mode!=1 else 2.88,.115 if mode==1 else .033)
    z=space(sat,.85,1.21,106,lowcut=297,hi=5860)
    out=keep_center(sat+[.122,.068,.177,.104][mode]*z,1.08)
    return fades(level(out,-13,-1.55),.003,.106)
def trial():
    outs={}
    for mode in range(4):
        y=ensemble(60,.76,mode)
        z=treated(y,60,mode)
        outs[f'voice {mode}']=z
        np.save(P/'work'/f'v{mode}.npy',z)
    comparison('mouth',outs,-19,-2.5)
if __name__=='__main__':trial()