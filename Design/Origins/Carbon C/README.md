# Carbon C

[54 finished WAVs](../../../Factory/Audio/Carbon%20C) · [54 one-shot presets](../../../Factory/Programs/Workshop/Carbon%20C) · [Catalog and SHA-256 checksums](Carbon.csv)

In Duet Synth, choose **Workshop → Carbon C**. Play MIDI 60 for the recorded speed. The 808s settle on C1 (32.70 Hz). In a sampler, set the root to MIDI 60 to get the same keyboard mapping. The noise-based claps and hats are unpitched.

Try B15 Night Market and B18 Relay in stereo and mono. The bass stays centered while a filtered saturation path feeds the stereo difference. [Width.py](Width.py) controls the amount and movement of the upper harmonics. The [bass measurements](Bass%20measurements.csv) show how much of the result survives a mono fold-down.

The numbered one-shots capture the finished sound. For B11–B14 and M05–M08, the [editable Duet patches](Duet) and their single-note or single-chord MIDI triggers are also available. Search for the title without its ID to find the editable version in Synth. The four editable bass patches play the dry core before the additional width processing.

## Rebuild the WAVs

From the repository root, use Python 3.12 or newer with NumPy and SciPy. Choose a new output directory for each run.

```powershell
py -3.14 -B '.\Design\Origins\Carbon C\Render.py' '.\qa\carbon-edit'
$duet = Join-Path $PWD 'Instrument\build\Duet_artefacts\Release\Duet.exe'
py -3.14 -B '.\Design\Origins\Carbon C\Render.py' '.\qa\carbon-full' --duet $duet --width 1
```

The first command generates the 46 Python voices. The second adds the eight Duet voices and retains their intermediate renders. Set `--width 0` to print mono bass. In Carbon.csv the WAV paths are relative to `Factory/Audio/Carbon C` or your new output directory. Recipe, preset and MIDI paths are relative to this folder.
