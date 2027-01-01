from glass import *
def pearl(k,hot,rr,i):
    y=color(k,hot,rr,[2,0,1,3][i])
    r=rng('case',k,hot,rr)
    z=color(k+12,.83*hot,1-rr,[3,2,3,0][i])
    t=np.arange(y.shape[-1])/RATE
    # The felt is heard at the key, while the upper bar is heard at the resonator.
    base=low(y,1280+831*hot)
    base+=eq(y,2024,-2.)*.31
    top=high(z,618)
    s=np.sin(TAU*hz(k)*t+np.cos(TAU*t*2+.77)*.045)
    body=np.exp(-t/.374)*s*ramp(t/.019)
    base+=.158*stereo(body)
    wood=hammer(k,t,hot,r)
    base+=stereo(wood)*.264
    if i==0:
        a=base*.74+shift(top,.013)*.39
        b=space(top,.925,1.23,194,lowcut=643,hi=6620)
        y=a+shift(b[:,::-1],-2.781)*.42+shift(b,.024)*.35
    elif i==1:
        a=base*.86+shift(z,.0083)*.19
        grain=space(top,1.53,1.27,194,lowcut=482,hi=6140)
        smear=shift(grain[:,::-1],-2.64)
        y=a+smear*.37+grain*.18
    elif i==2:
        a=base*.814+shift(z,.0053)*.157
        h=band(y,794,3800)
        noiseBed=space(h,1.01,1.23,842,lowcut=598,hi=4100)
        y=a+noiseBed*.316+shift(noiseBed[:,::-1],-2.876)*.271
    else:
        h=band(y,730,7140)
        a=base*.65+shift(z,.0038)*.28+.13*h
        soft=space(top,1.34,1.2,194,lowcut=570,hi=5708)
        y=a+shift(soft[:,::-1],-2.73)*.33+soft*.24
    front=eq(eq(y,433,-2.32),1590,-1.36)
    out=iron(front,2.4,.19,.161)
    out=wow(out,.95,.672,307+rr)
    out=keep_center(out,1.16,234)
    return fades(level(out,-12,-.91,slice(0,sec(.18))),.00184,.167)
def pad(mdl,grain,i):
    a=values(role=0,msLevel=.907,msWidth=121,msTouch=.085,attack=4,decay=1182,sustain=.627,release=377,cutoff=1170,
       res=.173,envA=7,envD=268,envS=.213,envR=317,envAmt=1.02,filter=0,edge=.652,depth=.52,motion=.423,
       dualA=.961,dualB=.747,output=4.7,lfoRate=.58,mxRate=1.11,mxFade=107,mxWave=5,chorus=.094,
       chorusDepth=.54,chorusRate=.25,delay=.207,delayTime=2,feedback=.29,echoTone=2640,reverb=.297,
       preDelay=24,damp=.55,size=.681)
    route(a,'Velocity','Cutoff',.194,2,3,118,.031,150,1.76)
    route(a,'Wheel','Cutoff',.193)
    route(a,'Wheel','Map level',-.16)
    route(a,'Random','Pan',.071)
    route(a,'Key','Cutoff',.332)
    route(a,'LFO 2','Pitch',.002)
    b=values(attack=233,decay=1567,sustain=.39,release=1217,filter=0,envA=211,envD=1027,envS=.217,envR=747,
        cutoff=1976,envAmt=1.14,edge=.687,res=.143,motion=.513,depth=.596,
        grClip=8,grRoot=60,grLevel=.288,grMode=4,grScan=.151,grStart=.236,grSpread=.69,grSize=167,grSpray=.463,grDrift=7.6,
        addLevel=.043,addSpread=.871,addPhase=2,addH1=.689,addH2=.513,addH3=.097,addH4=.174,addH6=.061,addH7=.03,
        addH9=.041,addH11=.035,addH14=.018,addTilt=-.25,addFine=3.1,addStretch=-.16,
        wtCLevel=.043,wtCWave='Felt',wtCStack=1,wtCDetune=7.7,wtCSpread=.67,wtCFine=-2.5,wtCPos=.21,
        mxRate=.412,mxWave=5,lfoRate=.23)
    route(b,'Wheel','Grain level',.583)
    route(b,'Wheel','C level',.087)
    route(b,'Pressure','Add tilt',.612)
    route(b,'Key','Cutoff',.214)
    route(b,'LFO 1','C position',.333)
    route(b,'LFO 2','Grain start',.158)
    route(b,'Wheel','Amplitude',.361)
    if i==1:
        a.update(attack=7,cutoff=920,envA=12,envD=327,envAmt=1.31,release=526,chorus=.116,delay=.16,
                 edge=.712,reverb=.318,dualB=.741)
        b.update(attack=173,grSize=197,grStart=.128,grScan=.21,addLevel=.062,wtCLevel=.052,
            cutoff=1370,envAmt=1.38,grLevel=.251,grMode=3)
    if i==2:
        a.update(attack=11,cutoff=914,envA=8,envD=317,envAmt=.72,release=493,chorus=.131,delay=.149,
                 edge=.672,reverb=.285,dualB=.677)
        b.update(attack=154,grSize=142,grStart=.147,grScan=.114,addLevel=.039,wtCLevel=.051,
            cutoff=1260,envAmt=1.48,grLevel=.339,grMode=3)
    if i==3:
        a.update(attack=3,cutoff=1107,envA=17,envD=247,envAmt=1.31,release=523,chorus=.114,delay=.193,
                 edge=.728,reverb=.294,dualB=.739,size=.701)
        b.update(attack=227,grSize=221,grStart=.257,grScan=.14,addLevel=.061,wtCLevel=.046,
            cutoff=1540,envAmt=1.33,grLevel=.391,grMode=4)
    return patch('Cameo',a,b,'Afterglow','Felt and glass. Short notes catch the knock. Longer notes grow a layer of drifting glass. Raise the wheel to make the air outlast the key or turn down B for a close, dry attack.',maps=[mdl],grains=[None,grain])
