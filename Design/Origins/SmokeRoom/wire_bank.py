"""Played steel through two microphones and a second independently controllable filter."""
from bank import build
from wiretap import *
def guitar(k,hot,rr,style):
    r=rng('winding',k,hot,rr)
    upper=stringtake(k,hot,rr,0)  # 1.55 seconds
    palm=stringtake(k,hot*.817,rr,3)[:len(upper)]
    upper=upper*.88+wah(upper,np.ones_like(upper)*hz(k),1.43)*1.18
    t=np.arange(upper.size)/RATE
    palm=shift(palm,.00194+.0031*r.random())
    # Independent right-hand damping and neck cavity color.
    A=upper*(.32+.68*np.exp(-t*(7.05-2.*hot)))
    B=palm*(.12+.88*np.exp(-t*(4.1-2.8*hot)))
    raw=.81*A+.54*B
    if style in (2,3):
        raw=raw+.47*low(palm,802)+.176*shift(high(A,1560),.00437)
    # Keep the rasp of a stroke against the heel of the hand.
    slap=r.normal(size=t.size)*np.exp(-t/.017)
    contact=excite(slap,[(319,.73,.037),(541,1.,.028),(810,.64,.039),(1390,.29,.021),(1870,.31,.04),(3031,.63,.032)])
    raw+=norm(contact)*.116*hot+band(slap,3910,8310)*.039
    raw=take_normal(raw,.199,.046)
    a=iron(eq(raw,1940,.98),2.46,.151,.35)
    b=wah(a,ease(t,(0,1460+524*hot),(.041,1273),(.109,690),(.201,525),(.553,986),(1.7,619)),2.31)
    wire=a+[.71,.31,.56,.71][style]*b
    y=cabinet(grit(iron(wire,1.54+2*hot,.308,.39),1650,.652),0)
    y=eq(eq(y,830,-2.3,1.24),378,1.69,1.1)
    y=wow(y,1.,.83,741+rr)
    rolled=shift(cabinet(wow(B,.73,2.78,743+rr),1),r.uniform(.0084,.016))
    grain=excite(rolled,[(521,.18,.087),(1172,.6,.045),(1998,.3,.118),(2932,.7,.086),(3801,.9,.045),(4140,.81,.057)])
    v=take_normal(rolled,.17,.06)
    grain=take_normal(grain,.1,.069)
    sides=high((v*.7+grain*.39)*[.32,.417,.337,.59][style],320)
    x=np.stack((y+sides,y-sides))
    if style==1:
        x=eq(x,3130,-1.,1.51)
        x+=space(x,.714,1.4,908,lowcut=762,hi=5860)*.311
    elif style==2:
        x+=shift(wow(x[::-1],1.13,2.22),.029)*.171
        x=eq(x,604,-2.1,.86)
    elif style==3:
        x+=.251*space(x,1.04,1.27,1860,lowcut=167,hi=4960)
        x=iron(x,2.5,.2,.3)
    x=atmo(x,.188,.31,309,lowcut=471,hi=5710)
    x=eq(x,2140,-1.07,2.1)
    return fades(level(keep_center(x,1.05,215),-11.54,-.88,slice(0,sec(.083))),.00026,.069)
