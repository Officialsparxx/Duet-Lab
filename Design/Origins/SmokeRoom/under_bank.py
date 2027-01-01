from sleet import *
from shutil import copyfile
def config(which,paths):
    a,b=paths
    p=variant(2,a,b)
    v=p['values']
    v.update(dualA=.974,dualB=.567,output=5.5,grLevel=.982,grDrift=7.,grSize=154,grSpray=.16,grScan=.233,
       wtCLevel=.087,wtCWave=8,wtCPos=.158,wtCStack=2,wtCSpread=.716,wtCDetune=14,wtCFine=-3.8,
       cutoff=748,envAmt=1.19,envA=18,envD=521,envS=.138,edge=.733,attack=13,release=649,
       op1Level=.186,op1Index=.062,op1Sustain=.684,op2Ratio=1.,op2Index=.173,op3Ratio=4.,
       mx1amt=.32,mx2amt=.103,mx4amt=.079,mx5amt=.246,delay=.151,feedback=.236,reverb=.314,size=.659,
       b_attack=12,b_edge=.715,b_decay=1150,b_release=565,b_cutoff=2590,b_envAmt=.26,b_envD=423,b_envA=3,
       b_grLevel=.671,b_grMode=3,b_grDrift=8.,b_grSize=71,b_mx1amt=.165,b_mx5amt=.239,b_mx6amt=.67,b_wtCLevel=.028)
    one,two={},{}
    if which==0:
        rhythm(one,[100,78,94,69],division='1/4',depth=.82,smooth=38,gate=68)
        rhythm(two,[0,90,0,46,0,81,0,69],division='1/8',depth=.967,smooth=24,gate=46)
    elif which==1:
        rhythm(one,[100,76,93,77],division='1/4',depth=.381,smooth=69,gate=47)
        rhythm(two,[100,36,72,0,93,43,89,0],division='1/8',depth=.984,smooth=17,gate=42)
        v.update(dualB=.523,grMode=3,grScan=.29,b_grSize=94,b_grMode=4,grSize=179,wtCLevel=.104,
            b_mx1amt=.244,b_cutoff=1832,b_grScan=.69,envAmt=1.48,filter=1,edge=.752,cutoff=941,release=832,
            mx1amt=.291,op1Level=.113,reverb=.317,delay=.126)
    elif which==2:
        rhythm(one,[100,62,78,48],division='1/8',depth=.851,smooth=61,gate=57)
        rhythm(two,[0,93,0,62],division='1/8',depth=.957,smooth=43,gate=68)
        v.update(dualB=.75,grSize=183,wtCLevel=.069,mx1amt=.379,cutoff=691,b_grSize=167,b_grMode=4,
            b_grScan=.35,release=791,op1Level=.144,envAmt=1.09,filter=1,edge=.794,b_edge=.68,b_grSpray=.34,b_grDrift=14.)
    else:
        rhythm(one,[100,78,92,78],division='1/4',depth=.829,smooth=17,gate=40)
        rhythm(two,[0,83,0,56,0,74,0,67],division='1/8',depth=.984,smooth=20,gate=55)
        v.update(dualB=.661,grSize=138,grSpray=.08,wtCLevel=.072,b_grSize=88,envAmt=1.13,
            b_grMode=3,b_cutoff=2970,filter=1,cutoff=976,mx1amt=.373,delay=.094,op1Level=.127,attack=6)
    v.update(one);v.update({'b_'+k:w for k,w in two.items()})
    p["description"]="Two clocks share one note. Pitched dust on top of a low, moving bed. Hold notes for the pulse or tap the opening. Raise the wheel to bring up the metallic edge. Shape each layer with Rhythm. Try MIDI 40 to 65."
    return canonical(p)
def trial():
    sparks,spray,silt,oxide,smear=sources()
    jobs={}
    for j,ab in enumerate([(oxide,sparks),(smear,sparks),(oxide,sparks),(silt,sparks)]):
        p=config(j,ab)
        for k in [48,60]:
            jobs[f'a{k}.{j}']=(p,schedule(pitch=k,velocity=101,hold=3.39,tail=1.,wheel=[(1.89+.02*i,i*2)for i in range(59)]))
    y=host(jobs,'slow')
    for k in [48,60]:
        comparison('slow'+str(k),{a:v for a,v in y.items() if a.startswith(f'a{k}')})
def final(a,b):
    p=config(2,(a,b))
    p['name']='Smoke Room / Turnstile'
    v=p['values']
    v.update(dualB=.56,release=710,op1Level=.123,grStart=.18,grSize=169,b_grStart=.413,b_grSpray=.42,
             wtCLevel=.064,cutoff=751,edge=.738,rhGate=61,rhSmooth=47,rhDepth=.801,envAmt=1.17,
             b_rhSmooth=29,b_rhGate=55,b_rhDepth=.951,b_grSize=93,b_grLevel=.596,b_cutoff=2310,
             b_mx6amt=.48,output=5.6,chorus=.117,reverb=.324,echoTone=2820,delay=.142)
    v.update(grTune=-12,wtCTune=-12,op1Tune=-12,op2Tune=-12,op3Tune=-12,b_grTune=0,b_wtCTune=0,
             grDrift=10.1,cutoff=887,wtCLevel=.038,op1Level=.091,mx1amt=.198,edge=.823,
             rhDepth=.682,rhGate=74,dualB=.417,b_grSize=62,b_mx6amt=.772,b_cutoff=1852)
    p['description']='Low pulse under scattering tuned metal. A sounds one octave down. Hold one key and raise the wheel to bring the second texture forward. The clocks follow the host. Adjust the gates in Rhythm. Try MIDI 48 to 64.'
    return canonical(p)
def publish():
    sparks,_,_,oxide,_=sources()
    a,b=KIT/'Oxide C.wav',KIT/'Sparks C.wav'
    x=load(oxide)[1]
    x=eq(eq(x,1050,-2.7,1.82),532,-1.6,1.31)
    write(a,level(x,-12.2,-.51))
    s=eq(high(load(sparks)[1],440),1540,-1.6,1.17)
    write(b,level(s,-13.6,-.85))
    save(DESIGN/'Turnstile.json',final(a,b))
if __name__=='__main__':trial()
