from bite import *
def dry(i):
    a,b=rasp(1)
    # Hollow fraction of the spectrum from the FM body, paired with unstable
    # overtones in a much shorter envelope. The onset and the tail play separately.
    a.update(cutoff=930,filter=0,mxRate=5.37,mxFade=364,envA=5,envD=182,envS=.192,envAmt=1.74,
          res=.267,op1Level=.631,op1Wave=0,op1Index=.067,op1Sustain=.866,op2Ratio=2.,op2Fine=-.7,
          op2Index=.332,op2Wave=0,op3Ratio=4.,op3Fine=4.4,op3Index=.165,op4Ratio=3.5,op4Fine=4.6,
          op2Sustain=.424,op2Decay=317,op3Sustain=.55,op3Decay=320,op3Attack=71,op4Decay=194,
          wtCWave=0,wtCLevel=.137,wtCStack=1,wtCDetune=12.,wtDLevel=.052,wtDWave=1,wtDRatio=2.,
          wtCAmount=.071,wtCRoute=1,wtCPos=.071,wtDPos=.433,wtCSpread=.731,wtDFine=2.3,
          attack=6,decay=437,sustain=.671,release=164,edge=.746,mx5amt=.213,mx5src=2,route5D=234,
          mx1amt=.317,mx2amt=.263,mx6amt=.113,mx7amt=-.096,mx8amt=-.039,
          dualA=.78,dualB=.769,chorus=.131,chorusDepth=.66,reverb=.251,preDelay=43,size=.561,delay=.186,echoTone=3120,
          glide=102,bendRange=2,output=.3)
    b.update(attack=2,decay=144,sustain=.049,release=244,envA=2,envD=176,envS=.311,envAmt=1.18,
         cutoff=826,filter=2,edge=.768,res=.14,wtCWave=10,wtCLevel=.257,wtCPos=.63,wtCAmount=.71,wtDLevel=.247,
         wtDRatio=4.01,wtDFine=-5.6,wtCTune=0,wtDWave=11,wtDDetune=13.,wtFWave=10,wtFLevel=.118,wtFRatio=6.31,
         wtELevel=.173,wtETune=0,wtEWave=2,wtEAmount=.84,addLevel=.063,wtCDetune=14.7,wtEDetune=11.,
         addStretch=.39,addTilt=.413,noise=.067,colour=.18,glide=79,
         mx7amt=.167,mx6amt=.198,route7D=47,mx5amt=.083)
    if i==1:
        a.update(op1Index=.041,op3Ratio=2.,op2Index=.167,op2Sustain=.621,wtCLevel=.153,wtCRoute=4,wtCAmount=.917,
            wtDLevel=.086,wtDRatio=1.,wtDWave=8,wtDPos=.091,wtCWave=0,wtCPos=.113,edge=.693,res=.173,
            cutoff=1300,envAmt=.947,envD=556,mx1amt=.29,mx5amt=.19,mx2amt=.206,
            mx6amt=-.46,glide=167,sustain=.81,attack=13,release=222,dualB=.778,delay=.214,reverb=.277)
        b.update(attack=9,decay=372,sustain=.057,grLevel=0,wtCAmount=.571,wtDLevel=.172,wtDRatio=3.,wtDWave=5,
            wtELevel=.107,wtFLevel=.173,wtFRatio=5.08,wtETune=12,wtCTune=12,mx5amt=.291,
            cutoff=1370,noise=.116,edge=.715,glide=112)
    if i==2:
        a.update(op1Index=.094,op2Ratio=2.,op3Ratio=5.,op2Index=.411,op2Decay=111,op3Sustain=.62,wtCLevel=.161,wtCWave=7,
            wtCPos=.212,wtDLevel=.104,wtDWave=1,wtDRatio=1.,wtCAmount=.023,edge=.833,cutoff=641,res=.486,
            envD=187,envA=18,envAmt=1.92,envS=.23,mx1amt=.364,mx5amt=.168,mx6amt=.279,glide=73,
            filter=1,release=133,decay=261,sustain=.529,dualB=.785,reverb=.134,delay=.132,chorus=.096)
        b.update(wtCLevel=.351,wtCTune=0,wtCDetune=10.,wtCAmount=.414,wtDLevel=.147,wtDRatio=2.,wtELevel=.19,
            wtFLevel=.207,wtFDetune=17.,wtFRatio=2.01,wtFWave=1,wtCWave=7,wtEWave=6,wtDWave=2,
            filter=0,cutoff=1310,envA=7,envAmt=1.68,envD=119,res=.22,noise=.041,edge=.873,glide=86,decay=196)
    if i==3:
        a.update(op1Index=.136,op2Ratio=2.,op3Ratio=1.,op4Ratio=5.,op2Index=.369,op3Index=.247,op2Sustain=.39,
            wtCLevel=.097,wtDLevel=.041,wtCRoute=1,wtCAmount=.097,wtCWave=8,wtCPos=.271,wtDWave=7,
            wtDRatio=2.,edge=.694,res=.317,cutoff=1230,envAmt=1.06,envD=127,mx1amt=.48,mx5amt=.37,
            mx2amt=.139,mx6amt=.149,glide=108,attack=3,release=198,dualB=.798,reverb=.237,delay=.171,
            mx4src=1,mx4dst=8,mx4amt=.178)
        b.update(attack=3,decay=296,sustain=.121,wtCLevel=.193,wtCDetune=17.,wtCWave=11,wtCAmount=.561,wtDLevel=.161,
               wtDWave=3,wtDRatio=1.99,wtELevel=.24,wtFLevel=.22,wtEAmount=.97,wtETune=12,wtFRatio=2.51,
               filter=3,cutoff=1534,res=.357,envAmt=1.021,envD=226,noise=.089,edge=.815,glide=152)
    return a,b