def gpatch(mp,variant=0):
    a=values(role=3,msLevel=.94,msWidth=115,msTouch=.07,attack=1,decay=562,sustain=.431,release=152,
         cutoff=1860,res=.182,envAmt=1.56,envA=3,envD=217,envS=.06,envR=189,filter=0,
         dualA=.943,dualB=.792,edge=.62,depth=.48,motion=.46,mxRate=4.8,mxFade=191,lfoRate=.76,
         chorus=.059,chorusDepth=.309,chorusRate=.378,reverb=.181,size=.42,damp=.51,preDelay=21,
         delay=.126,delayTime=2,feedback=.218,echoTone=3280,output=4.9)
    route(a,'Wheel','Map level',-.355)
    route(a,'Wheel','Cutoff',-.159)
    route(a,'Key','Cutoff',.27)
    route(a,'Velocity','Cutoff',.112,2,1,214,0,60,1.92)
    route(a,'Pressure','Pitch',.066)
    route(a,'Random','Pan',.105)
    route(a,'LFO 2','Pitch',.003)
    # A second tap at a separate filter. Shape and timing stay editable.
    b=values(msLevel=.317,msWidth=73,msTouch=.041,attack=2,decay=343,sustain=.24,release=167,
        filter='Band',cutoff=483,res=.692,envAmt=1.84,envA=64,envD=225,envR=178,envS=.144,edge=.768,
        lfoRate=.437,depth=.64,motion=.52)
    route(b,'Wheel','Map level',.656)
    route(b,'Wheel','Resonance',.123)
    route(b,'Wheel','Cutoff',.098)
    route(b,'Velocity','Cutoff',.083,2,6,216,.05,70,1.23)
    route(b,'Key','Cutoff',.278)
    route(b,'Pressure','Pitch',.066)
    route(b,'Random','Pan',.081)
    if variant==1:
        a.update(decay=776,release=276,envD=311,delay=.207,chorus=.124,reverb=.264,preDelay=30,edge=.694)
        b.update(envA=39,res=.56,msLevel=.227)
    elif variant==2:
        a.update(cutoff=1720,envAmt=1.23,envD=127,chorus=.071,reverb=.184,delay=.097,edge=.769,release=161)
        b.update(envA=96,msLevel=.26,res=.712)
    elif variant==3:
        a.update(cutoff=1900,envAmt=.66,envD=194,chorus=.093,reverb=.27,size=.575,delay=.214,delayTime=1,edge=.666,release=263)
        b.update(envA=21,msLevel=.208,res=.579,envD=152)
    return patch('Wiretap',a,b,'Envelope wah','Palm mute with a second filtered pickup. Play lightly for a softer touch. Turn the wheel for a voiced sweep. Pressure bends up slightly. Tap for chops or play through the fall. Try MIDI 48 to 79.',maps=[mp,mp])
def trial():
    folder=P/'test'/'wire'
    tests={}
    for i in range(4):
        name=f'W{i}'
        mp=mapping(folder,name,[record(folder,name,k,(1,127),0,guitar(k,.816,0,i)) for k in (48,60,72)])
        p=gpatch(mp,i)
        save(DESIGN/f'wire{i}.json',p)
        for letter,k,v,w in [('l',48,90,0),('m',60,105,0),('h',72,116,0),('w',60,112,127)]:
            tests[letter+str(i)]=(p,schedule(pitch=k,velocity=v,hold=.583,tail=.749,wheel=[(.0,w)]))
    y=host(tests,'wire')
    for i in ['lm','hw']:
        comparison('wire'+i,{k:y[k] for k in y if k[0] in i},-21)
def zone(k,weight,rr):
    x=guitar(k,weight,rr,2)
    # Several layers of attack. A hard pluck grazes a harmonic near the octave.
    t=np.arange(x.shape[-1])/RATE
    if weight>.89:
        p=guitar(k+12,.53,rr,0)
        edge=high(shift(p,.006),600)*.296*np.exp(-t/.21)
        x=eq(x+edge[:, :x.shape[1]],2240,1.6,1.53)
    if weight<.45:
        x=eq(low(x,4100),1700,-2.6)
        x*=.76+.24*ramp(t/.038)
    # The last few hundred ms are inaudible after the host envelope.
    x=fades(x[:,:sec(1.18)],.0004,.086)
    return level(x,-11.6,-.843,slice(0,sec(.096))),{}
def final(mp):
    p=gpatch(mp,2)
    p['values'].update(dualA=.916,dualB=.834,b_envA=53,b_msLevel=.204,cutoff=1680,
        release=194,reverb=.186,delay=.14,feedback=.241,edge=.716,output=4.1)
    return p
def publish():
    mp=build('wire_bank',KIT,'Wiretap',range(36,85,3),[(1,64,.28),(65,105,.74),(106,127,.96)],2)
    save(DESIGN/'Wiretap.json',final(mp))
if __name__=='__main__':trial()
