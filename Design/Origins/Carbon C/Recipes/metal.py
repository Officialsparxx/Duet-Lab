"""Carbon C. Deterministic acoustic-style metal voices tuned to C at A440.

bank() yields peak-normalized one shots at 48000 Hz. The mode frequencies
are in Hz. Attack, damping, room decay and all other times are in ms.
"""
import numpy as np
from scipy import signal

RATE = 48000

# MIDI numbers refer to the strongest ringing mode, not the lowest partial.
TINE, TUBE, BELL, PIN, LOW_BELL = 72, 84, 72, 84, 60


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _band(x, low, high):
    sos = signal.butter(2, [low, high], btype='bandpass', fs=RATE, output='sos')
    return signal.sosfilt(sos, x, axis=0)


class Metal:
    """A struck resonator with independent modes, hammer and room."""

    def __init__(self, length, seed, transpose=1):
        self.t = np.arange(round(length * RATE / 1000)) * (1000 / RATE)
        self.rng = np.random.default_rng(seed)
        self.transpose = transpose
        self.dry = np.zeros_like(self.t)

    def chime(self, hz, amp, decay, attack=.3, bend=0, fall=4, phase=None,
              split=0, twin=.47, offset=0, hold=0):
        """A mode may split into a close pair for slow natural beating.

        Decay is the e-folding time. Offset sets the starting phase between
        the pair. A half turn (pi) lets the note swell after the hammer falls.
        """
        t = self.t
        if phase is None:
            phase = self.rng.uniform(-np.pi, np.pi)
        cycles = hz * t - bend * fall * np.expm1(-t / fall)
        angle = 2 * np.pi * self.transpose * cycles / 1000 + phase
        ring = np.sin(angle)
        if split:
            ring += twin * np.sin(angle + 2 * np.pi * split * t / 1000 + offset)
        env = -np.expm1(-t / attack) * np.exp(-np.maximum(t - hold, 0) / decay)
        self.dry += amp * env * ring

    def hammer(self, low, high, amp, decay):
        grain = _band(self.rng.standard_normal(len(self.dry) + 512), low, high)[512:]
        gate = -np.expm1(-self.t / .08) * np.exp(-self.t / decay)
        self.dry += amp * gate * grain / np.std(grain)

    def space(self, predelay, decay, gain, cutoff):
        """Mix a diffuse stereo tail generated from the actual strike.

        Sparse randomized reflections reach each ear separately. A second,
        shorter path carries the high end so the space darkens as it fades.
        """
        wet = []
        for _ in range(2):
            times = np.arange(predelay, self.t[-1] - .6, .54)
            times += self.rng.uniform(0, .5, size=times.shape)
            taps = np.int64(RATE * times / 1000)
            impulses = np.zeros_like(self.dry)
            impulses[taps] = self.rng.choice([-1., 1.], len(times))
            level = np.exp(-(self.t - predelay) / decay)
            ir = _band(impulses * level, 110, cutoff)
            ir += _band(impulses * level ** 2, cutoff, 11200) * .68
            wet.append(signal.fftconvolve(self.dry, ir)[:len(self.dry)])
        wet = np.column_stack(wet)
        wet *= gain * np.linalg.norm(self.dry) * np.sqrt(2) / np.linalg.norm(wet)
        return self.dry[:, None] + wet


def tine(short=False):
    """The tongue bends on release. Very high modes die within a few ms."""
    v = Metal(175 if short else 225, 309, _hz(PIN if short else TINE) / 591)
    v.chime(591, .154 if short else .117, 57 if short else 119, attack=1.3, split=1.4, twin=.12)
    v.chime(591, .47, 4.5, bend=202, fall=1.84, phase=.61 if short else 2.84)
    v.chime(1182, .012, 86, attack=1, split=4.3)
    v.chime(3432, .39, 6.1, bend=54, fall=2.3, phase=-.47)
    v.chime(7510, .46, 1.54, phase=.6)
    v.chime(8530, .48, 1.78, phase=-1.5)
    v.hammer(1800, 11000, .117, 3.1)
    if short:
        v.chime(2240, .093, 14, split=11)
        return v.space(5, 33, .21, 6200)
    return v.dry


def lantern():
    """A bright tube with a narrow pitch center in a broad space."""
    v = Metal(2370, 613, _hz(TUBE) / 823)
    v.chime(823, .82, 111, attack=2.5, bend=132, fall=1.15, hold=17)
    v.chime(411.5, .097, 184, attack=.49, split=1.7, twin=.29)
    v.chime(1235, .073, 155, attack=2, split=2.8, twin=.19)
    v.chime(1646, .084, 137, attack=.37, split=7, offset=-.9, hold=16)
    v.chime(2065, .027, 164)
    v.chime(2469, .046, 135, hold=18)
    v.chime(2758, .021, 86)
    v.chime(3298, .017, 92, split=11, twin=.9)
    v.hammer(2100, 6700, .037, 7.8)
    v.chime(3861, .024, 76, split=11)
    v.chime(4943, .014, 72)
    v.chime(5761, .011, 105)
    v.chime(7410, .009, 68)
    v.dry *= .9 + .16 * np.cos(.147 * v.t + .32)
    direct = v.space(19, 349, .36, 2830)
    # Two parallel walls give a pitched flutter echo, receding into the room.
    for channel, spacing in enumerate((.0765, .079)):
        impulse = np.zeros_like(v.dry)
        samples = np.arange(1, int(len(impulse) / (spacing * RATE)))
        positions = np.rint(samples * spacing * RATE).astype(int)
        impulse[positions] = .148 * np.exp(-.29 * samples)
        reflections = signal.fftconvolve(v.dry, impulse)[:len(v.dry)]
        direct[:, channel] += _band(reflections, 280, 2000)
    # A lightly modulated late field softens repeated reflections.
    bloom = (1 - np.exp(-v.t / 179)) ** 2
    displacement = 4.2 * bloom * np.sin(.079 * v.t + .43 * np.sin(.026 * v.t))
    for channel in range(2):
        axis = np.arange(len(v.t))
        direct[:, channel] = np.interp(axis + displacement, axis, direct[:, channel])
    return direct


