"""Render isolated keys, wheel / touch variations and stress checks on Duet VST3."""
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[v]='1'
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json, struct, subprocess as sp, sys, hashlib, itertools, math
import numpy as np
from preset_file import preset

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
QA=ROOT/'qa'
SOUND=ROOT/'Factory/Audio'
PROGRAMS=ROOT/'Factory/Programs'
PLUGIN=Path(os.environ['CommonProgramFiles'])/'VST3/Duet Synth.vst3'
HOST=ROOT/'rack/tests/build/DuetPrint.exe'
BANK=QA/'stock07'
TEMP=Path(os.environ.get('DUET_WORK',str(ROOT/'work')))
SR=48000
def read(f):return json.loads(Path(f).read_text(encoding='utf-8-sig'))
def save(f,data):
    f=Path(f); f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def digest(f):
    with Path(f).open('rb') as src:return hashlib.file_digest(src,"sha256").hexdigest()
def local(p,base=SOUND):
    """Resolve only curated asset paths for 0.7.0 playback."""
    p=dict(p)
    for k in ('oneShotFile','grainFile','grainFileB','sampleMap','sampleMapB'):
        if p.get(k,'').startswith('factory:'):
            name=p[k][8:]
            f=(base/name).resolve(strict=True)
            if not f.is_relative_to(base.resolve()):raise ValueError(f)
            p[k]=str(f)
    return p
def note(key=60,vel=110,hold=1.25,tail=.65,wheel=0,*,keys=None,rate=SR,block=512,bpm=144.,change=0.,bpm2=144.,cc=(),repeat=1,stride=.22):
    keys=keys if keys is not None else [key]
    events=[[0,176,1,wheel]]+[[round(a*rate),176,1,v] for a,v in cc]
    for r in range(repeat):
        start=r*stride
        for i,k in enumerate(keys):
            at=round(start*rate)
            events.extend([[at,144,k,vel],[at+round(hold*rate),128,k,0]])
    return dict(rate=rate,block=block,tempo=bpm,ppq=0.,change=round(change*rate),bpm2=bpm2,
                samples=round((hold+tail+stride*(repeat-1))*rate),events=sorted(events,key=lambda e:e[0]))
def run(joblist,out,tag,plugin=PLUGIN,host=HOST,threads=4,chunk=72,skip=False,verify=True):
    if not Path(host).exists():raise FileNotFoundError(str(host))
    out.mkdir(parents=True,exist_ok=True)
    cfg=QA/'jobs'/tag
    cfg.mkdir(parents=True,exist_ok=True)
    items=[]; duplicate=set()
    for name,p,ev in joblist:
        if name in duplicate:raise KeyError(name)
        duplicate.add(name)
        f=out/(name+'.f32')
        if f.exists():
            if skip and f.stat().st_size==8*ev['samples']:continue
            if not (f.parent==out and name.isascii() and name.replace('_','').replace('-','').isalnum()):raise ValueError(name)
            f.unlink()
        if isinstance(p,dict):
            blob=preset(p)
            pf=cfg/(hashlib.sha256(blob).hexdigest()[:24]+'.vstpreset')
            if not pf.is_file() or pf.read_bytes()!=blob:pf.write_bytes(blob)
        else: pf=p
        items.append(dict(ev,id=name,preset=str(pf.resolve())))
    def once(pair):
        i,batch=pair
        dest=cfg/f'batch{i:04d}.json'
        save(dest,dict(plugin=str(plugin),output=str(out),jobs=batch))
        log=dest.with_suffix('.log')
        with log.open('wb')as fo:
            proc=sp.run([str(host),str(dest)],stdout=fo,stderr=sp.STDOUT,timeout=600,creationflags=sp.CREATE_NO_WINDOW)
        if proc.returncode:raise RuntimeError(f'{proc.returncode} {log}: {log.read_text(errors="replace")[-480:]}')
        if verify:
            for job in batch:
                x=audio(out/job['id'])
                if x.shape!=(2,job['samples']) or not np.isfinite(x).all():
                    raise ValueError(job['id'])
        return len(batch)
    n=0
    with ThreadPoolExecutor(max_workers=threads) as pool:
        for count in pool.map(once,enumerate(itertools.batched(items,chunk))):
            n+=count
            if n==len(items) or n%(chunk*4)==0:print(tag,n,'/',len(items),flush=True)
    return out
def audio(stem):
    return np.fromfile(Path(str(stem)+'.f32'),dtype='<f4').reshape(2,-1)
def stock():
    cache=QA/'previous.json'
    if cache.is_file():return read(cache)
    defaults={s['id']:s['default'] for s in read(BANK/'Schemas/Synth.json')}
    def shrink(p):
        v=p['values']
        p=dict(p,values={k:v[k]for k in v if abs(v[k]-defaults[k])>.000001})
        p['values']['clock']=0
        return p
    old=[shrink(read(f))for f in sorted((BANK/'Synth').glob('*.json'))]
    old.extend(read(f)for f in sorted(PROGRAMS.rglob('*.json'))if 'Wildcards' not in f.parts)
    assert len({p['name']for p in old})==len(old)
    save(cache,old)
    return old
def standard(key=60):
    return note(key=key,vel=108,hold=1.32,tail=.62)
if __name__=='__main__':
    old=stock()
    if 'test' in sys.argv:
        tasks=[(f'p{i}',local(p),standard())for i,p in enumerate(old[-9:])]
        run(tasks,QA/'quick','quick',threads=1)
        for nm,p,ev in tasks:
            x=audio(QA/'quick'/nm)
            print(nm,p['name'],round(np.max(abs(x)).item(),4))
    if 'stock' in sys.argv:
        tasks=[(f'o{i:04d}',local(p),standard()) for i,p in enumerate(old)]
        run(tasks,TEMP/'old','stock',threads=4,chunk=96,skip=True)
