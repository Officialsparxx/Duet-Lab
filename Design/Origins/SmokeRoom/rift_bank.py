from vanta import *
from bank import build
def sound(mp,mode):
    a=values(role=0,attack=13,decay=824,sustain=.649,release=622,msLevel=.966,msWidth=122,msTouch=.032,
        filter=1,cutoff=706,envA=38,envD=547,envS=.213,envR=533,envAmt=2.63,res=.178,edge=.756,
        depth=.53,motion=.454,mxRate=.37,mxWave=5,mxFade=243,sync='1 bar',dualA=.937,dualB=.573,
        output=3.3,chorus=.137,chorusRate=.29,chorusDepth=.43,reverb=.251,preDelay=71,size=.54,damp=.49,
        delay=.073,delayTime=1,feedback=.23,echoTone=1580)
    route(a,'Wheel','Cutoff',.424)
    route(a,'LFO 2','Cutoff',.071)
    route(a,'LFO 1','Pan',.079)
    route(a,'Key','Cutoff',.297)
    route(a,'Pressure','Resonance',.261)
    route(a,'Velocity','Cutoff',.231,2,4,473,.15,117,1.37)
    route(a,'Wheel','Amplitude',-.139)
    # Late, glinting, independently pitched tail, with a crisp shock through the body of the note.
    b=values(phase=2,attack=36,decay=1181,sustain=.416,release=1070,filter=0,cutoff=1371,envA=472,envD=890,
        envS=.36,envAmt=1.51,envR=744,res=.193,edge=.727,depth=.57,motion=.51,
        lfoRate=.31,mxWave=5,mxRate=.53,mxFade=47,
        wtCLevel=.126,wtCWave='Bow',wtCPos=.28,wtCStack=2,wtCTune=0,wtCDetune=18.,wtCSpread=.86,wtCFine=3.7,wtCPan=.078,
        wtCRoute='FM D',wtCAmount=.052,wtDWave='Breath',wtDLevel=.073,wtDPos=.32,wtDRatio=2.,wtDFine=-7.,
        wtDStack=1,wtDDetune=21,wtDSpread=.823,wtDPan=-.107,addLevel=.044,addH1=.53,addH2=.126,addH4=.44,
        addH6=.17,addH8=.103,addH9=.091,addH11=.112,addH13=.081,addH14=.067,addH16=.064,addFine=-6.3,addSpread=.89,addPhase=2,
        op1Wave='Tine',op1Level=.114,op1Attack=3,op1Decay=217,op1Sustain=.02,op1Release=194,op1Source=2,op1Index=.231,
        op2Ratio=2.,op2Fine=7.1,op2Source=3,op2Index=.132,op2Attack=4,op2Decay=121,op2Sustain=.142,op2Release=163,
        op3Ratio=5.,op3Fine=6.4,op3Attack=1,op3Decay=84,op3Sustain=.166)
    route(b,'LFO 2','C position',.417)
    route(b,'LFO 1','D position',.253)
    route(b,'Wheel','D level',.114)
    route(b,'Wheel','CD FM / ring',.16)
    route(b,'Pressure','Cutoff',.167)
    route(b,'Velocity','FM index',.144,2,2,179,0,218,1.43)
    route(b,'Contour','Add tilt',.657)
    route(b,'Key','Cutoff',.184)
    if mode==1:
        a.update(cutoff=598,envA=8,envAmt=2.16,envD=266,envS=.246,decay=594,sustain=.561,
            attack=5,release=501,edge=.819,dualA=.901,dualB=.711,mx6amt=.284,delay=.159,delayTime=2,reverb=.267)
        b.update(attack=9,decay=1743,sustain=.311,op1Level=.151,op1Decay=109,op1Index=.134,op2Ratio=3.,
            cutoff=2475,envA=217,envAmt=1.04,res=.213,wtCWave='Rust',wtCLevel=.067,wtCAmount=.104,wtCTune=12,
            wtDWave='Bow',wtDRatio=1.,wtDLevel=.092,addLevel=.041,addStretch=-.19)
    if mode==2:
        a.update(attack=8,cutoff=971,filter=0,envA=19,envD=316,envS=.176,envAmt=1.42,decay=667,sustain=.605,
            release=769,edge=.833,dualB=.559,chorus=.088,delay=.122,delayTime=2,reverb=.307,preDelay=46,size=.71,
            mx6amt=.222,mx1amt=.39,mx4amt=.268)
        b.update(attack=17,decay=943,sustain=.589,cutoff=3490,envAmt=.64,envA=263,
            wtCWave='Haze',wtDWave='Wire',wtCLevel=.134,wtCStack=2,wtDLevel=.087,wtDRatio=2.,wtCAmount=.036,
            op1Wave=0,op1Index=.093,op1Level=.103,op1Sustain=.11,op2Ratio=2.,op2Index=.07,addTilt=-.31,addLevel=.04)
    if mode==3:
        a.update(attack=22,cutoff=572,envA=32,envD=486,envS=.24,envAmt=2.13,decay=935,sustain=.736,
            release=822,edge=.756,dualB=.568,chorus=.098,delay=.118,delayTime=1,reverb=.293,preDelay=55,size=.684,
            mx6amt=.218,mx1amt=.426,mx4amt=.291)
        b.update(attack=98,decay=1514,sustain=.582,cutoff=1630,envAmt=.92,envA=293,
            wtCWave=7,wtDWave=5,wtCLevel=.108,wtCStack=2,wtDLevel=.115,wtDRatio=2.,wtCAmount=.067,
            op1Wave=0,op1Index=.148,op1Level=.096,op1Sustain=.18,op2Ratio=3.,op2Index=.127,addTilt=-.17,addLevel=.065)
    return patch('Rift',a,b,'Shear','Twelve detuned voices on a crumbling tape, with a separate FM and wavetable edge. Strike to hear the first half of the sweep. Hold and use the wheel to bring back the top. Try MIDI 45 to 72.',maps=[mp])
def trial():
    folder=P/'test/vanta'
    jobs={}
    for i in range(4):
        name=f'R{i}'
        x=load(folder/f'raw{i}.wav')[1]
        mp=mapping(folder,name,[record(folder,name,60,(1,127),0,x,loop=(1.23,4.56,.34))])
        p=sound(mp,i)
        save(DESIGN/f'rift{i}.json',p)
        jobs[f'hold{i}']=(p,schedule(pitch=60,hold=3.21,velocity=106,tail=1.13,wheel=[(1.37+.02*v,v*2) for v in range(61)]))
        jobs[f'stab{i}']=(p,schedule(pitch=60,velocity=114,hold=.194,tail=1.21))
    y=host(jobs,'rift')
    for typ in ('hold','stab'):comparison(typ,{k:v for k,v in y.items() if k.startswith(typ)},-20)
if __name__=='__main__':trial()