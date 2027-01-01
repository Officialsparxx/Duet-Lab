"""Preserve editable dry inputs, real stereo prints and local Rack presets.

The factory build never reads vendor state. This local desk is optional and
requires the same licensed plug-ins to make a new print.
"""
from render import *
from deposit import DESK, create, no_link, single
from outboard import RACK, EXE, ARCHIVE, CAT
from listen import peak, db, rms, check
from recycle import POST, REELS, sculpt
from collections import defaultdict
import re, tempfile, shutil, io
import soundfile as sf

RAW=TEMP/'Raw'
WET=TEMP/'Reamped'
SPOOL=TEMP/'Recall'
DRY=Path(os.environ.get('DUET_STUDIO',str(DESK/'Studio')))
LOCAL=CAT.parent/'presets/effect'
SECOND={item[0]:i for i,item in enumerate(REELS)}
LABELS={n:POST[i%len(POST)][0] for n,i in SECOND.items()}
SHOTS={'NegativeSpace','Fireworks','TrapDoor'}
def chain_title(name):
    return 'Wildcards - '+re.sub('([A-Z])',r' \1',name).strip()

def take(tag,name):
    if name in SECOND:
        f=SPOOL/'recycle'/(name+'.npy')
        if not f.is_file():
            f.parent.mkdir(parents=True,exist_ok=True)
            np.save(f,sculpt(SECOND[name]).astype('f'))
        return np.load(f),None,.23,.63,'060-0'
    path=WET/tag/name
    key='036' if tag in ('StreetLamp','Floorboards') else '060'
    f=sorted(path.glob(key+'-*.npy'))[-1]
    x=np.load(RAW/name/f.name)*(1 if tag in SHOTS else .72)
    y=np.load(f)
    if x.shape[1]>y.shape[1]:raise ValueError(name)
    return x,y,.314 if tag in SHOTS else .31,(y.shape[1]-x.shape[1])/SR,f.stem

def chain_map():
    group=defaultdict(list)
    for x in sorted(WET.iterdir()):
        if x.is_dir():group[x.name].extend(sorted(f.name for f in x.iterdir() if f.is_dir()))
    for name,tag in LABELS.items():group[tag].append(name)
    if len(group)!=25 or sum(map(len,group.values()))!=99:raise ValueError('Incomplete prints')
    return group

def recall(tag,names):
    path=ARCHIVE/tag
    fx=read(path/'recipe.json')
    info=read(path/'report.json')
    label=chain_title(tag)
    chain=path/(tag+'.duetrack')
    if not chain.is_file():raise FileNotFoundError(chain)
    dry={n:take(tag,n)for n in names}
    target=SPOOL/tag
    target.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SPOOL,prefix='host-')as tmp:
        job=Path(tmp)
        rack=job/'Duet Lab/Rack'
        dest=rack/'presets/effect'
        dest.mkdir(parents=True)
        single(CAT,rack/'catalog.xml')
        single(chain,dest/(label+'.duetrack'))
        files=[]
        for j,(name,(x,_,pre,post,_))in enumerate(dry.items()):
            ident='a'+str(j)
            a=np.pad(x,((0,0),(round(SR*pre),round(SR*post))))
            np.ascontiguousarray(a,dtype='<f4').tofile(job/(ident+'.dry'))
            files.append(dict(id=ident,bpm=144.))
        ticket=job/'ticket.json'
        save(ticket,dict(passes=[dict(id=tag,recall=label,files=files,fx=fx)]))
        with (target/'recall.log').open('wb')as log:
            proc=sp.run([str(EXE),str(RACK),'--print',str(ticket)],env=dict(os.environ,LOCALAPPDATA=tmp),
                        stdout=log,stderr=sp.STDOUT,timeout=200,creationflags=sp.CREATE_NO_WINDOW)
        if proc.returncode:raise ValueError((tag,(target/'recall.log').read_text(errors='replace')[-230:]))
        report=read(job/(tag+'.json'))
        delta=[]
        for ui,orig in zip(report['slots'],info['slots']):
            if ui['name']!=orig['name'] or ui.get('bypass',False):raise ValueError('Failed restore '+tag)
            old={z['id']:z for z in orig['parameters']}
            for p in ui['parameters']:
                prior=old[p['id']]
                if abs(p['value']-prior['value'])>.001:
                    delta.append([ui['name'],p['name'],prior['display'],p['display'],p['value']-prior['value']])
        if report['compensatedSamples']!=info['latency']:raise ValueError('Different latency '+tag)
        tests={}
        for j,(name,(x,printed,pre,post,key))in enumerate(dry.items()):
            y=np.fromfile(job/f'a{j}.wet','<f4').reshape(2,-1)[:,round(pre*SR):]
            x=np.pad(x,((0,0),(0,y.shape[1]-x.shape[1])))
            if y.shape!=x.shape or not np.isfinite(y).all() or peak(y)<1.e-5:raise ValueError(name)
            diff=rms(y-x)/rms(x)
            if diff<.0003:raise ValueError('No effect '+name)
            if printed is not None:
                tests[name]=dict(change=round(diff,5),level=round(float(db(rms(y)/rms(printed))),3),
                                 relative=round(float(db(rms(y-printed)/rms(printed))),3))
            else:tests[name]=dict(change=round(diff,5))
            np.save(target/(name+'.npy'),y)
        state=dict(name=tag,sha=digest(chain),latency=info['latency'],parameterDifferences=delta,comparisons=tests)
        save(target/'check.json',state)
        print(tag,'tested',len(tests),'changed controls',len(delta),'max abs level change',max(abs(t.get('level',0)) for t in tests.values()),flush=True)

