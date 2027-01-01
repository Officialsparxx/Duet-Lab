# Sound design and listening tests

The instrument builds directly from `Factory`. The scripts here document how the sounds were made. You can use the instrument without running them.

For Black Silk, Smoke Room, Cutlass, Carbon C and Blacktop see [Original synthesis recipes](Origins/README.md).

## Follow one note

Open [the offline player](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-Player.zip) and select **Low Tide**. Compare the dry attack, the SoundShifter Pitch → RVerb → J37 return and the finished instrument. The grain layer holds the last reflection. Use the [six matched comparisons](../Demos/signal-path.mp3) and [timing sheet](../Demos/signal-path.txt) for a shorter tour.

All 99 source pairs came through **Duet Rack FX** with the locally installed WaveShell 10.0.0.16. There are 25 saved chains using 18 distinct stereo effects. 678 Wildcards programs refer to printed material and 309 use other synthesis paths. There is no instance of a third-party effect in a factory preset.

## Authoring tools

| Files | Purpose |
| --- | --- |
| `objects.py`, `models.py`, `native`, `ateliers.py` | Exciters, resonant bodies, synthesized sources and transformed Studio recordings |
| `printing.py`, `outboard.py`, `recycle.py`, `flares.py` | Dry takes, latency-compensated Rack printing, spectral processing, further resynthesis |
| `palette.py`, `patch.py`, `gesture.py`, `scenes.py`, `contrast.py`, `changes.py` | Tone sources, envelopes, performance routing, round-robin and velocity switches |
| `render.py`, `listen.py`, `search.py`, `shortlist.py`, `trial.py`, `remix.py`, `edition.py` | Isolated performance tests, signal features, duplicate review and curation |
| `proof.py`, `bench.py` | Actual plug-in tests, preset export comparison and host memory test |
| `stems.py`, `recall.py`, `reopen.py`, `inspectfx.py`, `motiontest.py`, `finalchains.py` | Studio collection, fresh Recall, host save/reopen and independent measurements |
| `rehearsal.py`, `returns.py`, `ckeys.py`, `book.py`, `Player`, `checkdesk.py` | Listening WAVs, local preview data, gain-matched pairs, HTML and browser tests |
| `ThroughRack.py`, `preset_file.py` | Reusable command-line effects printing, wave export and playable instrument creation |

The exploratory scripts record a sequence of design sessions. Some expect intermediate takes, stock bank exports or deliberately untracked measurements in `qa`. They are not a one-command factory rebuild. Use [Through Rack](ThroughRack.md) to process new inputs. Keep scratch renders on a drive with space. The original comparison run used tens of GB.

## Reuse a print

Extract [Wildcards Studio](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-Studio.zip) and open `Wildcards/Studio`. For a direct comparison, load the same filename from both sides of `Matched`.

- `Studio/All inputs` holds 825 first-pass dry recordings at different keys or touches. The first 63 instrument sources combine 53 synthesized designs with 10 transformations using Duet's earlier Studio recordings. The latter derive from the credited VSCO Community Edition library. See [source notes](../Notices/SOURCES.md).
- `Studio/Raw` holds one input for each signal path. The 24 additional second-pass examples may already contain another process. Raw describes where the take sits in this chain.
- `Studio/Rack` contains float returns, including fresh captures of the second-pass examples. Some peaks exceed digital full scale. Use `Studio/Matched` for sampler-friendly copies and check `Matched/Levels.tsv` for trims. Modulated effects may differ between plays.
- `Studio/Settings` contains the 25 JSON recipes. `Studio/Index.json` connects each take to a chain, MIDI pitch, latency and level measurements. To make a new print you need the effects in that chain. The download excludes native plug-in states.
- `Recipes` contains three extra examples combining Waves, Focusrite, Klevgrand and UVI. These are inputs for the offline tool. They do not add slots or dependencies to the Synth.

## Original Wildcards validation

These results describe the original 0.7.1 sound-design sessions. They predate the additional Carbon C one-shots. The last section describes developer tests, some of which require the original authoring environment.

The design pool contained 6,653 candidates before revisions. Comparisons screened isolated notes for level, timing, timbre, width, duplicated gestures and overlap with the existing collection. The final 987 share materials and include related articulations. Metrics help remove collisions. They cannot establish that an individual producer will prefer every patch. Listening focused on selections and problem cases.

The original x64 binary passed headless pluginval at strictness 7 and separate editor tests. The factory and loose builds matched sample for sample in 5,946 Wildcards checks plus 2,445 earlier standard-key comparisons at 48 kHz. Maximum observed peak in the Wildcards checks was −2.901 dBFS. A further 69 render jobs exercised the 9 cycling and 15 velocity-switch maps. None of this guarantees headroom for every possible chord or gain setting. The installer was exercised against isolated files, including 0.7.0 upgrade, refusal cases and rollback.

All 5,157 browser takes decoded in an isolated Chromium session. The player loads local FLAC data as needed. C-key WAVs were played by the instrument at MIDI 36, 48, 60 or 72. The root tag describes the pressed key. Effects, unpitched hits and layered intervals can have other perceived pitches.

The Rack tests measured both loading a saved chain and restoring a host project in a new instance. WaveShell could show the right parameter and produce a different result. The live presets align related pitch, gain or rate parameters. Two J37 chains use a different bias and a small level correction. In the measured set, live recall and project reload differed by up to 1.252 dB RMS on individual inputs. Motion phase is not locked between instantiations. For exact sound use the saved print.

In one isolated 16-instance run, private-memory growth with 16 distinct sounds was 336 MiB on 0.7.1 and 430 MiB on 0.7.0. The first 0.7.1 instance took longer to load. This is a host-specific observation. It does not establish CPU usage, polyphony or dropout limits in a real project.

## Run additional tests

Use the instrument and host builds in the top-level README. For analysis on the production system the environment was Python 3.14, NumPy 2.4.4, SciPy 1.18.1 and soundfile 0.14.0. Player tests also need Playwright and its Chromium browser. Only the MP3 listening cuts use ffmpeg. Keep the user's actual catalog and plug-in licenses local.

```powershell
$env:DUET_WORK = 'D:\Duet Work\Checks'
$env:DUET_DESK = 'D:\Sounds\Duet Sessions\Wildcards'
$module = Join-Path $PWD 'Instrument\build\DuetSynth_artefacts\Release\VST3\Duet Synth.vst3\Contents\x86_64-win\Duet Synth.vst3'
py -3.14 -B .\Design\test_processing.py
py -3.14 -B .\Design\checkthrough.py --plugin $module
py -3.14 -B .\Design\checkthrough.py --plugin $module --after
py -3.14 -B .\Design\checkdesk.py --audio
```

The last three commands require the original studio workspace, including its local preset exports and the older flat VST3. The downloadable player omits those exports. The original cross-version comparison matched on all 594 checks per run across 99 effect returns. They included a single-key shot, a four-key shot, three wheel positions and a four-key granular test. The post-trim run retained at least 2 dB of measured peak headroom for those examples. The stand-alone signal-processing unit tests run without the instruments.

To rebuild the public player after editing the templates, extract the Player ZIP and run the following from the repository root. Use a new output path. The script verifies the catalog and preview files against the published edition.

```powershell
py -3.14 -B .\Tools\BuildPlayer.py .\Wildcards .\Wildcards-Player.zip
```

To test the extracted listening edition with Playwright and Chromium installed, run the following. Add `--audio` to decode every take.

```powershell
$env:DUET_DESK = (Resolve-Path -LiteralPath '.\Wildcards').Path
py -3.14 -B .\Design\checkdesk.py --player-only
```
