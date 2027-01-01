# Original synthesis recipes

These are selected models from the earlier Duet instrument sessions. They are separate from the factory build and have no effect on the installed plug-ins. Use the packaged factory files to restore a working instrument immediately. Rebuild the models to study or change the sound design.

The verified rebuild used 64-bit Python 3.14, NumPy 2.4.4 and SciPy 1.18.1 on Windows. Smoke Room needs the Visual Studio C++ tools. Cutlass also uses ffmpeg. A different CPU, library version or encoder can change individual sample values or WAV metadata.

## Reproduce the original sources

The [Carbon C kit](Carbon%20C/README.md) has its own render command and 54 ready-to-play WAVs. For the other models, follow the steps below.

Start at the repository root. Use a fresh working copy because the original design scripts write generated files next to their sources. These commands do not access FL Studio.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:OMP_NUM_THREADS = $env:OPENBLAS_NUM_THREADS = $env:MKL_NUM_THREADS = '1'
$lab = Join-Path $env:TEMP ('duet-models-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $lab | Out-Null
foreach ($name in 'SmokeRoom', 'Cutlass', 'BlackSilk', 'Blacktop') {
    Copy-Item -LiteralPath ".\Design\Origins\$name" -Destination $lab -Recurse
}

py -3.14 -B "$lab\BlackSilk\black_silk.py"
py -3.14 -B "$lab\BlackSilk\check_black_silk.py"

New-Item -ItemType Directory -Path "$lab\Cutlass\bench" | Out-Null
py -3.14 -B "$lab\Cutlass\loom.py"

pwsh -NoProfile -File "$lab\SmokeRoom\native\Build.ps1"
py -3.14 -B "$lab\SmokeRoom\bank.py" hiss under_bank witness_bank cameo_bank gloam_bank patina wire_bank latch_bank
py -3.14 -B "$lab\SmokeRoom\retune.py"

py -3.14 -B .\Design\Origins\check.py --silk "$lab\BlackSilk" --room "$lab\SmokeRoom" --cutlass "$lab\Cutlass"
```

`check.py` compares every recorded byte with the factory sources. The reference run matched all 103 Black Silk files, 530 Smoke Room files and Cutlass's single stereo source. It also matched all eight Smoke Room programs after translating the new working paths to factory references. Generated presets in the scratch directory depend on those files. The actual packaged instruments use embedded copies.

- **Black Silk** models two wires, a resonant body, fret noise and attack variation. Three touch ranges and two strokes per root produce 102 sources. See [the model notes](BlackSilk/Black%20Silk.md).
- **Cutlass** uses the `Blade.wav` take from `loom.py`. Slate and Iris are alternate sound-design studies.
- **Smoke Room** includes the original 923-parameter schema. The eight selected recipes on the `bank.py` command line are the supported regeneration route. The Witness mist layer regenerates its source from a synthetic ensemble. The final Cameo and Wiretap maps use a measured per-take correction from `retune.py`. Other exploratory functions in these source files preserve design notes and intermediate choices. Historical VST auditions are disabled here.
- **Blacktop** preserves five earlier percussion generators. In the same workspace, run the following in order. The accents use a metal recording produced by the second step. These produce 62 intermediate arrays and isolated checks. This is a subset of the percussion authoring tools. Do not replace the released drums with raw arrays.

```powershell
foreach ($part in 'kicks', 'metals', 'perc', 'snares', 'accents') {
    py -3.14 -B "$lab\Blacktop\kit_$part.py"
}
```

## Studio recordings

`Studio/build.py` and `Studio/sources.json` document a separate **external recording source**. See [Studio credits and license](../../Notices/SOURCES.md). The tested build already contains the processed recordings. All 49 zones, binary and metadata passed the original processing tool's offline check with the local raw cache.

To verify from your own existing source cache, copy `Studio` to a new work area, place the approved 49 source WAVs in its `raw` directory by basename, then place `Instrument/studio/Studio.bin`, `Instrument/studio/Studio.h` and `Notices/manifest.json` beside `build.py`. Run `py -3.14 -B .\build.py --offline --check` from that directory. Without `--offline`, the historical tool can retrieve missing sources. No raw recording cache is stored in this recipe folder.
