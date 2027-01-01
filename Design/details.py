"""Final ear edits of closely spaced pairs after comparing the renders."""
from remix import *
from patch import gates
TAGS=BASE+('revised',)
def contrast():
    b,_,_=bankdata(TAGS)
    selected=('y00009','y00035','e00006','x02815','y01196')
    # Narrow the transient without collapsing the cloud that follows it.
    b['x02815']['patch']['values'].update(stWidth=50,b_grSpread=.2,dualB=.77)
    # Keep a quiet, stable pitch center underneath the opening octave.
    table(b['y01196']['patch']['values'],'E','Pure',.081,.0,0)
    c=b['y00009']
    a=c['patch']['values']
    a.update(rhDepth=.86,rhRate=3,rhGate=58,rhSmooth=11,rh01=96,rh02=23,rh03=86,
             b_grStart=.231,b_grSize=91,b_grMode=4,b_grScan=.381,dualB=.756,b_attack=52,b_release=651,
             b_envA=116,b_envAmt=2.218,b_envD=667,b_cutoff=1536,
             delay=.149,delayTime=6,feedback=.26,echoTone=3542)
    c['family']='Flutter'
    wording(c,'A muted key with a triplet gate. The upper return travels backwards while the piano pulses. Wheel opens the key and raises the granular layer.')
    c=b['y00035']
    voice=blank(playMode=1,glide=61,bendRange=12,depth=.421,edge=.612)
    table(voice,'C','Felt',.724,.318,12)
    table(voice,'D','Hollow',.266,.491,24,3.6,1,4.1,.132)
    adsr(voice,38,814,.042,89)
    filt(voice,717,.187,1.23,237,17)
    mod(voice,'Wheel','D position',.381)
    mod(voice,'Wheel','Amplitude',.633)
    v=layer(c,voice,'Offbeat fuzz',.269)
    v.update(glide=61,edge=.697)
    # A bouncing low note with separately timed color above the low end.
    gates(v,[100,39,84,56],rate='1/8',depth=.786,gate=83,smooth=19,retrigger=1)
    k={}
    gates(k,[23,91,14,82],rate='1/8',depth=.849,gate=56,smooth=21,retrigger=1)
    v.update({'b_'+key:x for key,x in k.items()})
    wording(c,'Hold the low key for a pumping eighth-note bass. A fuzzy octave answers between the low accents. Wheel opens the bass and raises the answer.')
    c=b['e00006']
    v=c['patch']['values']
    v.update(grStart=.017,grMode=0,grTune=-12,grPan=.433,b_attack=4,b_decay=517,b_sustain=.04,
             b_cutoff=2173,b_depth=.362,dualB=.16,depth=.541,
             delay=.228,feedback=.36,delayTime=0,ping=.58,echoTone=3416,reverb=.201,size=.641)
    wording(c,'A room struck an octave down. The reflections widen after the hit. Wheel darkens the space and adds a high spring.')
    for k in selected:
        c=b[k]
        c['patch']['values']=compact(c['patch']['values'])
    return {k:b[k]for k in selected}
if __name__=='__main__':
    data=contrast()
    save(QA/'ear.json',data)
    tests('ear',data,1)
    stats('ear',data,1)
    run([(k,local(c['patch'],TEMP/'SourceKit'),standard())for k,c in data.items()],TEMP/'ear','ear',threads=1)
    analyze_set(TEMP/'ear',list(data),'ear',workers=1)
    measure('ear')
