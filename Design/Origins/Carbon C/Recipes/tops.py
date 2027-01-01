"""Duet • hats, claps and rims. Deterministic synthesis, no audio assets required.

Call bank() for stereo float arrays at 48 kHz. Comparisons in the metadata use
listening IDs only. All voices start with oscillators and seeded noise.
Envelope times are milliseconds. Frequency and filter bandwidth are hertz.
"""

import numpy as np
from scipy import signal


RATE = 48_000
INTERNAL = RATE * 2
TAU = 2 * np.pi


def clock(duration):
    return np.arange(round(duration * INTERNAL / 1000)) * (1000 / INTERNAL)


def filter_band(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], fs=INTERNAL, btype="bandpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def unit_rms(x):
    return x / np.sqrt(np.mean(x * x))


def texture(rng, t, bands):
    """Parallel banks with independent excitations to avoid comb cancellation."""
    out = np.zeros_like(t)
    for low, high, mix in bands:
        noise = rng.standard_normal(len(t))
        out += mix * unit_rms(filter_band(noise, low, high, 3))
    return unit_rms(out)


def stereo(mid, side, amount):
    lobe = side * amount
    return np.column_stack((mid + lobe, mid - lobe))


def gate(t, length, release):
    """Raised cosine closing ramp over the final release milliseconds."""
    return np.sin(0.25 * TAU * np.clip((length - t) / release, 0, 1)) ** 2


def finish(x, drive, top=20500, floor=95, fade=2.0, glue=0.0):
    """Drive before the output filters so generated grit stays in the passband."""
    x = np.tanh(drive * x)
    x = filter_band(x, floor, top, 3)
    if glue:
        # Round off transients returned by the filters, still at double rate.
        x = np.tanh(glue * x)
    x = signal.resample_poly(x, 1, 2, axis=0, window=("kaiser", 10.0))
    x[:4] *= np.linspace(0, 1, 4)[:, None]
    n = min(len(x), round(fade * RATE / 1000))
    x[-n:] *= np.cos(np.linspace(0, TAU / 4, n)[:, None]) ** 2
    return x / np.max(np.abs(x))


def metal(rng, t, center, looseness):
    """A cloud of inharmonic cymbal modes with independently moving phases."""
    y = np.zeros_like(t)
    for ratio, weight in (
        (0.78, 0.47),
        (0.886, 0.94),
        (0.962, 0.41),
        (1.0, 1.0),
        (1.053, 0.72),
        (1.102, 0.55),
        (1.19, 0.47),
        (1.34, 0.34),
    ):
        jitter = unit_rms(filter_band(rng.standard_normal(len(t)), 11, 168))
        phase = rng.uniform(0, TAU) + jitter * looseness
        frequency = center * ratio * rng.uniform(0.997, 1.003)
        y += np.sin(TAU * frequency * t / 1000 + phase) * weight
    return unit_rms(y)


def hat(
    seed,
    duration,
    decay,
    attack,
    close,
    center,
    width,
    air,
    ring,
    spread,
    drive,
    delay=0.0,
    sustain=0.0,
    shake=0.74,
):
    """Tone uses fractional bandwidth, spray level, and oscillator level.

    Spread sets the side/mid ratio. Delay keeps the first few milliseconds
    near center. Sustain blends a slower wash under the initial tight hit.
    """
    t = clock(duration)
    rng = np.random.default_rng(seed)
    # A focused metal band and a much higher, soft broadband spray.
    bands = (
        (center * (1 - width), center * (1 + width), 1.0),
        (center * 0.71, center * 1.48, 0.52),
        (2950, 5450, 0.122),
        (9950, 16_270, air),
    )

    def cymbal():
        edge = texture(rng, t, bands)
        return unit_rms(edge + ring * metal(rng, t, center, shake))

    mid = cymbal()
    side = cymbal() if spread else np.zeros_like(mid)
    opening = 1.0 - np.exp(-np.maximum(0, t - delay) / 1.7)
    width_curve = spread * opening if delay else spread
    body = stereo(mid, side, width_curve) / np.sqrt(1.0 + spread**2)
    wash = sustain * np.exp(-t / (decay * 5)) * (1.0 - 0.25 * np.exp(-(((t - 172) / 121) ** 2)))
    env = -np.expm1(-t / attack) * (np.exp(-t / decay) + wash)
    env *= gate(t, duration, close)
    env /= env.max()
    return finish(body * env[:, None], drive, floor=3230)


