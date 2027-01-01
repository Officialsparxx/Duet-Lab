from latch import *
def rack(k,hot,rr,style):
    r=rng('hinge',k,hot,rr,style)
    t=taxis(.69)
    if style==0:
        dry=latch(k,hot*.54,rr,2)*.891
        tail=latch(k,.44+.55*hot,rr,0)
        z=dry+shift(tail,.0013+r.random()*.00117)*(.167+.65*hot)
    elif style==1:
        a=latch(k,hot,rr,0)
        b=latch(k,.37+.61*hot,rr,1)
        z=(1.-.31*hot)*a+shift(b,r.uniform(.00289,.0059))*(.16+.79*hot)
    elif style==2:
        a=latch(k,hot,rr,1)
        b=latch(k-12,.31+.39*hot,rr,0)
        z=.74*a+.83*shift(b,r.uniform(.00084,.0026))
    else:
        a=latch(k,hot,rr,3)
        b=latch(k,.84,rr,2)
        z=a*.74+.61*shift(b,.00191)
    # High-pressure extra crack through a separate friction strip.
    bridge=band(r.normal(size=len(t)),820,8220)
    env=np.exp(-t/.0261)
    env+=.69*np.exp(-np.abs(t-.012)/.0031)+.47*np.exp(-np.abs(t-.019)/.0024)
    tail=eq(bridge*env,2080,3.18,.81)*hot**1.8
    if style in [1,2]:
        z+=stereo(tail)*.23
    else:z+=stereo(tail)*.086
    f=hz(k)
    core=contact(t,r,f,hot,0,.91)
    # A resonant center keeps the pitch coherent while the grit changes.
    z+=stereo(core)*.173
    z=eq(eq(z,425,-1.12),1870,-1.86)
    z=iron(z,2.77,.143,.29)
    z=grit(z,5320,.331)
    return fades(level(high(z,70),-12.8,-.86,slice(0,sec(.04))),.000071,.054)
def tailtake(k,hot,rr):
    t=taxis(.69)
    r=rng('zip',k,hot,rr)
    chain=scatter(t,r,hot,3)
    scrape=r.normal(size=len(t))
    s=wah(scrape,curve(t,(0,4200),(.051,2400),(.173,1005),(.36,1670)),7.3)
    s=stereo(s)*ramp(t/.016)*np.exp(-t/.081)
    y=(.561*chain+.654*s)*.8
    end=shift(high(y[:,::-1],1850),-.483)
    z=high(y+.51*end,1620)
    z=eq(z,3160,-3.41)
    z=iron(z,3.61,.29,.047)
    return fades(level(z,-13.77,-1.68,slice(0,sec(.049))),.00021,.064)
def drum(mp,zipper,i):
    a=values(role=3,msLevel=.987,msWidth=118,msTouch=.019,attack=1,decay=281,sustain=.17,release=166,
        cutoff=7080,res=.167,envA=1,envD=89,envS=.071,envR=89,envAmt=.37,edge=.687,
        dualA=.924,dualB=.841,output=4.6,reverb=.051,preDelay=11,size=.27,damp=.65)
    route(a,'Wheel','Cutoff',.173)
    route(a,'Velocity','Cutoff',.157)
    route(a,'Random','Pan',.072)
    route(a,'Pressure','Resonance',.181)
    b=values(msLevel=.086,msWidth=134,attack=1,decay=292,sustain=.467,release=213,edge=.709,
              filter=0,cutoff=3900,res=.079,envAmt=1.23,envA=7,envD=89,envS=.3,envR=155)
    route(b,'Velocity','Map level',.26,2,11,287,.13,277,.81)
    route(b,'Wheel','Map level',.692)
    route(b,'Wheel','Cutoff',.173)
    route(b,'Random','Pan',.345)
    if i==1:a.update(edge=.754,cutoff=5780,msWidth=119,envD=41,release=137)
    if i==2:a.update(edge=.722,cutoff=4700,envD=39,envAmt=.47,reverb=.044)
    if i==3:b.update(msLevel=.087,cutoff=5720)
    return patch('Latch',a,b,'Chain','A tuned case hit with a separately gated chain. Tap different velocities for ghost clicks and accented knocks. Hold the wheel up for more rattle. Try MIDI 48 to 74.',maps=[mp,zipper])
def tryout():
    folder=P/'test/latch'
    tasks={}
    tail=mapping(folder,'chain',[record(folder,'chain',60,(1,127),0,tailtake(60,.9,0))])
    for i in range(4):
        name='door'+str(i)
        mp=mapping(folder,name,[record(folder,name,k,(1,127),0,rack(k,.88,0,i)) for k in [48,60,72]])
        p=drum(mp,tail,i)
        save(DESIGN/f'latch{i}.json',p)
        for j,(key,wh) in enumerate([(60,0),(60,115),(48,0),(72,0)]):
            tasks[f'c{i}_{j}']=(p,schedule(pitch=key,velocity=111,hold=.196,tail=.506,wheel=[(0,wh)]))
    y=host(tasks,'contacts')
    comparison('contacts',y,-22,-2.6,.093)
def zone(k,weight,rr,aux=False):
    if aux:y=tailtake(k,weight,rr)
    else:
        i=0 if weight<.45 else 1 if weight<.82 else 2
        y=rack(k,weight,rr,i)
        if i==0:y=low(y,6440)
    return fades(y[:,:sec(.414 if aux else .347)],.0,.041),{}
def final(mp,zipper):
    p=drum(mp,zipper,1)
    p['values'].update(reverb=.029,dualA=.94,dualB=.81,b_msLevel=.036,
        b_mx1amt=.12,b_mx2amt=.698,output=-1.2,edge=.694,cutoff=6010,release=146)
    p['description']='Tuned rim, mechanical snap, then a deeper slam. Three velocities with four alternating takes. Use the wheel to add a sliding metal scrape. Layer B is the chain by itself. Try MIDI 46 to 76.'
    return canonical(p)
def publish():
    mp=build('latch_bank',KIT,'Latch',range(39,85,3),[(1,58,.31),(59,99,.68),(100,127,.961)],4)
    zp=build('latch_bank',KIT,'Chain',range(39,85,3),[(1,127,.86)],4,aux=True)
    save(DESIGN/'Latch.json',final(mp,zp))
if __name__=='__main__':tryout()
