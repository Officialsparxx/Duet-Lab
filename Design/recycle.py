"""A second pass. Render single Duet keys, transform the waveform in frequency,
time and physical domains, then send them through new parallel Duet Rack chains.
The stable pitch is supplied by a new live voice in each finished program.
"""
from render import TEMP, QA, run, local, audio, note
from printing import *
from showcase import featured
from scipy.fft import rfft,irfft
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from scipy.signal import hilbert
def color(x,s=.13):
    # Normalize short bursts before resynthesis without raising trailing silence.
    mu=np.sqrt(sg.lfilter([1-np.exp(-1/sec(s))],[1,-np.exp(-1/sec(s))],(x**2).mean(0)))
    return x/(.34*mu.max()+mu)
def chirpcomb(x,root,passes,cents,seconds):
    n=x.shape[-1];t=np.arange(n)/RATE
    delay=(1/root)*(1+cents/1200*np.sin(TAU*t/seconds))
    total=x.copy()
    state=x
    for i in range(passes):
        state=low(read_at(state,(t-delay)*RATE),7821)
        state=2.3*np.tanh(.379*state)
        total+=state
    return total
def breathe(t,src,n):
    # Reverse the quieter response into a short swell. No time-locked riff.
    return read_at(src,np.interp(t,[0,.16,.49,1.13,1.61,2.32,3.41],[.63,.3,.038,.02,.23,.081,.36])*RATE)
def respray(src,trig,ratio=1.):
    r=rng('retrigger',trig)
    n=src.shape[1];out=np.zeros((2,n))
    for i in range(112):
        start=r.integers(0,n)
        m=int(RATE*r.uniform(.022,.116)); t=np.arange(min(m,n-start))
        tone=r.choice([1.,1.,2.,.5,2.,1.])
        part=read_at(src.mean(axis=0),r.uniform(.001,.27)*RATE+t*ratio*tone*(1+r.uniform(-.004,.004)))
        out[:,start:start+len(t)]+=pansig(part*np.sin(np.pi*t/m)**2,r.uniform(-.92,.92))
    return out
def spectral(src,t,n,f,mode,r):
    # Formant mapping onto an evolving lattice with independent stereo phase.
    grid=np.fft.rfftfreq(n,1/RATE)
    carrier=np.zeros((2,len(grid)),complex)
    sc=gaussian_filter1d(np.abs(rfft(src,n=n)),31,axis=-1)
    sc/=np.max(sc)
    for i in range(1,44):
        ratio=i+(.027*i**1.18 if mode==2 and i>1 else 0)
        fc=f*ratio
        if fc>13200:break
        bw=(1.+.576*i)*[1.3,3.4,.53,7.2][mode]
        zone=np.flatnonzero(abs(grid-fc)<3.2*bw)
        if not zone.size:continue
        mag=np.exp(-.5*((grid[zone]-fc)/bw)**2)/(1+i*.088)
        guide=sc[:,np.minimum(sc.shape[-1]-1,(zone*[.5,.731,1.,2.03][mode]).astype('i'))]
        strength=.046+np.sqrt(guide)
        if mode==3:strength*=np.sqrt(i)*.311
        if mode==0 and i>5: strength*=.4
        carrier[:,zone]+=mag*strength*r.normal(.8,.225,size=(2,len(zone)))*np.exp(1j*r.uniform(0,TAU,size=(2,len(zone))))
    return norm(irfft(carrier,n=n))
