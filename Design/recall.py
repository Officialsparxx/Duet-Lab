"""An audio recall check for each optional studio chain, including automation.

Generate a fresh state only after the processor has accepted its VST3 parameter
queue. The same isolated signals run through a new instance via Recall.
"""
from stems import *
import xml.etree.ElementTree as XML
from scipy.fft import rfft
PREPARED=TEMP/'Ready'

def flux(a,b):
    def envelope(x):
        w=1920
        return np.sqrt(np.mean(x[:,:x.shape[-1]//w*w].reshape(2,-1,w)**2,axis=(0,2)))
    def spect(x):
        z=x[:,:x.shape[-1]//4096*4096].reshape(2,-1,4096)
        spectrum=(abs(rfft(z*np.hanning(4096),axis=2))**2).sum((0,1))[:-1]
        return np.sqrt(spectrum.reshape(256,8).sum(1))
    def score(x,y):
        return round(float(np.dot(x,y)/(np.linalg.norm(x)*np.linalg.norm(y)+1e-12)),5)
    return dict(level=round(float(db(rms(b)/rms(a))),3),
                delta=round(float(db(rms(b-a)/rms(a))),3),
                shape=score(envelope(a),envelope(b)),timbre=score(spect(a),spect(b)))
def freq(x):
    u=x[:,SR//3:SR]
    return float(np.argmax(np.abs(rfft(u*np.hanning(u.shape[1]),n=SR*2,axis=1)).sum(0))/2)

def control_state(tag,base):
    """Start each effect at its default and apply only the edits we authored.

    Several WaveShell 10 controls share a target (pitch, cents, interval, etc).
    Their inactive readouts can contradict the actual edited control. The
    optional rack preset uses the existing exact version and ID guard and
    deliberately has no opaque vendor state. Only for our fresh default recipes.
    """
    path=ARCHIVE/tag
    slots=read(path/'recipe.json')
    blob=(path/(tag+'.duetrack')).read_bytes()
    if blob[:4]!=b'VC2!' or struct.unpack_from('<I',blob,4)[0]!=len(blob)-9:raise ValueError(tag)
    root=XML.fromstring(blob[8:-1])
    for recipe,slot in zip(slots,root.findall('SLOT'),strict=True):
        if recipe['name']!=slot.get('name'):raise ValueError(tag)
        if base in ('fresh','all'):slot.find('STATE').text='0.'
        controls=slot.find('WAVES')
        if controls is None:raise ValueError('Not a Waves effect')
        if base=='native':
            slot.remove(controls)
            continue
        if base=='all':continue
        wanted=recipe['controls']
        seen=set()
        for node in list(controls):
            key=node.get('name')
            if key not in wanted:controls.remove(node)
            else:
                if abs(float(node.get('v'))-wanted[key])>.001:raise ValueError((key,node.get('v'),wanted[key]))
                seen.add(key)
        if seen!=set(wanted):raise ValueError((seen,wanted))
    encoded=XML.tostring(root,encoding='utf-8',xml_declaration=True)
    return blob[:4]+struct.pack('<I',len(encoded))+encoded+b'\0'

def exercise(tag,names,runfolder=PREPARED,*,host=EXE,mode='fresh'):
    path=ARCHIVE/tag
    rec=read(path/'recipe.json')
    original=read(path/'report.json')
    label=chain_title(tag)
    dry={n:take(tag,n)for n in names}
    # Include a steady test tone *after* the production sound.
    t=np.arange(SR*2)/SR
    y=np.broadcast_to((np.sin(220*2*np.pi*t)*.127*np.minimum(1,t/.002)*np.clip((1.25-t)*26.,0,1)),(2,len(t)))
    dry['Tone']=(y,None,.31,.4,'057-0')
    tgt=runfolder/tag
    tgt.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=tgt,prefix='host-')as tmp:
        job=Path(tmp)
        rack=job/'Duet Lab/Rack'
        dest=rack/'presets/effect'
        dest.mkdir(parents=True)
        single(CAT,rack/'catalog.xml')
        if mode!='full':(dest/(tag+'.duetrack')).write_bytes(control_state(tag,mode))
        passes=[]
        for key in [tag,'Verify']:
            files=[]
            for j,(name,(x,_,pre,post,_))in enumerate(dry.items()):
                ident=key+str(j)
                a=np.pad(x,((0,0),(round(SR*pre),round(SR*post))))
                np.ascontiguousarray(a,dtype='<f4').tofile(job/(ident+'.dry'))
                files.append(dict(id=ident,bpm=144.))
            passes.append(dict(id=key,recall=tag if key!=tag else '',save=key==tag and mode=='full',files=files,fx=rec))
        ticket=job/'ticket.json'
        save(ticket,dict(passes=passes))
        with (tgt/'ab.log').open('wb')as log:
            proc=sp.run([str(host),str(RACK),'--print',str(ticket)],env=dict(os.environ,LOCALAPPDATA=tmp),
                        stdout=log,stderr=sp.STDOUT,timeout=380,creationflags=sp.CREATE_NO_WINDOW)
        if proc.returncode:raise ValueError((tag,(tgt/'ab.log').read_text(errors='replace')[-260:]))
        manual=read(job/(tag+'.json'))
        reload=read(job/'Verify.json')
        deltas=[]
        for k,expected in enumerate(original['slots']):
            actual=reload['slots'][k]
            if actual['name']!=expected['name'] or actual.get('bypass',False):raise ValueError('Slot changed '+tag)
            old={p['id']:p for p in expected['parameters']}
            for q in actual['parameters']:
                p=old[q['id']]
                if abs(q['value']-p['value'])>.001:
                    deltas.append((expected['name'],p['name'],p['value'],q['value']))
        if reload['compensatedSamples']!=original['latency']:raise ValueError('Latency mismatch')
        tests={}
        for j,(name,(x,printed,pre,post,key))in enumerate(dry.items()):
            def pull(code):
                block=np.fromfile(job/f'{code}{j}.wet','<f4').reshape(2,-1)[:,round(pre*SR):]
                if peak(block)<1.e-6 or not np.isfinite(block).all():raise ValueError('Silent '+name)
                return block
            before=pull(tag)
            after=pull('Verify')
            if name=='Tone':
                tone=(freq(before),freq(after))
                continue
            tests[name]=flux(before,after)
            tests[name]['original']=flux(printed,before) if printed is not None else None
            err=rms(after[:,:x.shape[1]]-x)/rms(x)
            if err<.00025:raise ValueError((name,'passthrough'))
            tests[name]['change']=round(err,6)
            np.save(tgt/(name+'.npy'),before)
            np.save(tgt/('recall-'+name+'.npy'),after)
        output=tgt/(tag+'.duetrack')
        shutil.copyfile(dest/(tag+'.duetrack'),output)
        summary=dict(name=tag,sha=digest(output),latency=original['latency'],
                     parameterDifferences=deltas,tone=tone,comparisons=tests)
        save(tgt/'check.json',summary)
        print(tag,'keys',len(names),'controls',len(deltas),'Hz',tone,
              'max dB',max(abs(x['level'])for x in tests.values()),'min cosine',min(x['timbre']for x in tests.values()),
              'worst null',max(x['delta']for x in tests.values()),flush=True)
        return summary

if __name__=='__main__':
    if sys.argv[1:]==['--diagnose']:
        for mode in ('edits','native','all'):
            print(mode,flush=True)
            exercise('BleedThrough',['Low Tide'],TEMP/'Variants'/mode,mode=mode)
    else:
        group=chain_map()
        for tag in sys.argv[1:] or list(group):
            exercise(tag,group[tag])
