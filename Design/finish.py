"""Choose dry/wet blends and build portable maps from the original DSP takes."""
from printing import *
from halls import HALLS,DUBS
from concurrent.futures import ProcessPoolExecutor
from scipy.fft import rfft,irfft
ALL=PICKS+HALLS
# Body, width and wet color are independent. Keep the sharp pluck centered,
# move the filtered partials around it and leave space underneath the rapper.
SETTINGS=[
 (.382,1.22,1.25,6000,1.9),(.41,1.06,1.37,6900,1.1),(.247,1.45,1.54,5730,-.7),
 (.445,1.55,1.48,6240,1.6),(.79,1.14,1.31,11240,-1.9),(.211,1.36,1.21,8920,1.3),
 (.68,1.38,1.12,9290,2.1),(.54,1.28,1.18,6680,1.9),
 (.592,1.26,1.52,7240,-1.53),(.52,1.22,1.51,8080,2.1),(.62,1.23,1.22,5460,-1.15),
 (.477,1.4,1.09,7921,.2),(.332,1.41,1.28,6201,1.1),(.514,1.45,1.28,7460,-.6),
 (.613,.88,1.33,7810,1.2),(.38,1.26,1.07,6120,-1.3),(.64,1.21,1.36,9201,1.7),
 (.37,1.34,1.22,5500,.9),(.34,1.11,1.49,8695,-.36),(.55,1.24,1.25,7698,2.31),
 (.48,1.025,1.26,7210,-.18),(.48,1.36,1.34,7273,-1.8),(.46,1.19,1.28,9218,-1.07)]
