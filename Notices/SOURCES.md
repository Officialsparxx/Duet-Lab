# Duet Studio multisamples

The 49 stereo recordings in Studio.bin come from [VS Chamber Orchestra Community Edition](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e). Sam Gossner and Simon Dalzell recorded the library. Elan Hickler of Soundemote cut the samples. The source revision is 440300901dfe9275fd84e0b7763af1f8443ae62e.

The [upstream license](https://github.com/sgossner/VSCO-2-CE/blob/440300901dfe9275fd84e0b7763af1f8443ae62e/LICENSE) is [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/). A copy is included as CC0-1.0.txt. CC0 permits commercial reuse, adaptation and redistribution of these recordings. Credit is appreciated. The original creators have no affiliation with Duet. Keep these recordings identified as external sources when cataloguing new sounds. The Duet program has a separate license.

## Playing range

Each sampled pitch uses one dynamic layer. The strings combine cellos on the lower notes with violas on the higher notes. The lengths below include the final fade at the original pitch.

| ID | Instrument | MIDI roots | Seconds |
|---|---|---|---|
| 0 | Upright Nr. 1, pianissimo | 36, 43, 48, 55, 60, 67, 72, 79, 84 | 4.0 |
| 1 | Harp | 45, 48, 52, 55, 59, 62, 65, 69, 72 | 3.5 |
| 2 | Pizzicato cello section | 43, 47, 50, 53, 57, 60, 67, 71 | 2.0 |
| 3 | Sustained strings with vibrato | 43, 47, 53, 57, 60, 65, 69, 72, 76 | 4.5 |
| 4 | Flute with vibrato | 60, 64, 69, 72, 76, 81, 84 | 4.1 |
| 5 | Marimba | 41, 48, 55, 59, 65, 72, 79 | 2.4 |

## Processing and provenance

The source names use different octave conventions. The builder checks each root against its upper and lower octaves using a weighted harmonic spectrum. The cents field in manifest.json is an estimate of the initial tuning relative to equal temperament at A4 = 440 Hz. The recordings keep their natural tuning and vibrato.

The builder removes low-frequency rumble, trims leading silence with a short preroll, resamples to 32 kHz, applies a very brief onset fade and a longer tail fade, and scales both channels together to a peak of 0.78. Each stereo frame contains a left sample and a right sample in signed little-endian 16-bit PCM. Studio.h stores offsets and lengths in frames. The complete bank contains 5,424,000 frames and occupies 21,696,000 bytes.

Seven recordings had negative stereo correlation, including three upper piano notes that lost roughly 8–10 dB on a mono fold-down. The builder aligns one microphone by up to 43 frames (1.34 ms) for those notes and checks that all 49 samples have positive left/right correlation. The stereo_lag_frames field records the correction at 32 kHz. Positive values delay the right channel and negative values delay the left.

The input list in sources.json pins the Git object ID and SHA-256 digest for each file. The output manifest.json includes the individual download links, input and PCM hashes, trims, pitches and frame ranges.

## Rebuild

Python 3.14.2, NumPy 2.4.4 and SciPy 1.18.1 were used for the release. Run these commands in the directory containing build.py.

    python -B build.py
    python -B build.py --offline --check

The first command fetches missing recordings into raw/ and verifies all source checksums. The second checks for byte-identical results without accessing the network. To reproduce from an existing verified raw/ cache, add --offline to the first command. The compiled instrument plays the embedded bank without any download.
