"""Seven mono kicks. Independent voices, no audio assets.

Each function builds one 48 kHz hit. Times inside the generators are in
milliseconds, frequencies in Hz. Increase drive for grit, or shorten the
release to make room for a long 808. The MIDI value describes the settled
membrane pitch. The initial pitch sweep is free. Requires NumPy and SciPy.
"""

import numpy as np
from scipy import signal
from scipy.interpolate import PchipInterpolator

RATE = 48000
OS = 4  # Oversample the nonlinear stages to reduce aliasing.
FS = RATE * OS


def clock(length):
    return np.arange(round(length * FS / 1000)) * (1000 / FS)


def curve(t, *knots):
    """Shape-preserving smooth envelope with the last value held."""
    time, level = zip(*knots)
    return PchipInterpolator(time, level)(np.clip(t, time[0], time[-1]))


def phase(hz, start=0):
    """Integrate instantaneous frequency. Start phase is in cycles."""
    return 2 * np.pi * (start + np.cumsum(hz) / FS)


def settle(t, sweep, midi, begin, end):
    """Keep the original impact, then glide to the tuned tail in milliseconds."""
    target = 440 * 2**((midi - 69) / 12)
    u = np.clip((t - begin) / (end - begin), 0, 1)
    return sweep + (target - sweep) * u**2 * (3 - 2*u)


def noise(t, lo, hi, seed):
    rng = np.random.default_rng(seed)
    bp = signal.butter(2, (lo, hi), 'bandpass', fs=FS, output='sos')
    y = signal.sosfilt(bp, rng.standard_normal(len(t)))
    return y / np.std(y)


def finish(t, x, cutoff, attack=.05):
    # Ease both edges and roll off the striker separately for each voice.
    x = x * np.clip(t / attack, 0, 1)
    x = signal.sosfilt(signal.butter(2, cutoff, fs=FS, output='sos'), x)
    x = signal.sosfilt(signal.butter(1, 12, btype='highpass', fs=FS, output='sos'), x)
    x *= np.clip((t[-1] - t) / 12, 0, 1) ** 2
    y = signal.resample_poly(x, 1, OS, window=('kaiser', 8.0))
    return y / np.max(np.abs(y))


def knuckle(midi=24):
    # Double membrane. Let the beater ring briefly while the skin flexes.
    t = clock(225)
    sweep = (42 + 193*np.exp(-t/7.5) + 19*np.exp(-((t-22)/11)**2)
             - 5*np.exp(-((t-52)/17)**2))
    p = phase(settle(t, sweep, midi, 28, 55), -.08)
    skin = curve(t, (0, 0), (3, .6), (8, 1.12), (28, .9), (45, .68),
                 (74, .6), (146, .18), (200, 0))
    ring = np.sin(phase(250 + 705*np.exp(-t/6), .25))
    head = ring * (t/3.8)**4 * np.exp(4 - t/.95)
    grit = noise(t, 3800, 16300, 8) * np.exp(-t/27) * np.clip((t-3)/7, 0, 1)
    body = np.sin(p) + .17*np.sin(3*p+.48)*np.exp(-t/29)
    return finish(t, np.tanh(1.23*skin*body + 1.14*head) + .018*grit, 12800, .85)


def turnpike(midi=36):
    # A soft top over a heavily flattened front. Pull back the drive
    # early so the tail opens into a round tone.
    t = clock(370)
    bend = 397*np.exp(-t/13.5) + 26*np.exp(-((t-27)/5.3)**2)
    p = phase(settle(t, 46.5 + bend, midi, 30, 42), .05)
    drive = 16*np.exp(-t/36.7)
    return finish(t, np.tanh(drive * np.sin(p)), 2400)


def teeth(midi=24):
    # Hard clip, longer hold, much more bandwidth through the first cycle.
    t = clock(330)
    bend = np.maximum(0, 540*np.exp(-t/21.5) - 20)
    p = phase(settle(t, 46 + bend + 3310*np.exp(-t/.38), midi, 49, 82))
    drive = 45*np.exp(-t/28) + 2.5
    drive *= np.exp(-np.maximum(0, t-145)/23)
    return finish(t, np.tanh(drive * np.sin(p)), 12900)