GROUPS={**{i:tag for tag,c in DESK.items() for i in c},**{len(PICKS)+i:tag for tag,(c,_) in DUBS.items() for i in c}}
def convert(task):
    index,m,k,j,wet,dry=task
    lo,hi={1:[(1,127)],2:[(1,78),(79,127)],3:[(1,62),(63,100),(101,127)]}[m.nvel][j]
    a,b=np.load(dry).astype('d'),np.load(wet).astype('d')
    w,side,drive,lp,presence=SETTINGS[index]
    a=np.pad(a,((0,0),(0,b.shape[1]-a.shape[1])))
    b*=rms(a)/max(1.e-8,rms(b))
    ta=np.arange(a.shape[-1])/RATE
    # The tape's low register may wander. Treat just its detail as a send.
    if index in (0,2,3,5,7,14,15,21,22):
        b=high(b,260,2)+.47*low(b,260,2)
    mono,diff=ms(b)
    drymid,dryside=ms(a)
    c=drymid*(1.-w)+mono*w
    d=diff*side*max(.55,w)+dryside*(1.-w)
    # Keep a hollowed-out parallel path from wiping the pitch in mono.
    if rms(c)<.59*rms(drymid):c+=drymid*.29
    d=high(d,192,3)
    d*=min(1.,.705*rms(c)/max(1.e-12,rms(d)))
    z=np.stack((c+d,c-d))
    z=eq(low(z,lp),2280,presence,.86)
    z=iron(norm(z,-2.1),drive,.057,.086,over=2)
    z=high(z,40,2)
    if m.loop:
        z=z[:,:sec(m.seconds)]
    else:
        maximum=peak(z)
        index_last=np.flatnonzero(np.max(np.abs(z),axis=0)>maximum*.003)
        last=int(index_last[-1])+sec(.091)
        z=z[:,:max(sec(.40),last)]
    z=fades(z,.00075,.087)
    mid,edge=ms(z)
    balance=rms(z[0])/max(1.e-12,rms(z[1]))
    z*=np.array([1/np.sqrt(balance),np.sqrt(balance)])[:,None]
    z=norm(z,-1.65 if lo>1 or m.nvel==1 else -2.35)
    # The mixer normalizes the loudest 80 ms before key/velocity compensation.
    n=sec(.08)
    maxwin=np.max(np.sqrt(np.mean(z[:,:z.shape[1]//n*n].reshape(2,-1,n)**2,axis=(0,2))))
    trim=-12.25-float(db(maxwin))
    if m.name in ('Side Eye','Pool Cue','Nickel Roll'):trim+=1.65
    if m.nvel==2 and j==0:trim-=.86
    trim=np.clip(trim,-7.,5.75)
    zdef=record(MASTERS/'Wildcards',m.name,k,(lo,hi),0,z,trim=trim,loop=m.loop)
    return zdef
def prepare_files(indexes):
    table=[]
    for i in indexes:
        m=ALL[i]; group=GROUPS[i]
        picks=[]
        for m,k,j,v in keys(m):
            dry=RAW/pathof(m,k,j)
            wet=tag_path(group,dry)
            if not wet.is_file():raise FileNotFoundError(wet)
            picks.append((i,m,k,j,wet,dry))
        table+=picks
    with ProcessPoolExecutor(max_workers=3)as pool:
        result=list(pool.map(convert,table,chunksize=3))
    for i in indexes:
        m=ALL[i]
        zones=[z for z,source in zip(result,table) if source[0]==i]
        mapping(MASTERS/'Wildcards',m.name,zones)
        print(m.name, len(zones),'zones',flush=True)
def padwet(key):
    # The dedicated grain inputs are all tuned C4 sounds made here. A phase
    # smear or reversed reflection is able to move separately from the key.
    i,keyname,func=key
    m=ALL[i];p=RAW/pathof(m,60,m.nvel-1)
    y=np.load(tag_path(GROUPS[i],p)).astype('d')
    y=high(norm(y),83)
    r=rng('gallery',keyname)
    t=np.arange(y.shape[-1])/RATE
    if func=='melt':
        # Local spectral phase diffusion, 11 overlapping bands of time.
        n=24576; hop=3072
        x=np.pad(y,((0,0),(n,n)))
        out=np.zeros_like(x);win=np.hanning(n)
        ph=r.normal(0,2.83,(2,n//2+1))
        for a in range(0,x.shape[-1]-n,hop):
            u=rfft(x[:,a:a+n]*win)
            out[:,a:a+n]+=irfft(u*np.exp(1j*ph))*win
            ph+=r.normal(0,.127,ph.shape)
        y=out[:,n-n//3:-n+n//3]
    if func=='flip':
        y=(.38*y+shift(y,.057)+.27*shift(y,.26))[:,::-1].copy()
        front=np.flatnonzero(abs(y).max(0)>.0025*peak(y))
        y=y[:,max(0,front[0]-sec(.046)):]
        y=np.concatenate((y,y[:,::-1]),axis=1)
    if func=='sand':
        x=high(y,248)
        size=max(len(t),sec(2.16))
        y=np.zeros((2,size))
        for item in range(132):
            start=r.integers(0,size)
            length=r.integers(sec(.051),sec(.32))
            u=np.arange(min(size-start,length))
            w=r.uniform(0,.124)*RATE
            y[:,start+u]+=read_at(x,w+r.choice([1,1,1,.5,2.,4.])*u)*np.sin(PI*u/length)**2
    if func=='poles':
        c=wah(y,(1.2+np.cos(t*6.2))*1300,3.5)
        y=iron(c,4.2,.276,.087)
        y=y[:,::-1].copy()+.29*y
    y=norm(fades(y,.004,.154),-1.82)
    write(MASTERS/'Wildcards/Light'/(keyname+'.wav'),y)
    print('Light',keyname,stats(y))
LIGHTS=[(0,'Snakeskin','sand'),(1,'Porcelain','flip'),(3,'Suavity','melt'),(4,'Mercury','melt'),
        (5,'Circuit','sand'),(7,'Cord','poles'),(8,'Burn','melt'),(9,'Crease','flip'),
        (10,'Auditorium','melt'),(11,'Shutter','poles'),(12,'Tenor','flip'),(13,'Veil','melt'),
        (14,'Elastic','sand'),(16,'Dawn','poles'),(17,'Riot','melt'),(18,'Spring','flip'),
        (19,'Ivory','sand'),(20,'Season','melt'),(21,'Frost','sand'),(22,'Chalk','flip')]
if __name__=='__main__':
    idx=[int(i) for i in sys.argv[1:]] or list(range(len(ALL)))
    prepare_files(idx)
    for v in LIGHTS:
        if v[0] in idx:padwet(v)
