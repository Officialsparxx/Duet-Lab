from nerve import *
def rasp(i):
    a,b=style([3,2,4,1][i])
    a.update(dualA=.779,dualB=.761,output=-1.2,chorus=.149,chorusDepth=.541,reverb=.192,delay=.156,delayTime=2,
        wtCLevel=.25,wtCStack=2,wtCSpread=.59,wtCDetune=8.2,wtDLevel=.251,wtDStack=1,wtDDetune=4.6,wtDSpread=.56,wtDPan=.131,
        edge=.884,envA=14,envD=283,envS=.19,cutoff=880,envAmt=1.81,filter=1,res=.416,op1Index=.224,
        op2Index=.351,op3Index=.231,op3Sustain=.48,op2Sustain=.72,op1Level=.439,op1Pan=-.061,
        lfoRate=1.43,mxAttack=261,mxDelay=31,mxDecay=1123,mxSustain=.263,
        mx5amt=.239,mx6amt=.287,mx1amt=.302,mx2amt=.252,mx7amt=-.129,mx3amt=.007,glide=81)
    b.update(edge=.873,filter=2,cutoff=1190,res=.137,envAmt=.91,envA=341,envD=656,envS=.09,attack=9,decay=462,sustain=.644,
       phase=2,addLevel=.148,addTilt=.381,addStretch=.13,addH1=.31,addH2=.11,addH4=.21,addH8=.17,addH9=.128,addH11=.081,
       wtCLevel=.317,wtCWave=10,wtCRoute='FM D',wtCAmount=.49,wtCPos=.713,wtCTune=12,wtCFine=-8.,wtCStack=2,wtCDetune=22,wtCSpread=.812,wtCPan=.241,
       wtDWave=2,wtDLevel=.281,wtDStack=1,wtDRatio=2.,wtDFine=-6.8,wtDPan=-.219,wtDSpread=.817,
       wtEWave=7,wtEPos=.66,wtELevel=.201,wtETune=0,wtEStack=1,wtEDetune=9.7,wtERoute='Ring F',wtEAmount=.614,wtEPan=-.21,
       wtFWave=11,wtFLevel=.258,wtFFine=7.4,wtFPos=.31,wtFRatio=3.,wtFPan=.184,wtFStack=1,wtFDetune=12.3,
       glide=102,mxRate=1.64,mxWave=5,mx5amt=.37,mx4amt=.213,mx6amt=.463,mx7amt=.227)
    if i==1:
        a.update(cutoff=1210,res=.22,envAmt=1.53,envA=7,envD=382,envS=.221,wtCWave=5,wtCAmount=.264,wtDWave=0,
            wtDRatio=2.,op1Wave=0,op1Level=.511,op1Index=.148,op2Index=.226,op2Wave=0,op2Ratio=2.,op3Ratio=1.,op3Index=.48,
            op4Ratio=4.,op3Fine=1.2,mx2amt=.297,wtDLevel=.088,wtCStack=1,wtCDetune=5.,dualB=.669,release=227,
            edge=.777,glide=132,attack=12,delay=.184,reverb=.251,preDelay=48)
        b.update(wtCWave=6,wtDWave=11,wtCAmount=.263,wtEWave=5,wtFWave=2,cutoff=1520,wtETune=12,wtFRatio=2.,
            sustain=.423,decay=743,attack=46,envAmt=.51,envA=47,envD=317,wtCDetune=14.,wtCLevel=.237,wtDLevel=.153,
            addLevel=.078,wtFLevel=.091,wtELevel=.138,addStretch=-.14,edge=.773,glide=167)
    if i==2:
        a.update(wtCWave=11,wtDWave=10,wtCAmount=.143,wtDLevel=.219,wtDRatio=1.,op1Wave=1,op1Index=.263,op2Ratio=2.,
            op2Index=.139,op3Ratio=3.,op4Ratio=2.,op2Fine=-3.,op1Sustain=.73,op2Sustain=.592,glide=73,
            cutoff=838,envAmt=1.67,envD=347,envA=17,res=.462,edge=.924,dualB=.76,delay=.107,reverb=.139,chorus=.123)
        b.update(wtCStack=1,wtCDetune=18,wtCWave=7,wtCPos=.51,wtDWave=1,wtDRatio=2.,wtEWave=2,wtFLevel=.153,wtFRatio=3.,
            wtDLevel=.174,wtCTune=0,wtCAmount=.679,wtCLevel=.349,addLevel=.103,wtEAmount=.867,attack=12,
            envA=37,envD=617,envAmt=1.26,cutoff=1203,glide=89,res=.221)
    if i==3:
        a.update(op1Index=.136,op1Level=.41,op2Ratio=1.,op3Ratio=2.,op2Index=.248,op2Sustain=.614,filter=1,res=.557,
            cutoff=693,envA=5,envD=201,envS=.16,envAmt=2.48,wtCAmount=.038,wtDLevel=.183,wtCPos=.413,wtCLevel=.232,wtCWave=8,
            wtDRatio=2.,wtDWave=1,mx1amt=.192,dualB=.724,chorus=.117,reverb=.198,glide=67,delay=.113)
        b.update(wtCWave=10,wtCLevel=.231,wtDLevel=.209,wtDWave=7,wtEWave=11,wtFWave=1,wtFRatio=3.,
            wtCAmount=.516,wtEAmount=.471,wtFLevel=.083,wtELevel=.191,addLevel=.059,wtCDetune=9.3,
            attack=3,decay=261,sustain=.28,envA=12,envD=427,envS=.31,envAmt=.537,cutoff=924,glide=93,edge=.869)
    return a,b
def probe():
    jobs={}
    for i in range(4):
        p=named(*rasp(i))
        save(DESIGN/f'rasp{i}.json',p)
        for k in [48,60,72]:
            jobs[f'v{k}_{i}']=(p,schedule(pitch=k,velocity=107,hold=2.42,tail=1.08,wheel=[(.83+.017*j,2*j) for j in range(63)]))
        jobs[f's{i}']=(p,schedule(pitch=60,velocity=111,hold=.179,tail=.91))
    y=host(jobs,'rasp')
    for k in [48,60,72]:
        comparison(f'rasp{k}',{a:v for a,v in y.items() if a.startswith(f'v{k}')},-20)
    comparison('raspstabs',{a:v for a,v in y.items() if a.startswith('s')},-20)
if __name__=='__main__':probe()