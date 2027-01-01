"""Alternative architectures based on the new articulated recordings.
A smaller set of responsive one-key effects is deliberately marked as such.
"""
from tactile import *
from listen import analyze_set
from motion import measure
from dataclasses import dataclass
@dataclass(frozen=True)
class Form:
    key:str
    family:str
    left:str
    right:list
    focus:int
    clue:str
    terms:str

def Q(s):return ['q'+v for v in s.split()]
def source_name(k):return MANUAL[int(k[1:])].name if k[0]=='q'else label(k)
MALET=Q('2 5 6 10 11 12 14 16 17 18 26 29')
TUNES=Q('0 1 2 3 4 5 7 9 11 13 15 17 18 19 22 23 25 27 28 30')
FLASH=Q('2 7 9 10 11 12 13 14 16 17 18 19 20 21 24 26 27 29 31')
SHADOW=Q('1 3 4 5 15 17 22 23 25 27 28 30')
GLOW=G('1 2 6 8 9 10 11 14 16 17 21 22 25 26 27 28 30 32 36 38 39 41 43')
SILK=H('0 1 5 6 8 10 13 16 20')+F('0 4 5 8 16 17 21 25')+W('2 4 6 10 18 19 28')
DESK=[
 Form('lamps','Muted keys','0 1 2 5 7 9 12 13 17 18 19',SHADOW+GLOW+SILK,60,
      'A played key over a soft moving return. Balance B like a send.','dusty piano intimate muted'),
 Form('levers','Bent plucks','2 6 7 9 11 12 13 14 16 19 20 21 24 29',PICK+FLASH+R('1 2 3 4 8 9'),62,
      'A second string pulls into focus on the way out. Short low taps feel very different from held high notes.','guitar bite flick clav pluck'),
 Form('chime','Bells','1 5 6 10 11 14 16 17 18 26 29',GLASS+SHADOW+MALET,65,
      'The struck object dies away into a diffuse tail. Pressure lights the upper partials.','bell bronze cool metallic'),
 Form('touch','Mallets','6 10 11 12 14 16 18 21 26 29 31',FLASH+R('0 1 2 3 5 8')+M('0 1 3 5 6 19 21 22'),60,
      'Two separate contacts. Touch controls how loudly the second one answers.','short hit wood tactile tap perc'),
 Form('flutter','Flutter','1 3 4 5 15 17 19 22 23 25 27 28 30',LONG+GLOW+TUNES,57,
      'Hold the note. B moves steadily while A rises and falls with the project tempo.','tempo rhythm pad tremolo sync'),
 Form('crush','Digital','2 7 10 11 14 18 20 21 24 26 29 31',DIG+OP+SNAP,64,
      'A bit of grit at the front. Hard taps push it into a clipped digital snarl.','chip bitcrush gritty distorted arp'),
 Form('spin','Transitions','3 4 5 8 10 11 15 17 22 23 25 27 28 30',GLOW+FLASH+LONG,55,
      'A wind-up with a moving pitch. Use this as a one-key transition. Release to cut it short.','reverse swell lift fx swoop slide pitch'),
 Form('aloft','Pads','3 4 5 15 17 22 23 25 27 28 30',SHADOW+SILK+GLOW+LONG,54,
      'A slow attack and a staggered halo. Let the second voice breathe over an open interval.','hold ambient soft cloud'),
 Form('choir','Voices','3 4 15 22 23 25 28 30',M('12 13 14 15')+G('2 8 10 11 12 13 22 26 30 32 36 39 43')+W('2 9 12 25 28')+H('2 6 13 15 21'),56,
      'Ride the changing mouth shape. Try one held pitch below the vocal.','vowel stacked choir hum formant'),
 Form('wait','Stretched','0 1 3 4 5 7 9 13 15 17 18 19 22 23 25 27 28',PICK+MALET+FLASH+GLOW,50,
      'An object played at half speed, one octave below your key. A faster layer marks the attack.','tape slow drag murky'),
 Form('drip','Pulses','3 4 5 7 10 13 15 17 18 19 22 23 25 27 28 30',SILK+DEEP+LONG+SHADOW,55,
      'Call and response on one pitch. Hold to hear both sides of the pulse.','step motion rhythm sync'),
 Form('billow','Dark beds','0 1 3 4 5 7 13 15 17 19 22 23 25 27 28 30',SHADOW+M('8 10 11 12 16 17 18')+GLOW,50,
      'The dark body speaks first. A layer of dust opens in stereo just above it.','dark tense pad space'),
 Form('relic','Leads','2 3 4 7 11 13 15 17 18 19 20 21 22 24 28 30 31',DIG+SILK+DEEP,61,
      'Overlap notes for a slide. The sampled accent and sustained synth settle at different speeds.','lead legato slide glide'),
 Form('stamp','Stabs','2 6 7 9 10 11 12 14 16 18 19 20 21 24 26 29 31',M('8 9 11 12 13 14 15 16 17')+GLOW+SHADOW+V('1 4 6 9 12'),53,
      'A quick dirty accent with an answering splash. Leave a rest after it.','stab distortion brass perc punch')]
