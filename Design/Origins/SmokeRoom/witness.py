"""Witness. A moving vowel with a separate, playable field of upper harmonics."""
from voices import *
def revoice(y,mode,hard):
    t=np.arange(y.shape[1])/RATE
    if mode==0:
        # Smooth human to synthetic transition. Conserve attacks in the center.
        back=cloud(y,2,2,.071)
        halo=cloud(y,51,1,.033)
        y=eq(eq(y,710,-1.2),2300,-1.37)
        out=y*.83+halo*(.29+.14*ramp(t/.7))+back*(.14+.29*ramp((t-.21)/.53))
    elif mode==1:
        # Transparent vowel core with an unstable high, bowed tail.
        halo=cloud(y,19,1,.095)
        top=cloud(y,62,2,.085)
        edge=shaper(eq(eq(y,384,-4.8),2230,4.4),3.2,.17)
        fuzz=band(edge,860,5300)
        out=.69*y+.31*halo+fuzz*.61+top*.21
        out=eq(out,730,-1.6,.85)
    elif mode==2:
        # Moving negative image of the fricatives at the upper octave.
        halo=cloud(y,77,1,.06)
        ring=cloud(y,17,2,.044)
        out=.4*y+.49*halo+.34*ring
        box=low(out,1470)
        out=box+band(out,1320,6500)*(.6+.4*np.sin(2*PI*.48*t))
    else:
        out=y
    out+=space(out,1.14,1.21,47)*.11
    return fades(keep_center(wobble(out,.46),.96,135),.001,.156)
def mist_file(folder):
    # An additional granular source produced by focusing the high formants and consonant detail.
    # Regenerate the original take instead of depending on the old audition cache.
    y=treated(ensemble(60,.76,2),60,2)
    t=np.arange(y.shape[1])/RATE
    s=cloud(y,36,2,.077)
    s+=.21*cloud(y,83,4,.042)+.41*high(wobble(y,.71),1250)
    s=eq(eq(high(s,480),2732,-2.3),1480,-1.67)
    mist=folder/'Vapor C.wav'
    write(mist,fades(level(s,-14,-1),.056,.149))
    return mist
def raw(note,style,hot):
    mode=(3,2,0,1)[style]
    y=treated(ensemble(note,hot,mode),note,mode)
    y=revoice(y,style,hot)
    y=eq(y,3610,-1.)
    return fades(level(y,-13.3,-1.28),.003,.141)
def voicepatch(k,m,style=0):
    a=values(msLevel=.935,msWidth=107,msTouch=.031,attack=62,decay=1536,sustain=.703,release=1630,
        envA=206,envD=1356,envS=.38,envR=1243,envAmt=1.42,filter=0,cutoff=1890,res=.136,
        edge=.642,depth=.512,motion=.477,mxRate=.19,mxWave=5,mxFade=110,lfoRate=.35,
        dualA=.855,dualB=.616,role=0,output=2.9,reverb=.315,size=.71,preDelay=36,damp=.496,
        chorus=.081,chorusRate=.217,chorusDepth=.412,delay=.077,echoTone=2660,delayTime=2,feedback=.25)
    route(a,'Wheel','Cutoff',.313)
    route(a,'Velocity','Cutoff',.126,2,4,343,.04,481,.76)
    route(a,'Key','Cutoff',.29)
    route(a,'LFO 2','Pitch',.003)
    route(a,'Random','Pan',.07)
    route(a,'Wheel','Map level',-.062)
    route(a,'LFO 1','Cutoff',.097)
    b=values(grClip=8,grRoot=60,grMode=4,grScan=.12,grLevel=.261,grSize=159,grStart=.54,
         grSpray=.53,grSpread=.75,grDrift=11.3,attack=238,decay=1546,sustain=.78,release=1973,
         cutoff=3395,envA=428,envD=1800,envS=.44,envR=1292,envAmt=.78,res=.172,edge=.627,
         addLevel=.039,addSpread=.895,addTilt=-.27,addPhase=2,addFine=4.3,addStretch=-.24,
         addH1=.39,addH2=.15,addH3=.113,addH4=.22,addH5=.17,addH7=.15,addH9=.034,addH11=.118,
         wtCWave=5,wtCPos=.29,wtCLevel=.037,wtCStack=1,wtCFine=3.4,wtCDetune=14,
         mxWave=5,mxRate=.41,mxFade=126,depth=.54,lfoRate=.276)
    route(b,'Wheel','Grain level',.56)
    route(b,'Wheel','Add tilt',.53)
    route(b,'LFO 2','C position',.34)
    route(b,'LFO 1','Grain start',.226)
    route(b,'Wheel','C level',.053)
    route(b,'Pressure','Cutoff',.189)
    if style==1:
        a.update(attack=32,cutoff=1430,envA=48,envD=569,envAmt=1.86,envS=.3,edge=.731,dualB=.842,reverb=.29,delay=.102)
        b.update(attack=122,grLevel=.329,grScan=.46,grSize=98,addLevel=.054,addH1=.803,wtCWave=3,wtCLevel=.071,cutoff=2480)
    if style==2:
        a.update(edge=.798,envA=71,envD=1154,envAmt=.97,attack=104,cutoff=1510,reverb=.36,
                 release=2162,delay=.124,preDelay=52,dualB=.702,dualA=.892)
        b.update(attack=126,addLevel=.113,wtCLevel=.048,wtCWave=6,wtCStack=2,grLevel=.341,grSize=297,grStart=.66,grScan=.113)
    if style==3:
        a.update(attack=14,envA=184,envD=491,envAmt=2.05,cutoff=961,edge=.842,filter=1,
                 res=.32,dualB=.603,dualA=.838,release=1315)
        b.update(attack=279,grLevel=.597,addLevel=.082,addH1=.57,wtCWave=3,wtCLevel=.041)
    return patch('Witness',a,b,'Upper air','Wordless ensemble with a moving throat. Play lightly for a shadow, strike for a rougher vowel. Hold and raise the wheel to pull the high grains forward. Use Stack B for the haze. Try MIDI 46-74.',maps=[k],grains=[None,m])
def options():
    folder=P/'test'/'tract'
    mist=mist_file(folder)
    jobs={}
    for style in range(4):
        name='Vow'+str(style)
        y=raw(60,style,.76)
        z=record(folder,name,60,(1,127),0,y,loop=(1.04,4.03,.41))
        mp=mapping(folder,name,[z])
        patch_=voicepatch(mp,mist,style)
        save(DESIGN/f'w{style}.json',patch_)
        jobs['v'+str(style)]=(patch_,schedule(hold=2.81,tail=1.3,wheel=[(1.6+i*.025,4*i) for i in range(31)]))
        jobs['t'+str(style)]=(patch_,schedule(hold=.202,tail=1.24,velocity=116))
    y=host(jobs,'tract')
    comparison('voicesThroughDuet',{x:y[x] for x in y if x[0]=='v'})
    comparison('voicesTouch',{x:y[x] for x in y if x[0]=='t'})
if __name__=='__main__':options()
