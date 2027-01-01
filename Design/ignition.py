"""Digital texture, low notes and one-key transitions. These are isolated
instruments and accents. Nothing in the sampler plays a recorded progression.
"""
from ateliers import *

def circuit(s,i):
    t,f,v=s.t,s.f,s.v
    r=s.r
    if i==0:
        # Quantize the *modulator*, with independent arrival time for every bit.
        phi=s.phase((-271,.021),flutter=.23)
        phase=s.phase((171,.011),flutter=1.21)
        env=fall(t,.158)
        buses=np.zeros_like(t)
        code=((np.cos(phase*2)+1)*31.5).astype(int)
        for bit in range(6):
            b=((code>>bit)&1)*2-1
            buses+=shift(b,bit*.000173)*2**(bit-6)
        left=np.sin(phi+low(buses,4726)*4.473*env)
        right=np.sin(phi+low(shift(buses,.00029),4610)*4.127*env)
        y=np.array([left,right])*(1.83*fall(t,.107)+.46*fall(t,.776))
        return low(iron(y,1.486,-.173,.174),5370)+.45*wah(y,812+2943*sigmoid(t,.046,.024),3.3)
    if i==1:
        # Splitting bright sidebands on the decay of a tuned laser.
        p=s.phase((327,.026))
        z=np.sin(p*2+.77*np.sin(3*p+.44))+np.sin(p*.996+1.56*fall(t,.064)*np.sin(1.991*p))
        attack=wah(z,4900-3689*ramp(t/.134),1.26)
        body_=np.sin(p)*.26+z*.16
        x=norm(attack)*fall(t,.077)+body_*fall(t,.283)
        return atmo(iron(x,4.5,.314,.52),.281,.471)
    if i==2:
        # A syllable made from narrow bands of noise following the partials.
        out=0
        for j,(rate,g,pan)in enumerate([(1,.8,0),(2,.387,.1),(4,.27,-.5),(5,.241,.64),(7,.133,.31),(8,.133,-.23)]):
            carrier=s.phase((-53,.126),flutter=.51)*rate
            y=np.cos(carrier+.34*noise(r,t,129+13*j))
            envelope=(.23+.77*sigmoid(t,.08+j*.026,.098+j*.016))
            y*=g*envelope*(.85+.26*noise(r,t,9))
            out+=pansig(y,pan)
        x=low(out,4261)
        return wow(x,1.132,1.21,s.k)+.58*mist(x,t,1.161,.089)*fall(t,.518)
    if i==3:
        # Choir of detuned bowed bottles with circulating upper harmonics.
        out=0
        for j,oct_ in enumerate([1,2,3,4,6,8]):
            freq=s.phase((68,.07),detune=(-1)**j*r.uniform(0.,5.9),flutter=1.27)
            partial=np.sin(oct_*freq+.1*noise(r,t,41))
            gain=[.682,.352,.099,.117,.084,.041][j]
            voice=partial*gain*(.71+.237*np.sin(2.681*t+1.81*j)+.131*noise(r,t,4))
            out+=pansig(voice,[0,-.4,.47,.782,-.78,.24][j])
        return mist(out,t,2.615,.219,s.k)+.38*out*ramp(t/.756)
    if i==4:
        # Worn plastic reel with an audio-rate crush on the reflection.
        p=s.phase((-178,.063),flutter=.74)
        core=(np.sin(p)+.33*np.sin(3*p)+.16*np.sin(5*p)+.06*np.sin(7*p))
        metal=core*np.sign(np.sin(p*7.16))*fall(t,.142)
        stretch=read_at(metal,np.floor(t*10583)*RATE/10583)
        x=.6*core*fall(t,.517)+.49*low(stretch,5213)
        mod=.44*np.sign(np.sin(51*t))+.56
        return wow(pansig(x,.12)+pansig(.26*shift(x,.046)*mod,-.635),.93,1.347)
    if i==5:
        # A smooth low-pressure tone. Phase smearing is confined to the upper band.
        p=s.phase((42,.036),flutter=.174)
        base=np.sin(p+.217*np.sin(p+.437*np.sin(2*p)))
        line=np.cos(2*p+.593*np.sin(3*p)+np.sin(5*t))*.3
        detail=np.cos(7*p+.3*noise(r,t,71))*.116
        sky=space(detail+line,1.021,1.32,136,hi=6412)
        rec=base*(.782+.217*fall(t,.221))
        return .42*stereo(rec)*ramp(t/.083)+.27*norm(sky)*ramp(t/.593)+.098*line
    if i==6:
        # Broken ice: a small rupture excites a smeared tuned comb.
        phi=s.phase((1012,.012),flutter=.193)
        lower=np.sin(phi)*fall(t,.296)
        noise_source=band(s.white,1851,7417)*fall(t,.194)
        snow=0
        for k in range(23):
            st=.005+.312*(k/23)**1.83
            rat=r.uniform(.25,1.75)
            gi=read_at(noise_source,rat*(t-st)*RATE)*sigmoid(t,st+.007,r.uniform(.001,.009))
            snow+=pansig(gi*fall(t,.193),r.uniform(-.98,.98))
        frost=mist(snow,t,.561,.082,s.k)
        stem=stereo(lower)+.25*norm(snow)+.119*frost
        return stem+.407*shift(stem,.008)*fall(t,.314)
    if i==7:
        # Natural partials combed by a freely moving octave-up tape head.
        p=s.phase((52,.102),flutter=1.324)
        main=np.sin(p)*fall(t,.651)+.21*np.cos(2*p)*fall(t,.52)
        air=mist(main,t,1.912,.173)
        echoes=0
        for j in range(42):
            start=r.uniform(.053,1.368)
            dur=r.uniform(.047,.139)
            pitch=2**r.choice([0,0,1,2])
            p0=r.uniform(0,.226)
            y=read_at(main,((t-start)*pitch+p0)*RATE)
            y*=np.sin(np.pi*np.clip((t-start)/dur,0,1))**2
            echoes+=pansig(y,r.uniform(-.9,.9))
        return norm(echoes)*.527+stereo(main)*.457+air*.27
    if i==8:
        # A soft front is followed by moving peaks, alternating on the stereo sides.
        p=s.phase((-87,.119),flutter=.769)
        d=stdgrain(s,p)
        noise_dust=norm(band(s.white,1037,6178))*.108
        touch=(d+noise_dust)*(.31+.69*ramp(t/.117))
        pulses=0
        for j in range(6):
            centre=578+643*(1+np.sin(t*(4+j*.427)+1.32*j))
            q=wah(touch,centre*(1+j*.114),6.041)
            pulses+=pansig(q*np.sin(.331*t+.614*j),(-1)**j*.717)
        return low(norm(pulses),6130)*ramp(t/.14)+.181*touch
    if i==9:
        # Mechanical key, short scrape, resonating minute spring.
        phi=s.phase((117,.015))
        base=fall(t,.197)*np.sin(phi+.13*fall(t,.032)*np.sin(17*phi))
        clink=knock(s,.007,3612,.558,.623)
        snap=knock(s,.023,1968,.516,.314)
        return reflections(base+clink+shift(snap,.062)+.146*fall(t,.164)*np.sin(5.423*phi),2)
    if i==10:
        # A resonator bank for the whine of a motor turning over, keyed to pitch.
        p=s.phase((-79,.124),flutter=.482)
        core=stdgrain(s,p)
        y=wah(core,641+573*sigmoid(t,.127,.138)+214*np.sin(t*4.623),3.15)
        pick=norm(s.n(.119,2141,6218))*ramp(t/.026)
        return .63*norm(y)*ramp(t/.023)+.22*core+.071*pick
    if i==11:
        # Clean base plus an upper texture stuttering at a decreasing rate.
        phi=s.phase((41,.037))
        tone=np.sin(phi+.41*np.sin(2*phi))
        phase=np.cumsum((3.6+21*fall(t,.146))/RATE)
        teeth=ramp((np.mod(phase,1.)-.08)/.07)*ramp((.791-np.mod(phase,1.))/.23)
        over=np.cos(phi*3+2.2*np.sin(4*phi)*fall(t,.207))*teeth
        side=pansig(over,.426)+.674*pansig(shift(over,.031),-.72)
        return .63*tone*fall(t,.394)+.47*side*fall(t,.461)
    raise ValueError(i)
