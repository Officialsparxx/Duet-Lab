"""Articulation maps built from reviewed Wildcards recordings.
Each entry is one playable program. Different dynamics are not counted separately.
"""
from tactile import *
from trial import tests,stats,playing,PRACTICE
from craft import mapping
from listen import analyze_set,check
from motion import measure

# name, gesture, switch / cycle, recordings, companion, register, blend, key, note
MOVES=[
 ('Wrist Action','chop','cycle',(12,2,19),'g0',0,.282,59,'Mute, scratch, harmonic. A low contact under each pick holds the groove.'),
 ('Coin Toss','mallet','cycle',(6,16),'r8',12,.201,61,'Two taps against the same resonating frame.'),
 ('Rain Barrel','mallet','cycle',(14,6,14,26),'h1',-12,.28,62,'A liquid knock and a breaking ice accent. Leave space around repeated keys.'),
 ('Nickel Slots','chink','cycle',(10,11,17),'g1',12,.327,66,'Ceramic, metal and glass alternate behind a high click.'),
 ('End Credits','tine','cycle',(0,9),'h16',0,.226,54,'Two worn electric keys answer each other over a soft stop.'),
 ('No Signal','chip','cycle',(20,24,21,31),'w17',0,.215,60,'Four different digital contacts through one quick slide. Keep it staccato.'),
 ('Dealer Button','stab','cycle',(2,12,7),'f8',-12,.213,60,'Three pickup hits over one clipped lower attack.'),
 ('Bushings','pluck','cycle',(13,7,19),'r2',0,.339,56,'The same note plucked on three different courses. Try a light hand.'),
 ('Toll Road','rub','cycle',(32,37),'g12',24,.119,40,'A round low hit trades off with a much shorter knock.'),
 ('Dusk License','felt','switch',(1,0,9),'g16',12,.235,60,'Bleeding tape to felt to jittery keys. Use the middle range for the plainest attack.'),
 ('Bar Tab','tine','switch',(0,18,11),'h6',0,.314,57,'Start on felt. Hit harder for wire and then an electrified pickup.'),
 ('Velcro','chop','switch',(19,12,2),'w29',12,.171,61,'A pinched harmonic, a choked note and then a hard pickup.'),
 ('Drive Thru','chip','switch',(20,21,24),'g31',0,.354,66,'A biting front turns to a laser and then a damaged tape edge.'),
 ('Safety Glass','bell','switch',(5,17,10),'g18',-12,.382,65,'Hushed mallet tail, rods and a hard ceramic attack.'),
 ('Debris','chink','switch',(16,26,29),'f26',12,.158,64,'A wooden key breaks into ice. At the top there is only a sharp latch.'),
 ('Lift Gate','big','switch',(25,3,28),'g39',0,.439,55,'Understated low lights, bows and a band of moving peaks. Hold a key through the swell.'),
 ('Fine Print','slide','switch',(4,22,30),'w18',0,.228,61,'Soft breath hardens to a vowel and then into a motor. Connect notes for each slide.'),
 ('Stay Low','bass','switch',(33,32,34),'f27',12,.171,39,'Sustained and even, then round and percussive, then torn at the front.'),
 ('Truck Bed','rub','switch',(36,38,39),'g24',24,.158,41,'Deep stereo overtones lead into a picked attack and a restrained rasp.'),
 ('Cloud Money','wash','switch',(23,25,15),'g2',12,.437,57,'Bowed glass into a soft electronic bed. Dig in for the rougher bow.'),
 ('Twin Engines','bed','switch',(25,28,30),'h10',-12,.202,54,'Faint halo, moving bands and then a dark mechanical blur.'),
 ('Matinee','pluck2','switch',(1,7,13),'g13',0,.368,61,'From a backwards piano reflection, through a pickup, to four loose strings.'),
 ('On Tap','mallet','switch',(14,6,16),'r1',0,.228,60,'Liquid, then pitched, then wooden. Throw accents across the velocity boundaries.'),
 ('Fog Machine','reverse','switch',(23,27,8),'g22',0,.463,53,'A quiet wash and then skipping heads. The hardest keys trigger a pitch sweep.')]
def assembly(name,rows,kind):
    root=TEMP/'SourceKit/Wildcards'
    zones=[]
    roots=None
    for j,i in enumerate(rows):
        z=read(root/(MANUAL[i].name+'.duetmap'))['zones']
        side=48 if kind=='switch'and j==0 else 112
        items=[entry for entry in z if entry['velLo']<=side<=entry['velHi']]
        keys=[v['root']for v in items]
        if roots is not None and keys!=roots:raise ValueError(name)
        roots=keys
        cycle=kind=='cycle'
        lo,hi=(1,127)if cycle else [(1,64),(65,99),(100,127)][j]
        trim=0. if cycle else (.67,.06,-.312)[j]
        zones.extend(dict(v,velLo=lo,velHi=hi,gainDb=round(v['gainDb']+trim,3))for v in items)
    mapping(root,name,zones)
