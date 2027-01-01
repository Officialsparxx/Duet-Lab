# Duet Rack catalog

The live index is `%LOCALAPPDATA%\Duet Lab\Rack\catalog.xml`. The XML in this folder is a snapshot. Duet Rack reads the live copy. The scanner runs outside FL Studio and uses the standard 64-bit Windows VST3 directory.

## Refresh after installing a plug-in

Run this in PowerShell from this folder. Python 3.12 is available on this PC. The script uses only the standard library and the adjacent RackScanner.exe.

```powershell
py -3.12 -B .\Refresh.py
```

Reopen the rack's Plug-ins browser when the scan has finished. No administrator access is needed for this catalog. Adding Duet Rack itself to FL Studio is a separate step.

Each module runs in its own process with a timeout. The refresh replaces the live index atomically. If a plug-in file is present but its scan fails, the script retains previous entries for that file and returns code 2. An empty scan or a conflicting identifier leaves the old index in place. Only scan trusted installed VST3s. The scanner loads native code.

## What the catalog contains

- 573 distinct VST3 classes with no duplicate names or class keys in this snapshot. The 12 non-Waves entries cover four instruments and eight effects.
- WaveShell 9.7 reports three StudioRack variants. WaveShell 10 reports 558 classes. The combined Waves total of 561 includes eight instruments and multiple channel configurations such as mono, stereo and surround. Prefer the stereo version in a stereo rack.
- Discovery is separate from playback, licensing and library availability. The Waves factory reports class names, categories and IDs without opening sample libraries. For those rows, `factoryOnly="1"` and zero channel counts mean the bus layout must be obtained from the loaded plug-in. The rack host checks the actual layout when it opens a class.
- The legacy complete WaveShell 10 scan stopped progressing while opening Clavinet. The catalog uses the faster factory approach for Waves. Other modules use JUCE's regular full scan. No copies of vendor plug-ins or sound banks are included.

## Recheck selected Waves effects

```powershell
py -3.12 -B .\CheckWaves.py 'CLA-76 Stereo' 'SSLComp Stereo' 'F6 Stereo'
```

Each test uses an isolated process, 48 kHz stereo audio and 512-sample buffers. It checks for finite nonzero output and captures host state. A flat default preset may pass audio unchanged. The test does not verify each knob or require opening FL Studio.

| Tested class | Exposed controls | Latency in samples |
|---|---:|---:|
| C4 Stereo | 36 | 64 |
| CLA-76 Stereo | 9 | 0 |
| F6 Stereo | 91 | 0 |
| L1 limiter Stereo | 4 | 64 |
| SSLChannel Stereo | 33 | 1 |
| SSLComp Stereo | 9 | 0 |
| SSLEQ Stereo | 18 | 0 |
| SSLGChannel Stereo | 33 | 1 |

These eight classes passed on this PC. The build skips JUCE's MIDI controller mapping query for WaveShell classes that declare no MIDI input. A traced CLA-76 Stereo load spent 31.9 seconds querying those mappings. Its isolated load time fell from 33.3 seconds to 1.38 seconds with the adjustment. Load times depend on this machine's current workload. Plug-ins with MIDI input retain the normal JUCE behavior.

## Rebuild

Scanner source and the build-only JUCE compatibility adjustment are in `work/rack/catalog`. In an x64 Visual Studio developer shell with CMake and Ninja, run these commands there.

```powershell
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target RackScanner --parallel 3
```

The compiled scanner uses the static MSVC runtime. If updating the JUCE version, check that factory IDs still match JUCE's full scan and recheck the mapping adjustment in `WaveFix.cmake`.