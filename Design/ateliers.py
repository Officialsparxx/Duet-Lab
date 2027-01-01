"""Tactile counterweights to the oscillator bank. Invent a playable contact
for each key. Reuse the existing CC0 Studio recordings only in the first group.
"""
from printing import *
import re

@lru_cache(1)
def studio():
    folder=ROOT/'Instrument/studio'
    data=np.memmap(folder/'Studio.bin',dtype='<i2',mode='r').reshape(-1,2)
    records=re.findall(r'\{(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\}',(folder/'Studio.h').read_text())
    zones=[tuple(map(int,t))for t in records]
    assert len(zones)==49 and max(i+n for _,_,i,n in zones)==len(data)
    return data,zones

def sound(s,source,offset=0,seek=0,warp=0,shift_cents=0):
    data,zones=studio()
    key=s.k+offset
    patches=[t for t in zones if t[0]==source]
    _,k,i,n=min(patches,key=lambda q:abs(q[1]-key))
    raw=stereo(data[i:i+n].astype('d').T/32768.)
    # Upsample first so interpolation never aliases strongly on the high notes.
    raw=sg.resample_poly(raw,3,1,axis=-1)
    advance=2**((key-k+shift_cents/100)/12.)*2
    playback=advance*np.cumsum(2**(np.broadcast_to(warp,s.t.shape)/1200.))
    y=read_at(raw,playback-playback[0]+seek*96000)
    return norm(y)
def knock(s,d=.015,center=1425,width=.45,power=.25):
    t=s.t
    n=s.n(d,center*(1-width),center*(1+width),.00024)
    return norm(n)*power
def octave(z):return read_at(z,np.arange(z.shape[-1])*2)
def mist(y,t,dur,rise=.09,seed=41):
    noise_cloud=space(y,dur,1.32,seed,lowcut=179,hi=6902)
    return norm(noise_cloud)*ramp(t/rise)