def combination(s,qa,cb,j):
    i=int(qa[1:]); key=s.key
    r=seeded('counterweight 2D',key,qa,cb,j)
    pick=r.choice; f=r.uniform
    reg=pick([0,0,-12,12])
    dry=1.
    code='pluck2'
    if key in ('lamps','chime'):reg=pick([0,0,12,12,24,-12])
    if key in ('flutter','drip','billow','aloft','choir'):code='bed'
    if key in ('levers','touch','stamp','crush'):code='chop';reg=pick([0,0,12,12,24])
    if key=='relic':code='slide';reg=pick([0,0,0,-12,12])
    if key=='wait':reg=pick([0,0,12,24])
    if key=='spin':reg=pick([-12,0,0,12])
    a=front(i,-12 if key=='wait' else 0,width=r.randint(76,133))
    a.update(edge=f(.481,.643),depth=f(.526,.693),msTouch=.163)
    if cb[0]=='q':
        b=front(int(cb[1:]),reg,.937,width=r.randint(88,132))
        wb=('Cutoff',.279)
    else:b,wb=voice(cb,r,code,reg,False,key=='relic')
    b.update(edge=f(.509,.651),depth=f(.527,.712),mxWave=pick([0,1,5]),mxRate=f(.147,.816),mxFade=r.randint(24,243))
    gain=f(.439,.863)if cb[0] in 'mqsrg' else f(.184,.447)
    if reg==24:gain*=.787
    if key=='lamps':
        amp(a,1,r.randint(1131,2685),.412,r.randint(186,541))
        filt(a,r.randint(891,1943),.111,.89,r.randint(121,576))
        amp(b,r.randint(46,191),r.randint(1424,2782),.18,r.randint(475,1369))
        filt(b,r.randint(1428,4111),.157,.737,1271,246)
        gain*=.774
        room(a,pick(['studio','room','yard']),r)
        mod(b,'LFO 2','Pitch',f(.005,.014))
        mod(a,'Drift','Pitch',.003)
    elif key=='levers':
        amp(a,1,r.randint(311,923),.107,r.randint(98,271))
        filt(a,r.randint(1271,2692),.296,f(1.013,2.333),r.randint(97,341),r.randint(1,28))
        amp(b,r.randint(9,53),r.randint(163,413),.021,r.randint(139,272))
        filt(b,r.randint(923,2412),.47,1.714,r.randint(151,378),r.randint(21,91),kind=pick([0,1,3]))
        mod(b,'Velocity','Pitch',pick([-1,1])*f(.127,.656),mul(4,r.randint(97,245),0,94))
        mod(a,'Velocity','Pitch',f(-.112,-.027),mul(1,53,0,88))
        room(a,pick(['booth','street']),r)
    elif key=='chime':
        amp(a,1,1916,.45,r.randint(683,1413))
        filt(a,r.randint(2651,6348),.264,1.71,231)
        amp(b,r.randint(24,259),r.randint(1431,2526),.181,r.randint(1210,2042))
        filt(b,2175,.184,1.24,r.randint(461,1492),43)
        mod(b,'LFO 2','Pitch',.012)
        mod(b,'Pressure','Amplitude',.48)
        room(a,pick(['glass','long']),r)
    elif key=='touch':
        a.update(edge=.613)
        amp(a,1,r.randint(189,492),.032,r.randint(96,316))
        filt(a,r.randint(1822,3471),.247,1.421,r.randint(67,213))
        amp(b,r.randint(21,84),r.randint(119,412),.027,r.randint(47,227))
        filt(b,r.randint(1247,2701),.149,1.684,107,21)
        mod(b,'Velocity','Amplitude',.49,mul(2,334,.034,73))
        mod(b,'Random','Pan',.189)
        mod(b,'Velocity','Pitch',f(.031,.19),mul(1,r.randint(61,119),0,32))
        room(a,pick(['room','booth','street']),r)
    elif key=='flutter':
        amp(a,r.randint(21,197),1417,.837,1074)
        amp(b,r.randint(51,215),1613,.72,1351)
        filt(a,r.randint(1292,3177),.273,1.121,812,215)
        filt(b,r.randint(1017,2913),.124,1.53,1282,116)
        a.update(mxSync=pick([4,5,6,7,8,9]),mxWave=pick([0,1,3]),mxSkew=f(.29,.729),mxFade=r.randint(167,413))
        mod(a,'LFO 2','Amplitude',f(.39,.881))
        mod(a,'LFO 2','Pan',f(.267,.648))
        mod(b,'LFO 2','Cutoff',.119)
        room(a,pick(['rotor','long','glass']),r)
    elif key=='crush':
        amp(a,1,r.randint(293,803),.214,r.randint(107,362))
        a.update(edge=f(.737,.995))
        filt(a,r.randint(1126,2678),f(.321,.612),2.376,r.randint(71,278),r.randint(1,31),kind=1)
        amp(b,3,r.randint(361,946),.149,188)
        filt(b,r.randint(837,1934),.35,2.53,326,23)
        table(b,'G',pick(['Prism','Pulse','Hollow','Rust']),.106,.64,12,1.72,route=pick([1,2]),amount=.538)
        table(b,'H','Pure',.043,.074,0,-2.5,ratio=pick([1,2,3,4,6,8]))
        mod(b,'Velocity','GH FM / ring',.419,mul(2,448,.19,114))
        mod(b,'LFO 2','G position',.31)
        b.update(mxWave=6,mxRate=r.randint(13,26),mxFade=8,edge=.817)
        mod(a,'Velocity','Pitch',-.152,mul(1,r.randint(31,73),0,49))
        room(a,pick(['booth','street']),r)
    elif key=='spin':
        up=f(.17,.92)*pick([-1,1])
        aa=r.randint(262,1328)
        a.update(mxDelay=7,mxAttack=aa,mxDecay=941,mxSustain=.83,mxCurve=f(.611,2.862))
        mod(a,'Envelope 3','Pitch',up)
        mod(a,'Envelope 3','Pan',.49*pick([-1,1]))
        amp(a,r.randint(11,462),1437,.687,r.randint(81,538))
        filt(a,r.randint(912,2678),.46,2.39,199,aa,.147)
        amp(b,24,r.randint(389,1632),.114,712)
        filt(b,r.randint(1049,3811),.367,1.242,612,49)
        mod(b,'Envelope 3','Pitch',-.56*up,env(14,aa,0,134))
        room(a,pick(['shard','hall','tunnel']),r)
    elif key=='aloft':
        a.update(msStart=r.randint(0,17))
        amp(a,r.randint(116,657),1821,.717,r.randint(1530,2911))
        filt(a,r.randint(1117,2414),.193,1.666,1326,1124)
        amp(b,r.randint(238,871),2113,.74,r.randint(1601,2871))
        filt(b,r.randint(1149,3171),.242,1.91,1416,681)
        mod(a,'LFO 1','Cutoff',f(.079,.161))
        mod(b,'LFO 2','Pan',.287)
        mod(b,'Drift','Pitch',.011)
        room(a,'cloud',r)
        if cb[0]=='q':gain=min(1.,gain*1.215)
    elif key=='choir':
        amp(a,r.randint(31,92),1137,.786,r.randint(378,991))
        filt(a,r.randint(699,1891),.374,1.49,594,r.randint(176,378))
        amp(b,r.randint(41,176),1492,.648,r.randint(672,1334))
        filt(b,r.randint(681,1243),f(.421,.674),1.474,413,164,kind=3)
        mod(b,'LFO 2','Cutoff',f(.173,.36))
        mod(a,'LFO 1','Pitch',.008)
        a.update(lfoRate=f(3.771,6.014))
        b.update(mxWave=0,mxRate=f(.293,1.315))
        room(a,pick(['hall','studio','long']),r)
    elif key=='wait':
        amp(a,r.randint(2,74),1176,.622,r.randint(541,1311))
        filt(a,r.randint(1141,2964),.193,.927,604,147)
        amp(b,2,r.randint(481,1301),.087,r.randint(241,673))
        filt(b,r.randint(1516,3524),.271,1.279,348,5)
        mod(a,'LFO 2','Pitch',.014)
        a.update(mxWave=5,mxRate=f(.667,3.326))
        mod(b,'Velocity','Pitch',.064,mul(1,82,0,73))
        room(a,pick(['yard','tunnel','glass']),r)
    elif key=='drip':
        amp(a,3,1816,.805,r.randint(343,984))
        filt(a,r.randint(1612,1963),.339,1.774,843,114)
        amp(b,16,914,.71,631)
        filt(b,r.randint(647,1836),.192,1.37,761,179)
        div=pick(['1/8','1/8','1/16','1/8 T','1/4'])
        levels=pick([[91,17],[99,26,54,29],[98,22,7,81,23,52,0,83],[93,61,0,78,32,81]])
        gates(a,levels,div,.932,r.randint(49,87),r.randint(11,43))
        gates(b,[99-int(.93*x)for x in levels],div,.83,r.randint(63,99),r.randint(14,54))
        mod(a,'Rhythm','Cutoff',.253)
        mod(b,'Rhythm','Cutoff',.274)
        room(a,pick(['studio','street','long']),r)
    elif key=='billow':
        amp(a,r.randint(31,141),1244,.79,r.randint(1215,2086))
        filt(a,r.randint(457,1477),.264,.639,1213,384)
        amp(b,r.randint(147,451),1568,.684,r.randint(891,2350))
        filt(b,r.randint(438,1713),.294,1.92,1716,762,kind=pick([0,0,1,4]))
        mod(a,'LFO 1','Pan',.151)
        mod(b,'LFO 2','Cutoff',.185)
        b.update(mxWave=5,mxRate=f(.338,1.371))
        room(a,'tunnel',r)
    elif key=='relic':
        a.update(playMode=2,glide=r.randint(66,168))
        b.update(playMode=2,glide=r.randint(31,67))
        amp(a,4,694,.684,163)
        filt(a,r.randint(1126,3062),.341,1.792,391,27)
        amp(b,16,976,.792,221)
        filt(b,r.randint(842,2941),.237,1.28,971,123)
        mod(b,'LFO 2','Pitch',.012)
        b.update(mxRate=f(4.291,6.316),mxWave=0,mxFade=r.randint(141,412))
        room(a,pick(['studio','street','booth']),r)
        gain=min(gain*1.46,1.)
    elif key=='stamp':
        amp(a,1,r.randint(177,461),.029,r.randint(81,181))
        filt(a,r.randint(1647,3321),.242,1.981,123,2)
        amp(b,r.randint(5,53),r.randint(231,641),.096,r.randint(439,733))
        filt(b,r.randint(1142,3161),.183,1.272,634,52)
        a.update(edge=f(.638,.927))
        mod(b,'Envelope 3','Pitch',f(-.084,-.027),env(1,143,0,144))
        room(a,pick(['yard','booth','street']),r)
    else:raise ValueError(key)
    mod(a,'Wheel','Cutoff',.236)
    mod(a,'Velocity','Cutoff',.184,mul(1,211,.117,81))
    mod(a,'Pressure','Cutoff',.211)
    mod(b,'Wheel',*wb)
    mod(b,'Wheel','Amplitude',.392)
    mod(b,'Pressure','Cutoff',.197)
    meta=dict(a=qa,b=cb,reg=reg,j=j,wheel='Wheel opens A and raises B with '+wb[0]+'.')
    text=s.clue+' '+meta['wheel']
    tags=tuple(s.terms.split()+[MANUAL[i].name,source_name(cb)])
    return Candidate(key+' '+str(j),s.family,text,a,b,source_name(cb),gain,dry,tags,key,s.focus,meta)

def options(n=99):
    used=set()
    for s in DESK:
        r=seeded('contrast',s.key)
        pairs=[(a,b)for a,b in product(Q(s.left),set_order(s.right))if a!=b and tuple(sorted((a,b)))not in used]
        r.shuffle(pairs)
        freq={}
        for j in range(n):
            if not pairs:break
            a,b=min(pairs,key=lambda p:freq.get(p[0],0)+freq.get(p[1],0))
            k=tuple(sorted((a,b)))
            pairs.remove((a,b))
            if k in used:continue
            used.add(k)
            for x in (a,b):freq[x]=freq.get(x,0)+1
            yield combination(s,a,b,j)

def main():
    items=touches()+list(options())
    db={f'y{i:05d}':c.record() for i,c in enumerate(items)}
    print('contrast',len(db),flush=True)
    save(QA/'contrast.json',db)
    jobs=[(k,local(p['patch'],TEMP/'SourceKit'),standard())for k,p in db.items()]
    run(jobs,TEMP/'contrast','contrast',threads=4)
    analyze_set(TEMP/'contrast',list(db),'contrast',workers=3)
    measure('contrast')
if __name__=='__main__':main()
