# Build Duet Lab on Windows x64

Use a short local path with several gigabytes free for the checkout, resources, intermediate files and binaries. Install Git, PowerShell 7, the Visual Studio C++ desktop tools with the Windows SDK and CMake tools for Windows, and Python 3.12 or newer. The Visual Studio CMake component supplies Ninja. The factory packer uses only the standard library and needs [Python 3.12 WAV support](https://docs.python.org/3/library/wave.html) for extensible PCM headers.

## Build the instrument

```powershell
git clone --recurse-submodules https://github.com/Officialsparxx/Duet-Lab.git
Set-Location -LiteralPath .\Duet-Lab
git submodule status
pwsh -NoProfile -File .\Instrument\Build.ps1 -Configure -Jobs 3
```

If you already cloned without submodules, run `git submodule update --init --recursive` first. JUCE is pinned to `e929d107f59a7d14d826236bbe66fcc4ee46fdc8`. For a smaller build use `-SynthOnly` to skip Insert. The build leaves installed plug-ins alone.

| Target | Location under `Instrument/build` |
| --- | --- |
| Standalone instrument | `DuetSynth_artefacts/Release/Standalone/Duet Synth.exe` |
| Synth VST3 bundle | `DuetSynth_artefacts/Release/VST3/Duet Synth.vst3` |
| Insert VST3 bundle | `DuetInsert_artefacts/Release/VST3/Duet Insert.vst3` |
| Command-line tool | `Duet_artefacts/Release/Duet.exe` |

Open the standalone executable to try the bank. To test in a DAW, use a dedicated plug-in scan directory if your host supports one. Preserve any installed copy with the same plug-in ID. The outputs are unsigned local development builds.

![The Wildcards picks filter in the Duet Synth sound library](Demos/wildcards.png)

## Check the build

Run from the repository root. The first command validates all factory references and regenerates the resource blocks. CMake also runs this step during configuration. The console self-test checks preset recall, referenced audio, routing and editor behavior. The bank command exports the catalog and schemas into a fresh directory.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
py -3.14 -B .\Tools\Pack.py
$tool = Join-Path $PWD 'Instrument\build\Duet_artefacts\Release\Duet.exe'
$test = Join-Path $PWD ('qa\check-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $test | Out-Null
& $tool selftest "$test\self"
& $tool bank "$test\bank"
```

Use your installed Python version for the launcher commands. The expected counts are 3,486 Synth and 26 Insert presets. Test the VST3 in a host as well before relying on it in a session. The shared-engine tests do not cover DAW-specific behavior.

## Build Rack

```powershell
pwsh -NoProfile -File .\rack\Build.ps1
pwsh -NoProfile -File .\rack\tests\Build.ps1
```

The first script builds **Duet Rack FX** and **Duet Rack Instrument** in `rack/build`. The second builds the isolated test and print tools. See [Rack tests](rack/tests/README.md) for the local dependencies and [Through Rack](Design/ThroughRack.md) for printing effects.

## Work on the bank

[Factory/Programs](Factory/Programs) has 1,071 JSON presets. Their 1,549 WAVs and 95 maps live in [Factory/Audio](Factory/Audio). The remaining sounds are defined in the instrument sources and embedded banks. Reference an audio file with a `factory:` path relative to the audio root and a map zone with a relative filename. The packer rejects missing or unreferenced files. Keep Wildcards metadata in [Wildcards.json](Factory/Wildcards.json) synchronized.

Program order matters for hosts that save program numbers. The six Reflections sounds keep their existing positions. The 54 numbered Carbon C patches follow Wildcards. Preserve this order when extending the bank. Favorites indexed by old display names may need to be starred again.

To export loose versions of the file-based patches, choose two empty folders outside the repository. The first command is a dry run. The second requires a filesystem that supports hard links and refuses to overwrite changed files.

```powershell
$audio = Join-Path $HOME 'DuetExport\Audio'
$presets = Join-Path $HOME 'DuetExport\Synth'
py -3.14 -B .\Tools\RestoreBank.py --audio $audio --user $presets
py -3.14 -B .\Tools\RestoreBank.py --audio $audio --user $presets --apply
```

The embedded bank needs no loose files. Existing projects that reference absolute paths still need their original samples.

## Packaging

The optional [setup builder](Setup/Build.ps1) expects the SHA-256 of the exact **flat VST3 module** you have already validated. Its tests use a separate directory. It does not launch the installer. `Setup07` preserves the earlier 0.7.0 updater sources for reference.

```powershell
$tested = Read-Host 'SHA-256 of the validated Duet Synth VST3'
pwsh -NoProfile -File .\Setup\Build.ps1 -TestedSHA256 $tested
```

Before redistributing a build, keep the license notices and make the matching source available under the [license](LICENSE). The public sound downloads contain no Windows installer.
