"""Typed editors for actual Duet 0.7 parameters, plus an audition-only registry."""
from render import *
from dataclasses import dataclass,field
from copy import deepcopy
import random
S={s['id']:s for s in read(BANK/'Schemas/Synth.json')}
def seeded(*words):
    return random.Random(int(hashlib.sha256(repr(words).encode()).hexdigest()[:16],16))
def cv(k,x):
    s=S[k]
    if isinstance(x,str):
        if x not in s['choices']:raise ValueError((k,x,s['choices']))
        x=s['choices'].index(x)
    if s['step']:
        x=round(s['min']+round((x-s['min'])/s['step'])*s['step'],6)
        if s['step']==1:x=int(x)
    if x<s['min']-1e-6 or x>s['max']+1e-6 or not math.isfinite(x):
        raise ValueError((k,x,s['min'],s['max']))
    return round(x,6)
def compact(vals):
    out={}
    for k,x in vals.items():
        v=cv(k,x)
        if abs(v-S[k]['default'])>1e-6:out[k]=v
    return out
def blank(**changes):
    return dict(levelA=0,levelB=0,panA=0,panB=0,sub=0,phase=1,drift=0,amt1=0,amt2=0,amt3=0,
                edge=.515,depth=.62,res=.117,envAmt=0,attack=2,decay=730,sustain=.74,release=472,cutoff=7400)|changes
def env(t,d,s,r,curve=1):return (1,t,d,s,r,curve)
def mul(t,d,s,r,curve=1):return (2,t,d,s,r,curve)
def mod(v,src,dest,amount,shape=()):
    i=next((i for i in range(1,9)if f'mx{i}amt' not in v),None)
    if not i:raise ValueError(('Too many routes',src,dest))
    v[f'mx{i}src']=cv('mx1src',src);v[f'mx{i}amt']=amount
    if dest in S['mx1dst']['choices']:v[f'mx{i}dst']=cv('mx1dst',dest)
    else:v[f'route{i}Send']=cv('route1Send',dest)
    for part,x in zip(['Mode','A','D','S','R','Curve'],shape):v[f'route{i}{part}']=x
    return v
def gates(v,row,rate='1/8',depth=.83,gate=73,smooth=16,swing=0,retrigger=0):
    v.update(rhLength=len(row),rhRate=rate,rhDepth=depth,rhGate=gate,rhSmooth=smooth,rhSwing=swing,rhSync=retrigger)
    v.update({f'rh{j+1:02d}':x for j,x in enumerate(row)})
def amp(v,a,d,s,r):
    v.update(attack=a,decay=d,sustain=s,release=r);return v
def filt(v,fc,res=.12,amt=0,d=286,a=2,s=.035,r=284,kind=0):
    v.update(cutoff=fc,res=res,envAmt=amt,envD=d,envA=a,envS=s,envR=r,filter=kind);return v
def table(v,ch,wave,level,pos=.32,tune=0,fine=0,stack=0,det=8,pan=0,spread=.74,ratio=1,route=0,amount=0):
    data=dict(Wave=wave,Level=level,Pos=pos,Tune=tune,Fine=fine,Stack=stack,Detune=det,Pan=pan,Spread=spread,Ratio=ratio)
    if route:data.update(Route=route,Amount=amount)
    v.update({'wt'+ch+k:x for k,x in data.items()});return v
def partials(v,drawbars,gain=.6,spread=.3,stretch=0,tune=0,fine=0,tilt=0,phase=1,pan=0):
    v.update(addLevel=gain,addTilt=tilt,addSpread=spread,addStretch=stretch,addTune=tune,addFine=fine,addPan=pan,addPhase=phase)
    v.update({'addH'+str(i+1):x for i,x in enumerate(list(drawbars)+[0]*(16-len(drawbars)))})
    return v
def op(v,i,ratio,level,shape,source=0,index=0,wave=0,detune=0,pan=0,tune=0):
    data=dict(Ratio=ratio,Level=level,Source=source,Index=index,Wave=wave,Fine=detune,Pan=pan,Tune=tune)
    data.update(dict(zip(['Attack','Decay','Sustain','Release'],shape,strict=True)))
    v.update({'op'+str(i)+k:x for k,x in data.items()});return v
def reed(v,mode,gain,bright=.54,damp=.56,decay=1,body=.56,tune=0,air=.22,width=.56,fine=0):
    v.update(rsModel=mode,rsLevel=gain,rsBright=bright,rsDecay=decay,rsDamp=damp,rsBody=body,rsTune=tune,rsAir=air,rsWidth=width,rsFine=fine)
    return v
def halo(v,verb,size=.55,pre=15,delay=0,division=2,feed=.23,chorus=0,chorate=.26,damping=.47,high=3640):
    v.update(reverb=verb,size=size,preDelay=pre,damp=damping,delay=delay,delayTime=division,feedback=feed,echoTone=high,chorus=chorus,chorusRate=chorate)
    return v
def sample(v,name,level=.93,tune=0,rise=1,width=100,start=0):
    v.update(_map='factory:Wildcards/'+name+'.duetmap',msLevel=level,msTune=tune,msRise=rise,msWidth=width,msStart=start)
    return v
def grain(v,asset,gain,mode=2,offset=.14,size=76,scan=.16,spray=.17,spread=.74,drift=6,tune=0,root=60):
    if isinstance(asset,str):
        v['_grain']='factory:Wildcards/Light/'+asset+'.wav'
        asset=8
    v.update(grClip=asset,grLevel=gain,grMode=mode,grRoot=root,grTune=tune,grStart=offset,grSize=size,grScan=scan,grSpray=spray,grSpread=spread,grDrift=drift)
    return v
def program(title,details,a,b=None,bsound='',bg=.55,ag=1,*,family='',bass=False):
    state=dict(duet=1,kind='synth',name='Wildcards / '+title,description=details)
    if len(details)>299 or len(title)>67:raise ValueError((title,len(details)))
    v=dict(tempo=144,role=1 if bass else 3,clock=0)
    if b:
        if not bsound:raise ValueError(title)
        state['layerName']=bsound
        v.update(dualOn=1,dualB=bg,dualA=ag)
    for key,layer in [('',a),('B',b)]:
        if not layer:continue
        for k,x in layer.items():
            if k in ('_map','_grain'):state[('sampleMap'if k=='_map'else 'grainFile')+key]=x
            else:v[('b_' if key else '')+k]=x
    state['values']=compact(v)
    return state
@dataclass
class Candidate:
    title:str
    family:str
    note:str
    a:dict
    b:dict|None
    layer:str
    gain:float=.52
    ag:float=1.
    tags:tuple=()
    capsule:str=''
    focus:int=60
    meta:dict=field(default_factory=dict)
    def patch(self):
        return program(self.title,self.family+'. '+self.note,self.a,self.b,self.layer,self.gain,self.ag,bass=self.family in ('Bass','Subs'))
    def record(self):
        return dict(title=self.title,family=self.family,text=self.note,tags=self.tags,capsule=self.capsule,focus=self.focus,meta=self.meta,patch=self.patch())
