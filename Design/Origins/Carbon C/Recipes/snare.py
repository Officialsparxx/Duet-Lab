"""Original trap snares. Run bank() for deterministic 48 kHz floating-point audio.

Patch times are in ms. A noise level is RMS before its amplitude envelope,
a mode level is peak amplitude, and decay is the time to fall by 8.69 dB.
The reference IDs are labels for the listening sheet only.
"""
import numpy as np
from scipy import signal

RATE = 48000


def _filter(x, cut, kind, order=2):
    sos = signal.butter(order, cut, kind, fs=RATE, output='sos')
    return signal.sosfilt(sos, x, axis=0)


class Strike:
    """The head, wires, and room of one independent drum strike."""

    def __init__(self, length, seed):
        self.ms = np.arange(round(length * RATE / 1000)) * (1000 / RATE)
        self.rng = np.random.default_rng(seed)

    def env(self, decay, rise=.1, start=0, hold=0):
        age = np.maximum(0., self.ms - start)
        return -np.expm1(-age / rise) * np.exp(-np.maximum(age - hold, 0.) / decay)

    def mode(self, hz, decay, bend=0, fall=3, phase=0, **shape):
        """Integrate an exponential pitch drop so the tail holds its tuning."""
        t = self.ms
        cycles = (hz * t - bend * fall * np.expm1(-t / fall)) * .001
        return np.sin(2 * np.pi * cycles + phase) * self.env(decay, **shape)

    def wire(self, low, high, order=2):
        # Preroll keeps the leading edge independent of filter startup time.
        noise = self.rng.standard_normal(len(self.ms) + 1024)
        y = _filter(noise, [low, high], 'bandpass', order)[1024:]
        return y / np.std(y)

    def room(self, dry, predelay=9, decay=91):
        """Sparse, decorrelated reflections accumulate into a dark stereo tail."""
        rng = self.rng
        out = []
        for _ in range(2):
            times = np.arange(predelay, self.ms[-1] - .5, .45)
            taps = np.int64((times + rng.uniform(0, .41, len(times))) * RATE / 1000)
            ir = np.zeros_like(dry)
            ir[taps] = rng.choice([-1., 1.], len(taps)) * np.exp(-(times - predelay) / decay)
            ir /= np.linalg.norm(ir)
            wet = signal.fftconvolve(dry, ir)[:len(dry)]
            out.append(_filter(wet, [170, 5100], 'bandpass'))
        return np.column_stack(out)


def _stereo(mid, side):
    return np.column_stack((mid + side, mid - side))


def _push(x, drive):
    """Oversample only the nonlinear stage to control foldback."""
    up = signal.resample_poly(x, 2, 1, axis=0)
    return signal.resample_poly(np.tanh(drive * up), 1, 2, axis=0)


def _finish(x):
    y = _filter(x, 65, 'highpass')
    # Remove any pre-ringing at the first sample without rounding the attack.
    y[:4] *= np.linspace(0, 1, 4).reshape((4,) + (1,) * (x.ndim - 1))
    n = min(240, len(x))
    fade = np.linspace(1., 0., n) ** 2
    y[-n:] *= fade[:, None] if x.ndim == 2 else fade
    return y / np.max(np.abs(y))


def flash():
    """Hard limiter on the head. The wires emerge as the head backs off."""
    drum = Strike(195, 137)
    skin = 3.6 * drum.mode(261.626, 10.65, 161, 9.4, phase=.65)
    skin += .23 * drum.mode(780, 3.8, 480, 1.3)
    fizz = drum.wire(1120, 11300)
    dust = drum.wire(1100, 3900, 1)
    wires = (fizz + .50 * dust) * drum.env(24.8, rise=.12, hold=17)
    # Back off the limiting independent of the resonant tail.
    limiter = 1 - .14 * (1 - np.exp(-drum.ms / 29))
    return _push(skin + .87 * wires, 2.15) * limiter


def highwire(hot=False):
    """Two short ringing modes and a separate high-tension snare belt."""
    drum = Strike(109, 846 if hot else 124)
    pitch = 523.251
    skin = .93 * drum.mode(pitch, 6.0, 145 if hot else 48, 3.1, phase=-.8, rise=.39)
    skin += .128 * drum.mode(pitch*.5, 16, 37, 4, phase=1.2)
    wire = drum.wire(2520, 9000, 2)
    wire = (wire + .44 * drum.wire(3530, 6660, 3))
    belt = wire * (.346 * drum.env(18.6, rise=.25, hold=4.) + .126 * drum.env(12, rise=3, start=14))
    if hot:
        # A short metal accent and a tighter choke for fast fills.
        skin += .11 * drum.mode(1722, 5.0, 67, 1)
        belt *= .91
        return _push(skin + belt, 1.91) * drum.env(30, hold=12)
    return _push(skin + belt, 1.36)


