"""Latch. Physical contacts on a damped case with independently moving metallic debris."""
from models import *
from bank import build
def contact(t,r,f,hard,material=0,scale=1):
    hits=[[(1.,1.12,.119),(1.57,.237,.049),(2.13,.41,.059),(3.08,.53,.037),(5.66,.47,.019),(9.17,.31,.009)],
          [(1.,.84,.127),(1.854,.417,.041),(2.872,.33,.073),(5.21,.24,.15),(7.23,.201,.058),(10.41,.12,.028)],
          [(1.,1.1,.176),(1.48,.53,.047),(2.11,.44,.026),(2.52,.427,.035),(3.89,.32,.037),(5.18,.323,.057),(8.73,.39,.024)],
          [(1.,.66,.297),(1.997,.233,.129),(3.017,.126,.065),(4.784,.172,.091),(6.379,.133,.04),(7.127,.11,.144),(11.845,.093,.047)]]
    ring=0.
    drop=(1+.314*hard)*[.00085,.00028,.00157,.00023][material]
    for j,(m,g,T) in enumerate(hits[material]):
        if f*m>17400:continue
        q=r.uniform(.911,1.071)*(1.+hard*.116)
        jitter=np.clip((j/4.)**.6,0,.8)
        u=t+drop*(1.-np.exp(-t/.0028))
        ring+=g*np.sin(TAU*f*m*(1+jitter*r.uniform(-.031,.031))*u+r.uniform(-.45,.45))*np.exp(-6.908*t/(q*T*scale))
    return ring*ramp(t/.00033)
def snaps(t,r,hot,i):
    clicks=[]
    for pos in (0,.00086,.0031,.0054,.0122):
        shift_=pos*r.uniform(.91,1.17)
        rise=r.uniform(.000048,.00032)
        x=r.standard_normal(len(t))*np.exp(-t/r.uniform(.00043,.00162))*ramp(t/rise)
        y=band(x,760,9500)
        clicks.append(shift(y,shift_)*r.uniform(.55,.93))
    skin=sum(c*x for c,x in zip([1.,.761,.55,.43,.23],clicks))
    rim=excite(skin,[(791,.58,.016),(1296,1.,.019),(2125,.79,.014),(2624,.48,.013),
                        (3333,.5,.029),(4470,.87,.013),(6118,.58,.023),(7112,.41,.017)],.048)
    click=norm(rim)*.83+norm(skin)*.519
    return low(click,4560+hot*5200)
def scatter(t,r,hot,material):
    # A miniature chain with unevenly spaced collisions, moving over the case.
    x=np.zeros((2,len(t)))
    bright=[2115,1130,3280,2260][material]
    time=[.153,.201,.083,.277][material]*(.74+hot*.47)
    count=[16,24,11,18][material]
    resistance=[.747,.373,.779,.59][material]
    for j in range(count):
        z=(j+r.uniform(.1,.91))/count
        start=int((.0011+time*z**1.61)*RATE)
        if start>=len(t)-1:continue
        d=r.uniform(.018,.057)*(2.-resistance)
        u=t[:min(sec(d),len(t)-start)]
        f=bright*r.uniform(.67,1.53)
        strike=np.sin(2*PI*f*u)*np.exp(-6.91*u/d)
        strike+=np.sin(2*PI*f*2.319*u+r.random())*np.exp(-8.6*u/d)*.42
        strike+=np.sin(2*PI*f*3.41*u+r.random())*np.exp(-12.98*u/d)*.52
        strike+=1.56*r.normal(size=len(u))*np.exp(-u/.00143)
        stroke=band(strike*ramp(u/.00017),1030,10100)
        gain=r.uniform(.31,.92)*(1-z)**.6
        x[:,start:start+len(u)]+=gain*pansig(stroke,r.uniform(-.83,.83))
    # Wires settling: noise with the impulse pattern imprinted on it.
    rand=band(r.standard_normal(x.shape),1020,11240)
    m=np.sqrt(gaussian_filter1d(np.mean(x**2,axis=0)[::48],6.1))
    follow=np.interp(t,np.arange(len(m))*.001,m)
    x=x+rand*follow*.74
    return norm(x)
def latch(k,hot,rr,i):
    t=taxis(.69)
    r=rng('catches',k,hot,rr,i)
    f=hz(k)
    c=contact(t,r,f,hot,i)
    slap=snaps(t,r,hot,i)
    sc=scatter(t,r,hot,i)
    # Shell resonance is faintly excited even when struck in the middle.
    body=norm(contact(t,r,151*r.uniform(.92,1.07),hot,0,.63))
    edge=norm(contact(t,r,628*r.uniform(.86,1.14),hot,1,.47))
    skin=norm(c)+.28*body+.237*edge
    skin=norm(skin)
    collar=shift(slap, .0078+r.uniform(.0005,.0038))*.32 if i in [1,2] else 0.
    main=stereo(skin)*[.88,.72,.793,1.][i]+stereo(slap+collar)*[.72,.82,1.14,.48][i]*(.48+.63*hot)
    y=main+sc*(.15+.71*hot**2)*[.62,.95,.81,.726][i]
    y+=.149*shift(high(main,991),.00153)
    # A short stereo cabinet rather than a long send.
    y=atmo(y,.115,.128,487,lowcut=545,hi=7350)
    y=eq(eq(y,821,-1.8),3460,-1.4)
    y=iron(y,2.31,.213,.22)
    y=eq(eq(y,270,1.3),4700,.86)
    y=keep_center(y,1.,457)
    return fades(norm(y,-1.03),.00017,.052)
def rough():
    y={}
    for i in range(4):
        for j in [.35,.73,.99]:
            y[f'{i} {j}']=latch(60,j,0,i)[:,:sec(.607)]
    comparison('latch',y,-21)
if __name__=='__main__':rough()