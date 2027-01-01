"""Build Duet's CC0 multisamples. Audio cache lives beside this script.

Run python -B build.py to reproduce Studio.bin and Studio.h.
Use --offline to require a complete verified raw/ cache. --check compares
the existing data, header and manifest with a fresh in-memory render.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen
import warnings

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'raw'
SOURCE = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))
BASE = f"https://raw.githubusercontent.com/{SOURCE['repository']}/{SOURCE['commit']}/"
RATE = 32000
SECONDS = (4, 3.5, 2, 4.5, 4.1, 2.4)
FADE = (.72, .66, .28, .84, .85, .46)

# Maxima of normalized L/R cross-correlation at lags up to 45 frames
# for zones whose original microphones cancelled in mono. Positive lags
# delay R, negative lags delay L. Fixed per recording for reproducibility.
ALIGN = {(0, 67): -43, (0, 72): 32, (0, 79): 16, (0, 84): 21,
         (1, 72): -39, (4, 84): -39, (5, 72): 43}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(data, z):
    tag = f'blob {len(data)}\0'.encode()
    if (not data.startswith(b'RIFF') or sha(data) != z['sha256'] or
            hashlib.sha1(tag + data).hexdigest() != z['blob']):
        raise ValueError(f"Source verification failed for {z['path']}")


def fetch(z, offline):
    path = CACHE / Path(z['path']).name
    if path.exists():
        verify(path.read_bytes(), z)
        return path
    if offline:
        raise FileNotFoundError(path)
    for attempt in range(3):
        try:
            with urlopen(BASE + quote(z['path']), timeout=30) as response:
                data = response.read()
            verify(data, z)
            path.write_bytes(data)
            return path
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def pitch_check(x, z):
    """Verify pitch class and octave across the first eight partials.

    Several sources have a stronger second or third partial than the
    fundamental. Combine both channel spectra to avoid phase cancellation.
    """
    nfft = 131072
    count = int(RATE * (1.55 if z['instrument'] in (3, 4) else .56))
    window = x[:count] * np.hanning(count)[:, None]
    spectrum = np.abs(np.fft.rfft(window, n=nfft, axis=0)).mean(axis=1)
    spectrum /= spectrum.max()
    f0 = 440 * 2 ** ((z['root'] - 69) / 12)
    partials = np.arange(1, 9)
    grid = np.arange(-40, 41)
    targets = f0 * 2 ** (grid / 1200)
    scores = []
    for scale in (.5, 1, 2):
        bins = targets[:, None] * scale * partials * nfft / RATE
        peaks = np.interp(bins, np.arange(len(spectrum)), spectrum, right=0)
        scores.append((peaks / partials**.23).sum(axis=1))
    maxima = np.max(scores, axis=1)
    cents = int(grid[np.argmax(scores[1])])
    if np.argmax(maxima) != 1 or abs(cents) >= 35 or maxima[1] < .4:
        raise ValueError(f"Inspect pitch of {z['path']} at {cents} cents. Octave scores {maxima}")
    return cents


def convert(item):
    z, path = item
    index = z['instrument']
    sr, raw = wavfile.read(io.BytesIO(path.read_bytes()))
    if sr != 44100 or raw.ndim != 2 or raw.shape[1] != 2:
        raise ValueError(f"Unexpected source format in {path}")
    # Remove room rumble below the useful register. Preserve native stereo
    # balance, attack, dynamics, and natural movement of the players.
    highpass = butter(3, min(46, 440 * 2 ** ((z['root'] - 69) / 12) * .42),
                      btype='highpass', fs=sr, output='sos')
    x = sosfilt(highpass, raw.astype(np.float64), axis=0)
    hop = 96
    rms = np.sqrt((x[:len(x)//hop*hop].reshape(-1, 2*hop)**2).mean(axis=1))
    start = int(max(0, np.flatnonzero(rms > rms.max() * .038)[0] - 2) * hop)
    n = int(SECONDS[index] * RATE)
    x = resample_poly(x[start:start+int(SECONDS[index]*sr)+128], 320, 441,
                      axis=0, window=('kaiser', 9))[:n]
    if len(x) < n:
        raise ValueError(f"Too short {path}")
    x[:24] *= np.sin(np.linspace(0, np.pi/2, 24))[:, None] ** 2
    lag = ALIGN.get((index, z['root']), 0)
    if lag:
        delay = abs(lag)
        channel = int(lag > 0)
        x[delay:, channel] = x[:-delay, channel].copy()
        x[:delay, channel] = 0
    fade = int(FADE[index] * RATE)
    x[-fade:] *= np.cos(np.linspace(0, np.pi/2, fade))[:, None] ** 2
    x *= .78 / np.max(np.abs(x))
    cents = pitch_check(x, z)
    pcm = np.rint(x * 32767).astype('<i2')
    if np.any(pcm[[0, -1]]) or pcm.shape != (n, 2) or np.max(np.abs(pcm)) != round(.78 * 32767):
        raise ValueError(f"Bad render for {path}")
    if np.corrcoef(pcm.T)[0, 1] <= 0:
        raise ValueError(f"Inspect stereo phase of {path}")
    data = pcm.tobytes()
    return data, dict(instrument=index, root=z['root'], length=n, cents=cents,
                      stereo_lag_frames=lag,
                      trim_input_frames=start, source=z['path'], url=BASE + quote(z['path']),
                      source_sha256=z['sha256'], pcm_sha256=sha(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    zones = SOURCE['zones']
    pairs = [(z['instrument'], z['root']) for z in zones]
    if sorted(set(pairs)) != pairs or len({Path(z['path']).name for z in zones}) != len(zones):
        raise ValueError("Check zone order, roots and cache names")
    CACHE.mkdir(exist_ok=True)
    data = bytearray()
    manifest = []
    lines = ['#pragma once', '// Generated by studio/build.py. Offsets and lengths in stereo frames.',
             'namespace studio {', 'struct Zone { int instrument, root, offset, length; };',
             'inline constexpr Zone zones[] = {']
    with warnings.catch_warnings(), ThreadPoolExecutor(max_workers=4) as pool:
        warnings.filterwarnings('ignore', r'Chunk \(non-data\)', wavfile.WavFileWarning)
        paths = list(pool.map(lambda z: fetch(z, args.offline), zones))
        for pcm, entry in pool.map(convert, zip(zones, paths)):
            entry['offset'] = len(data) // 4
            lines.append('    {%d, %d, %d, %d},' % (entry['instrument'], entry['root'],
                                                      entry['offset'], entry['length']))
            data.extend(pcm)
            manifest.append(entry)
    lines += ['};', '} // namespace studio', '']
    if len(data) > 22000000:
        raise ValueError('Sample bank exceeds 22 MB')
    record = dict(rate=RATE, encoding='stereo s16le interleaved LR', frames=len(data)//4,
                  sha256=sha(data), license=SOURCE['license'], families=SOURCE['families'], zones=manifest)
    products = {'Studio.bin': data, 'Studio.h': '\n'.join(lines).encode(),
                'manifest.json': (json.dumps(record, indent=2) + '\n').encode()}
    for name, payload in products.items():
        dest = HERE / name
        if args.check:
            if dest.read_bytes() != payload:
                raise ValueError(f'{name} differs from the fresh render.')
        else:
            dest.write_bytes(payload)
    print(len(manifest), 'zones,', len(data), 'bytes, SHA-256', record['sha256'])


if __name__ == '__main__':
    main()