def paper():
    """A short pitched core keeps the spread stable when folded to mono."""
    drum = Strike(81, 690)
    edge = drum.env(8.6, rise=.34, hold=1)
    skin = .109 * drum.mode(261.626, 16, 283, 3.3, rise=4., hold=12)
    skin += .054 * drum.mode(943, 4.7, 97, 1)
    def brush():
        treble = .36 * drum.wire(3360, 3810) + .175 * drum.wire(1740, 13800, 1)
        paper_noise = .118 * drum.wire(765, 2630)
        return edge * treble + paper_noise * drum.env(26, rise=.35, hold=2)
    mid = skin + brush()
    side = .77 * brush()
    return _push(_stereo(mid, side), 1.48) * drum.env(8.8, hold=54)[:, None]


def yard():
    """Flammed layers strike a short hollow shell in a small bright room."""
    drum = Strike(820, 912)
    skin = .66 * drum.mode(261.626, 10, 134, 2.55, phase=.15)
    skin += .225 * drum.mode(523.251, 13, 226, 3.15)
    skin += .023 * drum.mode(261.626, 80)
    rattle = .25 * drum.wire(1400, 7680) * drum.env(21, hold=5)
    slap = sum(weight * drum.env(7.5, start=at, rise=.19) for at, weight in (
        (0, .32), (11.4, .21), (23, .31), (33.6, .21), (44.8, .31)))
    slap += .085 * drum.env(12, start=22, hold=26)
    center = drum.wire(828, 1470) + .52 * drum.wire(1300, 4650, 1)
    dry = _push(skin + rattle + center * slap, 1.65)
    return dry[:, None] + .219 * drum.room(dry, 9.4, 94)


def midsouth():
    """Lower two-mode snare with a looser, dusty wire layer."""
    drum = Strike(90, 539)
    head = .40 * drum.mode(261.626, 8.75, 139, 3.2, rise=.32)
    head += .201 * drum.mode(130.813, 19, 95, 6, phase=-.55, rise=.33)
    grain = drum.wire(2050, 8190, 2)
    grain += .26 * drum.wire(2800, 12400, 1)
    rattle = .187 * grain * drum.env(19.5, rise=.3, hold=7)
    return _push(head + rattle, 1.38) * drum.env(11, rise=.21, hold=63)


def oxide():
    """Hard resonant rim and a darker, late rattling layer."""
    drum = Strike(280, 437)
    shell = .42 * drum.mode(261.626, 23, 111, 4)
    shell += .48 * drum.mode(785, 10, 111, 1.6)
    shell += .29 * drum.mode(1570, 8, 56, 1.9)
    click = .39 * drum.wire(4100, 11500) * drum.env(2.9)
    chain = .245 * drum.wire(1100, 3900, 1) * drum.env(21, start=8, rise=.44)
    body = _push(shell + click + chain, 2.25)
    return body[:, None] + .16 * drum.room(body, 13, 49)


def bank():
    """Return a fresh independent copy of every voice."""
    patches = [
        ('Flash', 'S01', 'Study', 'Hard center with a bright burst of wire.', flash),
        ('Highwire', 'S08', 'Study', 'High tuned pop with a quick tail for rolls.', highwire),
        ('Paper Cut', 'S02', 'Study', 'Wide papery snap with a dry stop.', paper),
        ('Yard', 'S03', 'Study', 'A hollow slap with a small room around it.', yard),
        ('Midsouth', 'S09', 'Study', 'Soft lower knock with a dusty edge.', midsouth),
        ('Tripwire', 'S08', 'Flip', 'Sharper attack and a shorter bite for fills.', lambda: highwire(True)),
        ('Oxide', 'S03', 'Flip', 'Metal rim up front followed by a dark rattle.', oxide),
    ]
    return [dict(name=name, category='Snares', ref=ref, take=take, note=note,
                 audio=_finish(render())) for name, ref, take, note, render in patches]
