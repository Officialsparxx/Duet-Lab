# Rack regression tests

Run in this folder on Windows x64 with Visual Studio C++ and CMake, Python 3.12 and the local JUCE sources. A populated per-user rack catalog and installed, licensed plug-ins are required. The UVI Player test expects the local DX Keys VST3 preset in the rack imports folder.

```powershell
.\Build.ps1
py -3.12 -X utf8 run.py --full --folder '..\..\..\outputs\Duet Rack\VST3'
```

The runner copies the two rack VST3s to a temporary test directory and logs their SHA-256 hashes. Each case runs in a separate host process. Without `--folder` it uses the rack build tree. Without `--full` it runs only the two core suites. A specific child can be tested separately.

```powershell
py -3.12 -X utf8 run.py --only extra --waves 'SSLComp Stereo' Makeup 0.65
py -3.12 -X utf8 run.py --only extra --instrument 'UVI Player' Macro_1 0.2
```

The independent JUCE host runs the rack with the editor closed. File commands are restricted to new instance IDs belonging to its own PID. The core tests run at 48 kHz with variable buffer sizes, a two-tone source for effects and MIDI for instruments. They cover an empty rack, loading, invalid requests, stale revisions, parameter edits, host macro routing, bypass, chaining with FreeAMP, scratch preset recall, and restoring a second independent instance from the VST3 host state. Scratch presets use unique names and are removed on normal exit.

The full run checks one audible parameter on each of 12 newly installed plug-ins and eight Waves stereo effects. It checks the host-recalled value and compares rendered levels with tolerance for modulation and release tails. This does not evaluate sound quality, every parameter, real-time CPU performance, or FL Studio behavior.

## Offscreen editor checks

Build the rack Release targets first. Then run the following in this folder.

```powershell
.\Build.ps1 -Snapshots
.\build\RackFxImage.exe 'SSLComp Stereo'
.\build\RackKeysImage.exe
```

The snapshot tools link against the rack SharedCode libraries and render the JUCE editor into PNGs next to their executables. They also check whether a child editor can be created and released without a desktop peer. Native painting, mouse input, keyboard handling and DAW docking require separate interactive testing.
