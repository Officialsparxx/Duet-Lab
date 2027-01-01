"""Render Black Silk from its physical model. No recordings or external IRs.

Run with Python 3, NumPy and SciPy. Writes a complete .duetmap and 24-bit
WAVs alongside this file. Each event is a single isolated strike.
"""
from __future__ import annotations

import json
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from functools import lru_cache

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
NAME = "Black Silk"
SR = 44100
ROOTS = range(36, 85, 3)
TOUCH = (("Veil", 1, 55), ("Silk", 56, 98), ("Flint", 99, 127))
TAU = 2 * np.pi


def pitch(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def rms(x):
    return np.sqrt(np.mean(x*x))


def band(x, low, high):
    return signal.sosfilt(signal.butter(2, (low, high), btype="bandpass",
                                        fs=SR, output="sos"), x, axis=0)


def resonant(x, freq, q):
    return signal.lfilter(*signal.iirpeak(freq, q, fs=SR), x)


@lru_cache(maxsize=1)
def cabinet():
    """Dry bowl/bridge response. Keep the low modes nearly coincident."""
    t = np.arange(round(SR*.18))/SR
    rng = np.random.default_rng(41031)
    # Sound hole, air and bridge modes. Fixed for every key and articulation.
    ir = np.zeros((t.size, 2))
    ir[0] = .48
    modes = ((138, 3, .31), (228, 4.1, .72), (313, 5, .35),
             (458, 5.4, .46), (571, 4, .38), (823, 6, .57),
             (1080, 6, .28), (1348, 4, .39), (1984, 3.2, .31),
             (2570, 7.2, .33), (3480, 4, .21), (5160, 3, .15))
    for f,q,amount in modes:
        x = np.zeros_like(t)
        x[0] = 1
        pan = rng.uniform(-.22, .22) * min(1, f/750)
        ir += amount * resonant(x,f,q)[:,None] * np.array([1-pan, 1+pan])
    # Sparse wall reflections over a quiet, very short, diffuse tail.
    for channel, reflections in enumerate((
            ((.0031,.12),(.0078,-.091),(.0127,.07),(.021,-.043),(.033,.03)),
            ((.0049,.107),(.0092,.094),(.0154,-.068),(.024,.047),(.036,-.033)))):
        room = band(rng.normal(size=t.size),260,6200)
        room *= np.exp(-t*28) * np.clip((t-.005)*110,0,1)
        room *= .305/np.linalg.norm(room)
        room[0] = 1
        for delay,level in reflections:
            room[round(SR*delay)] += level
        ir[:,channel] = signal.fftconvolve(ir[:,channel],room)[:t.size]
    return ir


def string(t, f, layer, stroke, paired, rng):
    """Modes excited by releasing a stretched wire at a specific fret position.

    The second course is tuned just off the first. Its pick release is slightly
    later, and it loses its high modes more quickly as the courses interact.
    """
    force = (.18, .59, 1.)[layer]
    position = (.246,.149,.104)[layer] + stroke*.014 - .021*paired + rng.uniform(-.005,.005)
    start = .006 + (rng.uniform(.003,.007) if paired else 0)
    off = round(start*SR)
    u = t[:len(t)-off]
    # Keep the pitch centre stable under the weight of the second course.
    # Limit the beat rate up the keyboard so the fast, quiet course does not
    # swamp the main pitch in the short sustain of the highest notes.
    detune = (3.85 if paired else -1.) * stroke * min(1.,280/f)
    fundamental = f * 2**(detune/1200.)
    stiffness = (.000030+.000015*paired)*np.sqrt(f/260.)
    # Tiny release of extra tension. This is integrated into the mode phases.
    relax = .021
    tight = (1.4 + force*7) * np.log(2)/1200.
    cycles = fundamental*(u + tight*relax*(-np.expm1(-u/relax)))
    wobble = (.023 if paired else .008)*min(1.,f/270)
    cycles += wobble*np.sin(TAU*u*rng.uniform(2.,4.8)+rng.uniform(0,TAU))
    # The bridge transfers some of the first release to the other course.
    # Use its phase at the second strike to avoid hollowing out the root.
    lead = (off-round(.006*SR))*fundamental/SR
    cycle_offset = lead + stroke*rng.uniform(.009,.046) if paired else 0.
    sustain = (.2,.29,.35)[layer] * (261.63/f)**.193 * (.84 if paired else 1.)
    release_time = (.0021,.00124,.00061)[layer] * (1+.21*paired)
    rise = -np.expm1(-u/release_time)
    wire = np.zeros_like(u)
    for h in range(1,min(97, int(14400/f)+1)):
        ratio = h*np.sqrt(1+stiffness*(h*h-1))
        hz = fundamental*ratio
        if hz>14800:
            break
        # Pluck geometry and the finite contact area of the pick.
        a = np.sin(np.pi*h*position)/(np.sin(np.pi*position)*h**1.12)
        a *= np.exp(-((hz/(1650+4600*force))**1.6)) * rng.uniform(.88,1.12)
        # Palm damping and bending loss remove high partials first.
        life = sustain/(1+.06*(h-1)+.34*(hz/1600.)**1.33)
        life *= rng.uniform(.88,1.09)
        stop = min(len(u),int(9*life*SR))
        z = u[:stop]
        angle = TAU*(cycles[:stop]*ratio + cycle_offset*h)
        angle += rng.normal(0,.043)*min(7,h)
        # A faster orthogonal vibration drains into the saddle at the attack.
        envelope = np.exp(-z/life) + (.44+force*.49)*np.exp(-z/(.011+.24*life/h))
        wire[:stop] += a*envelope*np.cos(angle)
    out = np.zeros_like(t)
    out[off:] = wire*rise
    return out


def contact(t, f, layer, stroke, rng):
    """Plectrum scrape, the soft wooden knock, and a short bridge tine ring."""
    force = (.18,.59,1.)[layer]
    n = int(SR*.31)
    u = t[:n]
    rise = -np.expm1(-u/.00063)
    noise = rng.normal(size=n)
    rub = band(noise,850,3200+force*5700)
    rub /= rms(rub)
    scrape = rub*np.exp(-np.abs(u-.006)/(.004+force*.003))
    click = resonant(noise,490+28*stroke,1.8)
    knock = click/rms(click)*np.exp(-u/.013)
    scrape += .82*band(noise,1450,6400)*np.exp(-np.abs(u-.012)/.018)
    ring = np.zeros_like(u)
    for ratio,amplitude,decay in ((3.017,.56,.059),(4.94,.27,.041),(7.124,.21,.028)):
        if f*ratio<10500:
            ring += amplitude*np.sin(TAU*f*ratio*u)*np.exp(-u/decay)
    out = np.zeros_like(t)
    # A resonant tap shared by all notes from the same hollow instrument.
    body = np.zeros_like(u)
    for hz,decay,gain in ((176,.038,.12),(232,.033,.35),(384,.029,.29),
                          (506,.024,.32),(1180,.015,.25),(2222,.011,.2)):
        body += gain*np.sin(TAU*hz*u+rng.uniform(-.2,.2))*np.exp(-u/decay)
    out[:n] = rise*((.11+.62*force)*scrape + .5*knock + (.25+.84*force)*ring + 1.45*body)
    return out


def strike(midi, layer, rr):
    f = pitch(midi)
    duration = (.26, .35, .398)[layer] * (261.63/f)**.193 * 6.9 + .09
    t = np.arange(round(SR*duration))/SR
    rng = np.random.default_rng(131808 + 100*midi+2*layer+rr)
    stroke = 2*rr-1
    a = string(t,f,layer,stroke,0,rng)
    b = string(t,f,layer,stroke,1,rng)
    noise = contact(t,f,layer,stroke,rng)
    excitation = a + .43*b + noise
    # A quiet octave course released a little later, vibrating behind the bridge.
    octaves = np.zeros_like(t)
    for h in (2,4,6,8):
        if h*f>=8200:
            break
        offset = (4.+rng.uniform(.7,2.5))*stroke
        freq = f*h*2**(offset/1200.)
        octaves += (2/h)*np.sin(TAU*t*freq+.2*h)*np.exp(-t/(.38-.021*h))
    octaves *= (-np.expm1(-t/.038)) * (.12,.30,.40)[layer] * min(1,360/f)
    excitation += octaves
    # Short, asymmetric fret buzz from the largest initial excursions.
    buzz = np.maximum(excitation - 1.65,0.)
    excitation += (.05,.14,.31)[layer]*band(buzz,750,8100)
    stereo = excitation[:,None] + np.array([-.21,.21])*(.81*b-.34*a-1.4*octaves)[:,None]
    y = signal.fftconvolve(stereo,cabinet(),axes=0)[:len(t)]
    y = band(y,47, (3120,8350,12200)[layer] * min(1,(490/f)**.60))
    y *= np.sin(np.clip((duration-t)/.12,0.,1.)*np.pi/2)[:,None]**2
    # Keep occasional side resonances in the short room from overwhelming
    # the direct mono image when a harmonic lines up with a wall reflection.
    mid = .5*(y[:,0]+y[:,1])
    side = .5*(y[:,0]-y[:,1])
    side *= min(1.,.53*rms(mid)/rms(side))
    y = np.column_stack((mid+side,mid-side))
    # Equalize the energy under the pick, leaving velocity to the player.
    # The global synth envelope applies additional MIDI velocity gain.
    target = (-18.8,-15.8,-13.9)[layer] + np.clip((57-midi)*.070,-1.6,1.)
    y *= 10**(target/20)/rms(y[:round(SR*.215)])
    y *= (rms(y)/np.sqrt(np.mean(y*y,axis=0)))**.8
    ceiling = (.74,.84,.93)[layer]
    y = ceiling*np.tanh(y/ceiling)
    return y


def write_zone(args):
    midi,layer,rr = args
    title,lo,hi = TOUCH[layer]
    key = ("C","Eb","Gb","A")[midi%12//3]+str(midi//12-1)
    path = Path(NAME)/f"{midi:03} {key} - {title} {'AB'[rr]}.wav"
    y = strike(midi,layer,rr)
    if not np.isfinite(y).all() or np.abs(y).max()>=1:
        raise ValueError(f"Bad levels for {path}")
    # Pack little-endian signed PCM24 from the low three bytes.
    dither = np.random.default_rng(midi*19+layer*2+rr).triangular(-1,0,1,y.shape)
    pcm = np.rint(y*8388608+dither).astype('<i4').view('u1').reshape(-1,4)
    with wave.open(str(HERE/path),'wb') as fh:
        fh.setparams((2,3,SR,len(y),'NONE','not compressed'))
        fh.writeframes(pcm[:,:3].tobytes())
    return {"file":path.as_posix(),"root":midi,"velLo":lo,"velHi":hi}


def main():
    (HERE/NAME).mkdir(exist_ok=True)
    tasks = [(m,i,r) for m in ROOTS for i in range(3) for r in range(2)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        zones = list(pool.map(write_zone,tasks))
    manifest = {"duetmap":1,"name":NAME,"zones":zones}
    (HERE/f"{NAME}.duetmap").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf8")
    print(len(zones),"files,",sum((HERE/z["file"]).stat().st_size for z in zones),"bytes")


if __name__=="__main__":
    main()