# Each strike is specified by onset, weight, contact duration and decay.
# A clap is a crowd of distinct finger contacts and a longer palm closure.
HANDS = {
    "trail": [
        (0, 0.31, 3, 4),
        (8, 1.0, 6, 6),
        (20, 0.88, 3, 6),
        (31, 0.57, 3, 9),
        (38, 0.85, 9, 19),
    ],
    "round": [
        (0, 1.31, 4.9, 4.6),
        (13, 0.94, 1.8, 6),
        (24, 1.0, 3.4, 5.5),
        (35, 0.74, 2.4, 4.4),
        (48, 0.91, 6.4, 22),
    ],
    "cut": [(0, 0.53, 1, 3.2), (8.6, 1.0, 2.7, 2.8), (19.2, 0.88, 3, 3.6), (30, 0.93, 10, 15)],
    "dark": [(0, 0.88, 1.3, 3), (6, 1.0, 3.5, 5), (14, 0.93, 4.1, 9), (27, 0.69, 6, 19)],
}


def clap(seed, hand, duration, body, air, throat, room, spread, drive):
    """Choose a contact pattern from HANDS. Body sets the noise resonance.

    Throat adds a low palm thump. Room controls a diffuse stereo decay.
    """
    rng = np.random.default_rng(seed)
    t = clock(duration)
    bands = (
        (body * 0.78, body * 1.23, 0.97),
        (body * 0.42, 2950, 0.79),
        (1760, 4850, 0.62),
        (3100, 7700, 0.36),
        (6800, 12700, air),
    )
    if throat:
        bands += ((400, 980, 0.67),)
    x = np.zeros((len(t), 2))
    taps = HANDS[hand]
    for i, (onset, weight, hold, decay) in enumerate(taps):
        u = np.maximum(0, t - onset)
        env = weight * (-np.expm1(-u / 0.19)) * np.exp(-np.maximum(0, u - hold) / decay)
        # Short bright opening. Main contact has its own stereo scatter.
        palm = texture(rng, t, bands)
        skin = texture(rng, t, ((1300, 6100, 1.0), (5300, 9950, 0.57)))
        strike = palm + 0.43 * skin * np.exp(-u / 2.35)
        side = texture(rng, t, bands)
        amount = spread if i == len(taps) - 1 else spread * 0.245
        hit = stereo(strike, side, amount)
        x += hit * env[:, None]
    if throat:
        u = np.maximum(0, t - taps[2][0])
        shell = np.sin(TAU * (0.523251 * u + 0.058 * (1 - np.exp(-u / 2.4))))
        x += (throat * shell * np.exp(-u / 7.9))[:, None]
    if room:
        diffuse = stereo(texture(rng, t, bands), texture(rng, t, bands), 0.89)
        u = np.maximum(0, t - taps[-1][0] - 12.0)
        x += diffuse * (room * (-np.expm1(-u / 12)) * np.exp(-u / 62))[:, None]
    if hand == "cut":
        x *= gate(t, 77, 26)[:, None]
    return finish(
        x, drive, top=14100, floor=361 if throat else 510, fade=9, glue=1.09 if throat else 0.94
    )


