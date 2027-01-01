"""Audition dynamics, controller response, registers and simultaneous key load."""
from motion import *
from collections import Counter
import argparse
PRACTICE=TEMP/'touch'
LONG={'Voices','Strings','Pads','Dark beds','Textures','Flutter','Transitions','Pulses','Stretched','Stacks'}
BASS={'Bass','Subs'}
def playing(c):
    b=c['family'] in BASS
    long=c['family'] in LONG
    k=c['focus']
    lo=max(29,k-12) if b else k-12
    hi=k+12
    mono=c['patch']['values'].get('playMode',0)!=0
    length=3.19 if long else 2.37 if b else 1.82
    tail=1.528 if long else 1.36 if c['family'] in ('Picked','Bells','Keys','Muted keys') else .926
    # Exactly one simultaneous key cluster for a headroom check on poly patches.
    # No authored phrase. A mono patch is hit on its own, at maximum velocity.
    batch=[k] if mono else [k-12,k-5,k,k+3,k+12]
    return {
      'focus':note(k,108,length,tail),
      'wheel':note(k,108,length,tail,127),
      'soft':note(k,53,length*.743,tail),
      'low':note(lo,114,1.613,.642),
      'high':note(hi,114,1.399,.781),
      'load':note(k,127,1.978 if long else 1.236,.714,127,keys=batch),
    }
def tests(tag,bank,workers=3):
    folder=PRACTICE
    jobs=[]
    for k,c in bank.items():
        p=local(c['patch'],TEMP/'SourceKit')
        for attr,ev in playing(c).items():
            jobs.append((k+'_'+attr,p,ev))
    run(jobs,folder,'trial-'+tag,threads=workers,chunk=54)
def quality(arg):
    k,c=arg
    tests=playing(c)
    clips={kind:audio(PRACTICE/(k+'_'+kind))for kind in tests}
    qa={key:check(x) for key,x in clips.items()}
    accent_=accent(clips['focus'],c['focus'])
    x=clips['focus']
    w=clips['wheel']
    qa['key']=accent_
    qa['wheelDiff']=float(db(rms(x-w)/max(rms(x),.0000001)))
    if c['family'] in BASS:
        low=sg.sosfilt(sg.butter(6,112.,fs=SR,output='sos'),x,axis=-1)
        qa['lowMono']=round(width(low),3)
        qa['fund']=round(float(db(rms(low)/max(rms(x),.0000001))),3)
    return k,qa
def stats(tag,bank,workers=3):
    with ProcessPoolExecutor(max_workers=workers)as group:
        rows=dict(group.map(quality,list(bank.items()),chunksize=4))
    save(QA/('trial-'+tag+'.json'),rows)
    for feature,fn in [
        ('quietest',lambda q:min(q[k]['loud'] for k in ('focus','high','low'))),
        ('mono',lambda q:min(q[k]['mono'] for k in ('focus','high','low','wheel'))),
        ('balance',lambda q:max(abs(q[k]['balance']) for k in ('focus','low','wheel','high'))),
        ('wheel',lambda q:q['wheelDiff']),
        ('soft',lambda q:q['soft']['loud']-q['focus']['loud']),
        ('max load',lambda q:q['load']['peak'])]:
        print(feature,' '.join(str(round(v,2))for v in np.percentile([fn(t)for t in rows.values()],[0,1,5,25,50,75,95,99,100])))
    return rows
def subset(tag):
    if tag=='deck':
        db=read(QA/'deck.json')
        return {k:db[k] for k in read(QA/'shortlist.json')}
    if tag=='contrast':
        db=read(QA/'contrast.json')
        return {k:db[k] for k in read(QA/'extras.json')}
    raise ValueError(tag)
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('tag')
    cli.add_argument('--check',action='store_true')
    cli.add_argument('--workers',type=int,default=3)
    opts=cli.parse_args()
    data=subset(opts.tag)
    if not opts.check:tests(opts.tag,data,opts.workers)
    stats(opts.tag,data,opts.workers)