def foundry(dark=False):
    """A tolling bell. The hum persists long after the high partials fade."""
    # Keep the felt beater's upper metal modes higher than a straight
    # octave drop would. Tune the deep resonances independently.
    root = _hz(LOW_BELL if dark else BELL)
    center = 377 if dark else 617
    v = Metal(7840, 321 if dark else 907, root / center)
    # A slowly emerging hum and two bending families of overtones.
    v.chime(center / (2 if dark else 4), .109 if dark else .041, 653, attack=48, split=.46, hold=335)
    v.chime(center * (.753 if dark else .5), .032 if dark else .075, 526, attack=9, split=.76, offset=-1)
    v.chime(377, .24 if dark else .046, 886 if dark else 464, attack=5, split=1.1, twin=.21)
    # A clear strike first, then a slower beat that carries the pitch.
    v.chime(566 if dark else 617, .078 if dark else .258, 681,
            attack=8, split=1.86, twin=.53, offset=2.55, hold=182)
    v.chime(766, .055, 334, bend=18, split=13, offset=.4)
    v.chime(793, .086, 472, attack=32, split=2.9, twin=.24, hold=160)
    v.chime(924, .099, 429, attack=8, split=1.55, offset=-1.3)
    v.chime(999, .087, 475, attack=6, split=2.17, offset=-1.1)
    v.chime(1234, .126, 507, attack=12, split=3.3, twin=.18, hold=82)
    v.chime(1337, .074, 441, bend=57, split=8)
    v.chime(1628, .106, 441, bend=36, split=1.4, offset=-1.9)
    v.chime(1779, .057, 192, split=4.5)
    v.chime(2024, .104, 467, bend=19, split=2.7, offset=-1)
    v.chime(2443, .071, 272, attack=32, split=2.9, offset=-2, hold=128)
    v.chime(2532, .086, 299, bend=-31, split=11)
    v.chime(2874, .078, 286, bend=16, split=4.95)
    v.hammer(490, 3900, .067, 26)
    v.chime(496, .106, 9, bend=84)
    v.chime(1144, .117, 13, bend=25)
    v.chime(3806, .026, 180, split=7)
    v.chime(5166, .015, 183, split=3)
    v.chime(6960, .011, 166, split=6)
    if dark:
        # A felt beater and a resonant lower shell soften the pitched clang.
        v.chime(754, .146, 897, attack=17, split=.89)
        v.dry = _band(v.dry, 74, 1080)
        return v.space(37, 909, .91, 1280)
    # The swinging strike point makes the returning tone move gently.
    stereo = v.space(121, 864, .617, 3660)
    axis = np.arange(len(v.t))
    depth = (1 - np.exp(-v.t / 370)) ** 2
    for ear in range(2):
        sway = np.sin(.018 * v.t + ear * .19)
        drift = .135 * np.sin(.008 * v.t - .13 * ear) + .235 * sway
        stereo[:, ear] = np.interp(axis + RATE * .001 * depth * drift, axis, stereo[:, ear])
        stereo[:, ear] *= 1 + .18 * depth * sway
    return stereo * (1 - .089 * np.exp(-v.t[:, None] / 81))


def _finish(audio):
    n = min(len(audio) // 9, RATE // 5)
    fade = np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    audio[-n:] *= fade[:, None] if audio.ndim == 2 else fade
    audio[-1] = 0
    return audio / np.max(np.abs(audio))


def bank():
    patches = [
        ('Tine', TINE, 'Percussion', 'P05', 'Study', 'Quick glass tip with a small wooden knock.', tine),
        ('Lantern', TUBE, 'Percussion', 'P06', 'Study', 'A clear tube strike trailing into the distance.', lantern),
        ('Foundry', BELL, 'Melodic', 'M01', 'Study', 'A heavy iron toll that blooms and wavers.', foundry),
        ('Pin Drop', PIN, 'Percussion', 'P05', 'Flip', 'High pluck with a brief stereo shimmer.', lambda: tine(True)),
        ('Night Watch', LOW_BELL, 'Melodic', 'M01', 'Flip', 'A low felt strike with a dark rolling hum.', lambda: foundry(True)),
    ]
    return [dict(name=name, midi=midi, category=category, ref=ref, take=take, note=note,
                 audio=_finish(fn())) for name, midi, category, ref, take, note, fn in patches]
