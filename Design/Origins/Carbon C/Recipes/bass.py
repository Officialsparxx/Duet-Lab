"""Carbon bass. Hand-shaped oscillator, pitch and gain curves, with a separate drive envelope.
Every oscillator starts from phase. All times in the patch definitions are milliseconds.
"""
import numpy as np
from scipy import signal
SR = 48000
C, E, F, G, A = (440 * 2 ** ((n - 69) / 12) for n in (24, 28, 29, 31, 33))

def bass(hz, bend, amp, drive, bias=0, skew=0, dry=0, third=0, phase=0, low=940,
         lift=0, punch=0, tick=0, soften=0, hp=12):
    """Pitch multipliers, relative dB levels and drive are independently time-variable."""
    rate = 2 * SR
    t = np.arange(round(amp[-1][0] * rate / 1000)) / rate
    ms = t * 1000
    def curve(v):
        if np.isscalar(v):
            return float(v)
        return np.interp(ms, *zip(*v))
    def filt(data, freq, kind='lowpass', n=2):
        return signal.sosfilt(signal.butter(n, freq, btype=kind, fs=rate, output='sos'), data)

    # Vary the instantaneous frequency, never multiply an absolute phase by a moving ratio.
    theta = phase + (2*np.pi*hz/rate) * np.cumsum(curve(bend))
    body = np.sin(theta)
    core = np.sin(theta + curve(skew)*np.sin(theta))
    tube = np.tanh(curve(drive)*(core+curve(bias)))
    tube = filt(tube,hp,'highpass',1)
    # Parallel mid path for a small-speaker rasp. The clean path stays phase-locked.
    shaped = tube*(1-dry) + dry*body + curve(third)*np.sin(3*theta+.08)
    if lift:
        shaped += lift*filt(tube,113,'highpass',1)
    if punch:
        shaped += curve(punch)*body if not np.isscalar(punch) else punch*np.exp(-(ms/97)**3)*body
    if tick:
        shaped += tick*np.sin(2*np.pi*(156*t+.76*(1-np.exp(-ms/1.7))))*np.exp(-ms/4)
    if soften:
        softened = filt(shaped,180)
        a = np.clip((ms-soften)/230,0,1)
        shaped += a*(softened-shaped)
    env = 10 ** (curve(amp)/20)
    x = filt(shaped*env,low)
    x = filt(x,5,'highpass',1)
    x *= np.clip(ms/.32,0,1)*np.clip((ms[-1]-ms)/12,0,1)
    return signal.resample_poly(x,1,2)