def murk(s,i):
    t,f,v=s.t,s.f,s.v
    if i==0:
        # Felted upright, with a plucked harp course exciting a short body.
        x=sound(s,0,warp=-15*np.exp(-t*18)+1.7*noise(s.r,t,6.))
        h=sound(s,1,12,shift_cents=-8)
        tick=knock(s,.014,692,.79,.25)
        a=low(x,1390+v*1540)*(.84+.16*fall(t,.263))
        b=band(h,1120,5603)*fall(t,.217)
        body_=excite(a.mean(0),[(273,.65,.15),(351,1,.082),(791,.41,.197)])
        y=.832*a+.347*b+.151*stereo(norm(body_))+tick
        return atmo(wow(iron(y,1.62,.14,.28),1.,.571),.16,.42)
    if i==1:
        # Long record; the top transient is a backward bleed, not an echo.
        base=sound(s,0,warp=26*fall(t,.023)-7.3*sigmoid(t,.23,.09))
        rewind=sound(s,0,12,shift_cents=6.35)
        a=read_at(rewind,(.342-t)*RATE)*ramp(t/.076)
        high_air=shift(mist(a,t,1.834,.068),.012)
        return wow(low(base*.83+.31*a+.202*high_air,3497),.884,1.172,s.k)
    if i==2:
        # Pluck through an overdriven pickup and a muted second string.
        main=high(sound(s,1,warp=-67*fall(t,.015)),142)
        mute=high(sound(s,2,12,seek=.0013),316)
        y=norm(main*(.82*fall(t,.238)+.15)+.26*mute*fall(t,.182))
        accent=knock(s,.006,3132,.46,.141)
        return cabinet(iron(y,2.7,-.175,.36)+.18*shift(mute,.013)+accent,2)
    if i==3:
        base=sound(s,3,warp=23*fall(t,.133),seek=.118)
        edge=sound(s,2,12,shift_cents=5)
        wisps=shift(mist(edge,t,2.61,.037),.008)
        y=eq(band(base,143,2763),872,-4.2)
        y=wow(y,1.76,.827,s.k)*ramp(t/.256)
        z=high(wisps,927)*(.43+.237*np.sin(6.7*t))
        return .47*edge*fall(t,.139)+.31*z+y
    if i==4:
        # Doubling via a second breath with separate vibrato and no added saw.
        a=sound(s,4,warp=11*fall(t,.098))
        b=sound(s,4,12,seek=.143,warp=noise(s.r,t,3.42)*7.4)
        c=sound(s,4,seek=.152,warp=5.8*np.sin(22.41*t)-7.2)
        z=shift(b*.216,.029)+.45*shift(c[:,::-1],.048)
        y=norm((a+z)*ramp(t/.097))
        whistle=norm(band(s.white,4651,5818))*ramp(t/.082)*fall(t,.263)
        return .452*mist(y,t,2.357,.062,s.k)+y+.081*whistle
    if i==5:
        # A rubbed glass section made from the diffuse decay of the mallet.
        x=sound(s,5)
        y=mist(high(x,394),t,2.191,.083)
        diffuse=read_at(y,(.71-t*.5)*RATE)
        slow=mist(wow(diffuse,.87,.96),t,1.88,.116)
        return low(x,2728)+.21*diffuse*ramp(t/.112)+.38*slow
    if i==6:
        a=sound(s,2,warp=48*fall(t,.042))
        b=sound(s,5,12,shift_cents=-3.4)
        c=knock(s,.009,815,.71,.24)
        p=s.phase((-17,.012))
        dry=np.sin(p)*fall(t,.24)*ramp(t/.003)
        return .42*a+.37*low(b,3409)*fall(t,.084)+stereo(.42*dry+c)
    if i==7:
        # Electric halo made by resonating the noisy mechanical front of a piano.
        n=high(sound(s,0,12)[:,:sec(.12)],1487)
        n=fades(n,.001,.043)
        x=wow(sound(s,1,warp=-57*fall(t,.027)),1.4,.82)
        box=norm(sg.oaconvolve(x,n,axes=-1)[:,:len(t)])
        el=iron(x+.346*box,3.09,.141,.59)
        return low(eq(el,1930,-3.5),4816)+.19*mist(box,t,.94)
    if i==8:
        # Distant detuned harmonics played into a reversed string section.
        beds=[]
        for key,shift_,pan in [(0,1,-.63),(12,4,.68),(-12,-2,.15)]:
            z=sound(s,3,key,seek=.077,shift_cents=shift_)
            pos=(.31+1.11*(1-np.abs(np.sin(1.82*t+.182*pan))))*RATE
            beds.append(pansig(read_at(z,pos).mean(0),pan))
        x=norm(sum(beds))
        y=eq(low(x,3618),1109,-5.34)
        return .743*y*ramp(t/.197)+.821*mist(y,t,2.38,.363,337)
    if i==9:
        a=sound(s,0,warp=-41*fall(t,.109),seek=.023)
        c=norm(shift(high(a,1791),.079))
        air=knock(s,.19,6810,.388,.258)
        repeat=np.zeros_like(c)
        for n in range(4):
            # A disappearing gate on the key-up mechanism.
            t0=.119+n*.051
            repeat+=shift(c,.051*n)*sigmoid(t,t0,.014)*.7**n
        return low(a,1816)+.24*repeat+air+.146*mist(c,t,1.362,.08)
    raise ValueError(i)

