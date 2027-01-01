"""Breath, tape, and a quieter close voice in front of an ensemble."""
from witness import *
def close(k,t,r,hard,voice,mode):
    f=hz(k)
    width=[1.,1.04,.96,1.16,.875][voice]
    ta=[.048,.025,.073,.081,.063][voice]
    d=r.uniform(.75,1.1)
    vib=.9*np.sin(2*PI*t*r.uniform(4.2,5.5)+noise(r,t,1.8)*.7)
    flutter=noise(r,t,.821)
    h=.8+.22*hard+.06*noise(r,t,3)
    spread=[0,-8,7,4,-4][voice]
    dip=[110,158,80,175,164][voice]*d
    cents=-dip*np.exp(-t/ta)+(10*np.exp(-((t-.17)/.065)**2))+spread+noise(r,t,6)*2.8+flutter*4.4
    cents+=vib*(1+noise(r,t,2)*.33)*ramp((t-.06)/.46)*18.5+noise(r,t,130)*4.
    phase=np.remainder(np.cumsum(f*np.exp2(cents/1200))/RATE+r.random(),1.)
    mass=.5+.045*flutter-.083*hard
    q=np.clip(phase/mass,0,1)
    z=np.clip((phase-mass)/(.25-.049*hard+.018*vib),0,1)
    src=(np.sin(PI*q)/mass-np.sin(PI*z)/(.25-.049*hard+.018*vib))
    src*=1+.028*noise(r,t,350)+.047*noise(r,t,22)
    n=high(r.normal(size=t.size),570)
    breath=.29+(.16*(1-hard))+2.91*np.exp(-t/.045)
    air=n*breath*(.56+.55*(np.sin(PI*q/2)**2-np.sin(PI*z/2)**2))
    nasal=.5*np.exp(-t/.046)
    if mode==0:
        prog=ease(t,(0,.4),(.092*d,1.3),(.33*d,1.96),(.84*d,1.53),(1.49*d,.96),(2.5*d,1.6),(3.6*d,1.27),(4.9*d,1.17))
    elif mode==1:
        prog=ease(t,(0,2.74),(.085*d,2.64),(.24*d,1.55),(.65*d,.34),(1.07*d,.18),(1.63*d,.68),(2.4*d,.89),(3.16*d,.46),(4.43*d,.78))
    elif mode==2:
        prog=ease(t,(0,.04),(.15*d,1.13),(.29*d,2.1),(.54*d,2.72),(1.7*d,2.34),(2.4*d,2.19),(3.34*d,2.71),(4.61*d,2.45))
    else:
        prog=ease(t,(0,1.73),(.11*d,2.54),(.19*d,3.),(.4*d,1.91),(.69*d,.99),(1.5*d,.38),(2.38*d,.71),(3.58*d,.79),(4.82*d,.48))
    prog+=flutter*.083+vib*.029
    # The mouth stays centered on a region even when a key moves.
    shift=np.clip(f/225,.41,2.3)**.137*width*(1+.043*hard)*[.91,1.10,.934,.846][mode]
    h1=ramp((t-.012)/ta)**.75
    y=tract(src*h1,air,prog,shift,.84+.52*hard,f,nasal,RATE)
    y=high(low(y,7980),119)
    return level(y*h*ramp(t/.018)**.59,-16,-2)
def hush(note,mode,hot):
    r=rng('throat',note,mode,hot)
    t=taxis(4.34)
    y=0.
    for i,(level_,pos) in enumerate([(1.,0),(.61,-.8),(.61,.8),(.57,-.53),(.57,.56)]):
        k=note-(12 if mode in (0,3) and i in [3,4] else 0)+(12 if mode in (1,2) and i in [3,4] else 0)
        x=close(k,t,r,hot,i,mode)
        y=y+pansig(shift(x,r.uniform(.004,.047) if i else 0),pos)*level_
    # A more distant diffuse layer without losing the hesitation and pressure dip on the consonant.
    body=level(eq(eq(y,570,-3.43,.87),2470,1.56),-15)
    y=shaper(body,2.2,.124)
    y=wobble(y,.79)
    halo=cloud(y,19,1,.074)
    highAir=cloud(y,54,2,.063)
    # Compress the room tail into the gaps in the source
    fog=space(y,2.67,1.05,251,lowcut=410,hi=4990)
    out=y*.89+halo*.39+highAir*(.117+.103*ramp(t/.74))+fog*.347
    out=eq(out,2150,-.5,.74)
    out+=band(space(out,1.33,.97,57),260,4150)*.14
    out=keep_center(out,1.11,194)
    return fades(level(out,-13.3,-1.24),.002,.146)
def vp(m,g,mode=0):
    p=voicepatch(m,g,0)
    p['values'].update(attack=16,cutoff=2980,envAmt=.57,envA=153,envD=780,envS=.163,edge=.681,
        dualA=.968,dualB=.552,output=4.6,preDelay=75,reverb=.362,feedback=.29,echoTone=3120.,delay=.124,release=1289,
        b_grLevel=.23,b_addLevel=.043,b_wtCLevel=.025,b_wtCStack=1)
    if mode==3:p['values'].update(attack=8,envAmt=1.41,cutoff=1840,b_grSize=176)
    return p
def trial2():
    f=P/'test/tract'
    g=f/'Vapor C.wav'
    jobs={}
    for mode in range(4):
        name=f'vox{mode}'
        z=[record(f,name,k,(1,127),0,hush(k,mode,.81),loop=(1.12,4.04,.41)) for k in (48,60)]
        p=vp(mapping(f,name,z),g,mode)
        save(DESIGN/f'vv{mode}.json',p)
        for k in (48,60):jobs[f'v{k}_{mode}']=(p,schedule(pitch=k,velocity=110,hold=2.57,tail=1.24))
    yy=host(jobs,'vv',reopen=True)
    for k in (48,60):comparison(f'vo{k}',{a:yy[a] for a in yy if a.startswith(f'v{k}_')})
if __name__=='__main__':trial2()