"""Nerve, a sample-free lead. Pitched rasp, feedback, soft attack and mono transitions."""
from craft import *
def base():
    a=values(role=3,playMode=2,phase=2,glide=87,bendRange=2,drift=1.7,attack=4,decay=476,sustain=.591,release=159,
        cutoff=810,filter=1,envA=16,envD=246,envS=.193,envR=172,envAmt=1.44,res=.468,
        edge=.793,depth=.416,motion=.428,mxRate=5.11,mxFade=388,mxWave=0,lfoRate=.82,lfoShape=0,
        mxAttack=321,mxDelay=11,mxDecay=824,mxSustain=.213,mxRelease=418,
        dualA=.861,dualB=.775,output=1.6,chorus=.098,chorusRate=.314,chorusDepth=.27,delay=.138,delayTime=2,
        echoTone=3010,feedback=.217,reverb=.148,size=.379,damp=.63,preDelay=27,
        op1Level=.471,op1Ratio=1.,op1Wave='Sine',op1Pan=-.043,op1Source=2,op1Index=.117,op1Attack=1,op1Decay=371,op1Sustain=.82,op1Release=211,
        op2Ratio=2.,op2Wave='Reed',op2Fine=-2.1,op2Source=3,op2Index=.132,op2Attack=2,op2Decay=411,op2Sustain=.54,op2Release=116,
        op3Ratio=3.,op3Wave='Tine',op3Fine=5.3,op3Source=4,op3Index=.221,op3Attack=31,op3Decay=274,op3Sustain=.314,op3Release=117,
        op4Ratio=6.,op4Wave='Sine',op4Fine=-7.1,op4Source=4,op4Index=.44,op4Attack=1,op4Decay=244,op4Sustain=.27,op4Release=83,
        wtCLevel=.223,wtCWave='Wire',wtCStack=1,wtCDetune=4.3,wtCSpread=.473,wtCFine=1.2,wtCPos=.25,wtCRoute='FM D',wtCAmount=.073,
        wtDWave='Prism',wtDLevel=.059,wtDPos=.244,wtDRatio=2.,wtDFine=6.6,
        src1=2,dst1=1,amt1=.109,src2=6,dst2=1,amt2=.146,src3=4,dst3=1,amt3=.331)
    route(a,'Wheel','FM index',.247)
    route(a,'Wheel','Cutoff',.28)
    route(a,'LFO 2','Pitch',.005)
    route(a,'LFO 1','C position',.33)
    route(a,'Velocity','FM index',.243,2,1,156,.09,181,1.97)
    route(a,'Envelope 3','CD FM / ring',.163)
    route(a,'Wheel','Resonance',-.21)
    route(a,'Wheel','Amplitude',-.084)
    b=values(playMode=2,phase=2,glide=91,bendRange=2,attack=16,decay=813,sustain=.472,release=247,cutoff=1950,res=.227,
        envA=123,envD=404,envS=.27,envR=157,envAmt=.92,edge=.692,depth=.487,motion=.436,
        lfoRate=.38,mxRate=.627,mxWave=5,mxFade=47,
        wtCWave='Hollow',wtCLevel=.107,wtCPos=.174,wtCTune=12,wtCStack=1,wtCDetune=7.3,wtCSpread=.817,wtCFine=-4.6,
        wtCRoute='Ring D',wtCAmount=.46,wtDWave='Rust',wtDLevel=.089,wtDPos=.342,wtDRatio=1.,wtDFine=2.7,wtDStack=1,wtDDetune=8.3,wtDSpread=.678,
        addLevel=.061,addPhase=2,addFine=1.6,addH1=.7,addH2=.21,addH3=.113,addH4=.07,addH6=.16,addH9=.034,addH13=.053,
        addSpread=.931,addTilt=.053,addStretch=.076,src1=4,dst1=1,amt1=.34)
    route(b,'Pressure','C level',.134)
    route(b,'LFO 2','C position',.413)
    route(b,'LFO 1','D position',.327)
    route(b,'Wheel','D level',.107)
    route(b,'Wheel','CD FM / ring',.283)
    route(b,'Wheel','Add tilt',.419)
    route(b,'Velocity','D level',.152,2,1,127,.0,218,2.13)
    route(b,'Contour','Pan',.161)
    return a,b
