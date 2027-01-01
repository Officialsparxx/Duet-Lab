"""Perform original signal designs through an actual offline instance of Duet Rack FX."""
from render import *
import shutil, tempfile
RACK=PLUGIN.with_name('Duet Rack FX.vst3')
EXE=ROOT/'rack/tests/build/RackCheck.exe'
CAT=Path(os.environ['LOCALAPPDATA'])/'Duet Lab/Rack/catalog.xml'
ARCHIVE=QA/'rack'
def render_rack(tag,slots,sources,save_chain=True,timeout=210):
    # This temporary root contains only a copy of the user's FX list and data
    # created by the current batch. No DAW preset or live instance is addressed.
    folder=ARCHIVE/tag
    folder.mkdir(parents=True,exist_ok=True)
    scratch=TEMP/'outboard';scratch.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=scratch,prefix=tag+'-')as td:
        temp=Path(td).resolve()
        desk=temp/'Duet Lab/Rack'
        desk.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(CAT,desk/'catalog.xml')
        files=[]
        for i,src in enumerate(sources):
            if src.dtype.kind!='f' or src.ndim!=2 or src.shape[0]!=2 or not np.isfinite(src).all():
                raise ValueError(i)
            name=f'key{i:03d}'
            files.append(dict(id=name,bpm=144.))
            np.asarray(src,dtype='<f4',order='C').tofile(temp/(name+'.dry'))
        ticket={'passes':[dict(id=tag,files=files,save=save_chain,fx=slots)]}
        save(temp/'ticket.json',ticket)
        save(folder/'recipe.json',slots)
        loc=folder/'render.log'
        opts=dict(env=dict(os.environ,LOCALAPPDATA=td),creationflags=sp.CREATE_NO_WINDOW)
        with loc.open('wb')as log:
            result=sp.run([str(EXE),str(RACK),'--print',str(temp/'ticket.json')],stdout=log,stderr=sp.STDOUT,timeout=timeout,**opts)
        if result.returncode:raise RuntimeError(tag,loc.read_text(errors='replace')[-410:])
        report=read(temp/(tag+'.json'))
        info={'latency':report['compensatedSamples'],'slots':[]}
        for n,entry in enumerate(slots):
            current=report['slots'][n]
            assert current['name']==entry['name'] and not current.get('bypass',False),current['name']
            info['slots'].append(dict(name=current['name'],parameters=current['parameters']))
        if save_chain:
            chain=next(desk.rglob(tag+'.duetrack'))
            shutil.copyfile(chain,folder/chain.name)
        save(folder/'report.json',info)
        out=[np.fromfile(temp/(j['id']+'.wet'),'<f4').reshape(2,-1).astype('d') for j in files]
        assert all(x.shape==y.shape and np.isfinite(x).all() for x,y in zip(sources,out))
        return out,info
def probe(pair):
    tag,name=pair
    t=np.arange(SR*3)/SR
    x=np.zeros_like(t);u=t[(t>.25)&(t<1.7)]-.25
    x[(t>.25)&(t<1.7)]=np.sin(2*np.pi*150*u)*np.exp(-u*4)*.15+np.sin(2*np.pi*(260*u+1200*u**2))*.06
    x=np.array([x,np.roll(x,7)])
    try:
        ys,info=render_rack(tag,[dict(name=name+' Stereo')],[x],False,110)
        y=ys[0]
        print(tag,name,len(info['slots'][0]['parameters']),'params, latency',info['latency'],'peak %.4f diff %.4f'%(np.max(abs(y)),np.sqrt(np.mean((y-x)**2))),flush=True)
    except Exception as e:print('ERROR',tag,str(e)[-380:],flush=True)
if __name__=='__main__':
    choices=['MetaFilter','J37','Enigma','Doubler2','H-Delay','MondoMod','MannyM Distortion','GTR Amp',
             'Smack Attack','Reel ADT','Morphoder','Abbey Road Plates','Saphira','Aphex Vintage Exciter',
             'Brauer Motion','SoundShifter Pitch','H-Reverb','MaxxBass','Kramer Tape','RVerb','SSLChannel',
             'Torque','OneKnob Driver','MetaFlanger']
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(probe,[(f'Probe{i:02d}',v)for i,v in enumerate(choices)if not sys.argv[1:] or str(i) in sys.argv[1:]]))
