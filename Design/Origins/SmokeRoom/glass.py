"""Cameo studies. Free modes of a tine attached to a short, partially damped plate.
A second body takes energy from the first. A physical hammer and optical recording scrape."""
from bank import build
from models import *
from voices import cloud
# Partial ratio, gain, relative decay. Intentional split and tempered high modes.
matrices=[
[(1,1.,1.),(2.004,.41,.61),(2.992,.28,.77),(4.01,.164,1.3),(5.025,.05,.086),
 (5.437,.078,.27),(6.912,.073,.51),(7.97,.088,.65),(8.03,.119,.28),(9.28,.031,.87),
 (11.23,.04,.34),(13.81,.056,.29),(15.912,.092,.101)],
[(1.,1.,1.),(1.991,.55,.83),(2.006,.35,.43),(2.996,.086,.61),(3.99,.25,.77),
 (5.846,.077,.32),(6.20,.08,.12),(7.12,.09,.34),(7.978,.102,.33),(9.093,.053,.41),
 (12.058,.11,.27),(15.4,.053,.12),(17.83,.042,.211)],
[(1.,.96,1.),(1.87,.041,.27),(2.001,.18,.56),(2.986,.284,.35),(3.012,.216,.55),
 (4.02,.075,.77),(4.953,.052,.5),(5.922,.21,.29),(6.287,.116,.09),(7.98,.08,.73),
 (9.527,.052,.27),(10.447,.07,.14),(12.86,.117,.086),(16.601,.09,.14)],
[(1.,.887,1.),(1.991,.31,.51),(2.012,.071,.29),(3.,.11,.81),(3.98,.252,1.26),(4.035,.141,.63),
 (5.021,.197,.398),(6.784,.033,.56),(8.011,.14,.8),(8.64,.069,.43),(9.938,.051,.328),
 (12.447,.048,.186),(15.88,.061,.45),(18.876,.046,.13)]
]
def hammer(k,t,hard,r):
    # Two-stage contact. A short body thump, then the grazing scrape of the keybed.
    strike=r.normal(size=t.size)*ramp(t/.00051)*np.exp(-t/(.0068-.0011*hard))
    wood=excite(strike,[(117,.63,.044),(238,.98,.053),(391,.47,.055),(611,.81,.047),(894,.37,.032),(1723,.47,.027)])
    body=low(wood,1011+540*hard)
    nail=high(excite(strike,[(634,.814,.054),(1251,.81,.031),(1837,.758,.018),(2474,.21,.014),
                                  (3840,.763,.021),(5393,.63,.016),(7060,.26,.021)]),931)
    scrape=r.normal(size=t.size)*ramp(t/.009)*np.exp(-t/r.uniform(.019,.053))
    grit_=band(scrape,1662,8470)*(.072+.043*hard)
    b=norm(body)*(.42+.03*hard)
    n=norm(nail)*(.068+.241*hard)
    return b+n+grit_+shift(b*.29+n*.226,r.uniform(.0087,.0129))
def modes(k,hard,rr,i,duration=3.27):
    t=taxis(duration)
    r=rng('melt',k,hard,rr,i)
    f=hz(k)
    s=np.zeros((2,len(t)))
    # Coupling is strongest for the second and third partials, weaker near the rim.
    wob=(2.36*noise(r,t,1.6)+1.26*noise(r,t,11.1)+2.36*np.sin(TAU*t*3.57))
    fall=[1.73,2.54,1.36,2.67][i]*(np.clip(252/f,.39,2.3)**.39)
    contact=r.uniform(.067,.146)+.12*(1-hard)
    strike=hammer(k,t,hard,r)
    for j,(m,a,d) in enumerate(matrices[i]):
        if m*f>15800:continue
        velocity=(1.-.11*np.cos(contact*TAU*m))*(.79+.23*hard)**np.log2(m)
        w=.015+.07*r.random()
        hitVel=[8,19,13,27][i]*hard*(1+.59*r.random())*(1 if i in (0,2) else -1)
        pitch=hitVel*np.exp(-t/w)+wob*(.26 if j==0 else .51)
        rad=TAU/RATE*np.cumsum(f*m*2**(pitch/1200.))
        phi=r.uniform(-.28,.28)+np.pi*.5*np.cos(2*PI*m*contact)
        p=rad+phi
        # Small nonlinearities around contact, decaying much faster than the modes
        phase=f**.1*np.sin(rad*.503+.3)*(.12+.045*hard)*np.exp(-t/.064)
        tt=fall*d*r.uniform(.87,1.13)
        turn=(.0018+r.uniform(.0028,.0086)+.003*(1-hard))/(1+.28*j)
        env=ramp(t/turn)*np.exp(-6.91*t/tt)
        wet=env*np.sin(p+phase)
        if m>=3:wet*=np.exp(-t*.75)+.24
        pp=r.uniform(-.867,.867)*min(.93,.084+j*.196)
        pair=r.uniform(.87,1.75)*np.sqrt(max(1.,m*f/410))
        # Coupled second plate blooms as the first loses energy.
        dr=1.71*r.uniform(.81,1.39)
        body=(1.-np.exp(-t/(.029+.086/(j+1.))))*np.exp(-6.91*t/(tt*dr))
        alt=np.sin(rad+phi+TAU*t*pair*(-1 if j%2 else 1)+.26)*body
        s+=pansig(wet,pp)*a*velocity+(.31+.112*(j%3))*pansig(alt,-pp)*a
    s=shift(take_normal(s,.261,.117),.0028+.00187*(1.-hard))
    s+=stereo(strike)*[.443,.287,.73,.316][i]
    s=eq(eq(s,333,-2.23,1.01),2671,1.4,.74)
    return fades(s,.00073,.184)
def color(k,hard,rr,i):
    s=modes(k,hard,rr,i)
    t=np.arange(s.shape[1])/RATE
    # Slowly rocked pickup. A delayed side image decorrelates the edge on long keys.
    s=wow(s,1.04,[.782,1.114,.86,.979][i],825+rr)
    x=iron(grit(s,1460,.77),2.78+.94*hard,.224,.27)
    x=eq(x,1980,-1.84,1.02)
    tail=space(x,1.039,1.45,451,lowcut=211,hi=7620)
    x+=.211*tail
    halo=band(x,680,5390)
    # Coupling with a second, detuned bank creates shifting high partials.
    h=shift(wow(halo[::-1],2.9,3.8,596),.0187)
    y=x+.472*h
    y=keep_center(y,1.16,207)
    y=atmo(y,.167,.64,516,lowcut=417,hi=5410)
    return fades(level(y,-11.71,-.745,slice(0,sec(.152))),.00034,.204)
def chamber(k=60,kind=0):
    # Construct a swelling harmonic diffusion from high strings. Reverse the envelope
    # of individual ranges rather than reversing the whole instrument.
    t=taxis(3.27)
    x=color(k,.714,0,3)
    h=band(x,512,8300)
    e=cloud(h,291,1,.082)
    j=cloud(h,165,2,.061)
    ir=h+.45*space(h,1.461,1.21,513)
    g=shift(ir[:,::-1],-1.747)
    puff=e*(.37+ramp(t/.23))+.61*j+g*.64
    puff=eq(iron(puff,2.1,.043,.13),1480,-3.4)
    puff=band(space(puff,.773,1.55,987)*.243+puff,465,8210)
    return fades(level(puff,-13.39,-.91),.026,.098)
def rough():
    raw={}
    for i in range(4):
        y=color(60,.86,0,i)
        raw[str(i)]=y
    raw['halo']=chamber()
    comparison('rawglass',raw,-21)
if __name__=='__main__':rough()