def change(move):
    title,c,kind,rows,cb,reg,gain,focus,phrase=move
    assembly(title,rows,kind)
    seed=seeded('alternates',title)
    row=next(s for s in SCENES if s.code==c)
    dark=c in ('rub','bass')
    aa,bb,(pole,res,amount,ea,ed),location,_=SHAPES[c]
    # The front already decays. The second voice has independent damping.
    a=sample(blank(),title,.966,0,width=62 if dark else 99)
    mono=row.mono
    glide=72 if mono==2 else 31 if mono else 0
    b,w=voice(cb,seed,c,reg,False,dark)
    a.update(playMode=mono,glide=glide,edge=.583,msTouch=.092,depth=.436 if dark else .647)
    b.update(playMode=mono,glide=glide,edge=.571)
    amp(a,1 if not c in ('wash','bed','reverse') else 68,1117,.587 if c in ('chop','mallet','chink','stab')else .83,aa[3])
    filt(a,934 if dark else 2845,.118,.871,316,2)
    amp(b,*bb)
    filt(b,233 if dark else pole,res,amount*.641,ed,ea,kind=2 if dark else 0)
    if dark:
        amp(b,3,381,.032,117)
    else:
        room(a,location,seed)
        mod(b,'Random','Pan',.131)
        a['delay']*=.75
    mod(a,'Velocity','Cutoff',.156,mul(1,261,.07,111))
    mod(a,'Wheel','Cutoff',.293)
    mod(b,'Wheel',*w)
    mod(b,'Wheel','Amplitude',.417)
    mod(b,'Pressure','Cutoff',.218)
    text=('Each key cycles '+str(len(rows))+' attacks separately. ' if kind=='cycle' else 'Switch at MIDI velocities 65 and 100. ')+phrase+' Wheel raises B.'
    tags=[MANUAL[i].name for i in rows]+[label(cb),c,row.family]
    key='Cycles' if kind=='cycle'else 'Switches'
    meta=dict(a=title,b=cb,reg=reg,change=kind,sources=[MANUAL[i].name for i in rows])
    return Candidate(title,key,text,a,b,label(cb),gain,1,tuple(tags),c,focus,meta)
def verify(bank,embedded=None,plugin=PLUGIN):
    # Isolate the sampler so random phase, delay or B cannot mimic variation.
    jobs=[]
    for k,c in bank.items():
        p=local(c['patch'],TEMP/'SourceKit') if not embedded else c['patch']
        v=blank(msLevel=1,msWidth=100,cutoff=16271,sustain=1,edge=.5,depth=.5)
        p=dict(p,values=compact(v))
        if c['family']=='Cycles':
            n=len(c['meta']['sources'])
            ev=note(vel=105,hold=.145,tail=.57,repeat=n+1,stride=.684)
            p['values']['release']=32
            jobs.append((k+'_cycle',p,ev))
        else:
            for velocity in (64,65,99,100):
                jobs.append((k+'_'+str(velocity),p,note(vel=velocity,hold=.811,tail=.197)))
    out=run(jobs,TEMP/('motion-'+str(embedded)),'switched'+str(embedded),plugin=plugin,chunk=18,threads=2)
    def cmp(a,b):
        return float(np.linalg.norm(a/np.linalg.norm(a)-b/np.linalg.norm(b)))
    vals=[]
    for k,c in bank.items():
        if c['family']=='Cycles':
            n=len(c['meta']['sources'])
            x=audio(out/(k+'_cycle'))
            a=[x[:,round(i*.684*SR):round(i*.684*SR)+5300]for i in range(n+1)]
            change=min(cmp(a[i],a[i+1]) for i in range(n))
            home=cmp(a[0],a[-1])
        else:
            a=[audio(out/(k+'_'+str(v))) for v in (64,65,99,100)]
            home=cmp(a[1],a[2])
            change=min(cmp(a[0],a[1]),cmp(a[2],a[3]))
        vals.append((k,round(change,4),round(home,4)))
    print('switch and cycle checks',len(vals),'min change',min(x[1] for x in vals),'max control difference',max(x[2]for x in vals))
    issues=[x for x in vals if x[1]<.16 or x[2]>.12]
    if issues:raise ValueError(issues)
def main():
    data={f'z{i:05d}':change(m).record()for i,m in enumerate(MOVES)}
    save(QA/'changes.json',data)
    tests('changes',data,2)
    stats('changes',data,2)
    run([(k,local(c['patch'],TEMP/'SourceKit'),standard()) for k,c in data.items()],TEMP/'changes','changes',threads=2,chunk=12)
    analyze_set(TEMP/'changes',list(data),'changes',workers=2)
    measure('changes')
    verify(data)
if __name__=='__main__':main()
