"""Compare new, project-reopened and preset-reloaded copies of a single effect.

Drive every path with the same isolated studio input, test tone and broadband
noise. The fresh repeat helps distinguish modulation from a recall error.
"""
from recall import *
from copy import deepcopy


def probes(tag):
    first = chain_map()[tag][0]
    x, _, _, _, _ = take(tag, first)
    t = np.arange(2*SR)/SR
    env = np.minimum(1, t/.002) * np.clip((1.65-t)*16., 0, 1)
    tone = (np.sin(220*2*np.pi*t)*.063*env).astype('f')
    noise = np.random.default_rng(131).normal(0,.075,(2,len(t)))*env
    return {first:x, 'tone':np.stack([tone,tone]), 'noise':noise}


def single_slot(tag, index, change=None, variant='', host=RACK, *, quick=False):
    path = ARCHIVE/tag
    fx = deepcopy(read(path/'recipe.json')[index])
    if change:
        fx['controls'].update(change)
    key = tag+str(index)+variant
    dest = TEMP/'FxCheck'/key
    dest.mkdir(exist_ok=True,parents=True)
    inputs = probes(tag)
    with tempfile.TemporaryDirectory(dir=dest,prefix='slot-') as tmp:
        job = Path(tmp)
        rack = job/'Duet Lab/Rack'
        single(CAT,rack/'catalog.xml')
        passes=[]
        plan = ('Fresh','Reopen') if quick else ('Fresh','Repeat','Preset','Reopen')
        for code in plan:
            files=[]
            for n,x in enumerate(inputs.values()):
                ident=code+str(n)
                y=np.pad(x, ((0,0),(round(SR*.32),round(SR*.6))))
                np.ascontiguousarray(y,dtype='<f4').tofile(job/(ident+'.dry'))
                files.append(dict(id=ident,bpm=144.))
            passes.append(dict(id=code, recall='Fresh' if code=='Preset' else '',
                               save=not quick and code=='Fresh', capture=code=='Fresh', reopen=code=='Reopen',
                               files=files,fx=[fx]))
        ticket=job/'ticket.json'
        save(ticket,dict(passes=passes))
        with (dest/'print.log').open('wb') as log:
            proc=sp.run([str(EXE),str(host),'--print',str(ticket)],env=dict(os.environ,LOCALAPPDATA=tmp),
                        stdout=log,stderr=sp.STDOUT,timeout=265,creationflags=sp.CREATE_NO_WINDOW)
        if proc.returncode:
            raise ValueError((key,(dest/'print.log').read_text(errors='replace')[-300:]))
        summary = {}
        for code in plan:
            row=read(job/(code+'.json'))['slots'][0]
            if row['name']!=fx['name'] or row.get('bypass',False):
                raise ValueError('Wrong slot')
            data=[]
            for n,name in enumerate(inputs):
                y=np.fromfile(job/(code+str(n)+'.wet'),'<f4').reshape(2,-1)
                if not np.isfinite(y).all() or peak(y)<1.e-6:
                    raise ValueError((key,name))
                data.append(y)
            if code=='Fresh':
                baseline=data
                expected=row['parameters']
                if variant:
                    cmpdir=TEMP/'FxCheck'/(tag+str(index))
                    if (cmpdir/'0.npy').exists():
                        summary['original']=dict(controls={},tests={n:flux(np.load(cmpdir/(str(i)+'.npy')),y)
                                      for i,(n,y) in enumerate(zip(inputs,data,strict=True))})
                else:
                    for i,y in enumerate(data):np.save(dest/(str(i)+'.npy'),y)
                continue
            delta = {p['name']:[p['display'],q['display']] for p,q in zip(expected,row['parameters'],strict=True)
                     if abs(p['value']-q['value'])>.001}
            info = {n:flux(a,b) for n,a,b in zip(inputs,baseline,data,strict=True)}
            summary[code] = dict(controls=delta, tests=info)
        save(dest/'checks.json',dict(edit=fx,results=summary,values=expected))
        report = ' '.join(k+' '+str([m['level'] for m in v['tests'].values()])+' ctrl '+str(len(v['controls']))
                          for k,v in summary.items())
        print(key,fx['name'],report,flush=True)


if __name__=='__main__':
    for target in sys.argv[1:] or ['Brownstone1','GroundFloor0','GroundFloor1','Brownstone2','Brownstone0']:
        single_slot(target[:-1],int(target[-1]))
