"""Four stronger, more compact backbeats. Separate layer lengths and gated release."""
from kit_snares import snare, stick, mix, room, noise, contour, finalize, modal, cluster, band, time, ms
from pathlib import Path
import json,numpy as np
from scipy.signal import resample_poly
base=Path(__file__).parent
folder=base/'accents'
def short(r,i):
    # A felt head, two taps of the stick, a metallic snap. Room does not extend the gate.
    t=time(445)
    x=np.zeros((len(t),2))
    freq=[339,387,221][i]
    vel=[.33,.62,.19][i]
    ring=modal(r,t,freq,[1,1.59,2.18,2.76,3.8],[1,.49,.62,.31,.12],
        [15,12,16,9,6],phase=.58,drop=.15)
    mix(x,ring*contour(t,.04,115),0,vel)
    metal=modal(r,t,freq*2.43,[1,2.08,2.345,2.98,3.65],[1,.51,.49,.19,.29],
        [17,11,10,8,5],phase=.7,drop=.02)
    mix(x,metal,.14,[.19,.58,.069][i])
    for tap,p in enumerate(([0,1.6,4.5,12,17],[0,2.9,6.1],[0,4.9,7,14,25])[i]):
        gain=(1,.64,.54,.72,.34)[tap]
        tone=[1470,2380,1020][i]*r.uniform(.8,1.2)
        smack=.64*noise(r,t,tone*.72,tone*1.54)+.37*noise(r,t,tone*1.2,8800)
        smack+=.42*noise(r,t,4600,15400)*np.exp(-t*370)
        mix(x,smack*contour(t,.065,[4.4,3,4.6][i]),p,gain,r.uniform(-.32,.32))
    mix(x,stick(r,t,1.64),0,[.52,.49,.16][i])
    mix(x,noise(r,t,900,6200)*contour(t,.52,14),2,.24)
    for side in [-.92,.92]:
        mix(x,noise(r,t,1200,8200)*contour(t,1.8,11.8),5.2,.102,side)
    x=room(r,x,118,.094)*np.exp(-(t[:,None]/[.056,.041,.074][i])**4)
    return finalize(x,1.68,134 if i<2 else 239,15500)
def sizzle():
    r=np.random.default_rng(6011)
    x=np.zeros((ms(2350),2))
    shell=snare(r,187,45,59,.67,.91,.88,.78,1.12,13300,.19,456,ring=.4,pan=.77,wiretone=.335)
    mix(x,shell,0,.8)
    mix(x,cluster(r,'bark',1300,.91,38,1.09),2,.31)
    metal=np.load(next((base/'metals').glob('14 *.npy')))
    metal=resample_poly(metal,9,8,axis=0)
    t=np.arange(len(metal))/48000
    mix(x,band(metal,1540,16500)*contour(t,6,360)[:,None],3,.61)
    return finalize(room(r,x,488,.13),1.55,123,16700)
def main():
    folder.mkdir(exist_ok=True)
    rows=[]
    for i,(name,desc) in enumerate([('Splinter','A clipped spray of wires over a high, dry shell.'),
               ('Parking Meter','Clacky high rim with a fast gate. Try the spaces between hats.'),
               ('Flashbulb','A cluster of narrow hand slaps with a quick cutoff.'),
               ('Curtain','A heavy backbeat with a widening crash behind it. For a section change.')]):
        x=short(np.random.default_rng(2199+i),i) if i<3 else sizzle()
        path=f'{i+1:02} {name}.npy'
        np.save(folder/path,x)
        rows.append(dict(file=path,category='Claps' if i==2 else 'Snares',name=name,description=desc,use='clap' if i==2 else 'snare'))
    (folder/'index.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':main()
