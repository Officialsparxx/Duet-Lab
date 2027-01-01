"""Instrument checks on isolated notes. Metrics screen for collisions, not taste."""
from render import *
import scipy.signal as sg
from scipy.fft import rfft
from scipy.spatial.distance import cdist
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
def db(x):return 20*np.log10(np.maximum(x,1e-10))
def power(x):return 10*np.log10(np.maximum(x,1e-20))
def rms(x):return float(np.sqrt(np.mean(np.square(x),dtype='d')))
def amp(x):return 10**(x/20.)
def peak(x):return float(np.max(np.abs(x)))
def hz(key):return 440.*2**((key-69)/12.)
def sos(x,lo=None,hi=None):
    edge,kind=([lo,hi],'bandpass') if lo and hi else ((lo,'highpass') if lo else (hi,'lowpass'))
    return sg.sosfilt(sg.butter(2,edge,btype=kind,fs=SR,output='sos'),x,axis=-1)
def width(x):
    return float(db(rms(x.mean(0))/max(1e-12,rms(x))))
def check(x):
    # Short peak-weighted loudness estimate for comparing keys, not programme LUFS.
    window=round(.04*SR)
    z=sos(x,lo=42)+.49*sos(x,lo=1320)+.33*sos(x,lo=3250)
    w=np.sqrt((z[:,:z.shape[1]//window*window].reshape(2,-1,window)**2).mean(axis=(0,2)))
    frame=max(1e-12,float(w.max()))
    passing=w[w>frame*.21]
    typical=rms(passing) if len(passing) else frame
    avg=(db(frame)*.58+db(typical)*.42)
    mono=x.mean(0)
    return {k:round(float(v),3)for k,v in dict(peak=db(peak(x)),loud=avg,mono=width(x),
        balance=db(rms(x[0]))-db(rms(x[1])),crest=db(peak(x))-db(frame),
        tail=db(rms(x[:,-1440:])),dc=abs(mono.mean()),edge=db(peak(np.diff(x,axis=-1))),
        onset=np.argmax(w>.2*frame)*.04,maxAt=np.argmax(w)*.04).items()}
@lru_cache
def fbanks(n):
    freq=np.fft.rfftfreq(n,1./SR)
    coords=9.265*np.log1p(freq/228.8)
    centers=np.linspace(1.3,39.3,45)
    bands=np.maximum(1.-np.abs((centers[:,None]-coords[None,:])/(centers[1]-centers[0])),0.)
    return freq,bands
def normv(x):
    return x/np.maximum(1e-11,np.linalg.norm(x,axis=-1,keepdims=True))
def features(x):
    """Gain invariant time, tone and width features. Every audition uses identical MIDI."""
    x=np.asarray(x,dtype='d')/max(1e-10,peak(x))
    need=int(SR*1.94)
    if x.shape[-1]<need:x=np.pad(x,((0,0),(0,need-x.shape[-1])))
    x=x[:,:need]
    n=4096;hop=960
    freq,filters=fbanks(n)
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,((0,0),(n//2,n//2))),n,axis=1)[:,::hop,:]
    ft=rfft(frames*np.hanning(n),axis=2)
    spec=np.mean(abs(ft)**2,axis=0)
    sides=abs((ft[0]-ft[1])*.5)**2
    bands=spec@filters.T
    energy=spec.sum(axis=1)
    times=energy/max(1e-10,energy.max())
    selected=times>.008
    if not selected.any():selected[:]=True
    # Mean timbre downweights the opening transient. Include the upper sidebands.
    base=spec[selected].sum(axis=0)
    bmean=bands[selected].sum(axis=0)
    v1=normv((bmean)**.268)
    # Narrow resolution for partials up to 4 kHz, broader resolution above.
    v2=normv(base[2:366].reshape(-1,2).sum(axis=1)**.33)
    # Tone evolution at common landmarks. Scale faint slices toward silence.
    landmarks=[0,2,6,14,30,54,67,79,98]
    slices=[];side=[];details=[]
    whole=max(1e-10,energy.max())
    for left,right in zip(landmarks,landmarks[1:]):
        u=bands[left:right].mean(axis=0)
        volume=(energy[left:right].mean()/whole)**.21
        slices.append(normv(u**.29)*volume)
        side.append(np.sqrt(sides[left:right].sum()/max(1e-10,spec[left:right].sum()))*volume)
        details.append(volume)
    # Timing at 5 ms, independent of pure gain and modulation phase.
    short=(x**2).mean(axis=0).reshape(-1,240).mean(axis=1)
    full=normv(np.sqrt(short)**.75)
    # Compressed levels plus normalized time variation discriminate sustain, gates and envelopes.
    env=(times[:96].reshape(-1,3).mean(axis=1))**.28/np.sqrt(32)
    flux=normv(bands**.29)
    spectral=np.linalg.norm(np.diff(flux,axis=0),axis=-1)
    motion=np.array([np.mean(spectral[selected[:-1]]),np.percentile(spectral[selected[:-1]],85)]) if selected[:-1].any() else np.zeros(2)
    tint=(np.maximum(bmean,1e-12)/max(1e-12,bmean.max()))
    vec=np.concatenate([v1*1.23,v2*.60,np.ravel(slices)*.42,env*.87,full*.49,
                        np.asarray(side)*.29,motion*.29,np.clip((power(tint)+48)/48,0,1)*.098])
    fsum=max(1e-11,base.sum())
    info={k:round(float(v),4) for k,v in dict(centroid=np.dot(freq,base)/fsum,
           sub=power(base[freq<=90].sum()/fsum),upper=power(base[freq>4500].sum()/fsum),
           fizz=power(base[freq>10000].sum()/fsum),tone=power(base.max()/fsum),
           flux=motion[0],width=width(x),energetic=float(sum(selected))*.02).items()}
    return np.asarray(vec,dtype='f'),info
def analyze(f):
    x=audio(f)
    v,m=features(x)
    return v,m|check(x)
def analyze_set(folder,ids,tag,workers=4):
    paths=[folder/k for k in ids]
    with ProcessPoolExecutor(max_workers=workers)as pool:
        rows=list(pool.map(analyze,paths,chunksize=16))
    vecs=np.array([v for v,m in rows])
    np.save(QA/(tag+'-features.npy'),vecs)
    table={id_:row[1]for id_,row in zip(ids,rows)}
    save(QA/(tag+'-features.json'),table)
    print(tag,vecs.shape,'silent',sum(1 for q in table.values() if q['peak']<-60),flush=True)
    return vecs,table
def pair_dist(matrix):
    dist=cdist(matrix,matrix)
    np.fill_diagonal(dist,np.inf)
    return dist
if __name__=='__main__':
    old=stock()
    vecs,info=analyze_set(TEMP/'old',[f'o{i:04d}'for i in range(len(old))],'stock')
    dist=pair_dist(vecs)
    for start,stop in [(0,len(old)),(len(old)-30,len(old))]:
        v=dist[start:stop].min(1);print(np.percentile(v,[0,1,10,25,50,75,98,100]).round(3))
    for i in range(len(old)-10,len(old)):
        k=dist[i].argmin()
        print(old[i]['name'],old[k]['name'],round(dist[i,k],3))
