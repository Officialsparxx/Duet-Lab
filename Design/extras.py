"""Integrate the sampler gestures. Use the accepted synths as other neighbors."""
from shortlist import *
ALSO={
 'lamps':'felt','levers':'chop','chime':'bell','touch':'mallet','flutter':'turn',
 'crush':'bite','spin':'splinter','aloft':'wash','choir':'vowel','wait':'mirror',
 'drip':'turn','billow':'bed','relic':'slide','stamp':'stab'}
def shortlist(limit=.439):
    deck=read(QA/'contrast.json')
    keys=list(deck)
    features=read(QA/'contrast-features.json')
    shape=read(QA/'contrast-accents.json')
    v=np.load(QA/'contrast-features.npy')
    earlier=read(QA/'shortlist.json')
    earlier=np.load(QA/'deck-features.npy')[[int(k[1:])for k in earlier]]
    legacy=np.load(QA/'stock-features.npy')
    d0=distance(v,legacy).min(1)
    d1=distance(v,earlier).min(1)
    d2=distance(v,v)
    np.fill_diagonal(d2,10)
    fixed=[i for i,k in enumerate(deck)if deck[k]['capsule']=='Touch']
    print('signatures close',[(keys[i],round(float(d1[i]),3)) for i in fixed if d1[i]<.405])
    available={}
    score={}
    for i,k in enumerate(deck):
        c=deck[k]['capsule']
        if c=='Touch':continue
        f=features[k];a=shape[k]
        g=ALSO[c]
        if reasons(g,f,a):continue
        if d0[i]<.407 or d1[i]<limit:continue
        if c=='spin' and a['residue']<.16:continue
        if c in ('aloft','billow','flutter','choir') and a['hold']<.093:continue
        available.setdefault(c,[]).append(i)
        score[i]=desirability(g,f,a,d0[i])+.651*min(.745,d1[i])
    print('possible',sum(map(len,available.values())))
    picked=list(fixed)
    rows=list(deck.values())
    count=Counter()
    main=Counter()
    back=Counter()
    for j in range(33):
        for c,options in available.items():
            if count[c]>=({'spin':16,'chime':31,'drip':22,'stamp':19,'levers':29,'wait':25,'choir':17}.get(c,27)): continue
            if not options:continue
            best=-1;bestval=-1;dropped=set()
            for i in options:
                h=rows[i]['meta']['a']
                b=rows[i]['meta']['b']
                d=d2[i,picked]
                if d.min()<limit or main[h]>=13 or back[b]>=8:
                    dropped.add(i);continue
                if any(rows[picked[z]]['capsule']==c and d[z]<limit+.059 or
                       rows[picked[z]]['meta']['a']==h for z in np.flatnonzero(d<limit+.105)):
                    dropped.add(i);continue
                v=score[i]+1.8*min(.751,d.min())-.105*main[h]-.083*back[b]
                if v>bestval:
                    bestval=v;best=i
            if best>=0:
                dropped.add(best);picked.append(best);count[c]+=1
                main[rows[best]['meta']['a']]+=1
                back[rows[best]['meta']['b']]+=1
            available[c]=[i for i in options if i not in dropped]
    print('kept',len(picked),dict(count))
    print('nearest',np.percentile(np.minimum(d1[picked],d2[np.ix_(picked,picked)].min(1)),[0,5,10,50,90]).round(3))
    save(QA/'extras.json',[keys[i]for i in picked])
if __name__=='__main__':shortlist()
