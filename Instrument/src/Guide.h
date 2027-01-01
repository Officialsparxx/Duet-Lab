#pragma once
#include "Library.h"
namespace duet {
// Plain-language cues for the controls people most often explore by ear.
inline String guide(const Spec& spec) {
    static const std::map<std::string,String> tips {
        {"grRoot","MIDI note of the original recording. Use 60 for FL C5. Chime uses 72."},
        {"grMode","One pass and Reverse follow pitch. Freeze sustains a slice. Travel and Backwards move through the recording."},
        {"grClip","Eight Carbon sources or your own WAV. Drop a file on Layers > Grain. Set its root pitch."},
        {"grSize","Short grains create a buzz. Longer grains preserve more of the note."},
        {"grSpray","Randomize grain starts over up to 120 milliseconds in either direction."},
        {"grScan","Rate of movement through the file for Travel or Backwards. Independent of note pitch."},
        {"rsStrike","Change the excitation and relative strengths of the overtones."},
        {"rsDecay","Scale the natural ringing time. Keep the main envelope open to hear the whole decay."},
        {"rsBody","Add sympathetic resonances and the sound of the instrument body."},
        {"rsAir","Raise for more attack noise or for sustained texture on bows and flutes."},
        {"stModel","These six multisampled instruments use CC0 recordings from Versilian Studios. Raise Sample level to hear one."},
        {"stMode","Natural plays the recording once. Sustain blends a loop through the body. Reverse plays from the end."},
        {"stWander","Vary sample start and pitch slightly on each strike."},
        {"stDark","Roll off the recording's high frequencies before the main filter."},
        {"stTouch","Let gentle notes sound darker and stronger notes open the top end."},
        {"mxCurve","Shape Envelope 3. Values above 1 narrow the peak."},
        {"osPunch","Boost or soften the first impact. The time window follows the sample and its pitch."},
        {"osBody","Bring out or cut the main resonance. Focus selects the frequency."},
        {"osTone","Tilt the high end. The shelf sits higher on hats and lower on kicks."},
        {"osTail","Shorten the decay or lift the recorded ring. This does not add a synthetic tail."},
        {"cbTexture","Stereo harmonics from the Carbon C recipe. Zero leaves the 808 dry."},
        {"cbBody","Boost or trim the 808 below 92 Hz. Leave headroom when adding a kick."},
        {"cbSoften","Reduce upper mids and highs on the 808 with a 460 Hz shelf, up to 12 dB."},
        {"cbDuck","Dip the front of the 808 to make room for the kick. Full recovery by 90 ms."},
        {"tone","Opens or darkens the filter by up to three octaves. Try automating a small lift into the hook."},
        {"motion","Scales LFO movement. Above the middle it also sweeps the waveform and cutoff."},
        {"depth","Spreads the unison and stereo image. Keep a bass near the centre for a solid low end."},
        {"edge","Adds harmonics and saturation. A little can make an 808 clearer on small speakers."},
        {"waveA","Choose the main oscillator. Start with a sine for round bass or a saw for brighter layers."},
        {"waveB","Blend a second oscillator. Try a triangle one octave above a sine for rounded keys."},
        {"morphA","Shift the harmonic shape of oscillator A. Try a slow LFO here to animate sustained notes."},
        {"morphB","Shift the harmonics of B. Use a small amount for subtle movement against A."},
        {"fineB","Tune against oscillator A in cents. Try 4 to 8 cents for gentle beating."},
        {"coarseB","Semitones relative to the note. Try +12 for an octave or +7 for a fifth."},
        {"stack","Layer slightly detuned copies of every note. Five and seven voices cost more CPU."},
        {"fm","A sine at oscillator B's pitch bends A's phase, even with B muted. Tiny amounts add bell tones."},
        {"glide","With Legato, touch or overlap pitched sample notes to slide. Mono restarts each attack. Use regular MIDI notes."},
        {"playMode","Samples need Glide above zero for Mono or Legato. Repeat the same pitch for a fresh attack. Kit drum maps stay independent."},
        {"envAmt","Filter envelope depth in octaves. For a pluck, lower Cutoff and use a fast, positive sweep."},
        {"attack","Time for a note to bloom. Try 3 ms for a pluck or 350 ms for a soft pad."},
        {"release","How long the note rings after you let go. Shorten this when chords blur together."},
        {"cutoff","Filter frequency before Tone and modulation. Set it while other instruments are playing."},
        {"res","Emphasises the moving filter frequency. Raise it gradually to keep peaks under control."},
        {"sync","Lock LFO speed to tempo or choose Free to use the rate knob. Each note starts its own cycle."},
        {"filter","Try Low 24 for a steep roll-off, Band for a nasal colour or Notch for a moving hollow tone."},
        {"role","Select the generated part. Drums switches the instrument to a percussion kit for incoming notes too."},
        {"seed","Repeatable variation. Match the seed across instances to recall the same arrangement."},
        {"bars","Length of the preview and exported loop. Song export always builds a 32-bar arrangement."},
        {"noteGate","Shorten generated notes for more space, or lengthen them for connected phrasing."},
        {"swing","Delays alternate sixteenths. Start around 15 for a subtle pocket."},
        {"density","Choose how many supporting notes fill the gaps between the main accents."},
        {"hp","Roll off rumble. Raise until the body thins, then back off. Zero disables the filter."},
        {"deess","Tame bursts of sibilance. Sweep Ess freq while playing the brightest line."},
        {"gate","Attenuate pauses below this threshold. Check word endings and breaths. Minimum switches it off."},
        {"wet","Blend processed audio with the original signal before the output trim."},
        {"threshold","Set compressor onset. Ratio must be above 1. Watch GR while the loudest phrase plays."},
        {"ceiling","Sample-peak limiter. Zero disables it. Use full Blend and 0 dB Output to preserve the ceiling."},
        {"monoLow","Centre the bass below this frequency, useful for wide layers. Zero disables it."},
        {"chord","Hold a chord without routing MIDI. Turn Hold off for notes from your DAW."},
        {"vocoder","Shape the carrier with your input. Feed audio and play notes, or choose a chord in Carrier."},
        {"formant","Shift the spectral envelope without changing the pitch of the synth notes."},
        {"vocFreeze","Freeze the current band levels during a vowel. Play a new chord under the held shape."},
        {"feedback","Repeats per echo. High values create long tails. Press Stop to clear the buffer."},
        {"preDelay","Leave a gap before the room blooms. Try 25 ms to keep a vocal upfront."}
    };
    auto it=tips.find(spec.id);
    if (it!=tips.end()) return it->second;
    if(spec.page=="Matrix") return "Combine up to eight routes here plus three on Motion. Full pitch depth spans one octave.";
    if(spec.page.rfind("Table ",0)==0) {
        if(spec.label=="Modulator") return "Choose the oscillator that modulates this one. A silent modulator still shapes its partner.";
        if(spec.label=="Ratio") return "Frequency multiplier after Tune and Fine. Try 2.01 or 3.52 on an FM modulator.";
        if(spec.label=="Position") return "Scan the wavetable. Use Matrix to animate Position with an envelope, the wheel or Rhythm.";
        if(spec.label=="Amount") return "Modulation depth. FM bends the waveform and Ring multiplies two signals.";
    }
    if (spec.id.rfind("amt",0)==0) return "Bipolar modulation. Pitch spans 12 semitones and cutoff spans five octaves at full depth.";
    if (spec.id.rfind("src",0)==0) return "Choose what moves this route. Wheel follows MIDI CC1 and Pressure follows channel aftertouch.";
    if (spec.id.rfind("dst",0)==0) return "Choose a parameter to move, then adjust the matching Amount dial.";
    return String(spec.page)+"   /   "+String(spec.label)+"   /   "+String(spec.id);
}
}
