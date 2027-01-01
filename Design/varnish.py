"""Mix the second run of Rack prints into portable instruments."""
from ignition import *
from scipy.signal import sosfiltfilt

def split(x,f):
    return sosfiltfilt(sg.butter(3,f,fs=RATE,output='sos'),x,axis=-1)
OWNER={i:name for name,(ii,_,_,_) in VARNISH.items()for i in ii}

def take(i,m,k,j):
    tag=OWNER[i]
    mix=VARNISH[tag][2]
    rawfile=RAW/pathof(m,k,j)
    post=tag_path(tag,rawfile)
    dry=np.load(rawfile).astype('d')
    printed=np.load(post).astype('d')
    if m.loop or i>=32:printed=printed[:,:dry.shape[-1]]
    dry=np.pad(dry,((0,0),(0,printed.shape[-1]-dry.shape[-1])))
    # Preserve a firm center in the lows. The return replaces only upper
    # energy, keeping the transient contour even with phase-rotating effects.
    if i>=32:
        anchor=dry.mean(0)
        bottom=split(anchor,102)
        wet=printed-split(printed,118)
        top=anchor-bottom
        target=min(.45*rms(dry),1.32*rms(top)+.084*rms(dry))
        wet*=min(4.7,target/max(rms(wet),1.e-9))
        if np.sum(top*wet.mean(0))<0:wet*=-1
        y=stereo(bottom+(1.-mix*.62)*top)+mix*wet
        y=low(y,[1790,826,1940,1200,872,621,2721,917][i-32],3)
    else:
        wet=printed
        if tag in ('BleedThrough','Meltwater'):
            # SoundShifter is the octave return, not a transposition of the key.
            wet=low(wet,6367)-split(wet,198 if tag=='BleedThrough' else 94)
        if tag=='Brownstone':
            # Reduce phase cancellations caused by the tape head.
            wet=wet-.7*split(wet,257)
        wet*=min(8.,rms(dry)/max(rms(wet),1.e-11))
        y=dry*(1-mix)+wet*mix
        if rms(y.mean(0))<.46*rms(dry.mean(0)):y+=dry*.24
        y=eq(y,1277,-1.418,1.33)
    mid,edge=ms(y)
    edge-=split(edge,153 if i>=32 else 181)
    edge*=min(1.226,.621*rms(mid)/max(rms(edge),1.e-10))
    y=np.stack((mid+edge,mid-edge))
    balance=np.clip(rms(y[0])/max(rms(y[1]),1.e-11),.5,2.)
    y*=np.array([1/np.sqrt(balance),np.sqrt(balance)])[:,None]
    if i>=32:
        mid,edge=ms(y)
        edge-=split(edge,129)
        y=np.stack((mid+edge,mid-edge))
    if not m.loop:
        z=np.flatnonzero(np.max(np.abs(y),axis=0)>peak(y)*.002)
        y=y[:,:max(sec(.42),int(z[-1])+sec(.084))]
    y=fades(norm(y,-1.26),.00058,.107)
    if i>=32:
        # 32 kHz comfortably covers the filtered bass harmonics.
        y=sg.resample_poly(y,2,3,axis=-1)
        sr=32000
    elif i in (1,3,4,5,8,9,15,23,25,28):
        y=sg.resample_poly(y,2,3,axis=-1)
        sr=32000
    else:sr=RATE
    n=sec(.078,sr)
    y=norm(y,-1.11)
    maxwin=np.max(np.sqrt(np.mean(y[:,:y.shape[-1]//n*n].reshape(2,-1,n)**2,axis=(0,2))))
    trim=(-8.6 if i>=32 else -10.9)-float(db(maxwin))
    if m.nvel==2 and j==0:trim-=.64
    lo,hi={1:[(1,127)],2:[(1,75),(76,127)]}[m.nvel][j]
    return record(MASTERS/'Wildcards',m.name,k,(lo,hi),0,y,sr=sr,trim=np.clip(trim,-8.,5.82),loop=m.loop)

def finish_one(i):
    m=MANUAL[i]
    records=[take(i,m,k,j)for m,k,j,v in keys(m)]
    mapping(MASTERS/'Wildcards',m.name,records)
    return m.name
if __name__=='__main__':
    ids=[i for i in range(len(MANUAL)) if not sys.argv[1:] or OWNER[i] in sys.argv[1:]]
    with ProcessPoolExecutor(max_workers=3)as group:
        for name in group.map(finish_one,ids): print('Mapped',name,flush=True)
