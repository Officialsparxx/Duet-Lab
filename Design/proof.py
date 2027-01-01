"""Exercise a deployed Duet install and compare it to a packaged copy.

The working 0.7.0 uses the user folder. For 0.7.1 use the actual exported
factory catalog and never resolve the embedded samples on the filesystem.
"""
from trial import playing, PRACTICE
from render import *
from listen import peak, db, rms, amp
from deposit import HOME, LIB
from collections import Counter
import argparse

def collection():
    data=read(ROOT/'Factory/Wildcards.json')
    out={}
    for row in data:
        name=row['title']+'.json'
        p=read(PROGRAMS/'Wildcards'/row['family']/name)
        out[row['id']]=dict(row,patch=p,focus=row['pitch'])
    if len(out)!=len(data):raise ValueError('Duplicate id')
    return out

def exported(root):
    files=sorted((root/'Synth').glob('*.json'))
    byname={}
    for f in files:
        p=read(f)
        if p['name'] in byname:raise ValueError(f)
        byname[p['name']]=p
    if not byname:raise ValueError(f'Empty {root}')
    print('Synth count',len(byname),flush=True)
    return byname

def user_patch(c):
    p=read(HOME/'Wildcards'/c['family']/(c['title']+'.json'))
    if p!=local(c['patch'],LIB):raise ValueError('Local copy changed '+c['title'])
    return p

def response(c):
    ev=playing(c)
    if c['family']=='Cycles':
        ev['repeat']=note(c['focus'],105,.147,.824,repeat=4,stride=.418)
    elif c['family']=='Switches':
        ev['body']=note(c['focus'],83,1.716,.932)
    return ev

def new_jobs(pack,lookup):
    for k,c in pack.items():
        p=user_patch(c) if lookup is None else lookup[c['patch']['name']]
        for kind,ev in response(c).items():
            yield k+'_'+kind,p,ev

def compare(x,y):
    if x.shape!=y.shape:raise ValueError('Render lengths differ')
    delta=x-y
    return round(float(db(peak(delta))),3),round(float(db(rms(delta)/max(1.e-10,rms(y)))),3)

def validate(bank,folder,tag,reference):
    byid={}; misses=[]
    for k,c in bank.items():
        row={}
        for kind in response(c):
            name=k+'_'+kind
            x=audio(folder/name)
            if not np.isfinite(x).all():raise ValueError(name)
            p=round(float(db(peak(x))),3)
            if p>=-1.5 or p<-68:misses.append((name,p))
            if reference is not None:
                baseline=audio(reference/name)
            elif kind in ('repeat','body'):
                row[kind]=[p,None,None];continue
            else:
                baseline=audio(PRACTICE/name)*amp(c['patch']['values'].get('output',0))
            row[kind]=[p,*compare(x,baseline)]
        byid[k]=row
    save(QA/(tag+'.json'),byid)
    values=[(k,kind,*q)for k,row in byid.items()for kind,q in row.items()]
    print(tag,len(byid),'programs',len(values),'tests')
    print('Peak range',min(a[2]for a in values),max(a[2]for a in values))
    print('Peak by test', {k:max(a[2]for a in values if a[1]==k)for k in sorted({a[1]for a in values})})
    diff=[x for x in values if x[3]!=None]
    print('Worst absolute difference',max(q[3]for q in diff),'dBFS')
    failed=[q for q in diff if q[4]>-63 and q[3]>-85]
    print('Above comparison threshold',len(failed),sorted(failed,key=lambda q:-q[4])[:7])
    if misses:raise ValueError(('Level check',misses[:20]))
    if failed:raise ValueError('Mismatch between captures')

def earlier(lookup,plugin,threads,skip):
    old=stock()
    jobs=[]
    for i,p in enumerate(old):
        new=dict(lookup[p['name']])
        # Match the old collection's host-clock setting.
        new['values']=dict(new['values'],clock=p['values'].get('clock',0))
        jobs.append((f'o{i:04d}',new,standard()))
    out=run(jobs,TEMP/'restore-old','restore-old',plugin=plugin,threads=threads,chunk=108,skip=skip)
    delta={n:compare(audio(out/n),audio(TEMP/'old'/n))for n,_,_ in jobs}
    save(QA/'restore-old.json',delta)
    bad=[(int(n[1:]),p,q) for n,(p,q) in delta.items() if q>-63 and p>-85]
    print('Prior',len(delta),'largest sample error in dBFS',max(x[0]for x in delta.values()),'changed',len(bad))
    if bad:raise ValueError([(old[i]['name'],p,q)for i,p,q in bad[:8]])

if __name__=='__main__':
    opts=argparse.ArgumentParser()
    opts.add_argument('test',choices=['user','factory','legacy','maps'])
    opts.add_argument('--plugin',type=Path,default=PLUGIN)
    opts.add_argument('--bank',type=Path,default=QA/'stock071')
    opts.add_argument('--threads',type=int,default=3)
    opts.add_argument('--resume',action='store_true')
    a=opts.parse_args()
    print(a.test,a.plugin,digest(a.plugin),flush=True)
    pack=collection()
    if a.test=='maps':
        from changes import verify
        verify({k:c for k,c in read(QA/'changes.json').items() if k in pack},embedded=1,plugin=a.plugin)
    elif a.test=='legacy':earlier(exported(a.bank),a.plugin,a.threads,a.resume)
    else:
        user=a.test=='user'
        lookup=None if user else exported(a.bank)
        jobs=list(new_jobs(pack,lookup))
        folder=TEMP/('deployed' if user else 'embedded')
        tag='proof-'+a.test
        run(jobs,folder,tag,plugin=a.plugin,threads=a.threads,chunk=96,skip=a.resume)
        validate(pack,folder,tag,None if user else TEMP/'deployed')
