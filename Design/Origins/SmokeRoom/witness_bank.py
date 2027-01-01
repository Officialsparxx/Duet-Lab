"""Witness. Tape voices, two performances per key, a separate granular double."""
from choir import *
from bank import build
def zone(k,weight,rr):
    # Closed, softer voice opens later than the hard layer.
    if weight<.56:
        a=hush(k,0,weight)
        r=rng('backwall',k)
        b=close(k,taxis(4.34),r,.27,0,1)
        body=keep_center(eq(a*.66+stereo(b)*.57,1660,-2.8),.81)
        x=body+.18*space(body,.677,.94,1865,lowcut=210,hi=4130)
        x=eq(low(x,5030),470,-1.6,.83)
        x*=.63+.37*ramp(taxis(4.34)/.155)
    else:
        x=hush(k,3,weight)
    x=eq(x,2710,1.18)
    x=high(x,max(32.,min(113,hz(k)*.33)))
    x=level(x,-13,-.95)
    return fades(x,.002,.064),dict(loop=(1.31,4.03,.43))
def final(mp,gr):
    p=vp(mp,gr,3)
    p['name']='Smoke Room / Witness'
    p['description']='Faded vowel sliding into a low choir. Soft strikes bring a closer, less open voice. Hold for the tape drift. Push the wheel to wash the voice in its own upper grains. Stack B controls the haze. Try MIDI 43 to 72.'
    p['values'].update(attack=13,msLevel=.98,edge=.725,dualA=.987,dualB=.514,release=1504,
        envD=913,envA=116,envS=.27,cutoff=1930,output=5.1,chorus=.104,reverb=.372,delay=.101,echoTone=2630.,
        b_attack=302,b_grLevel=.22,b_mx1amt=.681,b_mx2amt=.682,b_addLevel=.033,b_wtCLevel=.039)
    return p
def publish():
    mp=build('witness_bank',KIT,'Witness',range(33,85,3),[(1,80,.276),(81,127,.81)],1)
    g=mist_file(KIT)
    save(DESIGN/'Witness.json',final(mp,g))
if __name__=='__main__':publish()