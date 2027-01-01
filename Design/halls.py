"""Longer carriers and acoustic impossibilities for the Wildcards bank."""
from objects import *
from printing import prepare,print_bank,slot,fx,CURL,CORNERS
from scipy.ndimage import gaussian_filter
from scipy.fft import rfft,irfft

def stack(s,mode):
    t,f,v=s.t,s.f,s.v
    # Nonidentical preamps for each voice. The body can move slower than the
    # grit, without modulating the fundamental at the same depth.
    y=0
    sets=[
        ([1,.67,-.43,.29,.33,-.21,.17,.1,-.14,.07,.08,.03,-.06,.03,.025,.043],.57,.19,2.1),
        ([.65,.36,.8,.21,.19,.43,.02,.22,.01,.05,.12,.02,.03,.02,.04],.21,.34,3.23),
        ([1,.36,.16,.32,.36,.13,.18,.06,.07,.12,.09,.062,.031],.87,.37,1.17),
        ([1,0,.59,.21,.39,.11,.16,.069,.19,.042,.07,.053,.083,.034,.011],.35,.074,1.45)]
    h,drift,rise,drive=sets[mode]
    for index,(detune,pan,gain) in enumerate([(0,0,.71),(-8.2,-.81,.28),(5.6,.74,.33),(-15.3,.92,.12),(11.5,-.9,.14)]):
        p=s.phase(((-1)**index*17,.141),detune=detune,flutter=drift)
        p+=.049*np.sin(TAU*t*(3.88+.28*index))*ramp(t/.43)+s.r.uniform(0,.87)
        y0=np.zeros(len(t))
        for i,level in enumerate(h,1):
            if f*i>15100:continue
            variation=.83+.13*np.sin(TAU*t*s.r.uniform(.16,.67)+s.r.uniform(0,TAU))+.17*fall(t,.04+.7/i)
            y0+=level*variation*np.sin(p*i+index*.11*i)
        y+=pansig(iron(y0,drive*(1+index*.104),.12+s.r.uniform(-.33,.14),.07,over=2)*gain,pan)
    y=norm(y)
    if mode==0:
        # Octave shimmer blooms into a clipped, darker midrange.
        p=s.phase((61,.065),detune=4.3,flutter=1.23)
        bright=np.sin(2*p+.83*np.sin(6*p)*(.87+.16*np.sin(3*t)))
        glitter=band(bright,1060,7200)*ramp(t/.3)
        y=iron(y+.218*pansig(glitter,.37),2.21,-.12,.4)
        y=eq(eq(y,1480,-3.65),3100,-2.71)
        y=low(y,5800)+.25*wah(y,698+810*ramp(t/.6)+180*np.sin(TAU*.39*t),1.46)
        return reflections(y*ramp(t/.021)*(.72+.28*fall(t,.49)),1)
    if mode==1:
        brass=y+1.72*wah(y,570+1371*sigmoid(t,.109,.064)+343*ramp(t/2.41),1.6)
        chest=band(brass,118,1900)
        edge=high(brass,2220)
        drive=iron(normalize(chest),1.76,-.137,.42)
        return .65*drive+(.12+.66*fall(t,.174))*edge+.114*y
    if mode==2:
        y=high(y,147)
        w=.17+.35*ramp(t/1.79)
        response=body(y,[(747,.35,.22),(603,.51,.137),(1730,1,.22),(2166,.57,.09)],.39)
        return y*(1-w)+response*w+.18*shift(response[:,::-1].copy(),.28)*ramp(t/1.7)
    if mode==3:
        # A wide compressed band opens above a narrow electric core.
        z=s.phase((17,.08))
        top=wah(y,901+849*ramp(t/.21)+304*np.sin(t*5.318),2.5)
        y=iron(low(y,2893)+.86*top+stereo(.17*np.sin(z)),3.86,.21,.65)
        yd=shift(read_at(y,(t+.00153*np.sin(8.54*t))*RATE),.041)
        return y+.25*yd

