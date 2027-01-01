"""Signature patches for the second printing session.
The A layer is playable by itself. B is the handle for a separate moving part.
"""
from gesture import *
from ignition import MANUAL,VARNISH
from varnish import OWNER

# layer B, shift, level, use case, front cutoff, stereo width, listening note
STROKES=[
 ('g16',12,.324,'felt',3422,99,'A soft felt attack with a flicker above the hammers. Try light, close notes.'),
 ('h7',12,.207,'felt',3610,128,'A backwards bleed on the piano. Hold through the swell and leave a gap.'),
 ('f27',0,.187,'chop',4951,104,'Dark pickups over a short string. Lean into the attack.'),
 ('g38',12,.432,'strings',3901,113,'The high pluck arrives before the strings. Hold the key for the slow lift behind it.'),
 ('h6',-12,.209,'breath',5321,116,'The low note grounds three separate breaths. Overlap notes for legato.'),
 ('g43',0,.456,'bell',7121,118,'A mallet in a receding room with a backwards tail. The grain layer holds the last reflection.'),
 ('r2',0,.364,'mallet',2884,98,'A pitched knock with a little string beneath the hit. Listen for the short return.'),
 ('w16',-12,.18,'pluck',4822,110,'An electric body driven by a harp. B fills just below the pick.'),
 ('h6',-12,.661,'reverse',5210,99,'A falling and rising string effect above a steady low stop. Hold the key for a full sweep.'),
 ('g24',12,.341,'felt',2491,113,'The key mechanism skitters to the right of the piano. Press harder for a more audible tap.'),
 ('r9',0,.227,'bell',6536,116,'A struck bowl with a small spring inside. Leave the tail exposed.'),
 ('f12',0,.192,'pluck',4926,96,'Metal tongue and a short magnetic buzz. Vary the strength of each tap.'),
 ('h10',-12,.22,'chop',3721,114,'A muted pickup with a second contact at the release of the string. Play detached.'),
 ('g21',0,.284,'pluck',5333,87,'Four separate strings staggered around the same note. More grain is hiding underneath.'),
 ('f29',0,.146,'mallet',4829,125,'A water drop with a bouncing upper pitch. B reinforces the low contact.'),
 ('g36',12,.481,'veil',4293,122,'A bow catches the plate in little pulses. Hold long notes to expose the friction.'),
 ('r3',0,.325,'mallet',4914,95,'A dry wooden knock and a small string slap. Try velocity accents.'),
 ('g8',-12,.268,'bell',4805,110,'Hanging glass with the room pitched below. One note or a bare interval works well.'),
 ('f16',12,.161,'tine',4912,92,'A wire rattles under an electric tine. The bright second strike is a separate FM voice.'),
 ('v3',0,.145,'pluck2',4631,99,'A pinched harmonic opening above the string. Try a short note, then a held one.'),
 ('w8',12,.192,'chip',5217,116,'A stepped phase distortion with a quick glide. The top bites hardest on fast notes.'),
 ('g31',0,.483,'bite',5240,98,'A short falling laser with a second rough surface. Tap a key repeatedly.'),
 ('h2',0,.338,'vowel',3926,128,'A soft throat with a scratchy upper breath. Pressure brings the scratch forward.'),
 ('g27',12,.48,'swell',5171,126,'A high mist floating above the glass. Hold for the delayed octave.'),
 ('f6',12,.131,'chip',3281,103,'A crushed, gated reflection. Short glides keep the center in tune.'),
 ('r9',12,.221,'wash',3518,113,'Stable in the center. The upper glass comes in slowly and fades after key-up.'),
 ('h4',12,.156,'mallet',5393,119,'Ice cracking across a short pitched body. B adds a second sharp contact.'),
 ('g39',-12,.391,'veil',4858,107,'Several broken tape heads scatter the overtones of the key. Pull B down to reveal the fragments.'),
 ('w28',0,.216,'bed',4517,114,'Narrow moving peaks circling a wide shadow. Open out a chord for the full effect.'),
 ('f30',12,.173,'chop',4799,102,'Small steel latch with a second spring. Keep the notes brief.'),
 ('v5',0,.177,'slide',3266,96,'A motor warming up. Connect notes for a slow bend or leave a gap to hear it turn over again.'),
 ('w13',0,.244,'bite',4376,117,'The top chatters as it decelerates around a fixed pitch. Let the note ring out.'),
 ('r0',12,.173,'floor',1577,51,'A compact low kick and a wider upper knock. Keep B down if the drums are already busy.'),
 ('h16',12,.116,'floor',1181,43,'The most restrained sub. Hold it and let the rounded second harmonic come up slowly.'),
 ('f6',12,.24,'bass',2144,62,'A dirty twisting attack that leaves a rounder note behind. Connect notes to slide.'),
 ('g34',24,.248,'rub',1226,64,'Low and syrupy with a very short crushed overtone. The rasp has its own decay.'),
 ('h18',24,.165,'floor',1187,83,'A centered note under slowly moving upper harmonics. Overlap two low keys.'),
 ('f29',12,.186,'rub',1853,55,'A short low knock. Try repeated, detached notes with no additional kick.'),
 ('g0',24,.237,'rub',2348,62,'A thumb on a string over a much cleaner low note. Dig in to bring out the pick.'),
 ('w30',24,.135,'bass',1191,71,'A thin rasp on a heavier center. B is all edge, with the low end left to A.'),
]
def front(q,reg=0,level=.987,width=100):
    v=sample(blank(),MANUAL[q].name,level,reg,1,width)
    v.update(msTouch=.173)
    return v