def rim(seed, wood, lip, depth, spread, length, bite):
    """Two damped strikes, their shell modes and a handful of early reflections."""
    rng = np.random.default_rng(seed)
    t = clock(length)

    def mode(frequency, decay, bend, onset, phase=0):
        u = np.maximum(0, t - onset)
        a = (u + bend * 2.7 * (-np.expm1(-u / 2.7))) * TAU * frequency / 1000
        return np.sin(a + phase) * (-np.expm1(-u / 0.13)) * np.exp(-u / decay)

    # A flexing wooden hoop and a much faster metal tick share an initial pitch bend.
    core = mode(lip, 4.85, 0.045, 0)
    core += depth * mode(wood, 8.9, 0.14, 0.65)
    core += 0.26 * mode(wood * 1.94, 6.2, 0.11, 0.31)
    core += 0.29 * mode(lip * 1.75, 3.38, -0.06, 0.05, -0.6)
    core += 0.19 * mode(lip * 2.32, 2.34, 0.06, 0, 0.8)
    stick = texture(rng, t, ((740, 5400, 1.0), (4800, 16300, 0.81)))
    core += bite * stick * np.exp(-t / 1.74)
    core *= gate(t, 15, 3.9)
    mid = core.copy()
    side = np.zeros_like(core)
    for ms, gain, pan in (
        (13.7, 0.32, 0.91),
        (17.3, 0.19, -1.0),
        (32.8, 0.081, 0.7),
        (39.2, 0.092, -0.9),
        (49.3, 0.054, 0.65),
    ):
        gain *= min(1.0, spread + 0.15)
        i = round(ms * INTERNAL / 1000)
        mid[i:] += core[:-i] * gain
        side[i:] += core[:-i] * gain * pan
    room = stereo(
        texture(rng, t, ((310, 520, 0.9), (1190, 1740, 1.0))),
        texture(rng, t, ((330, 460, 0.8), (1290, 1530, 1.0))),
        0.7,
    )
    x = stereo(mid, side, spread)
    x += room * (0.035 * (-np.expm1(-t / 16)) * np.exp(-t / 78) * spread)[:, None]
    return finish(x, 1.08, top=17250, floor=245, fade=16)


def bank():
    """Return named, editable one-shots. Each call regenerates identical results."""
    rows = []

    def add(name, ref, note, audio, take="Study"):
        group = {"H": "Hats", "C": "Claps", "R": "Rims"}[ref[0]]
        rows.append(dict(name=name, category=group, ref=ref, take=take, note=note, audio=audio))

    add(
        "Tack",
        "H01",
        "A centered closed tick with a dry, grainy tip.",
        hat(141, 49, 15, 0.19, 13, 7420, 0.135, 0.19, 0.51, 0.22, 0.26),
    )
    add(
        "Foil",
        "H04",
        "A soft catch in the center fans out into a wide silver edge.",
        hat(57, 89, 17, 1.7, 21, 7600, 0.124, 2.74, 0.43, 1.15, 0.36, delay=2.7),
    )
    add(
        "Latchkey",
        "H05",
        "An open hat with a firm bite and a quick stop.",
        hat(93, 247, 99, 0.21, 41, 7410, 0.155, 0.43, 0.71, 0.0, 0.37, shake=0.73),
    )
    add(
        "Crescent",
        "H08",
        "A long stereo tail with a faint metallic shimmer.",
        hat(
            178, 766, 87, 0.15, 150, 7470, 0.161, 1.11, 0.59, 0.91, 0.32, sustain=0.63, shake=0.64
        ),
    )
    add(
        "Coal",
        "H01",
        "A looser, darker hat with more weight under the strike.",
        hat(41, 104, 24, 0.11, 20, 5660, 0.195, 0.19, 1.08, 0.32, 0.56, shake=0.43),
        "Flip",
    )
    add(
        "Chainlink",
        "C01",
        "A tight cluster of fingers followed by a soft room tail.",
        clap(37, "trail", 439, 1210, 0.34, 0, 0.071, 0.054, 0.71),
    )
    add(
        "Hard Cash",
        "C02",
        "A close attack with a low palm note and a wider last slap.",
        clap(39, "round", 242, 1430, 0.33, 1.17, 0, 0.31, 0.88),
    )
    add(
        "Scuff",
        "C03",
        "A compact mono clap with a rough center and a fast cutoff.",
        clap(40, "cut", 97, 1310, 0.21, 0, 0, 0, 0.78),
    )
    add(
        "Crowd",
        "C02",
        "A lower, broader clap. The tail spills out to both sides.",
        clap(19, "dark", 382, 958, 0.19, 1.52, 0.26, 0.85, 0.71),
        "Flip",
    )
    add(
        "Rail",
        "R01",
        "A hollow wood knock with a bright lip and a wide reflection.",
        rim(17, 523.251, 1569.75, 0.64, 1.27, 436, 0.62),
    )
    add(
        "Casket",
        "R01",
        "Deeper wood, muted ring and a close dry finish.",
        rim(55, 261.626, 1046.5, 0.93, 0.16, 198, 0.46),
        "Flip",
    )
    return rows