def throat(s,mode):
    # Evolving differentiated glottal pulses. Distinct singer motion and
    # formant traces across the section. The quiet bandpass air follows F2.
    t,f,v=s.t,s.f,s.v
    y=0
    formants=[
      [(361,713,481,546),(844,985,713,856),(2352,2415,2670,2590),(3062,3024,3107,2985)],
      [(829,529,412,331),(1320,1897,2170,2150),(2150,2675,3129,3022),(3620,3645,3722,3567)],
      [(441,307,611,388),(1409,824,1172,847),(2313,2184,2543,2197),(3167,3425,3194,3176)],
      [(640,1160,770,471),(1890,1420,1210,947),(2880,2980,3310,2870),(3990,3847,3590,3741)]][mode]
    timetable=[(.0,.26,1.25,2.94),(.0,.49,1.38,2.78),(.0,.071,.197,.474),(.0,.041,.15,.293)][mode]
    for i,(offset,pan) in enumerate([(0,0),(-7,-.63),(9.7,.64)]):
        phase=s.phase(([-34,-48,265,-89][mode],.078 if mode<2 else .023),detune=offset,flutter=.6+.22*i)
        phase+=.133*np.sin(TAU*(4.19+i*.33)*t)*ramp(t/.43)
        src=np.zeros(len(t))
        for h in range(1,min(int(9200/f)+1,46)):
            mod=.142*np.sin(TAU*.385*t+i*1.61)
            src+=np.sin(h*phase+.31*i)/h**.89*np.sin(h*(1.363+mod)+.37)
        hiss=s.r.normal(size=t.size)
        src=src+.031*band(hiss,1100,6230)*(.66+.33*np.sin(phase))
        tract=np.zeros_like(src)
        for j,table in enumerate(formants):
            centers=np.interp(t,timetable,table)*(1+offset*.00263+.009*noise(s.r,t,3.3))
            tract+=wah(src,centers,[4.9,7.1,7.5,7.1][j])*[1,.89,.68,.27][j]
        tract=.095*src+tract
        y+=pansig(tract*([.64,.42,.38][i]),pan)
    if mode==0:
        return reflections(body(y,[(589,.84,.092),(1547,.81,.063),(1735,.41,.052)],.116),1)
    if mode==1:
        return high(y,133)*ramp(t/.178)+.147*low(y[:,::-1].copy(),2484)*ramp(t/.78)
    if mode==2:
        return y*fall(t,.276)+.16*shift(high(y,383),.081)*sigmoid(t,.216,.051)
    return y*fall(t,.19)+.051*stereo(s.n(.016,1130,3463))

def estranged(s,mode):
    """A spectral ice bed from the note's own exciter, with random reflection phases."""
    t,f=s.t,s.f
    n=len(t)
    p=s.phase((16,.053))
    r=s.r
    seed=harmonics(p,t,[1,.41,.12,.19,.09,.2,.15,.056,.13,.21,.023,.08,.07],.63,.00006,.094)
    seed+=.11*s.n(.422,420,4910)
    phasebed=np.zeros((2,n))
    grid=np.fft.rfftfreq(n,1/RATE)
    for h in range(1,19):
        center=f*h
        if center>12700:continue
        spread=(.36+.54*h) * [1,.71,1.84][mode]
        zone=np.where(np.abs(grid-center)<4.3*spread)[0]
        if not zone.size: continue
        env=np.exp(-.5*((grid[zone]-center)/spread)**2)*(.924+.076*np.cos(h*3.31))/(h**[1,.825,.721][mode]*np.sqrt(spread))
        if mode==1 and h%2==0:env*=.15
        for side in range(2):
            cs=np.zeros(len(grid),dtype=complex)
            cs[zone]=env*np.exp(1j*r.uniform(0,TAU,len(zone)))
            phasebed[side]+=irfft(cs,n=n)
    dust=norm(phasebed)*.68
    y=0.
    for c in [0,1]:
        x=read_at(seed,(t*(1+.0018*(c-.5))+.00084*np.sin(3*t))*RATE)
        grains=np.zeros(n)
        for i in range(int(s.t[-1]*34)):
            start=r.integers(0,n)
            size=int(RATE*r.uniform(.051,.293))
            seg=np.arange(min(size,n-start))
            pos=r.uniform(0,.38)*RATE
            ratio=r.choice([1.,1.,2.,2.,4.]) * r.choice([1,-1]) * 2**(r.uniform(-9,9)/1200)
            grains[start+seg]+=read_at(x,pos+ratio*seg)*np.sin(np.pi*seg/size)**2
        y+=pansig(grains,(-1 if c==0 else 1)*.78)
    y=norm(band(y,262,7361))
    if mode==0:return dust*.61+y*.47+stereo(.164*np.sin(p)+.095*np.sin(2*p))
    if mode==1:
        iris=.67+.15*np.sin(t*3.51)
        return iron(dust+.44*wah(y,820+675*np.sin(t*4.6+.41),3.2)+.217*stereo(np.sin(p)),2.4,.17,.24)*iris
    return high(dust,412)*.81+y*.227+stereo(.111*np.sin(p)+.17*np.sin(3*p)*fall(t,1.74))

