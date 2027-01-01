# Duet Lab

Duet Lab is a set of open-source instruments and effects for Windows x64. **Duet Synth** layers two sounds, plays samples and builds drum kits. It runs as a VST3 or a standalone instrument. **Duet Insert** processes audio, and **Duet Rack** hosts VST3 effects and instruments.

[Hear ten sounds · 25 seconds](https://raw.githubusercontent.com/Officialsparxx/Duet-Lab/main/Demos/first-listen.mp3) · [Download the sound library](https://github.com/Officialsparxx/Duet-Lab/releases/tag/sounds-v1) · [Build the plug-ins](BUILD.md)

## Made with Duet Lab

### [Sliding](https://www.youtube.com/watch?v=eyUVWW4FBEM&list=PLRntyc5RILzvtAmN2ufe8dmXt-sgGYrRm) · 78 BPM

Listen for the first bass bend [around 0:15](https://www.youtube.com/watch?v=eyUVWW4FBEM&t=15s). In Duet Synth, overlapping notes put the imported 808 into an 87 ms glide. Turning down **Punch** softened the attack on each retrigger, leaving room for the kick without ducking the sustained bass. On the snare, an EQ boost around 380 Hz and a compressor blended at 24% in Rack FX gave the short hit more body.

### [Riding](https://www.youtube.com/watch?v=pWyAo2d9ZxA&list=PLRntyc5RILzvtAmN2ufe8dmXt-sgGYrRm) · 75 BPM

**Scoring / Dark Trailer** layers brass and trembling strings with a voice that fades in behind them. Automating **Tone** pulls that pulse back at the transitions. A short upper kick doubles the low kick in the heavier sections. Both bass parts stay dry while a shared Duet room send puts the other parts in the same space.

[More instrumentals on YouTube](https://www.youtube.com/playlist?list=PLRntyc5RILzvtAmN2ufe8dmXt-sgGYrRm) · These production notes describe the sessions. The tracks also use external sounds and effects.

![Duet Synth with separate level and envelope controls for the two layers in Stack](Demos/stack.png)

## Play the sounds

The factory bank includes **3,486 Synth presets** and **26 Insert presets**. Factory audio is embedded. You can play it offline without the effects used to record it. The [sound downloads](https://github.com/Officialsparxx/Duet-Lab/releases/tag/sounds-v1) also work without compiling Duet.

| Start with | What to try |
| --- | --- |
| [Wildcards Player](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-Player.zip) | Extract the ZIP and open **Play Wildcards.html**. Start with 36 picks, then browse all 987 presets. Use **Space** to play and **P** to pin a sound for comparison. |
| [One-shots](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Duet-One-Shots.zip) | Drag 1,191 WAVs from Carbon, Carbon C, District and Strike into your sampler. Try **B15 Night Market** for a short knock followed by two swells of grit. |
| [C keys](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-C-keys.zip) or [suggested notes](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-Notes.zip) | Two sets of 987 Wildcards WAVs. The C-key takes have sampler root tags. The other set captures each patch in its suggested register. |
| [Wildcards Studio](https://github.com/Officialsparxx/Duet-Lab/releases/download/sounds-v1/Wildcards-Studio.zip) | Explore 825 source takes, 99 before-and-after pairs and 25 processing recipes. Start in **Matched** for headroom. Some original floating-point returns exceed 0 dBFS. |

### Follow a sound from scratch

- **[Low Tide](Factory/Programs/Wildcards/Bells/Low%20Tide.json)** starts with a mallet. A pitch shifter feeds a room reverb, then tape saturation. A granular layer holds the last reflection. [Listen to the dry hit, the return and the finished patch](https://raw.githubusercontent.com/Officialsparxx/Duet-Lab/main/Demos/signal-path.mp3) or [jump to another comparison](Demos/signal-path.txt).
- **[Black Silk](Design/Origins/BlackSilk/Black%20Silk.md)** uses a model of two vibrating wires. Repeat one key to alternate strokes, then raise velocity through 56 and 99 to hear the pick and fret noise change. Find it in **Collections → Reflections**.
- **[Carbon C](Design/Origins/Carbon%20C/README.md)** keeps the bass centered and spreads the upper harmonics. Search **Carbon C / B18 Relay** in the library. Play MIDI 60 to hear the recorded pitch, then compare it in mono.

## Build and explore

This is a source release. The [Windows build guide](BUILD.md) covers the toolchain, JUCE submodule, tests and standalone executable. To explore the instrument without a build, download the player above.

```powershell
git clone --recurse-submodules https://github.com/Officialsparxx/Duet-Lab.git
Set-Location -LiteralPath .\Duet-Lab
pwsh -NoProfile -File .\Instrument\Build.ps1 -Configure -Jobs 3
```

[Sound design notes](Design/README.md) · [Synthesis recipes](Design/Origins/README.md) · [Print your own sounds through Rack](Design/ThroughRack.md) · [Sample credits](Notices/SOURCES.md)

## License and music use

Duet Lab is licensed under [GNU AGPL version 3](LICENSE). **You can use the original sounds in your own music, including commercial releases, royalty-free.** You can choose your music’s license and keep your sessions private. See [music permissions and third-party notices](Notices/MUSIC.md) for the scope of that permission. The linked songs and third-party plug-ins remain with their respective rights holders.
