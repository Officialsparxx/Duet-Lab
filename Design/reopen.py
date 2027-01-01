"""Exercise project save/reopen separately from the Rack 'Recall' action."""
from recall import *
from hashlib import sha256

TAPE = ('Brownstone','Corners','Floorboards','LongPlate','NightBus','TrapDoor')
SWEEP = ('GroundFloor','BleedThrough','BoxRoom','Glacier','SmokeStack','TrapDoor')
MONDO = ('Curl','Fever','Modem','Suede')

def tuned(tag):
    """Preserve audible sweep speed and a stable operating point for live use."""
    base=tape(tag) if tag in TAPE else aligned(tag) if tag=='BleedThrough' else control_state(tag,'fresh')
    root=XML.fromstring(base[8:-1])
    old=XML.fromstring((ARCHIVE/tag/(tag+'.duetrack')).read_bytes()[8:-1])
    rec=read(ARCHIVE/tag/'recipe.json')
    for fx,a,b in zip(rec,old.findall('SLOT'),root.findall('SLOT'),strict=True):
        knobs={p.get('name'):p for p in a.findall('WAVES/P')}
        now={p.get('name'):p for p in b.findall('WAVES/P')}
        if fx['name']=='Enigma Stereo':
            # The two readouts on V10 use different log scales. An old
            # 6 BPM readout can override the rate on project reopen.
            rate=.005*4000.**fx['controls']['Rate']
            tempo=math.log(rate/.01)/math.log(2000.)
            if not 0.<=tempo<=1.:raise ValueError(rate)
            k=knobs['Tempo']
            k.set('v',str(round(tempo,6)))
            b.find('WAVES').append(k)
        if fx['name']=='MondoMod Stereo':
            # MondoMod has two units on one logarithmic control.
            k=knobs['Rate BPM']
            k.set('v',str(fx['controls']['Rate Hz']))
            b.find('WAVES').append(k)
        if fx['name']=='J37 Stereo' and tag in ('GroundFloor','BleedThrough'):
            # At the 811/7.5 ips setting the V10 bias changes the response
            # after reload. Use nominal bias and trim the live variation.
            now['Bias'].set('v','0.0')
            now['Output Level'].set('v','0.475')
    text=XML.tostring(root,encoding='utf-8',xml_declaration=True)
    return base[:4]+struct.pack('<I',len(text))+text+b'\0'

def tape(tag):
    # On Kramer, Record Level and Playback Level are linked in opposite
    # directions by default. The controller can show 0 dB after the native
    # processor has already trimmed playback to compensate for record gain.
    base=control_state(tag,'fresh')
    root=XML.fromstring(base[8:-1])
    original=(ARCHIVE/tag/(tag+'.duetrack')).read_bytes()
    old=XML.fromstring(original[8:-1])
    rec=read(ARCHIVE/tag/'recipe.json')
    count=0
    for fx,a,b in zip(rec,old.findall('SLOT'),root.findall('SLOT'),strict=True):
        if fx['name']!='Kramer Tape Stereo':continue
        knobs={p.get('name'):p for p in a.findall('WAVES/P')}
        if float(knobs['Link I/O'].get('v'))!=1. or 'Playback Level' in fx['controls']:
            raise ValueError('Unexpected gain configuration')
        k=knobs['Playback Level']
        k.set('v',str(round(1.-fx['controls']['Record Level'],6)))
        b.find('WAVES').append(k)
        count+=1
    if count!=1:raise ValueError(tag)
    text=XML.tostring(root,encoding='utf-8',xml_declaration=True)
    return base[:4]+struct.pack('<I',len(text))+text+b'\0'

def aligned(tag):
    # For the two exact-octave shifts only. WaveShell exposes redundant
    # parameters for the same tuning. A subsequent host snapshot stores them
    # all, so initialize their effective values together.
    source=ARCHIVE/tag
    recipe=read(source/'recipe.json')
    original=(source/(tag+'.duetrack')).read_bytes()
    base=control_state(tag,'fresh')
    root=XML.fromstring(base[8:-1])
    old=XML.fromstring(original[8:-1])
    for fx,a,b in zip(recipe,old.findall('SLOT'),root.findall('SLOT'),strict=True):
        if fx['name']!='SoundShifter Pitch Stereo':continue
        target=fx['controls']['PitchSemitones']
        if target not in (0.,1.):raise ValueError(tag)
        for k in a.findall('WAVES/P'):
            if k.get('name')in ('Pitch','PitchInterval'):
                k.set('v',str(target))
                b.find('WAVES').append(k)
    text=XML.tostring(root,encoding='utf-8',xml_declaration=True)
    return base[:4]+struct.pack('<I',len(text))+text+b'\0'
