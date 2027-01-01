# Through Rack

Print a sound through the installed **Duet Rack FX**, then play the return in **Duet Synth**. The local VST3 instances run in separate processes. FL can stay open. No messages go to a live instance or the current project.

Use the folder containing `ThroughRack.py` as the working directory. These examples use Windows x64, Python 3.14, NumPy, SciPy, the installed Duet plug-ins, a local Rack catalog and the licensed effects in the chain. [Build both host tools](../BUILD.md#build-rack) first.

## Choose the treatment

```powershell
py -3.14 -B .\ThroughRack.py list --filter Wildcards
py -3.14 -B .\ThroughRack.py list --effects --filter Waves
py -3.14 -B .\ThroughRack.py inspect "MannyM Distortion Stereo" --filter Drive
```

`list` reads local names. `inspect` loads a fresh effect and displays its parameter IDs, normalized readouts and displayed values. Only local effects in the Rack catalog are eligible. Names must be unique. For a duplicate name, use the full identifier printed by `list --effects`.

## Print a new take

Extract [Wildcards Studio](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-Studio.zip) to your Downloads directory or adjust the path below. Choose a new folder in an existing writable directory. Use a short mono or stereo WAV. The source stays where it is.

```powershell
$lab = Join-Path $HOME 'Downloads\Wildcards\Studio'
py -3.14 -B .\ThroughRack.py print "$lab\Raw\Swing Arm.wav" ".\Bass print" --recipe "$lab\Settings\Wildcards - Street Lamp.json" --root 36 --tail 0.55
```

For a local Rack chain use `--chain` with a name returned by `list`. To experiment with a recipe, copy a file from `Studio\Settings`, edit the copy, and use `--recipe`. The following command uses the original Curl recipe on a different source.

```powershell
py -3.14 -B .\ThroughRack.py print "$lab\Raw\Side Eye.wav" ".\Bent print" --recipe "$lab\Settings\Wildcards - Curl.json" --tail 1
```

Recipe files contain an ordered array of one to six effects. Each object has a name and optional controls. Values are normalized from 0 to 1. Use the ID when a parameter name is ambiguous. Example with a single stage follows.

```json
[
  {
    "name": "MannyM Distortion Stereo",
    "controls": {
      "Drive": 0.625,
      "Output": 0.436
    }
  }
]
```

## Try the three cross-vendor recipes

The [example recipes](Recipes) use controls available through the local VST3 catalog.

| Recipe | Input in the comparison | Processors |
| --- | --- | --- |
| Cold Solder | Side Eye | Klevgrand FreeAMP, Focusrite Red 2 EQ, UVI Tape Flanger, Klevgrand Revolv |
| Underpass | Swing Arm | Waves MannyM Distortion, Focusrite Red 3 Compressor, UVI Tape Color |
| Split Halo | Low Tide | UVI Tape Chorus, UVI Tape Delay, Waves Saphira |

```powershell
py -3.14 -B .\ThroughRack.py print "$lab\Raw\Swing Arm.wav" ".\Underpass blend" --recipe ".\Recipes\Underpass.json" --root 36 --gain 0 --wet 0.60 --mono-below 120 --tail 0.55
```

Drag `Underpass blend/Play.wav` into a sampler with MIDI 36 as the root.

The tool compensates the plug-ins' reported latency and mixes 60% return with 40% input on a linear gain scale. The two sources can have different levels. The low-frequency control rolls off only the stereo difference with a zero-phase high-pass. It preserves the mid signal and gradually narrows the bass. Check mono compatibility if an effect also changes phase. Both settings apply to Play.wav and the derived patches. Return float.wav always keeps the original output.

## What the folder contains

| File | What to do with it |
| --- | --- |
| `Play.wav` | Import this version for immediate use. It has a 24-bit stereo signal, a root tag, a short end fade and a peak of approximately −3 dBFS. |
| `Shot.vstpreset` | Load this into Duet for chromatic one-shot playback, with Punch, Body, Tail and Width. |
| `Freeze.vstpreset` | Play the granular instrument and sweep the wheel. The position and travel adapt to the return's active region. |
| `FreezeKey.wav` and `FreezeWheel.wav` | Hear the sampled instrument at minimum and maximum wheel positions. |
| `Shot.json` and `Freeze.json` | Edit the Duet settings or copy just these files to a new subfolder of Documents\Duet Lab\Synth. Leave Play.wav at its original path. |
| `Return float.wav` | Archive the 32-bit float effect output before level adjustment. Peaks can exceed 0 dBFS. Turn it down before monitoring or fixed-point conversion. |
| `Receipt.json` | Inspect the source digest, chain or recipe, effect identifiers, parameter readouts, gain, reported latency and actual host test peaks. |

The generated patches store an **absolute path** to Play.wav. Pick a permanent parent folder before printing. The tool leaves the registered library and installation unchanged. A future factory release requires an explicit asset and preset review.

`--gain` adjusts input level in dB before distortion. `--root` chooses the recorded-speed MIDI key from 36 to 84, default 60. It does not detect the musical pitch. `--bpm` sets the host clock, default 144. `--tail` adds 0.05 to 15 seconds after the input, default 2 seconds. Leave room for long reverb and echo. Duet imports up to 12 seconds including the tail. `--wav-only` allows inputs up to 60 seconds and omits the presets and Synth tests.

The tool renders at 48 kHz and compensates reported effect latency. It checks actual Synth output on single notes, wheel positions and a four-key stress test, then trims and retests if needed. Check levels for your own playing. Feedback, analog noise and free-running modulation can vary. Keep the print when you want the exact result.