def stdgrain(s,p):
    return sum(amp_*np.sin(k*p+.161*noise(s.r,s.t,11*k))for k,amp_ in [(1,.77),(2,.337),(3,.171),(5,.19),(7,.084)])

def foundation(s,i):
    """Eight MIDI-pitched bass articulations with a stationary, mono low band."""
    t,f,v=s.t,s.f,s.v
    length=[.957,1.351,.817,.604,1.67,.381,.517,1.184][i]
    bend=[145,38,73,13,0,242,39,81][i]
    rel=[.017,.013,.008,.006,.1,.011,.02,.027][i]
    p=deltafreq(f*2**(bend/1200*fall(t,rel)))
    hot=fall(t,length)
    core=np.sin(p)*ramp(t/.0027)*hot
    if i==0:
        punch=.431*np.sin(deltafreq(f+78*fall(t,.009)))*fall(t,.041)
        tone=iron(.95*core+punch,2.11,.18,.34)
        y=tone+.16*np.sin(2*p)*fall(t,.236)
    if i==1:
        y=core+.141*np.sin(2*p+.38)*fall(t,.948)+.117*np.sin(3*p+.082)*fall(t,.438)
        x=iron(y,1.68,.06,.14)
        y=.38*x+.62*y
    if i==2:
        attack=.124*np.sin(4*p+1.84*np.sin(2*p)*fall(t,.068))*fall(t,.238)
        x=iron(np.sin(p+.71*np.sin(2*p)*fall(t,.143))*hot,2.722,-.118,.45)
        y=core+.432*x+attack
    if i==3:
        boost=norm(high(iron(core,3.5,-.316,.62),166))
        y=low(.719*core+.413*boost*fall(t,.841),738)
        y+=.236*np.sin(2*p+.24)*fall(t,.209)
    if i==4:
        # Very low, long root. Slow parallel tape modulation begins above the third.
        haze=high(np.sin(3*p)+.368*np.sin(6*p),143)*hot
        y=stereo(core)+.149*wow(pansig(haze,.37)+.696*pansig(shift(haze,.004),-.58),.672,.613)
    if i==5:
        punch=np.sin(deltafreq(f*(1+.46*fall(t,.032))+91*fall(t,.017)))*fall(t,.046)
        y=iron(.437*core+.627*punch,2.54,.093,.31)
    if i==6:
        # Thumb-picked upper strings, stopping before the bass does.
        pick=s.string(.681,1801,.066,.123,.432,.31,1,138,.135)
        y=.816*core+.376*norm(band(octave(pick),164,1450))
    if i==7:
        # Welded square rasp in a high band, lightly combed then rolled off.
        ph=1.55*np.sin(2*p+.3)*(.087+.761*fall(t,.207))
        other=np.tanh(4.35*np.sin(2*p+ph))*hot
        y=core+.247*band(other,137,827,3)
    return stereo(y)