def trials():
    f=P/'test/glass';f.mkdir(exist_ok=True,parents=True)
    g=f/'Pearls C.wav'
    write(g,chamber())
    jobs={}
    for i in range(4):
        name=f'pearls{i}'
        mp=mapping(f,name,[record(f,name,k,(1,127),0,pearl(k,.839,0,i)) for k in (48,60,72)])
        p=pad(mp,g,i)
        save(DESIGN/f'pearl{i}.json',p)
        for k in [60,48,72]:
            jobs[f'v{k}_{i}']=(p,schedule(pitch=k,hold=1.81,tail=1.55,velocity=104,wheel=[(.54+.022*j,j*2)for j in range(41)]))
    y=host(jobs,'pearl')
    for k in [60,48,72]:
        comparison(f'pearls{k}',{a:v for a,v in y.items() if a.startswith(f'v{k}')},-21)
def zone(k,weight,rr):
    # First soft takes at these two high roots exhibited a sharp beat between the plates.
    if weight<.53 and rr==0 and k in (78,87): rr=3
    y=pearl(k,weight,rr,2 if weight<.53 else 3)
    y=keep_center(y,.79,197)
    # No looping on the resonator. The independent grain heads can sustain.
    n=sec(2.59 if k<51 else 2.28)
    return fades(level(y[:,:n],-11.79,-.88,slice(0,sec(.154))),.00076,.174),{}
def final(mp,grain):
    p=pad(mp,grain,3)
    p['values'].update(msWidth=105,msLevel=.984,attack=6,envA=9,envD=318,envAmt=1.18,cutoff=1230,edge=.722,
         dualA=.979,dualB=.663,release=398,feedback=.266,delay=.165,echoTone=2940,output=5.3,
         b_attack=218,b_grLevel=.265,b_grStart=.207,b_grScan=.11,b_grSize=181,b_grSpread=.551,
         b_addLevel=.049,b_addSpread=.638,b_wtCLevel=.041,b_sustain=.32,b_decay=1583,b_release=1321,
         b_mx1amt=.46,b_mx7amt=.29,b_cutoff=1630)
    p['description']='Felt contact with a coupled glass resonator. Two alternating takes per touch. Hold to let the grain layer surface, lift the wheel for a brighter ring, or reduce B for just the key. Try MIDI 47 to 76.'
    return canonical(p)
def publish():
    g=KIT/'Shimmer C.wav'
    x=chamber()
    x=eq(eq(width(x,.83),1040,-1.93,1.03),2174,-2.77)
    write(g,level(x,-14.2,-.896))
    mp=build('cameo_bank',KIT,'Cameo',range(36,88,3),[(1,79,.3),(80,127,.84)],2)
    save(DESIGN/'Cameo.json',final(mp,g))
if __name__=='__main__':trials()
