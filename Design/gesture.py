"""Playing envelopes, interaction, and space for the Wildcards audition deck.

Each row is a gesture, not a finished program. Timing is in ms, cutoff is Hz,
and contour intensity is in octaves. All pitches are relative to the user's key.
"""
from scenes import *

#                  A amp             B amp               filter cutoff/resonance/amount/attack/decay   space   register
SHAPES={
 'chop':    ((1,332,.07,93),    (33,179,.009,117), (1151,.36,2.18,3,176),     'booth', (0,12,12,24)),
 'scoop':   ((2,649,.11,241),   (2,383,.03,124),   (782,.526,2.47,47,368),    'booth', (0,0,12,-12)),
 'pluck':   ((1,764,.067,213),  (2,260,.028,148),  (1836,.174,2.41,1,236),    'yard',  (0,0,12,12)),
 'pluck2':  ((2,1142,.126,617), (137,1834,.35,1318),(1924,.196,1.44,2,558),   'glass', (0,0,-12,12)),
 'mallet':  ((1,387,.029,269),  (8,681,.085,526),  (2150,.213,1.13,1,195),    'room',  (0,0,12,-12)),
 'bell':    ((3,2872,.127,1512),(14,1809,.15,1243),(2961,.106,1.61,1,879),    'glass', (0,12,12,-12,24)),
 'chink':   ((1,292,.024,259),  (21,527,.01,262),  (2561,.297,1.873,2,138),   'street',(0,0,12,24)),
 'felt':    ((4,2489,.169,359), (35,2317,.316,874),(1281,.097,1.29,2,578),    'room',  (0,0,-12,12)),
 'tine':    ((2,1182,.126,382), (17,2611,.384,387),(1811,.155,1.711,3,394),   'studio',(0,0,0,-12)),
 'organ':   ((5,537,.83,177),   (36,981,.701,391), (3062,.178,.64,61,1410),   'rotor', (0,12,12,24,-12)),
 'wash':    ((299,2389,.769,2096),(541,1526,.728,2488),(2563,.12,1.49,764,2381),'cloud',(-12,0,12,12)),
 'swell':   ((530,3613,.704,2124),(791,2711,.82,2831),(1239,.156,2.32,1426,1797),'cloud',(12,12,24)),
 'bed':     ((137,2271,.828,1644),(398,1862,.691,2221),(612,.329,1.35,634,2011),'tunnel',(0,0,12,12,24)),
 'veil':    ((83,1836,.674,1556),(27,2814,.69,1051),(2310,.251,1.248,312,1882),'cloud',(0,0,-12,-12,12)),
 'reverse': ((388,757,.25,882), (24,658,.029,451), (2327,.271,1.62,543,276), 'long',  (0,0,12,-12)),
 'strings': ((78,1115,.751,1022),(171,2395,.671,1602),(2262,.162,1.482,205,1315),'hall', (0,0,12,-12)),
 'big':     ((24,1252,.776,954),(108,1528,.65,1682),(1611,.203,1.952,17,1467),'long',  (0,0,12,-12,12)),
 'stab':    ((2,393,.038,133),  (12,231,.02,191), (1218,.296,2.245,8,211),    'street',(0,0,12,24,-12)),
 'brass':   ((27,1162,.598,376),(73,823,.671,421),(2175,.314,1.03,72,626),    'hall',  (0,0,12,-12)),
 'vowel':   ((43,962,.695,718), (78,1760,.531,1039),(1329,.41,1.56,229,391),  'long',  (0,0,12,-12)),
 'breath':  ((38,928,.69,437),  (171,798,.636,869),(2193,.141,1.12,71,748),   'glass', (0,0,12,-12)),
 'slide':   ((3,723,.596,146),  (7,349,.264,253),  (1261,.386,1.97,9,544),    'street',(0,0,12,12,-12)),
 'smooth':  ((18,1025,.732,161),(96,948,.414,352), (1636,.214,1.201,23,426),  'studio',(0,0,12,-12)),
 'chip':    ((1,424,.357,98),   (17,268,.052,147), (1772,.438,1.754,14,267),  'booth', (0,12,12,24)),
 'bite':    ((2,441,.138,227),  (12,438,.042,327), (1413,.369,2.526,4,289),   'street',(0,12,12,24,-12)),
 'scorch':  ((9,1294,.76,537),  (111,833,.489,1016),(1545,.292,2.26,12,531),  'tunnel',(0,12,12,24)),
 'clock':   ((12,873,.813,271), (161,1809,.673,901),(926,.219,1.743,83,1102), 'studio',(0,12,12,-12)),
 'turn':    ((73,1912,.74,919), (31,1814,.706,791),(1271,.18,1.775,386,953),  'long',  (0,12,12,-12)),
 'coil':    ((2,1145,.652,261), (46,927,.53,411),  (1669,.349,1.686,47,622),   'booth', (0,0,12,12,24)),
 'splinter':((5,795,.137,688),  (38,1186,.378,941),(2641,.37,1.469,98,373),    'shard', (0,-12,-12)),
 'mirror':  ((3,613,.078,550),  (311,926,.121,709),(2374,.257,1.36,3,524),     'shard', (12,-12,24)),
 'bass':    ((3,993,.69,111),   (5,557,.216,136), (438,.218,2.255,6,433),      'none',  (12,12,24)),
 'rub':     ((2,863,.412,137),  (2,279,.025,147), (491,.297,2.036,18,252),     'none',  (12,12,24)),
 'floor':   ((4,2944,.671,181), (6,616,.032,172), (292,.128,1.46,7,194),      'none',  (12,24,24)),
}
# Verb, size, early gap, echo, taps, regeneration, chorus, chorus speed, damping, echo cutoff.
ROOMS={
 'none':   (0,0,0,0,[0],0,0,.1,.5,3000),
 'booth':  (.063,.271,11,.021,[0,6],.09,.024,.446,.633,3214),
 'street': (.106,.394,27,.127,[0,1,2,6],.236,.051,.32,.463,2926),
 'studio': (.134,.426,19,.061,[1,2,3],.176,.178,.241,.548,3758),
 'room':   (.167,.511,16,.029,[1,3],.174,.046,.239,.511,4728),
 'yard':   (.204,.739,38,.093,[2,4,6],.211,.034,.332,.669,3544),
 'glass':  (.236,.692,24,.148,[1,2,4,7],.319,.103,.184,.32,5682),
 'rotor':  (.171,.591,27,.013,[2],.156,.309,2.131,.612,1837),
 'cloud':  (.286,.844,39,.132,[2,3,4,5],.351,.159,.183,.433,3669),
 'tunnel': (.163,.827,61,.094,[0,1,3,4],.31,.093,.12,.712,1994),
 'long':   (.205,.723,28,.105,[1,2,3,5,7],.261,.121,.273,.461,3164),
 'hall':   (.241,.779,48,.045,[2,4],.183,.097,.32,.469,2681),
 'shard':  (.146,.571,23,.226,[0,1,2,6,7],.389,.096,.743,.501,6055),
}
LINERS={
 'clock':[[100,58],[100,19,71,38],[100,49,60,31,94,24,66,32],[95,0,68,13,94,30,24,55]],
 'turn':[[100,89,29,0],[100,82,55,27,10,35,62,89],[47,86,100,77],[100,65,22,54,95,94,81,42]],
 'coil':[[100,51,37],[100,17,69],[92,35,51,98,0,69],[100,37,70,83,54,0,100,16,51,81,31,28]]
}
def stretch(shape,r):
    times=r.uniform(.677,1.482)
    a,d,s,z=shape
    return (max(1,a*r.uniform(.41,1.754)),d*times,s*r.uniform(.782,1.124),z*r.uniform(.614,1.367))
