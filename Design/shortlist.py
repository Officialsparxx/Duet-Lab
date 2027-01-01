"""Preselection of the audition pool, before registering the additional instruments.
Track family identity and voice reuse as well as the sound of the recorded keys.
"""
from render import *
from collections import Counter

END={'floor','bass','rub'}
SMALL={'chop','mallet','chink','pluck','stab'}
TOUCH=SMALL|{'scoop','pluck2','felt','tine','bell','bite'}
BODY={'organ','vowel','slide','chip','smooth','big','brass','breath','strings','scorch'}
PAD={'wash','swell','bed','veil'}
STEP={'clock','coil','turn'}
ODD={'mirror','splinter','reverse'}
def distance(x,y):
    x=x.astype('f')
    y=y.astype('f')
    return np.sqrt(np.maximum((x*x).sum(1)[:,None]+(y*y).sum(1)-2*(x@y.T),0))
def store_dist(tag):
    mat=np.load(QA/(tag+'-features.npy'))
    d=distance(mat,np.concatenate((mat,np.load(QA/'stock-features.npy'))))
    np.fill_diagonal(d,10)
    np.save(QA/(tag+'-dist.npy'),d)
    return d

def reasons(c,f,a):
    if f['loud'] < -34.3 or f['peak']<-29.9:return 'faint'
    if f['mono'] < -2.42 or abs(f['balance'])>2.11:return 'image'
    if f['fizz']>-21 or f['upper']>-10.8 or f['centroid']>2360:return 'harsh'
    if a['active']<.092:return 'blip'
    if c in END:
        if a['core']<.741 or f['centroid']>778 or a['residue']>.142:return 'floor'
    if c!='splinter' and (a['core']<(.24 if c in ODD or c in ('veil','chink','bell')else .369) or a['residue']>.527):return 'key'
    if c in PAD and (a['hold']<.146 or f['width']>-.155):return 'short or narrow'
    if c in BODY and (a['hold']<.046 or a['front']>.81 and a['decay']<.019):return 'short'
    if c in SMALL and (a['hold']>.061 or a['peakAt']>.168 or a['onset']<.179):return 'contact'
    if c in ('tine','felt','pluck2','bell') and (a['peakAt']>.211 or a['hold']>.307 or a['decay']<.033):return 'keys'
    if c not in SMALL|END and f['width']>-.027 and a['change']<.162:return 'static'
    if c not in END and a['harmonic1']>.957:return 'plain'
    if c in BODY|PAD and a['change']<.15 and a['residue']<.002 and a['mid']>.293:return 'horn'
    if c in BODY|PAD and f['width']>-.118 and a['change']<.201:return 'thin sustain'
    if c in STEP and a['hold']<.037:return 'stops'
    if c in ('felt','smooth','bed') and f['centroid']>939:return 'bright'
    if c in ('scoop','slide','vowel','scorch','chip') and a['change']<.142:return 'movement'
    return ''

def desirability(c,f,a,legacy):
    # Larger distance helps, but does not make noise or poor tuning desirable.
    air=min(.71,-f['width']*.77)
    impact=min(1.,a['onset']+.36*a['front'])
    motion=min(1.,a['change']/.274)
    contrast=min(1.,a['color']/.434)
    q=.83*motion+.52*air+.28*contrast+.79*min(1.,legacy/.69)
    q-=.113*abs(f['balance'])+.043*max(0,-28-f['loud'])+.039*max(0,f['upper']+19)
    if c in PAD:
        q+=.31*a['hold']+.3*air+.237*min(1.,a['peakAt']/.831)
    if c in TOUCH:
        q+=.39*impact+.041*f['crest']+.26*min(1.,a['residue']/.082)
    if c in STEP:
        q+=.209*min(1.,f['flux']/.094)
    if c in END:
        q+=.48*a['harmonic1']-.39*air
    if c in BODY | PAD and c not in ('brass','organ','big','scorch'):
        q-=.455*min(1.,a['mid']/.526)
    return q

