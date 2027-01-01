"""Wiretap. Mute, plectrum, pickups, strings, two kinds of envelope filter and an imperfect amp."""
from bank import build
from models import *
def pole(k,hot,r,t,style,aux,rr):
    sr=2*RATE
    bias=(-1 if rr==1 else 1)
    f=hz(k)
    edge=.79+.44*hot
    # Playing towards the bridge emphasizes high partials. A small pick-face angle
    # and a slower, shadowed second plane of vibration weaken the harmonic nulls.
    pos=[.133,.213,.087,.27][style]+.012*bias+.053*(1-hot)+r.uniform(-.012,.012)
    pos+=.028*aux
    period=sr/f
    drive=np.zeros(t.size)
    span=round(pos*period)
    drive[:span]=1.
    drive[:int(period*1.5)]+=r.normal(0,.025*edge,int(period*1.5))
    drive=low(drive,min(19000,4570*edge**2+f*.57),2,sr)
    drive+=.067*hot*band(r.standard_normal(t.shape),670,8620,2,sr)*np.exp(-t/.0032)
    cents=(11+hot*20)*np.exp(-t/.019)+hot*8*np.exp(-t/.147)+aux*r.uniform(-8.1,-4.6)
    cents+=.51*noise(r,t,32)+(.83+3.*ramp((t-.14)/.45))*np.sin(TAU*5.37*t+r.random())
    pitch=f*2**(cents/1200)
    t60=np.clip([1.64,3.11,1.96,2.88][style]*(.84+.25*hot)*(1.0+.22*aux)*(240/f)**.28,1.09,4.)
    y=string_model(drive,pitch,t60,14100*edge+aux*4110,-.48+.074*aux,.061+.008*aux+.002*bias,
                   [.24,.284,.169,.316][style]-.019*aux,.035+.18*hot,sr)
    return sg.resample_poly(y,1,2)
def stringtake(k,hot,rr,style=0):
    r=rng('pick',k,hot,rr,style)
    t=taxis([1.55,2.43,1.49,2.32][style],2*RATE)
    body=pole(k,hot,r,t,style,0,rr)
    aux=pole(k,hot,r,t,style,1,rr)
    y=body+shift(aux,r.uniform(.00014,.00042))*.316
    t=t[::2]
    # Fret and pick contact with the bridge and body. The bulk of the impact is
    # in the wood and low mids. A soft stroke still sounds like a touched string.
    exc=band(r.normal(size=t.shape),327,9230)*ramp(t/.00038)*np.exp(-t/r.uniform(.0033,.0062))
    contact=excite(exc,[(188,.47,.067),(519,.63,.046),(937,.93,.041),(1361,.59,.023),(3221,.59,.017)],.115)
    knock=excite(exc,[(133,.5,.041),(258,1.,.05),(480,.63,.017),(1130,.22,.028)],.116)
    snap=band(exc,1290,9240)
    tap=norm(contact)*.53+norm(knock)*.69+norm(snap)*.41
    center=.267 if style!=2 else .327
    y=take_normal(y,center,.096)
    y=shift(y,r.uniform(.00065,.00178))+tap*(.186+.376*hot)
    # Coil and cable response, initial bias.
    y=eq(eq(eq(y,2710,2.73,1.1),432,-2.7,1.93),1210,-1.26,1.33)
    y=iron(low(y,7210),1.42+.96*hot,.144,.3)
    return fades(take_normal(y,.243,.094),.00024,.056)
def stroke(k,hot,rr,style):
    y=stringtake(k,hot,rr,style)
    r=rng('clav',k,rr,style,hot)
    t=np.arange(len(y))/RATE
    bend=.936+r.uniform(0,.116)
    if style==0:
        sweep=ease(t,(0,793),(.017*bend,1780+711*hot),(.064,1290),(.162*bend,608),(.315,453),(.72,860),(2.,604))
    elif style==1:
        sweep=ease(t,(0,385),(.029,680),(.123*bend,1360+956*hot),(.256,1080),(.409,597),(.693,785),(1.51,531),(3.,795))
    elif style==2:
        sweep=ease(t,(0,2350),(.052*bend,635),(.11,1201+726*hot),(.25,554),(.76,510),(3,876))
    else:
        sweep=ease(t,(0,1150),(.067,1080+811*hot),(.22,777),(.336,484),(.93,908),(2.4,689))
    sweep*=np.clip(2**((k-60)/70),.81,1.29)
    q=[3.08,4.3,6.3,2.71][style]
    wet=wah(y,sweep,q)
    tone=[.52,.302,.471,.721][style]*y+[1.64,2.86,2.63,.77][style]*wet
    if style==2:tone+=.3*grit(high(y,450),820,2.4)
    elif style==3:tone+=.13*wah(y,sweep*2.5,q*2.)
    a=iron(grit(tone,2400,.814),[2.26,2.38,4.7,1.89][style],.225,.286)
    cab=cabinet(a,[0,1,0,2][style])
    cab=eq(cab,980,-1.37,.727)
    cab=wow(cab,.98,.41,93+rr)
    sh=shift(eq(wow(cab,1.49,2.48,127),1290,1.35),.0164)
    sd=high(sh,397)*[.191,.26,.17,.317][style]
    duo=np.array([cab+sd,cab-sd])
    out=atmo(duo,[.107,.143,.071,.139][style],.355,716)
    out=keep_center(out,1.,155)
    return fades(level(out,-11.4,-.78,slice(0,sec(.114))),.00024,.066)
def test():
    for k in [60,72]:
        shots={}
        for i in range(4):
            for hot,rr in [(.87,0),(.42,1)]:
                x=stroke(k,hot,rr,i)
                shots[f'{i},{hot}']=x[:,:sec(1.13)]
        comparison(f'pluck{k}',shots)
if __name__=='__main__':test()