def room(v,name,r):
    if name=='none':return
    wet,size,early,db,div,fb,c,speed,damp,hi=ROOMS[name]
    f=r.uniform
    halo(v,wet*f(.563,1.271),min(.961,size*f(.891,1.162)),early*f(.45,1.57),
         db*f(.58,1.39) if name=='shard' or r.random()>.27 else 0,
         r.choice(div),fb*f(.671,1.286),c*f(.318,1.42),speed*f(.63,1.33),
         damp*f(.669,1.261),hi*f(.619,1.54))
    v['ping']=f(.325,1)
    v['chorusDepth']=f(.229,.624)

def animate(a,b,scene,front,shadow,reg,r):
    """Allocate at most two extra routes per layer to the signature gesture."""
    c=scene.code
    f=r.uniform
    if c=='chop':
        mod(a,'Velocity','Pitch',f(-.125,-.036),mul(1,55,0,51))
        mod(b,'Contour','Pitch',r.choice([-1,1])*f(.19,.63),env(7,r.randint(71,200),0,93,1.12))
        mod(b,'Pressure','Cutoff',.31)
    elif c in ('scoop','slide'):
        # Add a moving formant without thinning the whole instrument.
        b.update(filter=3,envA=r.randint(27,122),envD=r.randint(278,731),envAmt=f(1.26,2.88),
                 cutoff=r.randint(588,1467),res=f(.31,.557))
        mod(a,'Velocity','Pitch',f(-.162,-.04),mul(1,76,0,36))
        mod(b,'LFO 2','Cutoff',f(.078,.217))
        b.update(mxWave=r.choice([0,1,5]),mxRate=f(.847,2.648))
    elif c in ('pluck','mallet','chink'):
        mod(a,'Velocity','Pitch',f(.024,.131),mul(1,r.randint(17,57),0,20,1.3))
        mod(b,'Random','Pitch',.007)
        mod(b,'Velocity','Amplitude',.31,mul(1,127,.021,71))
    elif c in ('pluck2','felt','tine','bell'):
        mod(a,'Velocity','Amplitude',.201,mul(1,251,0,93))
        mod(b,'LFO 2','Pitch',f(.003,.014))
        mod(b,'LFO 1','Pan',f(.042,.206))
        b.update(mxRate=f(.343,2.45),mxWave=r.choice([0,1,5]),mxFade=126)
    elif c=='organ':
        a.update(lfoRate=f(3.532,6.424))
        mod(a,'LFO 1','Amplitude',f(.073,.168))
        b.update(mxWave=0,mxRate=f(2.931,6.282),mxFade=r.randint(221,673))
        mod(b,'LFO 2','Pan',f(.192,.451))
        mod(b,'LFO 2','Pitch',f(.008,.017))
    elif c in ('wash','bed','veil','swell'):
        mod(a,'LFO 2','Cutoff',f(.092,.277))
        mod(b,'LFO 1','Pan',f(.128,.354))
        mod(b,'Drift','Pitch',f(.005,.016))
        # Upper partial cluster can enter after the initial breath.
        if c in ('wash','swell'):
            table(a,'E',r.choice(['Bow','Haze','Choir','Pure','Prism'] ),.0,f(.1,.64),12,3.8,1,7.1,.082)
            mod(a,'Envelope 3','E level',f(.104,.284))
            a.update(mxDelay=r.randint(198,519),mxAttack=r.randint(523,1234),mxSustain=.357,mxDecay=1524)
    elif c=='reverse':
        if front[0]=='s':
            a.update(stMode=2,stStart=r.randint(8,38))
        elif front[0]=='g':
            a.update(grMode=1,grStart=f(.08,.569))
            for i in range(1,9):
                if a.get(f'mx{i}dst')==cv('mx1dst','Grain start'):
                    a[f'mx{i}dst']=cv('mx1dst','Pan')
        else:
            # A one-shot can expire before a slow envelope. Reinforce its rise.
            table(a,'E',r.choice(['Felt','Haze','Hollow','Prism','Choir']),f(.282,.493),.1,0,-2.4,1,4.7)
            mod(a,'Amp env','E position',.632)
            a['attack']=min(266,a['attack'])
        mod(b,'Envelope 3','Pitch',f(-.09,-.02),env(1,r.randint(93,312),0,80))
        mod(b,'Random','Pan',.163)
    elif c in ('strings','brass','breath','smooth'):
        mod(a,'Velocity','Pitch',f(-.104,-.019),mul(4,r.randint(101,208),0,53))
        b.update(mxRate=f(4.165,5.877),mxWave=0,mxFade=r.randint(169,611))
        mod(b,'LFO 2','Pitch',f(.008,.027))
        mod(b,'Velocity','Cutoff',.11)
        if c in ('smooth','breath'):
            mod(a,'LFO 2','Pitch',f(.004,.011))
            a.update(mxRate=f(4.878,6.246),mxWave=0,mxFade=r.randint(332,803))
    elif c in ('stab','big'):
        mod(a,'Velocity','Pitch',f(-.084,-.019),mul(1,r.randint(42,115),0,37))
        table(b,'E',r.choice(['Bow','Brass','Haze','Wire']),f(.081,.241),f(.165,.843),0,-4.3,2,8.2,-.142)
        mod(b,'Envelope 3','E pitch',f(.01,.134),env(1,r.randint(61,151),0,99))
        mod(b,'Pressure','E level',.175)
    elif c=='vowel':
        a.update(mxRate=f(.349,1.173),mxWave=r.choice([0,1,5]))
        mod(a,'LFO 2','Cutoff',f(.076,.217))
        b.update(filter=3,cutoff=r.randint(712,1517),res=f(.331,.671),envAmt=f(.65,1.68),
                 envA=r.randint(74,415),envD=r.randint(315,1280))
        mod(b,'LFO 2','Cutoff',-.132)
        mod(b,'Pressure','Resonance',.18)
    elif c in ('chip','bite','scorch'):
        # A high-passed pair of partials tears over the tone, with a separate drop.
        table(b,'E',r.choice(['Pulse','Hollow','Brass','Rust','Prism']),f(.087,.21),.17,
              12,r.uniform(-7,7),route=r.choice([1,2]),amount=f(.161,.707))
        table(b,'F',r.choice(['Pure','Felt','Wire']),.068,.21,12,0,ratio=r.choice([.5,1,2,3,4]))
        mod(b,'Contour','E position',.674)
        mod(b,'Velocity','EF FM / ring',.37,mul(1,153,.031,72))
        b.update(filter=2,cutoff=r.randint(357,1206),envAmt=f(-1.21,-.656))
        mod(a,'Velocity','Pitch',r.choice([1,-1])*f(.043,.169),mul(1,r.randint(19,77),0,26))
    elif c in LINERS:
        row=r.choice(LINERS[c])
        rate=r.choice({'clock':['1/8','1/8','1/16','1/4'],'turn':['1/4','1/8','1/8 D'],'coil':['1/16 T','1/8 T']}[c])
        atk={'clock':r.randint(7,24),'turn':r.randint(33,71),'coil':r.randint(4,15)}[c]
        gates(a,row,rate,f(.72,.993),r.randint(49,87),atk,r.randint(0,5),int(c=='coil'))
        mod(a,'Rhythm','Cutoff',f(.116,.298))
        if c!='clock':
            inv=[100-int(.81*x)for x in row]
            gates(b,inv,rate,f(.47,.932),r.randint(67,98),int(atk*1.52),a['rhSwing'],a['rhSync'])
            mod(b,'Rhythm','Pan',r.choice([-1,1])*.28)
        else:
            b.update(mxSync=4,mxWave=r.choice([0,1,3]))
            mod(b,'LFO 2','Amplitude',.44)
        mod(b,'Pressure','Cutoff',.27)
    elif c in ('splinter','mirror'):
        if c=='splinter':
            a.update(mxDelay=r.randint(17,80),mxAttack=r.randint(54,361),mxDecay=725,mxSustain=.08)
            mod(a,'Envelope 3','Pitch',r.choice([-.75,-.33,.45,1]))
            mod(b,'LFO 1','Pan',.326)
        else:
            mod(b,'Contour','Amplitude',-.982,env(1,r.randint(425,1031),0,300,.7))
            mod(b,'LFO 1','Pan',.391)
    elif c in ('floor','bass','rub'):
        # Root at the played pitch. Color above it, no octave below an 808.
        a.update(depth=0,spread=0,panA=0,panB=0,addSpread=0)
        table(a,'E','Pure',.821 if c=='floor' else f(.227,.541),0)
        if c=='floor':
            for key in ('levelA','levelB','op1Level','op3Level','wtCLevel','wtDLevel','addLevel'):
                if key in a:a[key]*=.358
        b.update(filter=2,cutoff=r.randint(172,342),envAmt=.29,depth=.406)
        mod(a,'Velocity','E pitch',f(.014,.058),mul(1,r.randint(16,43),0,29))
        mod(b,'Velocity','Cutoff',.162,mul(2,93,0,73))
    else:
        raise KeyError(c)