def pool(tag='deck',limit=.443,old_limit=.392,log=True,review=()):
    deck=read(QA/(tag+'.json'))
    features=read(QA/(tag+'-features.json'))
    shape=read(QA/(tag+'-accents.json'))
    where=QA/(tag+'-dist.npy')
    dist=np.load(where) if where.exists()else store_dist(tag)
    ids=list(deck)
    count=len(ids)
    assert dist.shape==(count,count+len(stock()))
    d0=dist[:,count:].min(1)
    record=[deck[k] for k in ids]
    source=lambda i:record[i]['meta'].get('a','solo'+str(i))
    group=lambda i:record[i]['capsule']
    rank=Counter(); rejected=Counter()
    pinned=[]; slots={}
    for i,k in enumerate(ids):
        c=group(i)
        if c=='Solos':
            pinned.append(i);continue
        f,a=features[k],shape[k]
        reason=reasons(c,f,a)
        if k in review:reason='ear'
        if reason:
            rejected[reason]+=1
            continue
        if d0[i]<old_limit-(.044 if c in ('big','brass','strings')else 0):
            rejected['stock']+=1
            continue
        rank[i]=desirability(c,f,a,d0[i])
        slots.setdefault(c,[]).append(i)
    chosen=list(pinned)
    usage=Counter()
    shadow=Counter()
    counts=Counter()
    # Round robin a small number of the strongest representatives across gestures
    # before filling less populated timbre regions.
    for turn in range(62):
        before=len(chosen)
        for c in sorted(slots,key=lambda g:len(slots[g])):
            cap=({'floor':7,'rub':19,'bass':19,'organ':15,'brass':18,'chip':24,
                  'scorch':21,'splinter':23,'mirror':33,'chink':25,'mallet':32,
                  'bell':32,'clock':27,'coil':29,'turn':28,'swell':32,'wash':32,
                  'chop':35,'reverse':33,'veil':31,'pluck':26,'slide':28}.get(c,27))
            if counts[c]>=cap:continue
            options=slots[c]
            if not options:continue
            vals=dist[np.ix_(options,chosen)]
            near=vals.min(1)
            same=np.array([group(j)==c for j in chosen])
            siblings=vals[:,same].min(1) if same.any() else np.full(len(options),10.)
            # Same front engine has to earn more separation than a new pairing.
            best=-1;high=-100.
            remove=set()
            for i,u,v,w in zip(options,near,siblings,vals):
                src=source(i);back=record[i]['meta']['b']
                if (u<limit or v<limit+.064 or usage[src]>=10 or shadow[back]>=16 or
                    any(source(chosen[h])==src for h in np.flatnonzero(w<limit+.099))):
                    remove.add(i);continue
                score=rank[i]+2.47*min(u,.734)+.431*min(v,.848)-.117*usage[src]-.036*shadow[back]
                if score>high:
                    high=score;best=i
            if best>=0:
                chosen.append(best)
                usage[source(best)]+=1
                shadow[record[best]['meta']['b']]+=1
                counts[c]+=1
                remove.add(best)
            slots[c]=[v for v in options if v not in remove]
        if len(chosen)==before: break
    if log:
        print('passing initial filters',len(rank),'kept in shortlist',len(chosen))
        print('reasons',dict(rejected))
        print(' '.join(k+' '+str(v) for k,v in sorted(counts.items())))
        chosen_dist=dist[np.ix_(chosen,chosen)].min(axis=1)
        print('nearest selected',np.percentile(chosen_dist,[0,10,50,90,100]).round(3))
        print('nearest stock',np.percentile(d0[chosen],[0,10,50,90,100]).round(3))
    return [ids[i] for i in chosen]
if __name__=='__main__':
    take=pool(limit=float(sys.argv[1])if len(sys.argv)>1 else .443)
    save(QA/'shortlist.json',take)
