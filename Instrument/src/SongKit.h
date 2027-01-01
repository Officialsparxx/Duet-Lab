#pragma once
#include "Bounce.h"
#include <filesystem>

namespace duet {
namespace song_detail {
// Use exact factory names so reordering the browser leaves kits unchanged.
// A missing alternative simply falls back to the matching Afterglow voice.
inline std::vector<Patch> lineup(const Patch& current, const score::Settings& settings)
{
    std::vector<Patch> band;
    addSignature(band);
    const auto& library = factory(false);
    const auto use = [&](int role, const char* name)
    {
        auto it = std::find_if(library.begin(), library.end(),
                               [name](const Patch& p) { return p.name == name; });
        if (it != library.end()) band[size_t(role)] = *it;
    };
    switch (settings.style)
    {
        case score::house:
            use(score::chords, "Keys / Honeycomb");
            use(score::bass, "Bass / Side Street");
            use(score::arp, "Pluck / Lemon Drop");
            use(score::lead, "Lead / Paper Plane");
            break;
        case score::broken:
            use(score::chords, "Keys / Night Bus");
            use(score::bass, "Bass / Dark Current");
            use(score::arp, "Pluck / Carbon Wire");
            break;
        case score::pulse:
            use(score::chords, "Pulse / After Hours");
            use(score::bass, "Bass / Root Cellar");
            use(score::lead, "Lead / Flashbulb");
            break;
        default: break;
    }
    if (settings.part != score::drums) band[size_t(settings.part)] = current;
    return band;
}

// Split the rendered MIDI, including its rest bars, markers and fill notes.
// Each type 0 file carries the conductor information and one end marker.
inline bool split(const juce::MidiFile& full, int role, const juce::File& path)
{
    juce::MidiMessageSequence track;
    for (auto* event : *full.getTrack(0))
        if (!event->message.isEndOfTrackMetaEvent()) track.addEvent(event->message);
    for (auto* event : *full.getTrack(role + 1)) track.addEvent(event->message);
    juce::MidiFile part;
    part.setTicksPerQuarterNote(full.getTimeFormat());
    part.addTrack(track);
    juce::FileOutputStream output(path);
    if (output.failedToOpen() || !part.writeTo(output, 0)) return false;
    output.flush();
    return output.getStatus().wasOk();
}
} // namespace song_detail

inline juce::String printPart(const juce::File& folder,Patch current,double bpm,
                              std::atomic<bool>* cancel=nullptr) {
    if (folder.getParentDirectory().createDirectory().failed()) return "Cannot create the destination.";
    std::error_code error;
    if (!std::filesystem::create_directory(std::filesystem::u8path(folder.getFullPathName().toStdString()),error))
        return "Choose a new print folder.";
    const auto midi=folder.getChildFile("Part.mid");
    const auto wave=folder.getChildFile("Part.wav");
    current.values["power"]=0;
    current.values["clock"]=0;
    current.values["tempo"]=float(std::clamp(std::round(bpm),40.,240.));
    if (!folder.getChildFile("Part.json").replaceWithText(encode(current,false))
        || !exportMidi(midi,expand(current),bpm,false)) return "Could not write the part.";
    return bounce(midi,wave,{current},false,cancel);
}

// Worker thread only. Reserve a fresh directory so simultaneous exports cannot
// overwrite each other. A cancelled render leaves the editable MIDI and presets.
inline juce::String songKit(const juce::File& folder, const Patch& current, double bpm,
                            bool loopOnly, std::atomic<bool>* cancel = nullptr)
{
    using namespace juce;
    const auto cancelled = [cancel] { return cancel && cancel->load(std::memory_order_relaxed); };
    if (cancelled()) return "Export cancelled.";
    if (!std::isfinite(bpm) || bpm < 20. || bpm > 400.) return "Expected a tempo from 20 to 400 BPM.";
    if (folder.getParentDirectory().createDirectory().failed()) return "Cannot create the parent folder.";
    std::error_code error;
    if (!std::filesystem::create_directory(std::filesystem::u8path(folder.getFullPathName().toStdString()), error))
        return folder.exists() ? "Choose a new folder. This one already exists." : "Cannot create the song kit folder.";

    const Values composition = expand(current);
    const score::Settings settings(composition, -1);
    auto band = song_detail::lineup(current, settings);
    const String title = loopOnly ? "Duet Loop" : "Duet Song";
    const auto midiPath = folder.getChildFile(title + ".mid");
    const auto audioPath = folder.getChildFile(title + ".wav");
    if (!(loopOnly ? exportMidi(midiPath, composition, bpm, true) : exportSong(midiPath, composition, bpm)))
        return "Cannot write the band MIDI file.";
    MidiFile full;
    {
        FileInputStream input(midiPath);
        if (input.failedToOpen() || !full.readFrom(input, false) || full.getNumTracks() != 6)
            return "Unable to reopen the band MIDI file.";
    }
    String notes;
    notes << title << "  /  " << String(bpm, 3).trimCharactersAtEnd("0").trimCharactersAtEnd(".")
          << " BPM  /  " << (loopOnly ? settings.bars : 32) << " bars  /  4/4\n\n"
          << "Play " << title << ".wav to hear the mix. The five numbered WAVs are stereo stems at 48 kHz, 24 bit. "
          << "Place all five at bar 1 with the mix muted. Each includes four seconds of tail.\n\n"
          << "For editable parts, set the project tempo above. Load a Duet Synth for each part. "
          << "Open the numbered JSON in that instance, then import the matching MIDI into its piano roll at bar 1. "
          << "Keep Clock on Keys so only the imported notes play. "
          << "The unnumbered MIDI contains the same five parts together.\n\n";
    constexpr const char* suffixes[] {"01 Chords", "02 Bass", "03 Arp", "04 Lead", "05 Drums"};
    for (int role = 0; role < 5; ++role)
    {
        if (cancelled()) return "Export cancelled.";
        const String stem = title + " - " + suffixes[role];
        if (!song_detail::split(full, role, folder.getChildFile(stem + ".mid")))
            return "Cannot save MIDI for " + stem;

        const bool customDrums=settings.part==score::drums && composition["kitMode"]>0;
        auto patch = role == score::drums
            ? (customDrums?current:Patch{"Drums / Electronic kit", "Play the matching drum MIDI with Clock on Keys.", {}})
            : band[size_t(role)];
        auto values = expand(patch);
        for (const auto& spec : specs())
            if (spec.page == "Compose") values.set(spec.id.c_str(), composition[spec.id.c_str()]);
        values.set("role", float(role));
        values.set("clock", 0);
        values.set("power", 0);
        // In Keys mode the DAW provides the exact tempo. The standalone tempo
        // control only accepts whole numbers in the range 40 through 240.
        values.set("tempo", float(std::clamp(std::round(bpm), 40., 240.)));
        const auto waves=patch.waves;
        const auto layerName=patch.layerName;
        patch = snapshot(values, false, patch.name, patch.description);
        patch.waves=waves;
        patch.layerName=layerName;
        if (!folder.getChildFile(stem + ".json").replaceWithText(encode(patch, false)))
            return "Cannot save the preset for " + stem;
        if (role != score::drums) band[size_t(role)] = patch;
        else if(customDrums) band.push_back(patch);
        notes << suffixes[role] << "   /   " << String(patch.name) << "   /   MIDI channel "
              << (role == score::drums ? 10 : role + 1) << "\n";
    }
    notes << "\nThe WAVs include a balance pass and shared peak protection. "
          << "Set your own faders for the MIDI version, or use the stems to keep the rendered levels.\n";
    const auto result = bounce(midiPath, audioPath, band, true, cancel);
    if (result.isNotEmpty()) return result;
    if (!folder.getChildFile("Read me.txt").replaceWithText(notes)) return "Could not save the kit notes.";
    return {};
}
} // namespace duet