PATCHWORK=[
 atelier('Carbon Copy','Digital','Crushed phase modulator',1.71,circuit,0),
 atelier('Thumb Drive','Digital','Fine falling squeal',1.32,circuit,1),
 atelier('Inhale','Voices','A noisy whispered vowel',2.14,circuit,2),
 atelier('Rose Water','Pads','Crossing bowed glass',3.53,circuit,3,loop=(1.166,3.27,.412)),
 atelier('Slow Codec','Digital','Gated plastic reel',1.676,circuit,4),
 atelier('Thin Air','Pads','Settled core and dissolving harmonics',3.307,circuit,5,loop=(1.193,3.008,.377)),
 atelier('Fracture','Mallets','Splitting ice',1.317,circuit,6),
 atelier('Curfew','Textures','Skipping tape head',2.31,circuit,7),
 atelier('Spinning Top','Textures','Orbiting resonances',3.4,circuit,8,loop=(.963,3.1,.372)),
 atelier('Door Pin','Bent plucks','Small spring contact',.819,circuit,9),
 atelier('Power Trip','Leads','Turning motor',2.814,circuit,10,loop=(.887,2.58,.25)),
 atelier('Stick Shift','Digital','Slowing upper chatter',1.794,circuit,11),
]
BOTTOMS=[atelier(n,'Bass' if j in (2,3,6,7)else 'Subs',d,t,foundation,j,1,(),keys=(28,33,36,40,43,48,52,57,60))
         for j,(n,d,t)in enumerate([
           ('Pit Crew','Round bass and a compact low kick',2.38),
           ('Port Authority','Stable long sub',3.42),
           ('Swing Arm','Twisted front and a round body',2.521),
           ('Molasses','Parallel harmonic crunch',1.93),
           ('Oil Slick','Steady bottom with moving overtones',3.56),
           ('Back Heel','One short knock under the key',1.177),
           ('Curb Stop','Thumb on a low course',1.852),
           ('Top Heavy','A filtered upper rasp',2.793)])]