def write_wave(f,x):
    # Float avoids quantizing the original source or clipping above 0 dBFS.
    if not f.exists():
        buf=io.BytesIO()
        sf.write(buf,x.T,SR,format='WAV',subtype='FLOAT')
        create(f,buf.getvalue())
    y,rate=sf.read(f,always_2d=True,dtype='float32')
    if rate!=SR or not np.array_equal(x.astype('f'),y.T):raise ValueError(f)

def retain_all(group):
    amount=0
    for tag,names in group.items():
        for name in names:
            if name in SECOND:continue
            for f in sorted((RAW/name).glob('*.npy')):
                x=np.load(f)*(1 if tag in SHOTS else .72)
                write_wave(DRY/'All inputs'/name/(f.stem+'.wav'),x)
                amount+=1
    if amount!=825:raise ValueError(amount)
    print('Dry takes preserved',amount,flush=True)

def deliver(group,install=False):
    rows=[]
    for tag,names in group.items():
        path=ARCHIVE/tag
        restored=TEMP/'Ready'/tag
        chain=restored/(tag+'.duetrack')
        fx=read(path/'recipe.json')
        report=read(restored/'check.json')
        if digest(chain)!=report['sha'] or set(names)!=set(report['comparisons']):raise ValueError(tag)
        if report['parameterDifferences'] or abs(report['tone'][0]-report['tone'][1])>2.:
            raise ValueError(('Review controls',tag))
        for name,test in report['comparisons'].items():
            if test['shape']<.90 or test['timbre']<.90 or abs(test['level'])>1.5:
                raise ValueError(('Review recall',tag,name,test))
        label=chain_title(tag)
        from finalchains import validated
        chain,_=validated(tag,names)
        single(chain,DRY/'Chains'/(label+'.duetrack'))
        single(path/'recipe.json',DRY/'Settings'/(label+'.json'))
        for name in names:
            x,y,_,_,key=take(tag,name)
            if y is None:y=np.load(restored/(name+'.npy'))
            row=dict(chain=label,tag=tag,name=name,pitch=int(key[:3]),slots=[f['name'].removesuffix(' Stereo') for f in fx],
                     generation=2 if name in SECOND or tag in SHOTS else 1, latency=report['latency'],
                     recording='new return' if name in SECOND else 'original return')
            for sig,signal in [('Raw',x),('Rack',y)]:
                file=DRY/sig/(name+'.wav')
                write_wave(file,signal)
                m=check(signal)
                row[sig.lower()]=dict(level=m['loud'],peak=m['peak'],duration=round(signal.shape[1]/SR,3))
            rows.append(row)
    if len({r['name'] for r in rows})!=len(rows):raise ValueError('Artist name collision')
    save(QA/'racklist.json',rows)
    create(DRY/'Index.json',json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    if install:
        no_link(LOCAL)
        for tag in group:
            filename=chain_title(tag)+'.duetrack'
            single(DRY/'Chains'/filename,LOCAL/filename)
    print('Desk',DRY,'Pairs',len(rows),'chains',len(group),'effects',len({fx for r in rows for fx in r['slots']}),flush=True)

if __name__=='__main__':
    no_link(DRY)
    group=chain_map()
    if 'test' in sys.argv:
        SPOOL.mkdir(exist_ok=True,parents=True)
        tags=sys.argv[2:] or list(group)
        for tag in tags:recall(tag,group[tag])
    elif 'takes' in sys.argv:retain_all(group)
    else:deliver(group,'install' in sys.argv)
