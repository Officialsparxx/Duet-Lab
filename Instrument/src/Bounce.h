#pragma once
#include "Engine.h"
#include <atomic>

namespace duet {
// Offline only. Each engine receives the same parameter and MIDI messages as
// the plug-in. Scratch storage keeps memory independent of song duration.
inline juce::String bounce(const juce::File& midiFile, const juce::File& waveFile,
                           const std::vector<Patch>& patches, bool stems = false,
                           std::atomic<bool>* cancel = nullptr)
{
    using namespace juce;
    const auto cancelled = [cancel] { return cancel && cancel->load(std::memory_order_relaxed); };
    if (cancelled()) return "Render cancelled.";
    ScopedNoDenormals silenceDenormals;
    constexpr int rate = 48000, block = 4096, maxSeconds = 600;
    const bool band = patches.size() == 4 || patches.size()==5;
    if (!band && patches.size() != 1) return "Supply one preset or four band presets.";
    if (midiFile == waveFile || !waveFile.hasFileExtension("wav")) return "Choose a separate WAV output.";
    if (midiFile.getSize() > 1024 * 1024) return "The MIDI file exceeds 1 MiB.";
    MidiFile midi;
    {
        FileInputStream input(midiFile);
        int type = 0;
        if (input.failedToOpen() || !midi.readFrom(input, true, &type) || midi.getTimeFormat() == 0 || type > 1)
            return "Expected a standard type 0 or type 1 MIDI file.";
    }
    int eventCount = 0, tempoCount = 0;
    for (int i = 0; i < midi.getNumTracks(); ++i)
    {
        if (cancelled()) return "Render cancelled.";
        const auto* track = midi.getTrack(i);
        eventCount += track->getNumEvents();
        for (auto* entry : *track)
            if (entry->message.isTempoMetaEvent())
            {
                if (entry->message.getMetaEventLength() != 3 || entry->message.getTempoSecondsPerQuarterNote() <= 0)
                    return "Invalid MIDI tempo.";
                ++tempoCount;
            }
    }
    if (eventCount > 120000 || tempoCount > 4096) return "This MIDI sequence is too dense to bounce.";
    midi.convertTimestampTicksToSeconds();
    struct Event { int sample, track; const MidiMessage* message; };
    std::vector<Event> events;
    bool hasNotes = false;
    int end = 0;
    for (int i = 0; i < midi.getNumTracks(); ++i)
        for (auto* entry : *midi.getTrack(i))
        {
            if (cancelled()) return "Render cancelled.";
            const auto& m = entry->message;
            const double seconds = m.getTimeStamp();
            if (!std::isfinite(seconds) || seconds < 0 || seconds > maxSeconds)
                return "Use a MIDI sequence up to 10 minutes long.";
            const int time = int(std::round(seconds * rate));
            end = std::max(end, time);
            if (m.isTempoMetaEvent()) events.push_back({time, -1, &m});
            else if (const int channel = m.getChannel(); channel > 0)
            {
                if (band && channel > 4 && channel != 10) continue;
                const int track = !band ? 0 : channel == 10 ? 4 : channel - 1;
                events.push_back({time, track, &m});
                hasNotes = hasNotes || m.isNoteOn();
            }
        }
    if (!hasNotes) return "No playable notes on the requested MIDI channels.";
    std::stable_sort(events.begin(), events.end(), [](const auto& a, const auto& b) {
        return a.sample < b.sample;
    });
    int total = end + 4 * rate;
    const int count = band ? 5 : 1;
    const int files = band && stems ? 6 : 1;
    const float balance[] { 1.95f, 1.08f, 2.5f, 1.64f, .63f };
    std::vector<Engine> engines(static_cast<size_t>(count));
    std::vector<Values> values;
    for (auto& patch : patches) values.push_back(expand(patch));
    if (band && patches.size()==4) values.emplace_back(specs());
    std::array<CustomBank,5> filesByTrack{};
    for (size_t i=0;i<engines.size();++i) {
        auto& engine=engines[i];
        engine.prepare(rate,false);
        if(i>=patches.size()) continue;
        if(!values[i]["kitMode"] && !values[i]["osOn"]) {
            if(values[i]["grClip"]==8) {
                filesByTrack[i][grainSlot]=openWave(patches[i].waves[grainSlot]);
                if(values[i]["grLevel"]>0 && !filesByTrack[i][grainSlot]) return "Missing or unreadable Grain WAV.";
            }
            if(!values[i]["cbOn"]) {
                const auto release=std::max(values[i]["release"],values[i]["dualOn"]>0?values[i]["b_release"]:0.f);
                const int tail=int(rate*.001*release);
                total=std::max(total,end+tail+rate/2);
                if(values[i]["dualOn"]>0 && values[i]["b_grClip"]==8) {
                    filesByTrack[i][grainBSlot]=openWave(patches[i].waves[grainBSlot]);
                    if(values[i]["b_grLevel"]>0 && !filesByTrack[i][grainBSlot])
                        return "Missing or unreadable layer B Grain WAV.";
                }
            }
            for(int k=mapSlot;k<=mapBSlot;++k) {
                if(k==mapBSlot && !values[i]["dualOn"]) break;
                const auto& path=patches[i].waves[k];
                if(path.empty()) continue;
                if(k==mapBSlot && path==patches[i].waves[mapSlot]) filesByTrack[i][k]=filesByTrack[i][mapSlot];
                else filesByTrack[i][k]=openMap(path);
                if(!filesByTrack[i][k]->library) return filesByTrack[i][k]->mapFailure;
            }
            engine.attach(filesByTrack[i]);
            engine.align(true,0);
            continue;
        }
        filesByTrack[i]=loadWaves(patches[i]);
        if(values[i]["osOn"]) {
            if(values[i]["osSample"]==externalShot && !filesByTrack[i][shotSlot])
                return "Missing or unreadable One Shot WAV.";
            engine.attach(filesByTrack[i]);
            continue;
        }
        for(int pad=0;pad<padCount;++pad) {
            if(values[i]["kitMode"]==1 && values[i]["kitPad"]!=pad+1) continue;
            if(!filesByTrack[i][pad] && values[i][kitId(pad,"Sound").c_str()]==userSound)
                return "Missing or unreadable WAV on pad "+String(pad+1);
        }
        engine.attach(filesByTrack[i]);
    }
    const auto tempoChange = [&](double bpm)
    {
        for (int n = 0; n < count; ++n)
            engines[n].set(values[n], bpm, band ? n == 4 : values[n]["role"] == 4.f);
    };
    double tempo = 120;
    for (auto& ev : events)
    {
        if (ev.sample > 0) break;
        if (ev.track == -1) tempo = 60. / ev.message->getTempoSecondsPerQuarterNote();
    }
    tempoChange(tempo);

    const auto directory = waveFile.getParentDirectory();
    if (directory.createDirectory().failed()) return "Unable to create the output directory.";
    const int64 bytes = int64(total) * files * 2 * (sizeof(float) + 3);
    const auto freeBytes = directory.getBytesFreeOnVolume();
    if (freeBytes > 0 && freeBytes < bytes + 1048576) return "Insufficient space for temporary audio and WAV files.";
    TemporaryFile scratch(waveFile);
    AudioBuffer<float> audio(files * 2, block);
    float peak = 0;
    {
        FileOutputStream scratchOut(scratch.getFile());
        if (scratchOut.failedToOpen()) return "Unable to create a scratch file.";
        auto ev = events.begin();
        for (int first = 0; first < total; first += block)
        {
            if (cancelled()) return "Render cancelled.";
            const int length = std::min(block, total - first);
            for (int j = 0; j < length; ++j)
            {
                const int now = first + j;
                while (ev != events.end() && ev->sample == now)
                {
                    if (ev->track >= 0) engines[ev->track].event(*ev->message);
                    else if (now != 0) tempoChange(60. / ev->message->getTempoSecondsPerQuarterNote());
                    ++ev;
                }
                if (now == end) {
                    for (auto& e : engines)
                        total=std::max(total,end+e.finishScore()+rate/2);
                    if(freeBytes>0 && freeBytes<int64(total)*files*2*(sizeof(float)+3)+1048576)
                        return "Insufficient space for sample tails.";
                }
                const float fade = std::min(1.f, float(total - 1 - now) / float(rate / 5));
                float sumL = 0, sumR = 0;
                for (int n = 0; n < count; ++n)
                {
                    float l = 0, r = 0;
                    engines[n].frame(l, r);
                    const float fader = fade * (band ? balance[n] : 1.f);
                    l *= fader;
                    r *= fader;
                    sumL += l;
                    sumR += r;
                    peak = std::max(peak, std::max(std::abs(l), std::abs(r)));
                    if (files > 1)
                    {
                        audio.setSample(2*n+2, j, l);
                        audio.setSample(2*n+3, j, r);
                    }
                }
                peak = std::max(peak, std::max(std::abs(sumL), std::abs(sumR)));
                audio.setSample(0, j, sumL);
                audio.setSample(1, j, sumR);
            }
            for (int channel = 0; channel < 2*files; ++channel)
                if (!scratchOut.write(audio.getReadPointer(channel), sizeof(float) * length))
                    return "Scratch file write failed.";
        }
        scratchOut.flush();
        if (scratchOut.getStatus().failed()) return "Unable to finish the scratch file.";
    }
    if (peak <= 0 || !std::isfinite(peak)) return "The render was silent or invalid. Check the preset and MIDI notes.";

    // Keep the same linear attenuation for every file, including the sum.
    const float trim = std::min(1.f, .89125094f / peak);
    const char* suffixes[] {"", " - 01 Chords", " - 02 Bass", " - 03 Arp", " - 04 Lead", " - 05 Drums"};
    std::vector<std::unique_ptr<TemporaryFile>> pending;
    std::vector<std::unique_ptr<AudioFormatWriter>> writers;
    WavAudioFormat format;
    const auto options = AudioFormatWriterOptions{}.withSampleRate(rate).withNumChannels(2).withBitsPerSample(24);
    for (int n = 0; n < files; ++n)
    {
        const auto path = n == 0 ? waveFile : directory.getChildFile(waveFile.getFileNameWithoutExtension() + suffixes[n] + ".wav");
        if (path == midiFile) return "One of the stems would replace the source MIDI file.";
        pending.push_back(std::make_unique<TemporaryFile>(path));
        std::unique_ptr<OutputStream> out = pending.back()->getFile().createOutputStream();
        if (!out) return "Cannot create " + path.getFullPathName();
        writers.push_back(format.createWriterFor(out, options));
        if (!writers.back()) return "Unable to start the WAV writer.";
    }
    FileInputStream scratchIn(scratch.getFile());
    if (scratchIn.failedToOpen()) return "Unable to read the scratch file.";
    AudioBuffer<float> stereo(2, block);
    for (int first = 0; first < total; first += block)
    {
        if (cancelled()) return "Render cancelled.";
        const int length = std::min(block, total - first);
        for (auto& writer : writers)
        {
            for (int channel = 0; channel < 2; ++channel)
            {
                const int size = int(sizeof(float)) * length;
                if (scratchIn.read(stereo.getWritePointer(channel), size) != size)
                    return "Incomplete scratch file.";
            }
            stereo.applyGain(0, length, trim);
            if (!writer->writeFromAudioSampleBuffer(stereo, 0, length)) return "WAV write failed.";
        }
    }
    for (auto& writer : writers)
        if (!writer->flush()) return "Error finalizing the WAV file.";
    writers.clear();
    if (cancelled()) return "Render cancelled.";
    for (auto& result : pending)
        if (!result->overwriteTargetFileWithTemporary()) return "Cannot replace " + result->getTargetFile().getFullPathName();
    return {};
}
}