def make(s,ca,cb,j):
    c=s.code
    r=seeded('Wildcards performance 3',c,ca,cb,j)
    f=r.uniform
    aa,ba,contour,space,octaves=SHAPES[c]
    dark=space=='none'
    reg=r.choice(octaves)
    a,wa=voice(ca,r,c,0,True,dark)
    b,wb=voice(cb,r,c,reg,False,dark)
    amp(a,*stretch(aa,r))
    amp(b,*stretch(ba,r))
    pole,res,amt,up,d=contour
    color=2**f(-1.064,.84)
    filt(a,pole*color,res*f(.692,1.18),amt*f(.654,1.247),d*f(.594,1.503),
         max(1,up*f(.43,1.67)),f(.021,.346),a['release'],int(r.random()<.462))
    filt(b,pole*2**f(-.419,1.567),res*f(.367,1.16),amt*f(.321,1.123),d*f(.378,2.323),
         max(1,up*f(.138,2.47)),f(.033,.493),b['release'],r.choice([0,0,1,4]))
    if reg==24:b['cutoff']=min(9911,b['cutoff']*1.61)
    mono=s.mono
    glide=r.randint(25,131) if mono else 0
    if c=='chip':glide=r.randint(18,59)
    for q in (a,b):
        edge={'big':(.65,.84),'bite':(.67,.931),'scorch':(.814,1.),'chip':(.671,.821),
              'floor':(.533,.651),'bass':(.631,.814),'rub':(.614,.72),'stab':(.632,.864)}.get(c,(.489,.679))
        q.update(playMode=mono,glide=glide,bendRange=12 if dark else 2,edge=f(*edge),depth=f(.51,.736),
                 lfoRate=f(.077,.712),mxWave=r.choice([0,0,1,5]),mxRate=f(.083,.816),
                 mxPhase=f(0,1),mxSkew=f(.224,.768),mxFade=r.randint(41,346))
    # Keep breath, timbral movement, and pitch identity independent.
    if c in ('strings','breath','felt','veil','bed','chop','mallet'):
        a.update(noise=f(.0014,.0096),colour=f(.161,.564))
    animate(a,b,s,ca,cb,reg,r)
    room(a,space,r)
    # One wheel always moves the front and separately the defining color of B.
    if c=='reverse' and ca[0]=='g':wa=('Cutoff',.193)
    w1,w2=wa,wb
    if w1[0]==w2[0]=='Cutoff':
        w2=('Amplitude',.59)
    mod(a,'Wheel',*w1)
    mod(b,'Wheel',*w2)
    mod(a,'Velocity','Cutoff',f(.113,.269) if not dark else .112,mul(3,r.randint(74,411),.177,116))
    mod(a,'Pressure','Cutoff',.223)
    if not dark:
        mod(b,'Key','Cutoff',f(.079,.212) if b['filter']!=2 else -.045)
        mod(a,'Key','Cutoff',f(.102,.236))
    if reg==24 or dark:vol=f(.314,.581)
    elif cb[0] in 'gmsr':vol=f(.621,.936)
    else:vol=f(.418,.783)
    if ca[0] in 'gmsr' and cb[0] in 'fwvh':vol*=.854
    if c=='veil':vol=max(.545,vol)
    if c=='floor':vol*=.579
    if c=='mirror':vol=min(.95,vol*1.296)
    if c=='splinter':vol=max(vol,.746)
    if ca[0]=='m':a['msWidth']=r.randint(85,113)
    if cb[0]=='m':b['msWidth']=r.randint(91,127)
    wheel=f'Wheel moves {w1[0]} on A and {w2[0]} on B.'
    desc=s.cue+' '+wheel
    tags=s.tags.split()+[label(ca),label(cb)]
    meta={'a':ca,'b':cb,'j':j,'reg':reg,'space':space,'wheel':wheel}
    return Candidate(c+' '+str(j),s.family,desc,a,b,label(cb),vol,1,tuple(tags),c,s.focus,meta)