def bank():
    out=[]
    def add(name,ref,note,hz,shape,env,drv,take='Study',**params):
        # Keep the absolute pitch of the initial strike. Anchor its decay to C1.
        if hz != C:
            times = np.array(sorted({ms for ms,_ in shape} | {10,18,25,32,42,54,68,82,100,116,145,182}))
            drop = np.interp(times, *zip(*shape))
            weight = np.clip((times-12)/95,0,1)
            home = 1-weight*weight*(3-2*weight)
            shape = list(zip(times, drop*(1+(hz/C-1)*home)))
        out.append(dict(name=name,ref=ref,category='808s',take=take,hz=C,note=note,
                        audio=bass(C,shape,env,drv,**params)))
    tap=[(0,5.8),(4,2.92),(11,2.34),(20,1.7),(32,1.3),(46,1.1),(81,1.045),(196,1.012),(337,1)]
    hard=[(0,6.5),(5.4,3.65),(13,3.27),(21,2.8),(30,2.16),(39,1.78),(48,1.44),(57,1.04),(70,1)]
    add('Quick Cut','B01','Low C with a compact knock and a fast, rounded exit.',C,tap,
        [(0,-42),(2,-6),(6,0),(39,-.2),(158,-2),(260,-5),(460,-12),(585,-18),(660,-29),(730,-70)],
        [(0,3.8),(49,2.09),(250,1.99),(520,1.62)],bias=.078,skew=.065,dry=.28,phase=2.8,tick=.33,hp=10)
    add('Overtime','B02','The edge is strongest while the note holds. It rolls away just before the tail.',C,hard,
        [(0,-46),(1.6,-5),(5,0),(61,-.2),(530,-.3),(770,-1),(919,-1.25),(1030,-3.5),(1090,-12),(1170,-55),(1210,-80)],
        [(0,4.6),(100,4.2),(620,3.95),(815,3.2),(1000,1.42),(1160,.8)],
        bias=[(0,.025),(670,.04),(910,.13)],skew=.026,phase=1.28,hp=15,tick=.22,low=1020)
    add('Long Way','B03','A deeper rounded C. The impact clears well before the low note fades.',C,tap,
        [(0,-61),(3,-8),(6,-1),(12,0),(143,-.3),(355,-2.3),(626,-5.4),(948,-10),(1180,-17),(1270,-26),(1390,-72)],
        1.81,dry=.365,bias=.077,phase=1.75,hp=9,low=750,tick=.22)
    add('Cold Steel','B04','The low C drops back after the hit. Upper harmonics keep the note audible.',E,
        [(0,5.2),(4,3.4),(10,3.04),(20,2.72),(35,1.77),(50,1.27),(85,1.08),(185,1.015),(330,1)],
        [(0,-48),(1,-9),(4,0),(55,0),(106,-1.5),(158,-3),(420,-2),(1850,-2),(2220,-3),(2350,-11),(2510,-74)],
        4.58,bias=.186,skew=-.045,phase=2.9,hp=74,punch=[(0,.29),(15,.36),(45,.61),(80,.98),(101,.86),(139,.07),(172,0)],lift=.34,tick=.52,low=1480)
    add('Cutlass','B06','Short C with a ragged first few cycles and a firm finish.',F,
        [(0,2.8),(8,2.64),(22,2.12),(42,1.78),(58,1.41),(72,1.11),(102,1.009),(160,1)],
        [(0,-30),(1,0),(68,-.2),(215,-.4),(440,-.7),(590,-2),(674,-5),(740,-24),(782,-80)],
        [(0,7.5),(57,6),(161,3.4),(515,2.7),(645,2.14),(732,.65)],
        bias=[(0,-.15),(85,-.192),(134,-.11),(232,-.05)],dry=.18,skew=-.04,phase=-.6,hp=10,tick=.6,low=1650)
    add('Uptown','B10','A hard square edge above a quick drop to C.',2*C,
        [(0,4.7),(5,2.1),(11,1.58),(18,1.4),(27,1.11),(46,1)],
        [(0,-23),(1.2,-3),(6,0),(88,-.1),(213,-1.2),(318,-4),(439,-11),(571,-26),(684,-80)],
        [(0,5.8),(173,4.6),(325,3.5),(570,1.5)],bias=.194,skew=.085,phase=.99,low=1620,hp=7,tick=.47)
    add('Dogwood','B12','A hollow low C. The woody third harmonic decays into a soft round tail.',A,
        [(0,3.4),(5,2.03),(12,1.52),(26,1.23),(65,1.066),(166,1)],
        [(0,-43),(3,-1),(7,0),(49,-1.95),(620,-7),(980,-11),(1390,-17),(1530,-24),(1660,-75)],
        1.72,bias=.14,dry=.48,third=[(0,-.456),(400,-.54),(820,-.399),(1300,-.29)],
        skew=[(0,.135),(610,.32),(900,.39)],phase=2.54,tick=.41,low=671)
    add('Side Street','B02','Less pitch travel and a low, dry bark. Designed to leave room for a separate kick.',C,
        [(0,1.65),(13,1.12),(50,1.018),(121,1)],
        [(0,-65),(5,-7),(13,0),(112,-.12),(525,-1.3),(872,-2.5),(1060,-5),(1330,-28),(1480,-79)],
        [(0,3.6),(345,3.1),(675,2.28),(1200,1.1)],take='Flip',bias=-.127,skew=.15,lift=.27,low=506)
    add('Vise','B04','A low C with the midrange swelling into the sustain. Hard attack, no air layer.',G,
        [(0,2.71),(6,2.3),(11,1.88),(17,1.22),(36,1.017),(100,1)],
        [(0,-56),(1.8,-3),(4,0),(83,-2.7),(157,-4.1),(651,-3.1),(900,-6),(1140,-22),(1260,-76)],
        [(0,3.4),(130,1.78),(360,4.14),(662,5.7),(1090,2.23)],take='Flip',bias=.15,skew=-.19,
        dry=.17,lift=.8,third=-.09,punch=.36,tick=.34,low=766)
    add('Skip Trace','B01','A very short C. The near-silent gap after it is part of the sound.',F,
        [(0,4.2),(5,2.01),(12,1.52),(21,1.11),(44,1.012),(88,1)],
        [(0,-34),(1.8,-2),(4,0),(45,-.1),(127,-1.5),(230,-3.8),(332,-12),(380,-23),(454,-79)],
        [(0,4.1),(98,2.9),(240,1.7),(442,.52)],take='Flip',bias=-.037,tick=.5,skew=-.082,third=-.155,low=1005)
    add('Night Market','', 'A tight knock followed by two waves of grit. The note stays put as the edge fans out.', C,
        [(0,5.5),(2,3.61),(8,3.1),(14,2.45),(22,1.72),(31,1.31),(41,1.10),(61,1.018),(118,1)],
        [(0,-51),(1.7,-3),(4,0),(45,-.2),(129,-1.9),(356,-1.3),(605,-2.15),(793,-2.1),(998,-3.1),
         (1180,-6),(1290,-14),(1370,-42),(1420,-81)],
        [(0,4.7),(72,2.52),(192,3.7),(354,5.6),(514,3.55),(837,6.3),(1071,3.7),(1311,1.56)],
        take='New',bias=[(0,-.033),(117,.021),(485,.17),(851,.024),(1255,-.1)],
        skew=[(0,-.1),(424,.13),(805,-.139),(1270,.02)],dry=.24,phase=.15,low=1090,lift=.33,punch=.2,tick=.39,hp=10)
    add('Backspin','', 'Clipped upper edge, a woody double knock and a fast stop. The low note only moves down.', C,
        [(0,4.27),(2,3.02),(9,2.16),(13,1.59),(18,1.4),(35,1.08),(48,1.005),(77,1)],
        [(0,-76),(1.13,-2.4),(3,0),(23,-.6),(49,-.8),(65,-1.65),(126,-.9),(247,-1.44),(354,-2.9),(478,-8),(580,-36),(612,-79)],
        [(0,5.6),(72,2.42),(146,6.73),(251,4.8),(410,2.53),(565,1.31)],take='New',bias=-.07,skew=-.19,
        third=[(0,-.02),(85,-.28),(218,-.09),(379,-.12)],low=1230,lift=.32,tick=.44,hp=12)
    add('Sable','', 'Rounded entrance and long, soft sub. A faint octave comes into focus halfway through.', C,
        [(0,1.79),(13,1.51),(21,1.22),(36,1.08),(56,1.02),(121,1)],
        [(0,-51),(7,-5),(15,-.2),(55,0),(772,-.62),(1301,-1.1),(1682,-1.42),(1976,-2.9),(2354,-7.3),(2600,-21),(2790,-78)],
        [(0,1.66),(290,2.9),(645,2.15),(1424,3.23),(1810,2.76),(2088,1.69),(2480,1.31)],
        take='New',bias=[(0,-.037),(418,-.097),(1274,.231),(1698,.08),(2156,-.05)],dry=.33,
        third=-.084,skew=[(0,.04),(1220,.285),(2331,-.08)],low=782,phase=.2,lift=.19,hp=9)
    add('Relay','', 'A hard push and a pitched metallic edge that closes down to a nearly clean hum.', C,
        [(0,6.3),(3,3.9),(7,3.1),(14,2.93),(19,2.61),(27,1.73),(38,1.21),(49,1.057),(90,1)],
        [(0,-43),(2,-1),(4,0),(61,-.48),(111,-2.12),(231,-2.39),(421,-2.6),(735,-2.9),(921,-4.6),(1131,-13.1),(1321,-74)],
        [(0,5.4),(73,3.67),(153,5.24),(369,3.51),(641,1.74),(1185,1.46)],
        take='New',bias=.118,skew=-.23,third=[(0,.08),(121,.19),(344,.06),(789,-.046)],low=1400,
        lift=.52,dry=.13,tick=.51,punch=.38,hp=17)
    return out