def tack(midi=24):
    # High, dry grain over a quieter and softer membrane.
    t = clock(310)
    sweep = 41 + 345*np.exp(-t/14) + 26*np.exp(-((t-25)/8)**2)
    p = phase(settle(t, sweep, midi, 38, 78), .05)
    drive = 1.16 + 4*np.exp(-t/10)
    skin = np.tanh(drive * (np.sin(p) + .14*np.sin(2*p)))
    skin += .35*np.sin(phase(91 + 100*np.exp(-t/18))) * np.exp(-t/9)
    dust = noise(t, 4600, 16500, 17) * (.29*np.exp(-t/3.8) + .08*np.exp(-t/7))
    release = np.exp(-np.maximum(t-107, 0)/39)
    return finish(t, np.tanh(.91*skin*release + dust), 15500)


def freight(midi=24):
    # Let the first tap clear before the long shell resonance enters.
    t = clock(620)
    p = phase(settle(t, 44 + 164*np.exp(-t/14), midi, 32, 81), .15)
    sub = np.sin(p) + .34*np.sin(2*p+.2)*np.exp(-t/170)
    rim = settle(t, 92 + 52*np.exp(-t/34), midi + 12, 41, 108)
    sub += .52*np.sin(phase(rim))*np.exp(-t/212)
    drive = curve(t, (0, 0), (6, .17), (14, 4.9), (66, 2.3),
                  (112, 1.6), (160, .56))
    drive *= np.exp(-np.maximum(0, t-160)/102)
    hit = np.sin(phase(104 + 570*np.exp(-t/2.5), .21))
    hit += .16*noise(t, 1450, 6300, 23)
    hit *= 1.55 * np.exp(-((t-2.2)/1.16)**2)
    hit += .46*noise(t, 745, 2700, 53) * (t/3) * np.exp(-t/3)
    return finish(t, np.tanh(sub*drive + hit), 5400, .4)


def boxcutter(midi=36):
    # Short upper-bass answer to Turnpike, with a wooden rim.
    t = clock(164)
    sweep = 65 + 208*np.exp(-t/11) + 270*np.exp(-t/2.8)
    p = phase(settle(t, sweep, midi, 34, 54))
    rim = np.sin(phase(1220 + 820*np.exp(-t/2.1))) * np.exp(-t/4)
    rim += .54 * np.sin(phase(710 + 150*np.exp(-t/6))) * np.exp(-t/14)
    drive = 3.9 * np.exp(-t/49 - np.maximum(0, t-69)/19)
    return finish(t, np.tanh(drive*np.sin(p) + 2.6*rim), 7300, .18)


def underpass(midi=24):
    # Tuned shell and a moving upper partial. Fade the extra dirt
    # early to keep the final low note clear.
    t = clock(430)
    sweep = 37 + 103*np.exp(-t/16) + 131*np.exp(-t/4)
    p = phase(settle(t, sweep, midi, 34, 70), -.09)
    shell = np.sin(p) + .55*np.sin(3*p+.17)*np.exp(-t/73)
    snap = noise(t, 900, 3700, 34) * np.exp(-t/3)
    knock = np.sin(phase(445 + 1800*np.exp(-t/2))) * np.exp(-t/5.2)
    drive = 3.5*np.exp(-t/102 - np.maximum(0, t-154)/48)
    return finish(t, np.tanh(drive*shell + 1.7*knock + .46*snap), 6200, .21)


def bank():
    presets = [
        (knuckle, 24, 'Knuckle', 'K01', 'Study', 'Round, low thud with a small hollow tap.'),
        (turnpike, 36, 'Turnpike', 'K02', 'Study', 'Dense first punch with the sharp edge rolled off.'),
        (teeth, 24, 'Teeth', 'K03', 'Study', 'Clipped bite up front and a thick, sustained body.'),
        (tack, 24, 'Tack', 'K04', 'Study', 'A fleck of bright grit above a soft low knock.'),
        (freight, 24, 'Freight', 'K09', 'Study', 'Deep chest hit that hangs in the air.'),
        (boxcutter, 36, 'Boxcutter', 'K02', 'Flip', 'Short, woody crack that leaves space for bass.'),
        (underpass, 24, 'Underpass', 'K09', 'Flip', 'Grainy first hit with a dark, growling sub.'),
    ]
    return [dict(name=name, category='Kicks', ref=ref, take=take,
                 note=note, midi=midi, audio=render(midi))
            for render, midi, name, ref, take, note in presets]