def magnet(s,mode):
    t,f,v=s.t,s.f,s.v
    q=s.phase((44,.021),flutter=.54)
    x=np.zeros((2,len(t)))
    ratios=[
      [1,1.0009,2.006,4.016,5.021,7.15,9.18,11.36,15.54],
      [1,1.0013,2,2.71,2.74,5.41,7.27,10.88,12.93],
      [1,1.002,2.76,3.07,3.11,4.01,6.43,8.92,15.12],
      [1,1.002,2.025,3.022,4.16,5.13,6.25,7.264,10.5]][mode]
    lengths=[[1.4,1.19,.28,.146,.105,.077,.48,.133,.024],
             [1.15,2.11,.37,.827,.86,.328,.17,.096,.132],
             [.32,.342,.08,.47,.119,.157,.23,.069,.057],
             [.74,.84,.621,.347,.197,.21,.13,.078,.04]][mode]
    for i,(ratio,d) in enumerate(zip(ratios,lengths)):
        ch=.93 if i%2 else -.76
        vol=[.56,.41,.34,.24,.12,.113,.092,.064,.043][i]
        if i>1:vol*=v*1.1
        wave=np.sin(q*ratio+.16*np.sin(q*(1.+mode*2.))*(v+.16)*fall(t,.164))
        x+=pansig(wave*fall(t,d)*vol,ch*[.31,.41,.74,.91][i%4])
    if mode==0:
        x+=pansig(s.n(.015,294,3185)*.071*v,.25)
        return body(iron(x,2.06,.173,.34),[(370,.68,.175),(921,1,.129),(1343,.36,.18)],.143)
    if mode==1:
        return x+.31*shift(wah(x,1120+345*fall(t,.084),4.38),.06)
    if mode==2:
        puck=s.n(.013,2830,9701)*.123
        return reflections(iron(x+stereo(puck),1.63,.08,.1),0)
    y=s.string(1.86,6010,.21,.316,.23,.13,.68,62,.279)
    return reflections(.54*x+pansig(.4*normalize(y),-.41),2)
def held(name,group,description,dt,func,arg,lo=36,hi=85):
    return Maker(name,group,description,dt,func,1,tuple(range(lo,hi,6)),(arg,),(.84,dt-.29,.219))
def struck(name,group,description,dt,func,arg):
    return Maker(name,group,description,dt,func,2,tuple(range(36,85,4)),(arg,))