def check_state(tag,method='as-saved',all_inputs=False):
    group=chain_map()
    examples=group[tag]
    names=examples if all_inputs else examples[:1]
    rec=read(ARCHIVE/tag/'recipe.json')
    f=PREPARED/tag/(tag+'.duetrack')
    builders={'aligned':aligned,'tape':tape,'tuned':tuned,'as-saved':lambda tag:f.read_bytes()}
    payload=builders[method](tag)
    dst=TEMP/'Reopen'/method/tag
    dst.mkdir(parents=True,exist_ok=True)
    dry={n:take(tag,n)for n in names}
    seconds=np.arange(SR*2)/SR
    x=np.sin(220*2*np.pi*seconds)*.127*np.minimum(1,seconds/.002)*np.clip((1.25-seconds)*26.,0,1)
    dry['Tone']=(np.broadcast_to(x,(2,len(x))),None,.31,.4,'057-0')
    with tempfile.TemporaryDirectory(dir=dst,prefix='host-')as tmp:
        job=Path(tmp)
        rack=job/'Duet Lab/Rack';folder=rack/'presets/effect'
        folder.mkdir(parents=True)
        single(CAT,rack/'catalog.xml')
        (folder/(tag+'.duetrack')).write_bytes(payload)
        passes=[]
        for op in ['Recall','Host']:
            files=[]
            for j,(name,(x,_,pre,post,_))in enumerate(dry.items()):
                ident=op+str(j)
                a=np.pad(x,((0,0),(round(SR*pre),round(SR*post))))
                np.ascontiguousarray(a,dtype='<f4').tofile(job/(ident+'.dry'))
                files.append(dict(id=ident,bpm=144.))
            passes.append(dict(id=op,recall=tag if op=='Recall' else '',capture=op=='Recall',reopen=op=='Host',files=files,fx=rec))
        ticket=job/'ticket.json'
        save(ticket,dict(passes=passes))
        with (dst/'ab.log').open('wb')as log:
            result=sp.run([str(EXE),str(RACK),'--print',str(ticket)],env=dict(os.environ,LOCALAPPDATA=tmp),
               stdout=log,stderr=sp.STDOUT,timeout=360,creationflags=sp.CREATE_NO_WINDOW)
        if result.returncode:raise ValueError((tag,(dst/'ab.log').read_text(errors='replace')[-240:]))
        before=read(job/'Recall.json')
        after=read(job/'Host.json')
        if before['compensatedSamples']!=after['compensatedSamples']:raise ValueError('Latency mismatch')
        changed=[]
        for ui,restored in zip(before['slots'],after['slots']):
            if ui.get('name','')!=restored.get('name',''):raise ValueError('Slot mismatch')
            for a,b in zip(ui.get('parameters',[]),restored.get('parameters',[]),strict=True):
                if a['id']!=b['id'] or abs(a['value']-b['value'])>.001:changed.append([a['name'],a['value'],b['value']])
        stats={}
        for j,(name,(_,_,pre,_,_))in enumerate(dry.items()):
            def pull(task):
                signal=np.fromfile(job/(task+str(j)+'.wet'),'<f4').reshape(2,-1)[:,round(pre*SR):]
                if peak(signal)<1.e-5 or not np.isfinite(signal).all():raise ValueError('Silent '+name)
                return signal
            a,b=pull('Recall'),pull('Host')
            if name=='Tone':
                tones=(freq(a),freq(b));continue
            stats[name]=flux(a,b)
            stats[name]['manual']=flux(np.load(PREPARED/tag/(name+'.npy')),a)
        save(dst/'comparison.json',dict(tones=tones,results=stats,controls=changed,sha=sha256(payload).hexdigest()))
        (dst/(tag+'.duetrack')).write_bytes(payload)
        print(tag,method,len(stats),'tones',tones,'ctrl',len(changed),'max dB',max(abs(a['level']) for a in stats.values()),
              'min spectrum',min(a['timbre']for a in stats.values()),'vs manual',min(a['manual']['timbre']for a in stats.values()),flush=True)
if __name__=='__main__':
    if '--mondo' in sys.argv:
        for tag in MONDO:
            check_state(tag,'tuned',True)
    elif '--tuned' in sys.argv:
        for tag in SWEEP:
            check_state(tag,'tuned',True)
    elif '--tape' in sys.argv:
        for tag in TAPE:
            check_state(tag,'tape',True)
    elif '--octaves' in sys.argv:
        for tag in ['BleedThrough','Meltwater']:
            check_state(tag)
            check_state(tag,'aligned',True)
    else:
        for tag in sys.argv[1:] or [t for t in chain_map() if t not in ('BleedThrough','Meltwater')]:
            check_state(tag,all_inputs=True)