MANUAL.extend(PATCHWORK+BOTTOMS)
VARNISH.update({
 'Floorboards':([32,33,36,37],[
    fx('SSLChannel',Analog=0,LF_Gain=.543,LF_Frq=.24,LMF_Gain=.434,LMF_Frq=.161,HMF_Gain=.443),
    fx('MaxxBass',Frequency=.481,Harmonics_gain=.49,Harmonics_Decay=.349,Orig_Bass_gain=.633,Ratio=.317),
    fx('Kramer Tape',Speed=1,Record_Level=.526,Flux=.541,Wow_and_Flutter=.27,Delay_Level=0,Noise=0)],.508,.18),
 'StreetLamp':([34,35,38,39],[
    fx('MannyM Distortion',Input=.403,Drive=.625,Direct_LVL=.831,Dist_LVL=.637,Mid=.431,LP=.51,Treble=.332,Output=.436),
    fx('Saphira',Warmth_Send=.691,Warmth_Return=.641,Edge_Send=.501,Edge_Return=.573,Harmonics_Modes=.61),
    fx('SSLChannel',Analog=0,LF_Gain=.551,LMF_Gain=.47,HMF_Gain=.353,HF_Gain=.346)],.365,.233),
 'Modem':([20,21,24,29,31],[
    fx('J37',Speed=1,Bias=.5,Saturation=.648,Noise_Level=0,Level_Link=0,Input_Level=.591,Output_Level=.461),
    fx('MondoMod',Rate_Hz=.59,FM_Depth=.088,AM_Depth=.27,Pan_Range=.184,Mix=.43,Waveform=.33),
    fx('H-Delay',Analog=0,Sync=0,Delay_Sec=.059,PingPong=1,HiPass=.327,LoPass=.718,LoFi=1,Mix=.163,Feedback=.274)],.569,.84),
 'Meltwater':([22,23,25,26,27,28,30],[
    fx('SoundShifter Pitch',PitchSemitones=0.,Mode=1.),
    fx('Brauer Motion',Path_1=.333,Path_2=.667,Depth_1=.54,Depth_2=.43,Mix=.687),
    slot('Abbey Road Plates',{'Plate Selector':.333,'Dry/Wet':.483,'BassCut':.333,'Damper':.281,'Analog':0})],.304,1.04),
})
if __name__=='__main__':run_studio(sys.argv[1:] or list(VARNISH)[-4:])