HALLS=[
    held('Lost Receipt','Stacks','Ragged octave glint under a clipped mass of reeds.',3.38,stack,0),
    held('Bleachers','Brass','Swollen horn attack with a hot copper edge.',2.78,stack,1),
    held('Arc Light','Pads','A soft ensemble reflected backwards on itself.',3.95,stack,2),
    held('Gas Leak','Stacks','Wide snarling harmonics and a moving, compressed middle.',3.18,stack,3),
    held('Choir Loft','Voices','Three low murmurs opening into one mouth.',3.21,throat,0),
    held('Ice House','Voices','Separate vowel and breath layers leaning in from both sides.',3.68,throat,1),
    struck('Lip Read','Bent plucks','A punched vowel that shuts like a clav.',1.65,throat,2),
    struck('Talk Back','Voices','A synthetic throat with a short bark and no words.',1.21,throat,3),
    held('Side Chapel','Pads','Crystals moving in a tuneable fog of partials.',3.76,estranged,0),
    held('Wet Cement','Textures','A wandering resonant band inside an odd harmonic cloud.',3.61,estranged,1),
    held('Heat Map','Textures','Pale reflections ringing above an electric center.',3.88,estranged,2),
    struck('Coil Spring','Keys','Padded tine with a little unstable wire in the low mids.',2.62,magnet,0),
    struck('Trophy Case','Bells','A family of cracked resonances around one clean pitch.',2.87,magnet,1),
    struck('Nickel Roll','Mallets','Two metals ringing through a short hollow knock.',1.82,magnet,2),
    struck('Dusk Loom','Picked','A slow-twisting hammered string under the wire attack.',2.41,magnet,3)]
DUBS={
    'Pressure':([0,3,6],[fx('MannyM Distortion',Drive=.72,Direct_LVL=.71,Dist_LVL=.54,Mid=.576,LP=.724,Treble=.37,Output=.40),
                         fx('Doubler2',Voice1_Gain=.812,Voice2_Gain=.791,Voice1_Detune=.562,Voice2_Detune=.451,Voice1_Delay=.071,Voice2_Delay=.168,EQHighGain=.821)]),
    'LongPlate':([1,4,12],[fx('Kramer Tape',Record_Level=.58,Speed=1,Flux=.621,Wow_and_Flutter=.57,Noise=0,Delay_Level=0),
                            slot('Abbey Road Plates',{'Dry/Wet':.43,'Damper':.56,'BassCut':.66,'Treble':.411,'Analog':0,'Plate Selector':.333})]),
    'Glacier':([2,5,8],[fx('Enigma',Rate=.317,Min_Freq=.376,Max_Freq=.769,Depth=.23,FB_Decay_Time=.61,Stereo=.85,Mix=.441),
                         slot('H-Reverb',{'ReverbTime':.516,'Dry/Wet':.374,'Buildup Time':.21,'Reverb Size':.67})]),
    'Fever':([7,9],[fx('MetaFlanger',Delay=.423,Depth=.84,Rate=.361,Mix=.524,FeedBack=.531,Stereo=.81),
                    fx('MondoMod',Rate_Hz=.522,FM_Depth=.212,AM_Depth=.518,Pan_Range=.195,Mix=.38)]),
    'Scuff':([10,13,14],[fx('J37',Bias=.5,Saturation=.521,Speed=0,WOW_Depth=.548,Noise_Level=0,Level_Link=0,Input_Level=.63,Output_Level=.39),
                           fx('H-Delay',Sync=0,Analog=0,HiPass=.424,LoPass=.69,LoFi=1,Delay_Sec=.061,Depth=.19,Feedback=.19,PingPong=1,Mix=.157)]),
    'Suede':([11],[fx('Saphira',Warmth_Send=.623,Warmth_Return=.655,Edge_Send=.485,Edge_Return=.581,Harmonics_Modes=.521),
                     fx('MondoMod',Rate_Hz=.592,Pan_Range=.248,FM_Depth=.089,AM_Depth=.263,Mix=.61)])}
def stage():
    prepare(HALLS)
    for tag,(idx,chain)in DUBS.items():
        print_bank(tag,chain,[HALLS[i]for i in idx],post=1.15)
if __name__=='__main__':stage()
