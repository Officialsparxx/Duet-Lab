"""Measure AM rate from a constant test tone before/after host reopen."""
from reopen import *
from scipy.signal import find_peaks

def rate(x):
    # Channel energy sampled in 10 ms windows. Compare the strongest
    # recurring variations. No notes, drum hits or tempo markers.
    frame=SR//100
    s=x[:,:x.shape[-1]//frame*frame].reshape(2,-1,frame)
    y=np.mean(s**2,axis=-1,dtype='d')[:,100:-30]
    y=y-y.mean(1,keepdims=True)
    z=np.abs(np.fft.rfft(y*np.hanning(y.shape[-1]),n=16000,axis=-1)).sum(0)
    peaks=find_peaks(z,distance=8)[0]
    peaks=peaks[peaks>8]
    return [[round(i/160,3),round(float(z[i]/z.max()),2)] for i in sorted(peaks,key=lambda i:-z[i])[:5]]

def test(tag):
    dst=TEMP/'Modulation'/tag
    dst.mkdir(parents=True,exist_ok=True)
    rec=read(ARCHIVE/tag/'recipe.json')
    seconds=np.arange(SR*11)/SR
    tone=np.broadcast_to(.125*np.sin(seconds*2*np.pi*220),(2,len(seconds)))
    with tempfile.TemporaryDirectory(dir=dst,prefix='rate-')as tmp:
        job=Path(tmp)
        rack=job/'Duet Lab/Rack'
        folder=rack/'presets/effect'
        folder.mkdir(parents=True)
        single(CAT,rack/'catalog.xml')
        passes=[]
        for variation,block in [('Original',control_state(tag,'fresh')),('Linked',tuned(tag))]:
            (folder/(variation+'.duetrack')).write_bytes(block)
            for project in (False,True):
                code=variation+('Host' if project else 'Recall')
                np.ascontiguousarray(tone,dtype='<f4').tofile(job/(code+'.dry'))
                passes.append(dict(id=code,fx=rec,capture=not project,reopen=project,
                                   recall='' if project else variation,files=[dict(id=code,bpm=144.)]))
        ticket=job/'ticket.json'
        save(ticket,dict(passes=passes))
        with (dst/'host.log').open('wb')as log:
            sp.run([str(EXE),str(RACK),'--print',str(ticket)],env=dict(os.environ,LOCALAPPDATA=tmp),
                   stdout=log,stderr=sp.STDOUT,timeout=600,creationflags=sp.CREATE_NO_WINDOW,check=True)
        data={}
        for p in passes:
            x=np.fromfile(job/(p['id']+'.wet'),'<f4').reshape(2,-1)
            if not np.isfinite(x).all() or peak(x)<1.e-6:raise ValueError(tag)
            data[p['id']]=rate(x)
            print(tag,p['id'],data[p['id']][:4],flush=True)
        save(dst/'rate.json',data)

if __name__=='__main__':
    for tag in sys.argv[1:] or ['Fever']:
        test(tag)