def objects(s,i):
    t,f,v,r=s.t,s.f,s.v,s.r
    if i==0:
        # A spring on ceramic. Two sets of inharmonic resonances drift apart.
        z=0.
        for q,vol,d,tilt in [(1,.76,.74,1),(1.995,.3,.78,-1),(2.726,.15,.162,1),
                              (4.123,.38,.138,-1),(6.01,.148,.374,1),(7.492,.054,.17,-1)]:
            phi=s.phase((48/q,.033),flutter=.39)*q
            z+=pansig(vol*fall(t,d)*np.sin(phi+r.uniform(-2,2)),tilt*.49)
        return z+knock(s,.008,792,.62,.37)
    if i==1:
        # A nail against a heavy tongue of metal, with a moving pickup.
        a=s.string(T=2.78,loss=3665,disp=.246,point=.118,neck=.231,scrape=.267,bend=26)
        sizzle=norm(s.n(.514,4310,8342))*np.sqrt(.25+.23*np.sin(6*s.phase()))
        y=sg.hilbert(a)
        p=s.phase((698,.01))
        q=y.real*.8+y.imag*.25*np.sin(5*p)*fall(t,.263)
        return atmo(norm(q)+.136*sizzle+knock(s,.009,1498,.58,.32),.127,.73)
    if i==2:
        # Finger muted bass guitar harmonics and an abrupt fall away.
        root=s.string(.772,2524,.083,.264,.41,.21,1,21,.25)
        a=norm(low(root,2871))
        b=norm(s.string(.374,4100,.109,.177,.893,.38,1,79,.16,4.3))
        y=(.62*a+.31*octave(b))*(1-ramp((t-.106)/.172))
        bridge=shift(knock(s,.013,932,.62,.188),.137)
        return cabinet(iron(y,2.021,-.114,.28)+bridge)+.061*stereo(norm(s.n(.049,491,7721)))
    if i==3:
        # Tight four-string course with nonlinear sympathetic energy.
        y=0.
        for j,(shift_,pan) in enumerate([(-4,.69),(3.4,-.72),(0,0),(9.8,-.163)]):
            x=s.string(2.134,3300+j*717,.132,.119,.781,.116,bend=51-9*j,detune=shift_)
            if j==3:x=octave(x)*.52
            y+=pansig(shift(norm(x),j*.0067)*[.833,.714,1,.714][j],pan)
        z=iron(norm(y),1.862,.162,.35)
        ribs=excite(z,[(246,1,.12),(352,.74,.213),(741,.472,.116)])
        return z+.122*norm(ribs)
    if i==4:
        # Water drops on the skin. One rising cavity per contact, one held pitch.
        p=s.phase((39,.019))
        z=stereo(.42*np.sin(p)*fall(t,.482))
        for j,(dt,d,rise,pan) in enumerate([(0.,.064,1.22,0),(.025,.041,.54,-.73),(.071,.029,.83,.63)]):
            pitch=2*f*(1.+rise*(1.-np.exp(-t/(d*.41))))
            y=np.sin(deltafreq(pitch))*fall(t,d)*ramp(t/.003)
            z+=pansig(shift(y,dt)*(.55-j*.159),pan)
        return body(z,[(573,.74,.186),(811,.283,.141),(1320,.3,.12)],.152)
    if i==5:
        # A bow grips and releases a felted plate. No saw oscillator.
        rr=[1.,1.9981,3.711,4.062,6.273,8.102,11.314]
        z=0.
        for j,q in enumerate(rr):
            p=s.phase(((-1)**j*161,.143),flutter=.637)*q
            trem=np.maximum(.08,.5+.17*noise(r,t,22)+.32*np.sin(t*38.4+j))
            y=np.sin(p+.126*noise(r,t,55))*trem*ramp(t/(.23+.026*j))
            z+=pansig(y*[1,.527,.245,.18,.133,.091,.053][j],r.uniform(-.65,.65))
        friction=norm(band(s.white,1720,4785))*ramp(t/.21)*(.49+.41*np.sin(t*38.4))
        return z+.094*friction
    if i==6:
        # A soft hammer hits tuned wood, triggering inharmonic low modes.
        y=0
        p=s.phase((128,.013),flutter=.086)
        for q,d,g in [(1,.247,1),(1.986,.083,.62),(3.923,.068,.43),(4.74,.029,.41),(7.16,.017,.216)]:
            y+=np.sin(q*p)*g*fall(t,d)
        hit=knock(s,.019,1417,.626,.433)
        return atmo(stereo(y)+hit,.219,.266,s.k)
    if i==7:
        # Glass rods suspended over a slow resonant body.
        q=np.array([1,2.011,2.993,4.041,4.157,5.983,7.01,8.16,11.172])
        z=0.
        for j,ratio in enumerate(q):
            p=s.phase((11,.013),flutter=.273)*ratio
            x=fall(t,r.uniform(.29,.827) if j else 1.39)
            z+=pansig(np.sin(p)*x*(ratio**-.73),r.uniform(-.69,.69) if j else .0)
        return z+.287*mist(z,t,2.31,.047,s.k)+knock(s,.007,2801,.272,.131)
    if i==8:
        # Prepared tines interacting with a small snare wire.
        p=s.phase((46,.017),flutter=.234)
        a=np.sin(p+.182*fall(t,.163)*np.sin(p*13.88))*fall(t,.841)
        b=.313*np.sin(2.007*p)*fall(t,.577)+.108*np.sin(6.905*p)*fall(t,.139)
        n=norm(s.n(.23,671,4908))*np.maximum(0.,a-.33)
        y=a+b+.21*n
        return reflections(y+.316*norm(excite(y,[(691,.27,.074),(1652,.482,.164)])),1)
    if i==9:
        # Pinched double harmonic, surging behind the main note.
        x=norm(s.string(2.27,6132,.073,.125,.453,.12,bend=-92,pick=.3))
        short=norm(low(x,2101))*fall(t,.204)
        high_=wah(octave(x),2941-2381*ramp(t/.47),4.37)
        return atmo(wow(short+.373*norm(high_)*ramp(t/.138),1.71,1.36),.15,.371)
    raise ValueError(i)

def atelier(title,group,label,seconds,method,mode,vel=1,loop=(),keys=(36,43,48,55,60,67,72,79)):
    return Maker(title,group,label,seconds,method,vel,keys,(mode,),loop)