def transform(i,key,a,b):
    n=sec(3.54);t=np.arange(n)/RATE
    a=norm(color(a[:,:n])); b=norm(color(b[:,:n]))
    f=hz(key)
    r=rng('evolution',i)
    if i==0:
        x=chirpcomb(respray(a,i),f,14,9,1.46)
        return wah(x,940+519*np.cos(4.1*t),3.4)+.2*x
    if i==1:
        mov=modulate(b[:,::-1],(.481,.25,.18),(.29,1.41,.1))
        return np.tanh(2.7*(mov+.227*respray(a,61,2.)))*ramp(t/.09)
    if i==2:
        x=spectral(a,t,n,f,2,r)
        # soft side-chain from the pressure of the note
        dynamic=gaussian_filter1d(maximum_filter1d(np.abs(b.mean(0)[::48]),71),7)
        return x*(.19+np.repeat(dynamic,48))+.097*shift(x[:,::-1],.39)
    if i==3:
        pieces=respray(b,i)
        return np.diff(chirpcomb(.25*a+.48*pieces,f*.5,18,31,1.21),axis=1,prepend=0.)
    if i==4:
        robot=np.sign(b)*a
        return low(robot,6039)+respray(robot,25)*.231
    if i==5:
        z=spectral(b,t,n,f,3,r);q=wah(z,783+627*np.sin(TAU*t*.65),4.61)
        return .3*z+q+.28*wah(z,2035+351*np.cos(t*2.39),5.)
    if i==6:
        scar=respray(a,i,1.)
        return np.tanh(3*chirpcomb(scar,f,7,1.5,3.33)+.63*shift(scar,.23))
    if i==7:
        left=sg.oaconvolve(a,b[:,::-1].copy(),axes=-1)[:,n//3:n//3+n]
        return norm(left)*.56+spectral(a,t,n,f,1,r)*.41
    if i==8:
        x=respray(a,i,2.)
        return .33*x+high(chirpcomb(x,f*2,9,14,1.78),2370)
    if i==9:
        ph=np.exp(1j*(TAU*f*t+1.3*np.sin(TAU*2.62*t)))
        z=np.real(sg.hilbert(respray(b,9),axis=-1)*ph)
        return .59*band(z,391,3610)+.28*low(respray(a,34,.5),1100)
    if i==10:
        slow=spectral(a,t,n,f,0,r)
        return sg.oaconvolve(slow,norm(b[:,:sec(.113)]),axes=-1)[:,:n]
    if i==11:
        return wah(spectral(a,t,n,f,2,r),2130+1270*np.sin(TAU*.914*t),2.5)
    if i==12:
        x=spectral(a,t,n,f,0,r)
        y=wah(b,843+714*np.sin(3.7*t),2.15)
        return np.tanh(3*norm(chirpcomb(x*y,f/2,18,.3,1.03)))
    if i==13:
        return spectral(b,t,n,f,1,r)*.42+norm(body(respray(a,i),[(1864,1,.21),(2341,.65,.123)],.85))
    if i==14:
        # Bending transparent overtones held over a near-silent body.
        z=respray(b,i,1.)
        down=read_at(z,sec(3.54)-np.cumsum(1.+.027*np.sin(3.73*t)))
        return down*.37+wah(down,3003+1297*np.sin(2.6*t),3.51)
    if i==15:
        z=read_at(a,np.arange(n)//7*7)
        return np.sin(3.2*z)*b+.17*respray(z,i,.5)
    if i==16:
        pink=spectral(a,t,n,f,3,r)
        return wetglass(pink,frequency=1713)+.21*respray(b,9,.5)
    if i==17:
        return spectral(b,t,n,f,2,r)*iron(respray(a,i,1.),2.7,.21,.33,over=1)
    if i==18:
        ir=r.normal(size=(2,n))*np.exp(-3*t)
        ir=band(ir,147,2100)
        ir[:,:2000]=0
        return sg.oaconvolve(a,ir,axes=-1)[:,:n][:,::-1].copy()
    if i==19:
        return spectral(a,t,n,f,1,r)*.42+spectral(b,t,n,f,3,r)*.239+respray(a,i,.5)*.163
    if i==20:
        # Plucked surrogate excitation into two imperfectly coupled strings.
        y=norm(respray(b,2,2.))
        out=[]
        for j in range(2):
            bend=2.1*np.sin(2.75*t+j)+j*5.3
            string=string_model(.073*y[j],f*2**(bend/1200),.88,7395,.31,.184,.27,.27,RATE)
            out.append(string)
        return np.stack(out)
    if i==21:
        # Quantization error as the source of a separate granular oscillator.
        u=spectral(b,t,n,f,0,r)
        return np.tanh(6.*(np.round(u*6.)/6.-u))+.14*u
    if i==22:
        s=spectral(a,t,n,f,0,r)
        return read_at(s,np.cumsum(.7+.34*np.sin(t*5.4)))+.4*respray(a,i,2.)
    if i==23:
        z=respray(a,i,.5)
        return 1.3*wah(z,542+143*np.cos(t*4.4),5.)+.53*wah(z,1910+230*np.sin(t*4.1),4.6)
    raise KeyError(i)
def wetglass(pink,frequency):
    t=np.arange(pink.shape[-1])/RATE
    return .25*pink+wah(pink,frequency+710*np.sin(t*3.234)+551*np.sin(t*8.711),7.6)
REELS=[
    ('Goldleaf',0,3),('Swan',5,14),('Mirrors',12,0),('Piping',8,4),
    ('Dirt',16,11),('Gale',6,8),('Foam',13,0),('Umbra',11,17),
    ('Chalkdust',15,7),('Eyelid',14,5),('Moon',16,8),('Cinders',10,1),
    ('NerveGas',9,8),('Plastic',1,2),('Chimes',8,6),('Damage',15,12),
    ('Inlet',16,5),('Hinges',4,22),('Halo',21,11),('Oyster',14,22),
    ('Oracle',5,11),('Raster',1,14),('Rewind',20,4),('Hush',9,1)]
POST=[
    ('SmokeStack',[fx('MannyM Distortion',Drive=.782,Dist_LVL=.686,Direct_LVL=.863,LP=.726,Bass=.38,Output=.36),
                    fx('Enigma',Rate=.608,Depth=.419,Notches=.773,FB_Delay=.66,FB_Decay_Time=.631,Stereo=1.,Mix=.632),
                    fx('H-Delay',Analog=0,Sync=0,HiPass=.39,LoPass=.751,Delay_Sec=.123,PingPong=1,Feedback=.25,Mix=.174)]),
    ('MirrorRoom',[slot('Abbey Road Plates',{'Dry/Wet':.752,'Damper':.74,'BassCut':.66,'Treble':.422,'Analog':0,'Plate Selector':1}),
                   fx('Saphira',Warmth_Send=.702,Warmth_Return=.655,Edge_Send=.67,Edge_Return=.605),
                   fx('MetaFlanger',Mix=.437,Delay=.56,Stereo=.68,Depth=.718,Rate=.379,FeedBack=.672)]),
    ('NightBus',[slot('RVerb',{'Reverb Type':.41,'Time':.421,'Size':.61,'Diffusion':.63,'Wet-Dry':.61}),
                 fx('Kramer Tape',Record_Level=.65,Flux=.68,Wow_and_Flutter=.65,Noise=0,Delay_Level=0),
                 fx('Aphex Vintage Exciter',AX_Mix=.73,Noise=0,Input=.42)])]
def sculpt(i):
    name,p,q=REELS[i]
    path=TEMP/'Generations'
    a=audio(path/f't{p:02d}').astype('d')
    b=audio(path/f't{q:02d}').astype('d')
    x=transform(i,60,a,b)
    x=norm(fades(band(x,94,11871),.012,.14),-9.)
    assert np.isfinite(x).all() and rms(x)>.001
    return x
def stage():
    jobs=[(f't{i:02d}',local(c.patch(),MASTERS),note(60,114,3.25,1.12,79))for i,c in enumerate(featured())]
    run(jobs,TEMP/'Generations','second-print',threads=2,chunk=7)
    for part,(label,chain)in enumerate(POST):
        group=list(range(part,len(REELS),len(POST)))
        if all((MASTERS/f'Wildcards/Light/{REELS[i][0]}.wav').is_file()for i in group):continue
        with ProcessPoolExecutor(max_workers=2)as pool:
            sources=list(pool.map(sculpt,group))
        prep=[np.pad(x,((0,0),(sec(.23),sec(.63))))for x in sources]
        processed,stats_=render_rack(label,chain,prep)
        for i,y,x in zip(group,processed,sources):
            y=y[:,sec(.23):sec(.23)+x.shape[1]]
            d=rms(y-x)/rms(x)
            assert .001<d<20 and 1.e-6<peak(y)<8
            z=.67*norm(y)+.33*norm(x)
            m,s=ms(z);s=high(s,302)
            s*=min(1,.808*rms(m)/rms(s))
            z=np.stack((m+s,m-s))
            z=norm(fades(z,.018,.14),-1.79)
            key=REELS[i][0]
            print(label,key,stats(z),'delta',round(float(d),2),flush=True)
            write(MASTERS/f'Wildcards/Light/{key}.wav',z)
if __name__=='__main__':stage()