def lead(i):
    m=MANUAL[i]
    cb,reg,mix,c,fc,width,clue=STROKES[i]
    s=next(s for s in SCENES if s.code==c)
    dark=i>=32
    r=seeded('Atelier',i)
    a=front(i,width=width)
    b,move=voice(cb,r,c,reg,False,dark)
    shape,extra,control,space,_=SHAPES[c]
    glide={4:68,20:38,24:27,30:119,32:81,33:104,34:139,35:43,36:121,37:0,38:32,39:91}.get(i,0)
    mono=1 if i in (20,24,32,35,37,38) else 2 if glide else 0
    long=bool(m.loop)
    stage=(i in (3,4,8,15,23,25,28))
    a.update(playMode=mono,glide=glide,edge=.544 if dark else .558,depth=.414 if dark else .643,
             bendRange=12 if dark else 2,msTouch=.026 if dark else .113)
    b.update(playMode=mono,glide=glide,bendRange=a['bendRange'],edge=.561 if not dark else .63,depth=.517)
    life=133 if dark else shape[-1]
    amp(a,7 if stage else 1,1931,.892 if long else .814,life)
    filt(a,fc,.067,.243,284)
    mod(a,'Velocity','Cutoff',.163,mul(2,161,0,173))
    mod(a,'Pressure','Cutoff',.214)
    mod(a,'Wheel','Cutoff',.167)
    if dark:
        amp(b,2,361,.028,98)
        filt(b,222,.17,.22,85,kind=2)
        if i in (33,36):amp(b,227,1251,.511,186)
        if i in (32,35,37,38):mod(b,'Velocity','Pitch',.147,mul(1,42,0,32))
        mod(b,'Wheel','Amplitude',.693)
    else:
        amp(b,*extra)
        _,res,amount,ea,ed=control
        filt(b,1348 if reg<0 else 1921,res,amount,ed,ea)
        if long:
            amp(b,259 if i!=8 else 34,1363,.689,1516)
            b.update(mxRate=r.uniform(.17,.671),mxWave=5,mxFade=246)
            mod(b,'LFO 2','Pan',.177)
            mod(b,'LFO 2','Cutoff',.18)
        if i in (0,1,4,5,7,9,12,17,18,19,22,27):
            amp(b,{5:115,9:61,12:3,18:5,22:21}.get(i,70),r.randint(621,1669),.136,681)
        if i==14:
            amp(b,1,114,0,137)
            mod(b,'Velocity','Pitch',.256,mul(1,52,0,22))
        if i in (20,21,24,29,31):
            b.update(filter=1,res=.419)
            mod(b,'Velocity','Pitch',-.19,mul(1,81,0,24))
        if i in (23,25):
            amp(b,681,1716,.682,2571)
        if i==30:b.update(envA=143,cutoff=943)
        mod(b,'Pressure','Cutoff',.247)
        mod(b,'Wheel','Amplitude',.437)
        room(a,space,r)
        a['reverb']*=.736
        if i in (6,10,11,14,16,18,20,21,24,29,31):a['delay']=0
    mod(b,'Wheel',*move)
    family='Transitions' if i==8 else m.family
    text=clue+' Wheel opens A and raises B with '+move[0]+'.'
    tags=(m.label,OWNER[i],label(cb),'mono' if mono else 'poly','studio' if i<10 else 'physical' if i<20 else 'electronic')
    return Candidate(m.name,family,text,a,b,label(cb),mix,1,tags,'Touch',40 if dark else s.focus,dict(a='q'+str(i),b=cb,reg=reg,space=space))
def touches():return [lead(i)for i in range(len(MANUAL))]