MANUAL=[
 atelier('Underscore','Keys','Felt, strings and ribs',2.63,murk,0,2),
 atelier('Sun Spots','Keys','Bleeding tape piano',3.17,murk,1),
 atelier('Grand Prix','Picked','Harp pickup',1.98,murk,2,2),
 atelier('Frost Line','Strings','Brittle bowed section',3.21,murk,3,loop=(1.12,2.94,.33)),
 atelier('Whisper Booth','Winds','Multiple reed breaths',2.97,murk,4,loop=(.82,2.68,.37)),
 atelier('Low Tide','Bells','Inverted room return',2.51,murk,5),
 atelier('Root Beer','Mallets','Pizzicato on bars',1.81,murk,6,2),
 atelier('Drop Cloth','Picked','Electric harp with a piano bridge',2.264,murk,7),
 atelier('Red Thread','Dark beds','Drifting reverse ensemble',3.47,murk,8,loop=(1.047,3.12,.433)),
 atelier('Pocket Change','Keys','Keys with a jittering upper edge',2.227,murk,9),
 atelier('Wheel Well','Bells','Elastic ceramic modes',2.11,objects,0),
 atelier('Bolted Down','Picked','Long metal tongue',2.46,objects,1),
 atelier('Pillow Talk','Bent plucks','Choked pickup',.837,objects,2,2),
 atelier('Four Aces','Picked','Four loose strings',2.376,objects,3),
 atelier('Raindance','Mallets','Rising cavities',1.219,objects,4),
 atelier('Whetstone','Textures','A bow on felted steel',3.11,objects,5,loop=(.84,2.89,.281)),
 atelier('Box Cutter','Mallets','Wooden split note',1.208,objects,6,2),
 atelier('Cut Flowers','Bells','Hanging glass rods',3.21,objects,7),
 atelier('Thin Ice','Electric keys','Prepared tine pickup',2.374,objects,8),
 atelier('Wide Awake','Picked','An overtone above the string',2.221,objects,9),
]
# The first three fields are the instrument indices, chain, and amount sent
# back through the parallel path. Last field is the amount of post-roll.
VARNISH={
 'Brownstone':([0,2,7,9,12,13],[
     fx('SSLChannel',Analog=0,LMF_Gain=.411,LMF_Frq=.242,HMF_Gain=.441,HMF_Frq=.372,HF_Gain=.562),
     fx('Kramer Tape',Speed=0,Record_Level=.662,Flux=.62,Wow_and_Flutter=.656,Delay_Level=0,Noise=0),
     slot('Abbey Road Plates',{'Plate Selector':0,'Dry/Wet':.237,'BassCut':.66,'Damper':.247,'Analog':0})],.493,.64),
 'BleedThrough':([1,5,8,17,19],[
     fx('SoundShifter Pitch',PitchSemitones=1.,Mode=.667),
     slot('RVerb',{'Reverb Type':.72,'Time':.56,'Size':.814,'Diffusion':.81,'Wet-Dry':.823}),
     fx('J37',Speed=0,Formula=.5,Bias=.5,Saturation=.43,WOW_Depth=.68,Flutter_Depth=.52,Input_Level=.44,Level_Link=0,Output_Level=.49,Noise_Level=0)],.282,1.1),
 'Flywheel':([3,4,15],[
     fx('Brauer Motion',Path_1=.33,Path_2=1.,Depth_1=.614,Depth_2=.482,Mix=.626,Offset_2=.3),
     slot('H-Reverb',{'ReverbTime':.493,'Dry/Wet':.451,'Buildup Time':.19,'Reverb Size':.62})],.526,.92),
 'BoxRoom':([6,10,11,14,16,18],[
     fx('OneKnob Driver',OKDriver=.243),
     fx('Enigma',Rate=.641,Min_Freq=.581,Max_Freq=.892,Notches=.361,Depth=.241,FB_Decay_Time=.71,Stereo=.918,Mix=.364),
     fx('H-Delay',Analog=0,Sync=0,Delay_Sec=.112,PingPong=1,HiPass=.424,LoPass=.661,LoFi=1,Mix=.192,Feedback=.317)],.412,.812)
}
def run_studio(which):
    makers={k:MANUAL[k]for tag in which for k in VARNISH[tag][0]}
    prepare(list(makers.values()),threads=3)
    for name in which:
        ids,slots,wet,tail=VARNISH[name]
        print_bank(name,slots,[makers[i]for i in ids],tail)

if __name__=='__main__':
    run_studio(sys.argv[1:] or list(VARNISH))