def style(i):
    a,b=base()
    if i==1:
        a.update(cutoff=581,res=.543,envA=5,envD=198,envAmt=2.63,envS=.231,op1Wave=1,op1Level=.373,op1Index=.236,
            op2Wave=0,op2Ratio=1.,op3Ratio=2.,op3Fine=-.9,op4Ratio=5.,op2Sustain=.51,op3Sustain=.42,
            wtCWave=7,wtCLevel=.191,wtDWave=8,wtDRatio=2.,wtDLevel=.094,wtCAmount=.152,mx1amt=.19,mx5amt=.136,edge=.811)
        b.update(attack=51,wtCWave=11,wtDWave=2,wtCTune=0,wtCLevel=.136,wtDLevel=.077,wtCAmount=.294,
             cutoff=1560,addLevel=.051,wtDDetune=9.3,wtCDetune=10.)
    if i==2:
        a.update(cutoff=1050,filter=0,res=.373,envA=24,envD=341,envAmt=1.24,envS=.17,attack=9,decay=733,sustain=.781,
            op1Wave=0,op1Level=.594,op1Index=.061,op2Wave=1,op2Ratio=2.,op3Ratio=4.,op2Index=.275,op4Ratio=1.,
            op2Sustain=.67,op3Sustain=.55,wtCWave=8,wtCFine=2.1,wtCLevel=.161,wtDWave=6,wtDRatio=1.,wtDLevel=.07,
            wtCAmount=.054,mx1amt=.276,mx5amt=.131,edge=.715,release=193,delay=.19,reverb=.23,glide=138)
        b.update(attack=14,wtCWave=5,wtDWave=7,wtCTune=12,wtCLevel=.192,wtDLevel=.061,wtCAmount=.442,
             cutoff=1390,addLevel=.038,wtDDetune=4.7,wtCDetune=6.9,glide=113)
    if i==3:
        a.update(cutoff=720,filter=1,res=.38,envA=24,envD=292,envAmt=1.53,envS=.191,op1Wave=0,
            op1Level=.329,op1Index=.251,op2Wave=0,op2Ratio=3.,op3Ratio=2.,op2Index=.257,op4Ratio=4.,
            op2Sustain=.83,op3Sustain=.34,wtCWave=10,wtCLevel=.294,wtDWave=7,wtDRatio=2.,wtDLevel=.105,
            wtCAmount=.097,mx1amt=.26,mx5amt=.17,edge=.876,delay=.082,reverb=.117,glide=73,dualB=.61)
        b.update(attack=7,wtCWave=2,wtDWave=11,wtCTune=0,wtCLevel=.118,wtDLevel=.047,wtCAmount=.73,
             cutoff=2340,addLevel=.087,wtDDetune=7.3,wtCDetune=8.4,edge=.77,glide=66)
    if i==4:
        a.update(cutoff=960,res=.281,envA=21,envD=391,envAmt=1.59,envS=.293,op1Level=.327,op1Index=.114,
            op2Wave=2,op2Ratio=1.,op3Ratio=3.,op3Fine=1.9,op4Ratio=4.,op2Sustain=.61,op3Sustain=.42,
            wtCWave=6,wtCLevel=.26,wtDWave=3,wtDRatio=2.,wtDLevel=.086,wtCAmount=.186,mx1amt=.192,mx5amt=.178,
            edge=.763,mx6amt=.264,glide=103,chorus=.13,reverb=.23)
        b.update(attack=32,wtCWave=1,wtDWave=9,wtCTune=0,wtCLevel=.138,wtDLevel=.069,wtCAmount=.233,
             cutoff=1210,addLevel=.034,wtDDetune=6.7,wtCDetune=8.3,glide=93)
    return a,b
def named(a,b):
    return patch('Nerve',a,b,'Glass grit','Legato lead. A four-operator cascade moves against a ring-modulated double. Overlap notes to avoid reattacking. Wheel turns up the grind and releases the filter. Try MIDI 47 to 77.')
def batch():
    jobs={}
    for i in range(5):
        p=named(*style(i))
        save(DESIGN/f'nerve{i}.json',p)
        for k in [48,60,72]:
            jobs[f'v{k}_{i}']=(p,schedule(pitch=k,velocity=107,hold=2.42,tail=.847,wheel=[(.824+.019*j,2*j) for j in range(63)]))
    y=host(jobs,'nerve')
    for k in [48,60,72]:
        comparison(f'nerve{k}',{a:v for a,v in y.items() if a.startswith(f'v{k}')},-20)
if __name__=='__main__':batch()