def probe():
    jobs={}
    for i in range(4):
        p=named(*dry(i))
        save(DESIGN/f'nv{i}.json',p)
        for k in [48,60,72]:
            jobs[f'v{k}_{i}']=(p,schedule(pitch=k,velocity=107,hold=2.44,tail=1.071,wheel=[(.89+.017*j,2*j)for j in range(63)]))
        jobs[f's{i}']=(p,schedule(pitch=60,velocity=111,hold=.208,tail=1.12))
    y=host(jobs,'hiss')
    for k in [48,60,72]:
        comparison(f'hiss{k}',{a:v for a,v in y.items() if a.startswith(f'v{k}')},-20)
    comparison('hissstabs',{a:v for a,v in y.items() if a.startswith('s')},-20)
def final():
    a,b=dry(0)
    a.update(cutoff=865,envAmt=1.63,envA=9,envD=187,envS=.215,res=.343,
             op1Index=.103,op2Sustain=.466,wtCLevel=.186,wtCWave='Hollow',wtCRoute='FM D',wtDLevel=.058,wtCPos=.096,
             mx1amt=.302,mx2amt=.172,mx5amt=.236,mx6amt=.167,mx7amt=-.136,
             # The main level falls gently with key number. Counteract the equal-tempered
             # spacing of upper harmonics with a flatter cutoff curve above the middle.
             src3=4,amt3=.074,dst3=1,mx8src=4,mx8dst=5,mx8amt=-.381,
             attack=4,edge=.738,dualB=.751,glide=108,output=.85,chorus=.164,reverb=.224,delay=.161)
    b.update(attack=3,noise=.041,decay=204,sustain=.069,wtCLevel=.234,wtDLevel=.211,
             wtFRatio=5.77,wtELevel=.164,cutoff=896,res=.141,edge=.757,src1=4,dst1=5,amt1=-.218,glide=94)
    p=named(a,b)
    p['description']='Hollow mono lead. A four-operator cascade and a short, ragged high layer. Taps bark. Overlap notes to glide without a fresh attack. Use the wheel to growl. Try MIDI 44 to 69.'
    p['layerName']='Frayed edge'
    return p
def publish():save(DESIGN/'Nerve.json',final())
if __name__=='__main__':probe()
