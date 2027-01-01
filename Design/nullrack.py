"""Separate recall-state errors from modulation time and file order.

Feed identical, unsequenced test inputs to a freshly configured chain and a
recalled copy, then repeat a note after a silent gap on both paths.
"""
from stems import *
from listen import db, rms

def compare(tag,name):
    path=ARCHIVE/tag
    label=chain_title(tag)
    rec=read(path/'recipe.json')
    chain=path/(tag+'.duetrack')
    x,printed,pre,post,_=take(tag,name)
    t=np.arange(SR*2)/SR
    y=np.broadcast_to((np.sin(220*2*np.pi*t)*.127*np.minimum(1,t/.002)*np.clip((1.25-t)*26.,0,1)),(2,len(t)))
    tests=[x,np.zeros((2,SR*4)),x,y,y]
    tgt=TEMP/'rackAB'/tag
    tgt.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=tgt,prefix='host-')as tmp:
        job=Path(tmp)
        rack=job/'Duet Lab/Rack'
        dest=rack/'presets/effect'
        dest.mkdir(parents=True)
        single(CAT,rack/'catalog.xml')
        single(chain,dest/(label+'.duetrack'))
        passes=[]
        for key in ['Manual','Reload','ReloadAgain']:
            files=[]
            for j,z in enumerate(tests):
                ident=key+str(j)
                a=np.pad(z,((0,0),(round(SR*pre),round(SR*post))))
                np.ascontiguousarray(a,dtype='<f4').tofile(job/(ident+'.dry'))
                files.append(dict(id=ident,bpm=144.))
            passes.append(dict(id=key,recall=label if key!='Manual' else '',files=files,fx=rec))
        ticket=job/'ticket.json'
        save(ticket,dict(passes=passes))
        with (tgt/'ab.log').open('wb')as log:
            proc=sp.run([str(EXE),str(RACK),'--print',str(ticket)],env=dict(os.environ,LOCALAPPDATA=tmp),
                        stdout=log,stderr=sp.STDOUT,timeout=320,creationflags=sp.CREATE_NO_WINDOW)
        if proc.returncode:raise ValueError((tag,(tgt/'ab.log').read_text(errors='replace')[-230:]))
        results=[]
        for entry in passes:
            key=entry['id']
            res=[np.fromfile(job/f'{key}{j}.wet','<f4').reshape(2,-1)[:,round(pre*SR):]for j in range(len(tests))]
            results.append(res)
            for j,a in enumerate(res):np.save(tgt/(key+str(j)+'.npy'),a)
    summarize(results,printed)

def summarize(results,printed):
    def ratio(a,b):return round(float(db(rms(a)/max(1.e-9,rms(b)))),2)
    def pitch(a):
        f=np.abs(np.fft.rfft(a[:,SR//3:SR],n=SR*4,axis=1)).sum(0)
        return np.argmax(f)/4.
    for key,rr in zip(('Manual','Recall','Repeat'),results):
        x,sil,z,s1,s2=rr
        print(key,'dB RMS',round(float(db(rms(x))),2),'repeat diff',ratio(z-x,x),'silence peak dB',round(float(db(peak(sil))),2),
              'pitch peaks',pitch(s1),pitch(s2),'vs original dB',ratio(x,printed) if printed is not None else '-',flush=True)
    for a,b in [(0,1),(1,2)]:
        print(a,b,'repeat nulls',[ratio(y-x,x)for x,y in zip(results[a],results[b])],
              'level changes',[ratio(y,x)for x,y in zip(results[a],results[b])],flush=True)
if __name__=='__main__':compare(*sys.argv[1:])
