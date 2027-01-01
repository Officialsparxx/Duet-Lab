"""Adjust problem patches after a listening pass, then print those cases again."""
from trial import *
from patch import cv,blank,amp as adsr,filt,table,mod,op,compact,mul,env
from copy import deepcopy
BASE=('deck','contrast','changes','flares')
def bankdata(sources=BASE):
    bank={};tests_={};stats_={}
    for tag in sources:
        codes=subset(tag) if tag in ('deck','contrast') else read(QA/(tag+'.json'))
        bank.update(codes)
        tests_.update(read(QA/('trial-'+tag+'.json')))
        stats_.update(read(QA/(tag+'-features.json')))
    return bank,tests_,stats_

def layer(data,b,name,amount):
    v={k:x for k,x in data['patch']['values'].items()if not k.startswith('b_')}
    v.update({'b_'+k:x for k,x in compact({k:x for k,x in b.items()if not k.startswith('_')}).items()})
    data['patch']['values']=v
    for key in ('grainFileB','sampleMapB'):data['patch'].pop(key,None)
    data['patch']['layerName']=name
    v['dualB']=amount
    data['meta']['b']=name
    return v
def wording(c,desc):
    c['text']=desc;c['patch']['description']=c['family']+'. '+desc

def fixes():
    # Preserve earlier recordings for comparison. Edit the layer of the
    # instrument itself rather than introducing a master EQ for the whole bank.
    bank,meters,_=bankdata(BASE[:3])
    replace={}
    for k,c in bank.items():
        settings=c['patch']['values']
        v=deepcopy(settings)
        q=meters[k]
        worst=min(q[key]['mono'] for key in ('focus','wheel','low','high'))
        off=max(abs(q[key]['balance']) for key in ('focus','wheel','low','high'))
        if worst<-2.49 or off>2.71:
            factor=.626 if worst<-3.08 or off>3.62 else .798
            for pre in ('','b_'):
                for target in ('depth','grSpread','spread'):
                    f=pre+target
                    if f in v:v[f]*=factor
                for t in ('C','D','E','F','G','H'):
                    f=pre+'wt'+t+'Pan'
                    if f in v:v[f]*=.694
                for i in range(1,9):
                    route=pre+'mx'+str(i)
                    if v.get(route+'dst')==6:v[route+'amt']*=.655
            for f in ('chorus','delay'):
                if f in v:v[f]*=(.76 if worst<-3.05 else .896)
            if c['capsule']!='spin':
                for f in ['msWidth','b_msWidth']:
                    if f in v:v[f]=min(v[f],91)
        if k=='x00004':
            v.update(b_attack=63,b_cutoff=2324,b_envA=86,b_envAmt=1.744,b_grLevel=.702,b_addLevel=.263,
                     msWidth=104,edge=.612,preDelay=34)
        if k=='x00006':
            v.update(attack=1,cutoff=4639,b_wtCLevel=.207,b_wtDLevel=.37,dualB=.627,edge=.593)
        if k=='y00009':
            v.update(dualB=.513,b_attack=29,b_sustain=.057,b_decay=641,b_cutoff=3127,b_grSize=68,b_grScan=.71)
            v.update(rhDepth=.41,rhRate=3,rhSync=1,rhLength=3,rh01=100,rh02=43,rh03=81,rhSmooth=27,rhGate=78)
            wording(c,'The piano has a loose upstroke and a little triplet flutter. Play detached for just the mechanical front. Wheel opens A and raises the granular return.')
        if k=='y00026':
            v.update(b_decay=182,b_sustain=0,b_release=116,dualB=.136,b_cutoff=2947,b_envAmt=2.163)
        if k=='y00032':
            # Add the thud at the front only. No broadband kick noise.
            b=blank(edge=.672,depth=.161,playMode=1,glide=81,bendRange=12)
            table(b,'C','Felt',.951,.073,0)
            mod(b,'Velocity','C pitch',.779,mul(1,53,0,35,1.442))
            mod(b,'Wheel','Amplitude',.527)
            mod(b,'Wheel','C position',.513)
            adsr(b,1,197,0,57);filt(b,527,.131,1.724,68)
            v=layer(c,b,'Soft beater',.353)
            wording(c,'A compact low kick into a long sub. Pull B down if a separate kick is already playing. Wheel raises the beater and warms its edge.')
        if k=='y00033':
            v.update(b_decay=1178,b_sustain=.171,b_release=121,b_attack=97)
        if k=='y00035':
            v.update(b_decay=193,b_sustain=0,dualB=.391,b_grStart=.01,b_grSize=51,b_release=55)
        if k=='y00036':
            v.update(b_sustain=.143,b_decay=1121,b_attack=117,b_cutoff=158,b_addTilt=-.163)
        if k=='y00038':
            b=blank(edge=.619,depth=.479,playMode=1,glide=32,bendRange=12)
            op(b,1,2,.541,(1,386,.028,63),2,.336,0)
            op(b,2,6,.0,(1,91,0,51),0,0,1)
            mod(b,'Wheel','FM index',.241)
            mod(b,'Wheel','Amplitude',.392)
            mod(b,'Velocity','Pitch',.084,mul(1,27,0,28))
            adsr(b,2,329,0,67);filt(b,738,.273,1.4,62)
            v=layer(c,b,'Hard thumb',.336)
            wording(c,'Thumb on a low string. The transient gets a harder edge from FM, then clears the soft sub. Wheel adds bite to the thumb.')
        if k=='y00039':v.update(b_sustain=0,b_decay=544)
        if k=='y00037':v.update(b_sustain=0,b_decay=234)
        if k.startswith('x')and q['wheelDiff']<-23. and k>'x00022':
            # Broad response to the wheel on a quiet digital companion.
            for i in range(1,9):
                if 'b_mx'+str(i)+'amt' not in v:
                    v.update({f'b_mx{i}src':3,f'b_mx{i}dst':5,f'b_mx{i}amt':.551})
                    break
        if v!=settings or k in ('y00032','y00038'):
            c['patch']['values']=compact(v)
            replace[k]=c
    return replace

def main():
    edits=fixes()
    print('replacement programs',len(edits),flush=True)
    save(QA/'revised.json',edits)
    tests('revised',edits,3)
    stats('revised',edits,3)
    run([(k,local(c['patch'],TEMP/'SourceKit'),standard())for k,c in edits.items()],TEMP/'revised','revised',threads=3,chunk=32)
    analyze_set(TEMP/'revised',list(edits),'revised',workers=3)
    measure('revised')
if __name__=='__main__':main()
