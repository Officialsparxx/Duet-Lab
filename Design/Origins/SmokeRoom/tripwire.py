"""Held-key texture studies. No pitch sequencing. Each layer has its own clocked modulation grid."""
from craft import *
def prototype(i):
    a=values(role=0,phase=2,attack=11,decay=710,sustain=.754,release=344,cutoff=904,filter=1,res=.33,
       edge=.723,depth=.5,motion=.481,mxWave=5,mxRate=1.78,mxFade=172,lfoRate=.29,sync='2 bars',
       envA=17,envD=431,envS=.15,envR=526,envAmt=.68,dualA=.8,dualB=.69,output=-3.7,
       chorus=.126,chorusRate=.31,chorusDepth=.57,delay=.107,delayTime=2,feedback=.29,echoTone=1870,
       reverb=.193,size=.61,damp=.51,preDelay=24,
       wtCWave='Hollow',wtCPos=.17,wtCStack=2,wtCLevel=.39,wtCDetune=10,wtCSpread=.57,
       wtCRoute='FM D',wtCAmount=.033,wtCFine=-3.,wtDWave='Wire',wtDLevel=.064,
       wtDPos=.282,wtDRatio=2.,wtDFine=2.,wtDPan=.258,
       op1Wave='Tine',op1Ratio=1.,op1Level=.271,op1Pan=-.11,op1Source=2,op1Index=.097,op1Sustain=.666,
       op2Ratio=3.0,op2Fine=-3.,op2Wave='Sine',op2Source=3,op2Index=.039,op2Attack=71,op2Decay=851,op2Sustain=.68,
       op3Ratio=2.,op3Attack=32,op3Decay=850,op3Sustain=.53,op3Fine=3.8)
    rhythm(a,[100,72,82,59,91,74,81,68],division='1/8',depth=.883,smooth=14,gate=61)
    route(a,'Rhythm','Cutoff',.27)
    route(a,'Rhythm','FM index',.11)
    route(a,'LFO 2','C position',.291)
    route(a,'LFO 1','D position',.277)
    route(a,'Wheel','Cutoff',.241)
    route(a,'Wheel','CD FM / ring',.183)
    route(a,'Key','Cutoff',.38)
    route(a,'Velocity','Amplitude',.29,2,1,190,0,86,2.44)
    b=values(phase=2,attack=37,decay=1584,sustain=.74,release=524,filter=0,cutoff=1610,envAmt=.44,
       envA=206,envD=1011,envS=.16,envR=361,res=.231,mxWave=5,mxRate=.47,lfoShape=0,sync='1 bar',
       edge=.683,depth=.53,motion=.458,wtCLevel=.162,wtCWave='Breath',wtCPos=.35,wtCTune=12,
       wtCStack=2,wtCDetune=21.,wtCSpread=.776,wtCFine=-2.8,wtCPan=.161,wtCRoute='Ring A',wtCAmount=.418,
       wtDWave='Haze',wtDLevel=.114,wtDPos=.35,wtDStack=1,wtDDetune=7,wtDFine=2.9,
       addLevel=.118,addH1=.18,addH2=.172,addH3=.021,addH4=.134,addH5=.067,addH6=.02,addH8=.123,
       addH10=.073,addH12=.042,addH16=.027,addPhase=2,addSpread=.89,addTilt=.43,addStretch=.13,
       addFine=3.7)
    rhythm(b,[0,91,0,63,0,86,0,71],division='1/16',depth=.91,smooth=26,gate=88)
    route(b,'Rhythm','Cutoff',.218)
    route(b,'LFO 1','Pan',.47)
    route(b,'LFO 2','C position',.419)
    route(b,'Rhythm','D position',.47)
    route(b,'Wheel','Add tilt',.38)
    route(b,'Wheel','Amplitude',.637)
    route(b,'Pressure','D level',.181)
    route(b,'Key','Cutoff',.306)
    if i==1:
        a.update(wtCWave='Bow',wtDWave='Hollow',wtDLevel=.164,wtDRatio=1.,wtCStack=3,wtCDetune=17,
            cutoff=545,envAmt=1.36,envA=96,envD=705,envS=.22,res=.261,op1Level=.172,op1Wave=2,
            op2Ratio=1.,mx1amt=.317,mx2amt=.162,release=761,dualB=.914,dualA=.712,reverb=.34,
            delay=.14,size=.7,chorus=.169,feedback=.34,preDelay=44)
        rhythm(a,[100,67,86,75],division='1/8',depth=.849,smooth=43,gate=56)
        b.update(attack=73,cutoff=910,wtCTune=0,wtDWave='Choir',wtDStack=2,wtDDetune=13,wtDLevel=.209,
            wtCAmount=.249,addLevel=.102,addStretch=-.14,mx1amt=.22,release=864)
        rhythm(b,[0,100,0,79],division='1/8',depth=.89,smooth=51,gate=81)
    if i==2:
        a.update(wtCWave='Wire',wtDWave='Rust',wtDLevel=.097,wtDRatio=2.,wtCStack=1,wtCDetune=7,
            cutoff=697,envAmt=.48,envA=7,envD=203,res=.543,op1Level=.244,op1Wave=0,op2Ratio=2.,
            mx1amt=.441,mx2amt=.214,release=276,dualB=.643,dualA=.719,reverb=.155,
            delay=.125,size=.415,chorus=.082,preDelay=21,edge=.795)
        rhythm(a,[100,77,89,70],division='1/8',depth=.91,smooth=23,gate=42)
        b.update(attack=13,cutoff=1730,wtCTune=12,wtDWave='Prism',wtDLevel=.14,wtDStack=1,wtDDetune=7,
            addLevel=.066,wtCAmount=.42,addStretch=.35,mx1amt=.142,mx2amt=.27,release=273)
        rhythm(b,[0,100,0,56,0,81,0,63],division='1/16',depth=.94,smooth=12,gate=51)
    if i==3:
        a.update(wtCWave='Brass',wtDWave='Pulse',wtCLevel=.348,wtDLevel=.163,wtDStack=1,wtDDetune=9.,
            wtDRatio=1.,cutoff=637,envAmt=1.06,envA=41,envD=504,envS=.24,res=.212,op1Level=.172,op1Wave=2,
            op2Ratio=2.,mx1amt=.372,mx2amt=.17,release=536,dualB=.696,dualA=.638,reverb=.267,
            delay=.153,size=.66,chorus=.139,feedback=.29,preDelay=53)
        rhythm(a,[100,78,85,57],division='1/8',depth=.729,smooth=66,gate=66)
        b.update(attack=95,cutoff=821,envAmt=.86,wtCTune=0,wtDWave='Hollow',wtDStack=2,wtDDetune=18,wtDLevel=.18,
            wtCAmount=.342,addLevel=.128,addStretch=-.17,mx1amt=.36,release=802)
        rhythm(b,[88,69,87,64],division='1/4',depth=.91,smooth=63,gate=68)
    return a,b
def example(i):
    return patch('Underpass',*prototype(i),'Response','Dual tremolo with a moving metallic response. Hold one note. Wheel opens the center and adds grit. Rhythm sets pulse length. Both parts follow the host.')
def listen():
    jobs={}
    for i in range(4):
        p=example(i)
        save(DESIGN/f'under{i}.json',p)
        for k in [48,60]:
            jobs[f'v{k}.{i}']=(p,schedule(hold=3.36,tail=1.06,pitch=k,velocity=102,wheel=[(1.8+.018*j,2*j)for j in range(61)]))
    y=host(jobs,'under')
    for k in [48,60]:
        comparison('under'+str(k),{a:v for a,v in y.items() if a.startswith(f'v{k}')})
if __name__=='__main__':listen()