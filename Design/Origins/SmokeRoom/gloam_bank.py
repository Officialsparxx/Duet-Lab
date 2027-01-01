from gloam import *
def veiled(k,i,x=None):
    if x is None:x=atmosphere(k,i)
    t=taxis(5.94)
    f=hz(k)
    r=rng('hush',k,i)
    # Bring a center line through the moving sides. Keep the sub layer gentle.
    p=TAU*f/RATE*np.cumsum(np.exp2((1.3*noise(r,t,2.41)+3.7*np.sin(TAU*t*.519+1.2))/1200.))
    line=np.sin(p+.48*np.sin(p))+.378*np.cos(2.*p+.32*np.sin(TAU*t*1.52))
    line*=.89+.12*noise(r,t,.83)
    y=eq(width(x,.628),1210,-2.13,.87)
    y+=stereo(line)*[.062,.047,.073,.066][i]
    y=keep_center(y,1.,217)
    y=high(y,91,2)
    y=press(y,.317)
    return fades(level(iron(y,2.81,.203,.17),-12.27,-.846),.019,.147)
def config(mp,g,i):
    a=values(role=0,msLevel=.944,msWidth=105,msTouch=.012,attack=242,decay=2380,sustain=.793,release=2230,
        cutoff=1040,envA=771,envD=1841,envS=.309,envR=2030,envAmt=1.48,res=.12,edge=.691,
        dualA=.94,dualB=.661,output=4.91,depth=.495,motion=.468,sync='2 bars',mxRate=.376,mxWave='Wander',mxFade=217,
        reverb=.386,size=.811,damp=.52,preDelay=48,delay=.12,delayTime=2,feedback=.305,echoTone=2670,
        chorus=.148,chorusDepth=.573,chorusRate=.19)
    route(a,'Wheel','Cutoff',.331)
    route(a,'Velocity','Cutoff',.151,2,7,1476,.061,662,1.23)
    route(a,'LFO 2','Pitch',.003)
    route(a,'LFO 1','Cutoff',.083)
    route(a,'Key','Cutoff',.283)
    route(a,'Random','Pan',.083)
    route(a,'Wheel','Map level',-.127)
    b=values(grClip=8,grLevel=.124,grMode=4,grSize=136,grSpray=.621,grDrift=17.,grSpread=.763,grRoot=60,
        grStart=.387,grScan=.21,grTune=-12,attack=618,decay=2200,sustain=.684,release=2357,
        wtCLevel=.062,wtCWave='Haze',wtCStack=2,wtCDetune=16.,wtCSpread=.871,wtCFine=-6.,wtCPos=.314,wtCPan=-.094,
        wtDWave='Breath',wtDLevel=.029,wtDFine=5.1,wtDStack=1,wtDRatio=2.,wtDDetune=19.,wtDPos=.316,
        wtCRoute='Ring D',wtCAmount=.19,
        cutoff=1270,envA=1390,envD=2310,envS=.461,envAmt=1.37,envR=1775,res=.082,
        edge=.657,depth=.54,motion=.468,mxWave=5,mxRate=.419,sync='1 bar')
    route(b,'Wheel','Grain level',.418)
    route(b,'Wheel','D level',.039)
    route(b,'Wheel','Cutoff',.167)
    route(b,'LFO 2','C position',.477)
    route(b,'LFO 1','Grain start',.252)
    route(b,'Key','Cutoff',.217)
    route(b,'Pressure','C level',.093)
    route(b,'LFO 2','Pan',.275)
    if i==1:
        a.update(attack=187,envA=442,envAmt=1.43,cutoff=894,reverb=.417,preDelay=64,edge=.744,dualB=.614)
        b.update(grSize=68,grLevel=.098,wtCLevel=.07,grScan=.54,grSpray=.83,grMode=3,attack=614,cutoff=1480)
    if i==2:
        a.update(attack=196,envA=593,envAmt=1.52,cutoff=911,reverb=.383,preDelay=74,dualB=.683,
                 release=1866,decay=1807,sustain=.817,edge=.701,delay=.142)
        b.update(grSize=192,grLevel=.146,wtCLevel=.057,wtDLevel=.027,grStart=.283,grScan=.19,
                 grMode=4,attack=441,cutoff=1710,mx1amt=.368)
    if i==3:
        a.update(attack=142,envA=493,envAmt=1.77,envD=1208,envS=.216,cutoff=773,reverb=.412,preDelay=55,
                 dualB=.723,release=1952,sustain=.763,edge=.734)
        b.update(grSize=217,grLevel=.127,wtCLevel=.077,wtDLevel=.038,grScan=.27,grMode=3,
            wtCWave=4,wtCAmount=.234,attack=561,cutoff=1220,mx1amt=.344)
    return patch('Gloam',a,b,'Filaments','A slowly moving field of pitched noise and bowed overtones. A holds the low fog. B glints as you raise the wheel. Hold two seconds before judging the tail. Try MIDI 43 to 70.',maps=[mp],grains=[None,g])
def grains(folder):
    g=folder/'Filaments C.wav'
    x=dust(60)
    x=low(eq(width(x,.74),2070,-3.81,1.45),5970)
    write(g,level(x,-14.23,-.91))
    return g
def test():
    folder=P/'test/veil'
    g=grains(folder)
    jobs={}
    for i in range(4):
        name=f'G{i}'
        raw=load(folder/f't{i}.wav')[1]
        x=veiled(60,i,raw)
        mp=mapping(folder,name,[record(folder,name,60,(1,127),0,x,loop=(1.69,5.57,.67))])
        p=config(mp,g,i)
        save(DESIGN/f'g{i}.json',p)
        jobs[f'd{i}']=(p,schedule(pitch=60,velocity=96,hold=3.71,tail=1.34,wheel=[(1.69+.024*j,2*j)for j in range(62)]))
    comparison('gloam',host(jobs,'veil'),-20)
def zone(k,weight,rr):
    y=veiled(k,2 if weight<.53 else 0)
    if weight<.53:y=eq(y,2040,-1.91,.69)
    return y,dict(loop=(1.51,5.54,.68))
def final(mp,g):
    p=config(mp,g,2)
    p['values'].update(attack=212,output=4.5,dualB=.644,b_grLevel=.136,b_mx1amt=.386)
    p['description']='Slow, dark swell with a suspended metallic glint. Soft notes lean into the lower octave. The wheel reveals dust and bowed harmonics. Hold for at least two seconds. Try MIDI 43 to 70.'
    return canonical(p)
def publish():
    g=grains(KIT)
    mp=build('gloam_bank',KIT,'Gloam',range(36,81,4),[(1,80,.34),(81,127,.91)],1)
    save(DESIGN/'Gloam.json',final(mp,g))
if __name__=='__main__':test()
