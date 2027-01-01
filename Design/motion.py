"""Secondary listening cues. The measures here are for screening and play tests.
No audio analysis is required at install time or while browsing the VST.
"""
from listen import *

@lru_cache(48)
def harmonic_windows(key,n):
    fr=hz(key)
    bins=np.fft.rfftfreq(n,1./SR)
    masks=np.array([abs(bins-fr*j)<min(.33*fr,17+fr*.028*j) for j in range(1,18)])
    return masks, bins

def accent(x,key=60):
    # Residual noise, inharmonic motion and temporal shape. A pure sine, a
    # dry saw and a piano can all share a dominant fundamental at this key.
    n=8192
    x=np.array(x,dtype='d')
    x=x[:,:min(x.shape[-1],round(SR*2.5))]
    if x.shape[-1]<n:x=np.pad(x,((0,0),(0,n-x.shape[-1])))
    data=np.lib.stride_tricks.sliding_window_view(x,n,axis=-1)[:,::2880]
    h,bins=harmonic_windows(key,n)
    v=rfft(data*np.hanning(n),axis=2)
    p=(np.abs(v)**2).mean(axis=0)
    p/=max(1.e-18,float(p.sum()))
    binsum=p.sum(axis=0)
    t=p.sum(axis=1)
    peakwin=max(1.e-15,float(t.max()))
    t/=peakwin
    harmonic=binsum@h.T
    odd=harmonic[::2].sum()
    grain=1.-harmonic.sum()
    color=harmonic[1:].sum()
    z=np.cumsum(t)/max(1.e-15,t.sum())
    ninetieth=int(np.argmax(z>.90))
    # Transient vs. middle, including a short-time (12.5 ms) estimate.
    increments=600
    raw=(x[:,:x.shape[1]//increments*increments].reshape(2,-1,increments)**2).mean(axis=(0,2))
    raw/=max(1.e-17,raw.max())
    fraction=lambda start,end: float(np.mean(raw[start:end])) if len(raw)>start else 0.
    peakAt=np.argmax(raw)*.0125
    active=np.sum(raw>.036)*.0125
    onset=fraction(0,4)
    front=fraction(2,10)
    hold=fraction(50,100)
    decay=fraction(22,48)
    tail=fraction(113,138)
    # Spectral movement with fixed mid and tip windows.
    bits=np.column_stack((p@h.T,p[:,~h.any(axis=0)].sum(axis=1)))
    bits=normv(bits**.384)
    use=t>.018
    variation=(np.mean((bits[use]-bits[use].mean(axis=0))**2,axis=0).sum()**.5) if use.any() else 0.
    # Absolute key support. A high harmonic can encode a clear pitch, even if
    # the fundamental is missing. Examine the first four partials together.
    core=harmonic[0]+harmonic[1]*.86+harmonic[2]*.49+harmonic[3]*.716
    lowmid=binsum[(bins>=485)&(bins<=1660)].sum()
    return {k:round(float(val),5)for k,val in dict(core=core,color=color,residue=grain,odd=odd,
        harmonic1=harmonic[0],mid=lowmid,change=variation,peakAt=peakAt,active=active,
        onset=onset,front=front,decay=decay,hold=hold,tail=tail,n90=ninetieth*.06).items()}
def profile(path):return accent(audio(path))
def measure(tag,other=None):
    ids=list(read(QA/(tag+'.json')))
    with ProcessPoolExecutor(max_workers=3)as proc:
        rows=list(proc.map(profile,[TEMP/(other or tag)/k for k in ids],chunksize=16))
    save(QA/(tag+'-accents.json'),dict(zip(ids,rows)))
    for k in rows[0]:
        print(k,' '.join(str(round(v,3))for v in np.percentile([r[k]for r in rows],[2,10,25,50,75,90,98])))
if __name__=='__main__':measure(sys.argv[1] if len(sys.argv)>1 else 'deck')
