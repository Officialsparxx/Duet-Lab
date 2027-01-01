"""Playing gestures. Curated source pools and topology per scene.
The search stage explores combinations without writing any of them to Duet.
"""
from palette import *
from itertools import product

@dataclass(frozen=True)
class Scene:
    code:str
    family:str
    front:list
    shadow:list
    focus:int
    cue:str
    tags:str
    mono:int=0

def take(t,nums):return pool(t,[int(k) for k in nums.split()])
def F(i):return take('f',i)
def H(i):return take('h',i)
def W(i):return take('w',i)
def V(i):return take('v',i)
def R(i):return take('r',i)
def M(i):return take('m',i)
def G(i):return take('g',i)
def A(i):return take('s',i)
FX=pool('g')
PICK=M('0 1 2 3 4 5 6 7 14 15 19 20 21 22')
LONG=M('8 9 10 11 12 13 16 17 18')
MAL=R('0 1 2 3 4 5 8 9')+A('0 1 2 5')
ROOM=G('2 3 6 8 10 11 13 14 17 20 21 22 25 27 29 30 32 36 38 39 40 43')
SNAP=G('0 1 4 5 7 9 12 15 16 18 19 23 24 26 28 31 33 34 35 37 41 42')
BODY=H('0 1 2 3 4 5 6 7 8 9 10 11 13 15 16 17 18 20 21 23')
SOFT=V('1 3 5 8 9 13 14')+W('0 2 4 6 10 11 12 16 18 19 21 24 28')+F('0 5 8 16 17 18 21 25 27 28')
DIG=W('1 3 7 8 9 13 15 17 20 22 23 25 26 27 29 30')+V('0 4 7 10 11 12 15')
OP=F('0 1 4 5 6 7 8 9 10 11 12 14 16 19 20 23 25 26 27 29 30')
DEEP=F('0 2 3 5 6 8 9 10 12 13 15 17 18 21 22 24 25 27 28 31')+W('1 3 5 6 9 10 11 12 14 16 17 19 20 23 24 25 29')
GLASS=H('4 7 9 14 17 18 19 22')+F('1 4 5 7 11 16 19 20 23 26 30')+W('0 8 13 15 22 26')
SCENES=[
 Scene('chop','Bent plucks',PICK+V('0 2 7 10 14')+R('1 2 3 8')+OP,DIG+SNAP+BODY,60,'Cut the notes short. A bent accent catches the end of the pick.','funk muted palm rubber punch'),
 Scene('scoop','Bent plucks',DIG+F('0 2 6 8 10 12 22 27')+M('0 2 14 15'),MAL+PICK+SOFT,63,'Hit a key firmly to open the moving mouth. Let the answer die.','wah elastic clav talking'),
 Scene('pluck','Picked',PICK+R('1 2 3 4 8')+A('1 2')+W('0 11 21 24'),GLASS+V('0 2 3 10 14')+SNAP,60,'Try a low stab and a light high tap. Listen to the string after the attack.','acoustic steel strings hard'),
 Scene('pluck2','Picked',MAL+H('0 7 9 11 18')+M('1 3 7 19 22'),ROOM+M('10 12 13 16 17')+SOFT,59,'Plucked in front, haze behind. Hold a few keys to hear the soft layer rise.','harp dreamy muted strings'),
 Scene('mallet','Mallets',R('0 2 3 4 8 9')+A('2 5')+PICK+F('1 4 7 12 27 29'),BODY+MAL+SNAP,62,'A wooden knock with a separate tuned after-ring. Vary touch on repeated hits.','percussion mallet wood clean'),
 Scene('bell','Bells',GLASS+R('4 5 9')+M('4 6 20 21'),H('1 4 7 8 9 14 16 17 18 22')+ROOM+PICK,63,'Let each note ring through. Press harder for a brighter strike.','glass bell ring metallic'),
 Scene('chink','Bells',OP+R('4 5 8 9')+M('4 6 20 21'),SNAP+GLASS+W('3 7 11 29'),65,'A small metallic flash. Fast taps bring the second contact forward.','ice metal crisp bright high'),
 Scene('felt','Keys',A('0 1 5')+R('0 1 2')+M('3 6 7 19 22')+H('0 5 6 10 13 16'),SOFT+ROOM+R('1 6 9'),60,'Stay gentle for a muted front. Hold for a second layer of color.','felt piano warm round gentle'),
 Scene('tine','Electric keys',F('0 1 4 5 7 8 12 16 17 18 20 21 25 26 27 30')+V('1 3 5 8 10')+M('3 7 19')+R('0 1'),BODY+SOFT+MAL,60,'A quick metallic tine over a warmer electric body. The top gives way first.','electric keys rnb neo soul'),
 Scene('organ','Organ',H('0 1 3 5 6 8 10 11 12 13 15 16 18 20 21 23')+V('2 5 14')+W('12 23'),LONG+SOFT+BODY,55,'Hold open intervals. The upper stops drift against a more stable center.','gospel drawbar soul organ'),
 Scene('wash','Pads',ROOM+LONG+W('2 4 6 10 16 28')+A('3'),SOFT+BODY+R('6 7 9'),58,'Leave space before the next chord. The air arrives behind the lower voice.','ambient haze bloom choir pad'),
 Scene('swell','Pads',SOFT+LONG+H('1 3 6 8 11 13 15 18 23'),ROOM+LONG+GLASS,54,'Slow pressure from a low bed into a luminous top octave. Hold several seconds.','pad airy dreamy shimmering wide'),
 Scene('bed','Dark beds',LONG+DEEP+V('0 3 9 12 14'),ROOM+BODY+M('8 10 11 12 17'),50,'Try a low held key. The low center has an unsettled, moving surface.','dark ambient pad suspense film'),
 Scene('veil','Textures',ROOM+SNAP,SOFT+LONG+BODY,57,'The foreground is granular. Use the Stack balance to bring the pitch into focus.','grain mist moody ghost pad'),
 Scene('reverse','Textures',A('0 1 2 3 4 5')+G('1 7 9 10 15 19 21 27 30 38 42')+PICK,SOFT+ROOM+GLASS,62,'Let it inhale. The second layer speaks before the reversed body crests.','backwards reverse swell tension'),
 Scene('strings','Strings',R('6 8')+A('2 3')+W('5 6 9 11 16 21 24 30')+M('8 10 16 22'),SOFT+LONG+ROOM,55,'Lean on longer notes. Try low octaves for the friction under the bow.','bowed cinematic tense string'),
 Scene('big','Stacks',W('1 2 5 9 10 11 14 16 20 23 24 25 27 30')+V('0 1 6 9 12 15')+M('8 9 10 11 17'),DEEP+LONG+FX,53,'The first hit opens into a torn, wide chord sound. Keep the voicing sparse.','wide distorted synth chord dark'),
 Scene('stab','Stabs',DIG+V('1 6 9')+M('8 9 11 14')+F('2 3 13 22 24'),MAL+PICK+BODY+G('12 23 26 28'),54,'Short and forward. Use the gaps between notes to hear the reply.','hit stab bright brass rhythm'),
 Scene('brass','Brass',W('1 3 5 11 14 20 23 27 31')+V('1 6 9 12')+M('8 9 11')+F('2 3 13 15 22 28'),LONG+SOFT+H('0 11 12 15 21 23'),52,'A slight scoop pushes into the horn. Hold a single low note or play octaves.','brass stadium horns trap thick'),
 Scene('vowel','Voices',M('12 13 14 15')+G('10 11 12 25 32 43')+V('5 12 13')+W('2 9 12 25')+H('2 6 13 15 21'),ROOM+DEEP+M('12 13 14 15'),55,'A changing vowel over a steadier pitch. Give it space to move.','vocal formant choir mouth'),
 Scene('breath','Winds',R('6 7')+A('4')+V('1 3 5 13')+W('2 4 10 18 24 28 31')+M('13 16'),SOFT+ROOM+GLASS,65,'The air swells a moment after the pitch. Play single notes across the top.','breath wind flute soft reed'),
 Scene('slide','Leads',DEEP+V('0 1 4 7 10 12 15')+H('0 7 9 11 14 19'),DIG+BODY+PICK+SNAP,60,'Connect the notes for a slide. A separated tap gives a fresh attack.','legato mono lead portamento',2),
 Scene('smooth','Leads',SOFT+BODY,R('1 6 7 9')+ROOM+LONG+SOFT,65,'A rounded solo line with late vibrato. Let the first note settle before sliding.','mono soft airy slide whistle',2),
 Scene('chip','Digital',DIG+V('1 2 3 8')+F('2 9 12 15 22 27'),OP+PICK+SNAP,67,'Keep taps short for clean edges. Overlap notes for a tiny digital smear.','chip bit arp electronic pulse mono',1),
 Scene('bite','Digital',OP+W('3 7 8 12 15 17 22 26')+M('2 5 14 15'),DIG+FX+H('3 4 7 9 12 14 19 22'),61,'A bright digital pinch folds down into a softer note. Press into the attack.','fm pluck arp digital crushed'),
 Scene('scorch','Distorted',DEEP+DIG+V('0 4 6 11 15'),FX+LONG+PICK,53,'Hold just past the initial bark for a rough stereo fringe. Edge controls the break-up.','distortion drive broken aggressive'),
 Scene('clock','Pulses',DEEP+SOFT+LONG,FX+BODY+MAL,57,'Hold one note. The pulse follows the DAW clock, with an accent floating above it.','tempo rhythm pulse arp gate'),
 Scene('turn','Pulses',ROOM+LONG+V('0 1 4 5 8 9 14')+BODY,SOFT+DIG+LONG,54,'Hold an interval. Two separate envelopes move against the same tempo.','sync tempo pulse gate shimmer'),
 Scene('coil','Pulses',DIG+F('0 2 3 8 9 11 12 13 15 22 27 31')+V('6 9 13'),SNAP+GLASS+SOFT,59,'Retrigger for a sharp start. The chopped layer repeats one pitch, even when held.','triplet arp pulse gate stutter'),
 Scene('splinter','Oddities',SNAP+ROOM+H('4 7 9 14 17 19 22'),GLASS+DIG+F('1 7 16 23 30'),64,'The pitch stays on the lower voice as the upper layer skids away. Try a single key at a time.','experimental unstable soundscape fx'),
 Scene('mirror','Oddities',DIG+FX,FX+BODY+LONG,60,'A short attack and a delayed reflection in different registers. The second contour has its own decay.','strange trippy effect echo'),
 Scene('bass','Bass',F('0 2 3 5 8 9 12 13 15 17 22 24 25 27')+V('0 1 2 3 6 7 8 11 14 15')+H('5 8 10 16 20'),DIG+PICK+BODY+LONG,42,'Play low. Overlap to connect the pitches and listen to the top snap back.','bass glide dark mid driven',2),
 Scene('rub','Bass',DEEP+V('0 1 2 3 4 6 7 8 9 11 14 15'),SNAP+PICK+GLASS+MAL,43,'A short rubber attack above a longer bass note. Use detached hits for a fresh thud.','bass funk punch mono greasy',1),
 Scene('floor','Subs',H('5 6 10 16 20')+F('0 5 12 17 25 27')+V('2 3 8')+W('6 19 24'),PICK+SNAP+OP+BODY,40,'Long low body with a separate upper layer. Turn down B for a cleaner bottom.','sub bass 808 mono warm glide',1)]
def decks(n=92):
    """Every paired topology is tried only once. Small round-robin slices keep
    one plentiful source type from taking over the library."""
    pools=[];used=set();items=[]
    for s in SCENES:
        r=seeded('Wildcards pool v2',s.code)
        pairs=list(product(set_order(s.front),set_order(s.shadow)))
        pairs=[p for p in pairs if p[0]!=p[1] and p[0][0]!=p[1][0]]
        r.shuffle(pairs)
        pools.append(pairs)
    seen=[{}for s in SCENES]
    for j in range(n):
        for k,(s,pairs) in enumerate(zip(SCENES,pools)):
            choices=[]
            while pairs and len(choices)<33:
                x=pairs.pop()
                if tuple(sorted(x))not in used:choices.append(x)
            if not choices:continue
            counts=seen[k]
            a,b=min(choices,key=lambda p:counts.get(p[0],0)*1.15+counts.get(p[1],0))
            choices.remove((a,b));pairs[:0]=choices
            used.add(tuple(sorted((a,b))))
            for code in (a,b):counts[code]=counts.get(code,0)+1
            items.append((s,a,b,j))
    return items
def set_order(v):return list(dict.fromkeys(v))
