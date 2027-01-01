"""Magnetic dropouts on the edge signal, mid-side folding, irregular mechanical wear."""
from rift_bank import *
def restoration(x):
    t=np.arange(x.shape[1])/RATE
    r=rng('lip',234)
    # Fast dust slivers through a worn playback head. Correlation independent.
    dust=[]
    for i in range(2):
        s=r.uniform(-1,1,len(t))*(r.random(len(t))<.0057)
        s=excite(s,[(667,.6,.0019),(1120,.57,.00243),(3510,.92,.0019),(6980,.72,.00169)],.018)
        dust.append(s)
    return level(band(np.stack(dust),1690,11900),-48.,-29.)*(.15+.85*np.exp(-t/.55))
def process(x,style,k=60):
    r=rng('burnt',style)
    m,s=ms(x)
    t=np.arange(m.size)/RATE
    hi=band(x,1151,8270)
    h=iron(grit(hi,2160,1.34),13.4,.074,.23)
    a=shift(h[::-1],.0016)+.67*hi
    wood=band(x,496,2880)
    # Nonlinear edge: two related states with motion between amplifier and folded signal.
    sig=sg.resample_poly(wood+.43*h,3,1,axis=-1)
    k1=(1+.27*noise(r,t[::1],11.11))
    over=np.repeat(k1*6.2,3)[None,:]
    sh=np.tanh(sig*over*1.61)*.158+np.sin(sig*over*1.86)*.146
    edge=sg.resample_poly(sh,1,3,axis=-1)
    edge=eq(eq(band(edge,1111,8861),3107,-2.78),1596,-3.71)
    edge=level(edge,-18,-3.1)
    dry=low(x,2240)
    gritraw=eq(x,823,-2.3)
    flutter=.76+.28*noise(r,t,8.32)+.12*noise(r,t,26.58)
    gate=np.maximum(.0,(noise(r,t,47.9)+.482*noise(r,t,17.1))*.27+.84)
    if style==0:
        y=dry*.68+gritraw*.297+flutter*(edge*.63+a*.89)
        y+=shift(space(edge,1.22,1.16,752,lowcut=915,hi=6560),.036)*.39
    if style==1:
        y=dry*.35+gritraw*.74+gate*(a*.745+flutter*edge*.54)
        extra=cloud(x,316,2,.071)
        y+=extra*(.22+.18*ramp(t/.45))
    if style==2:
        edge_2=level(iron(edge+a,4.3,.22,.198),-17,-2.83)
        y=.46*dry+.37*gritraw+gate*.68*edge_2
        y+=.251*space(a,.82,1.16,165,lowcut=764,hi=7186)
        y+=.21*cloud(edge,65,1,.063)
    if style==3:
        y=.49*dry+.48*gritraw+.39*edge*gate
        y+=.329*cloud(x,93,2.,.063)+.186*cloud(x,78,1.,.057)
        y+=.19*space(y,2.11,1.06,165,lowcut=439,hi=5786)
    hold=ramp(t/.19)
    y=eq(eq(y,610,-1.8,.881),2250,-1.44)
    y=wow(press(y,.38),1.24,.537,167)
    y=high(y,75)
    y=eq(y,128,1.28)*(.838+.26*(1-hold))
    y=keep_center(y,1.236,222)
    y+=restoration(y)
    return fades(level(iron(y,2.66,.073,.21),-11.73,-.78),.0012,.086)
def config(mp,i):
    p=sound(mp,2)
    v=p['values']
    v.update(attack=13,decay=1068,sustain=.617,release=852,msLevel=.983,msWidth=115,envA=45,envD=646,
             envS=.267,envAmt=1.14,cutoff=1730,filter=0,res=.158,mx6amt=.13,mx1amt=.356,edge=.775,dualA=.969,
             b_attack=23,b_decay=740,b_sustain=.434,b_wtCTune=12,b_wtCLevel=.104,b_wtCWave=6,
             b_wtDLevel=.054,b_wtDRatio=1.,b_wtCAmount=.036,b_op1Level=.089,b_op1Index=.173,
             b_mx8amt=.287,b_wtCFine=-8.,b_wtDFine=3.1,b_wtCPos=.153,output=3.8)
    if i==0:v.update(envA=17,envD=313,cutoff=1880,edge=.824,b_attack=137,dualB=.69)
    if i==1:v.update(envA=35,envAmt=1.46,envS=.33,decay=781,release=607,cutoff=1490,edge=.842,
                     b_attack=36,b_wtCTune=0,b_wtCWave=5,b_wtCPos=.276,b_wtDRatio=2.,dualB=.627)
    if i==2:v.update(envA=29,envD=753,envAmt=1.,envS=.37,attack=8,cutoff=2140,edge=.78,
                     b_attack=111,b_wtCLevel=.087,dualB=.579,reverb=.265,delay=.081)
    if i==3:v.update(envA=86,envD=937,envS=.317,envAmt=1.72,attack=19,decay=1102,release=1398,
                     cutoff=1440,edge=.719,b_attack=107,b_wtCWave=1,b_wtDWave=4,dualB=.498,reverb=.345,delay=.134)
    return canonical(p)
def cases():
    folder=P/'test/vanta'
    jobs={}
    for i in range(4):
        name=f'Q{i}'
        x=process(load(folder/f'raw{[2,0,2,3][i]}.wav')[1],i,60)
        mp=mapping(folder,name,[record(folder,name,60,(1,127),0,x,loop=(1.12,4.51,.36))])
        p=config(mp,i)
        save(DESIGN/f'Q{i}.json',p)
        for k in [60,48]:
            jobs[f'x{k}_{i}']=(p,schedule(pitch=k,velocity=107,hold=2.14,tail=1.27))
        jobs[f's{i}']=(p,schedule(pitch=60,velocity=105,hold=.177,tail=1.24))
    y=host(jobs,'patina')
    for k in [60,48]:
        comparison('burn'+str(k),{a:v for a,v in y.items() if a.startswith(f'x{k}')},-20)
    comparison('strike',{a:v for a,v in y.items() if a.startswith('s')},-20)
def zone(k,weight,rr):
    soft=weight<.5
    y=wall(k,3 if soft else 0,weight)
    y=process(y,3 if soft else 1,k)
    if soft:
        t=taxis(4.85)
        y*=.55+.45*ramp(t/.184)
        y=eq(y,3227,-1.46,.76)
    return fades(level(y,-11.94,-.75),.002,.043),dict(loop=(1.29,4.55,.425))
def final(mp):
    p=config(mp,1)
    p['values'].update(attack=12,envA=31,envD=429,envAmt=1.24,envS=.28,cutoff=1560,edge=.811,decay=909,
                       sustain=.621,release=846,output=3.3,msWidth=112,b_attack=54,dualA=.931,b_op1Index=.133)
    p['description']='A wall of twelve drifting oscillators with separate FM and wavetable accents. Above velocity 82, the tape haze gives way to a harder attack and a torn edge. Wheel reopens the upper harmonics. Try MIDI 44 to 72.'
    return canonical(p)
def publish():
    mp=build('patina',KIT,'Rift',range(32,85,4),[(1,82,.36),(83,127,.86)],1)
    save(DESIGN/'Rift.json',final(mp))
if __name__=='__main__':cases()
