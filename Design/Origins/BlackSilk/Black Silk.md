# Black Silk

Keep `Black Silk.duetmap` beside the `Black Silk` folder. These original single strikes come from a paired-wire model with a short octave response, plectrum contact, fret buzz, a resonating bowl and close stereo reflections. The instrument needs no external recordings, impulse responses or loop files.

## Playing

Try MIDI 43–74 for the clearest balance of wood, wire and transient. For a dry first listen, mute other sources and use `msLevel` 1, `msWidth` 90, `msStart` 0, `msRise` 1 ms and `msTouch` 0. The main amp already follows velocity. Start with 1–2 ms attack, full sustain, 210 ms release and a 12 kHz cutoff. Use Cycle for repeating notes. The samples include a little pick contact before the main string speaks.

| MIDI velocity | Touch | Character |
| --- | --- | --- |
| 1–55 | Veil | Soft finger noise and a damped body |
| 56–98 | Silk | Rounded double course with a short metallic edge |
| 99–127 | Flint | Sharper pick, fret buzz and more octave resonance |

Each touch has two alternating strokes at every sampled root. The 17 roots run from MIDI 36 to 84 in minor thirds. Duet transposes the nearest root for the remaining keys. All 102 samples are one-shot, 44.1 kHz stereo PCM24 with A4 tuned to 440 Hz.

## Reproduction

`black_silk.py` regenerates the map and samples in this folder with Python, NumPy and SciPy. Running it overwrites the generated bank. `check_black_silk.py` verifies the existing WAVs and reports estimated fundamental pitch, level, stereo correlation and attack brightness.
