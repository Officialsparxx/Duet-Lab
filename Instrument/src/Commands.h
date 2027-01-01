#pragma once
#include "Ideas.h"
#include "Bounce.h"
#include "PrintHit.h"
#include <charconv>
#include <iostream>
#include <memory>

namespace duet {
namespace cli {
inline constexpr const char* help = R"(Duet   |   Offline music and sound design

  Duet schema synth|insert
  Duet bank directory
  Duet sketch synth|insert "dark rap keys" out.json
  Duet edit in.json out.json key=value ...
  Duet pad in.json out.json 1 sample.wav
  Duet shot sample.wav out.json
  Duet grain in.json out.json sample.wav
  Duet hit preset.json out.wav
  Duet midi preset.json out.mid part|band|song
  Duet render preset.json in.mid out.wav
  Duet kit preset.json new-directory song|loop
  Duet band in.mid out.wav [keys.json bass.json arp.json lead.json]
  Duet analyze recording.wav prep|finish out.json

  Duet list
  Duet send id preset.json
  Duet set id key=value ...

Use numeric values in the units from schema. Choices take zero-based indices
or labels. Quote a whole assignment if it contains spaces, e.g. "filter=Low 24".
Band writes a mix and five stems from channels 1-4 and 10.
Enable Link in the open editor to list its ID. Send replaces the patch.
Set changes only the listed controls. The editor consumes each request locally.
)";

inline int fail(const String& message)
{
    std::cerr << "Duet: " << message.toRawUTF8() << '\n';
    return 1;
}

inline File path(const String& name)
{
    return File::getCurrentWorkingDirectory().getChildFile(name);
}

inline String kind(bool fx) { return fx ? "insert" : "synth"; }

inline String fullPreset(const Patch& p, bool fx)
{
    auto result=snapshot(expand(p),fx,p.name,p.description);
    result.waves=p.waves;
    result.layerName=p.layerName;
    return encode(result,fx);
}

// Use a sibling temporary so a reader never observes a half-written preset.
// Check flush status before committing, including disk-full errors.
inline bool publish(const File& target, const String& text)
{
    if (target.isDirectory() || target.getParentDirectory().createDirectory().failed()) return false;
    TemporaryFile temp(target);
    {
        FileOutputStream out(temp.getFile());
        if (out.failedToOpen() || !out.write(text.toRawUTF8(),text.getNumBytesAsUTF8())) return false;
        out.flush();
        if (out.getStatus().failed()) return false;
    }
    return temp.overwriteTargetFileWithTemporary();
}

inline int save(const File& target, const String& text)
{
    if (!target.hasFileExtension("json")) return fail("Choose a .json file.");
    if (!publish(target,text)) return fail("Cannot write " + target.getFullPathName());
    std::cout << target.getFullPathName().toRawUTF8() << '\n';
    return 0;
}

inline int writeBank(const File& directory)
{
    int count = 0;
    for (bool fx : {false,true})
    {
        const String folder = fx ? "Insert" : "Synth";
        const auto table = directory.getChildFile("Schemas").getChildFile(folder+".json");
        if (!publish(table,schema(fx))) return fail("Cannot write " + table.getFullPathName());
        for (const auto& p : factory(fx))
        {
            const String name = File::createLegalFileName(String(p.name).replace(" / "," - ") + ".json");
            const auto output = directory.getChildFile(folder).getChildFile(name);
            if (!publish(output,fullPreset(p,fx))) return fail("Cannot write " + output.getFullPathName());
            ++count;
        }
    }
    std::cout << count << " presets and 2 schemas in " << directory.getFullPathName().toRawUTF8() << '\n';
    return 0;
}

// Parse the entire token in a locale-independent format. A numeric choice is
// always an index, even where an on-screen choice happens to be a number.
inline bool valueOf(const Spec& spec, const String& text, float& value)
{
    if (text.isEmpty()) return false;
    auto token = text.toStdString();
    const char* begin = token.data();
    const char* end = begin + token.size();
    if (*begin == '+' && begin+1 != end && begin[1] != '-') ++begin;
    float f = 0;
    const auto result = std::from_chars(begin,end,f);
    if (result.ec == std::errc{} && result.ptr == end)
    {
        if (!std::isfinite(f) || f < spec.lo || f > spec.hi || (spec.step >= 1 && f != std::round(f)))
            return false;
        value = range(spec).snapToLegalValue(f);
        return true;
    }
    for (size_t i = 0; i < spec.choices.size(); ++i)
        if (text.equalsIgnoreCase(String(spec.choices[i])))
        {
            value = static_cast<float>(i);
            return true;
        }
    return false;
}

inline String assignments(const StringArray& args, int start, bool fx, Patch& edits)
{
    for (int i = start; i < args.size(); ++i)
    {
        const auto& pair = args[i];
        const int split = pair.indexOfChar('=');
        if (split <= 0) return "Expected key=value, got " + pair;
        const auto key = pair.substring(0,split).trim();
        auto* spec = findSpec(key.toStdString());
        if (!spec || !visible(*spec,fx)) return "Unknown " + kind(fx) + " parameter " + key;
        float f = 0;
        if (!valueOf(*spec,pair.substring(split+1).trim(),f))
            return "Invalid value for " + pair + ". Check Duet schema " + kind(fx) + ".";
        if (!edits.values.emplace(spec->id,f).second) return "Repeated parameter " + key;
    }
    return {};
}

inline int analyze(const File& input, bool polish, const File& output)
{
    if (input == output) return fail("Choose a separate output file.");
    auto stream = input.createInputStream();
    if (!stream) return fail("Cannot open " + input.getFullPathName());
    WavAudioFormat wav;
    std::unique_ptr<AudioFormatReader> reader(wav.createReaderFor(stream.release(),true));
    if (!reader || reader->numChannels < 1 || reader->numChannels > 2 || reader->lengthInSamples < 1
        || !std::isfinite(reader->sampleRate) || reader->sampleRate <= 0)
        return fail("Expected a non-empty mono or stereo WAV recording.");
    Probe probe;
    probe.start(reader->sampleRate);
    constexpr int block = 8192;
    AudioBuffer<float> audio(2,block);
    for (int64 offset = 0; offset < reader->lengthInSamples; offset += block)
    {
        const auto n = static_cast<int>(std::min<int64>(block,reader->lengthInSamples-offset));
        if (!reader->read(&audio,0,n,offset,true,true)) return fail("Could not read audio samples.");
        auto* left = audio.getReadPointer(0);
        auto* right = audio.getReadPointer(reader->numChannels == 1 ? 0 : 1);
        for (int j = 0; j < n; ++j)
        {
            if (!std::isfinite(left[j]) || !std::isfinite(right[j]))
                return fail("The WAV contains non-finite samples.");
            probe.push(left[j],right[j]);
        }
    }
    const auto reading = probe.read();
    const String summary = reading.describe() + "     Low " + String(reading.bass,1)
        + " dB rel.     High " + String(reading.treble,1) + " dB rel.";
    std::cout << summary.toRawUTF8() << '\n';
    auto suggestion = reading.suggest(polish);
    if (suggestion.values.empty()) return fail(String(suggestion.description));
    suggestion.description = summary.toStdString();
    return save(output,fullPreset(suggestion,true));
}

inline bool validId(const String& id)
{
    return id.length() == 8 && id.containsOnly("0123456789abcdefABCDEF");
}

inline bool live(const File& state)
{
    const int64 age = Time::currentTimeMillis() - state.getLastModificationTime().toMilliseconds();
    return state.existsAsFile() && age >= 0 && age <= 5000;
}

inline int listSessions()
{
    for (const auto& state : links().findChildFiles(File::findFiles,false,"*.state.json"))
    {
        const String id = state.getFileName().upToFirstOccurrenceOf(".state.json",false,false);
        bool fx = false;
        Patch p;
        String err;
        if (!validId(id) || !live(state) || !readPatch(state,p,fx,err)) continue;
        const auto title = String(p.name).replaceCharacters("\r\n\t","   ");
        std::cout << id.toRawUTF8() << '\t' << kind(fx).toRawUTF8() << '\t' << title.toRawUTF8()
                  << '\t' << state.getFullPathName().toRawUTF8() << '\n';
    }
    return 0;
}

inline int send(const StringArray& args)
{
    const auto id = args[1].toLowerCase();
    if (!validId(id)) return fail("Use an eight-digit hexadecimal ID from Duet list.");
    const bool partial = args[0] == "set";
    const auto state = links().getChildFile(id + ".state.json");
    const auto applyFile = links().getChildFile(id + ".apply.json");
    const auto setFile = links().getChildFile(id + ".set.json");
    // Serialize concurrent console senders across both packet types. This lock
    // is never acquired by the editor or the processor's audio callback.
    InterProcessLock lock("DuetSend_" + id);
    if (!lock.enter(500)) return fail("Another sender is busy. Try again.");
    Patch current, packet;
    bool fx = false;
    String err;
    if (!live(state)) return fail("Session unavailable or stale. Open its editor and enable Link.");
    if (!readPatch(state,current,fx,err)) return fail("Invalid session state. " + err);
    if (partial)
    {
        packet.name = current.name;
        packet.description = current.description;
        err = assignments(args,2,fx,packet);
        if (err.isNotEmpty()) return fail(err);
    }
    else
    {
        bool sourceFx = false;
        if (!readPatch(path(args[2]),packet,sourceFx,err)) return fail(err);
        if (sourceFx != fx) return fail("The session expects a " + kind(fx) + " preset.");
    }
    const auto json = partial ? encode(packet,fx) : fullPreset(packet,fx);
    if (!live(state)) return fail("The session stopped reporting.");
    if (applyFile.exists() || setFile.exists()) return fail("A request is already pending for " + id + ".");
    if (!publish(partial ? setFile : applyFile,json)) return fail("Cannot write a request to " + id + ".");
    std::cout << "Queued " << (partial ? "changes" : "preset") << " for " << id.toRawUTF8() << '\n';
    return 0;
}
} // namespace cli

inline int commands(const juce::StringArray& args)
{
    const int n = args.size();
    const String cmd = n ? args[0] : String();
    if (n == 0 || cmd == "--help" || cmd == "help" || cmd == "-h")
    {
        std::cout << cli::help;
        return 0;
    }
    if (cmd == "list" && n == 1) return cli::listSessions();
    if ((cmd == "send" && n == 3) || (cmd == "set" && n >= 3)) return cli::send(args);
    if (cmd == "bank" && n == 2 && args[1].isNotEmpty()) return cli::writeBank(cli::path(args[1]));
    String err;
    Patch p;
    bool fx = false;
    if ((cmd == "schema" && n == 2) || (cmd == "sketch" && n == 4))
    {
        if (args[1] != "synth" && args[1] != "insert") return cli::fail("Choose synth or insert.");
        fx = args[1] == "insert";
        if (cmd == "schema")
        {
            std::cout << schema(fx).toRawUTF8() << '\n';
            return 0;
        }
        if (!sketch(args[2],fx,p,err)) return cli::fail(err);
        return cli::save(cli::path(args[3]),cli::fullPreset(p,fx));
    }
    if (cmd == "edit" && n >= 4)
    {
        if (!readPatch(cli::path(args[1]),p,fx,err)) return cli::fail(err);
        Patch edits;
        err = cli::assignments(args,3,fx,edits);
        if (err.isNotEmpty()) return cli::fail(err);
        for (const auto& [key,f] : edits.values) p.values[key] = f;
        return cli::save(cli::path(args[2]),cli::fullPreset(p,fx));
    }
    if(cmd=="grain" && n==4) {
        if(!readPatch(cli::path(args[1]),p,fx,err)) return cli::fail(err);
        auto path=cli::path(args[3]).getFullPathName().toStdString();
        if(fx || !openWave(path) || !cli::path(args[2]).hasFileExtension("json"))
            return cli::fail("Choose a synth preset, JSON destination and mono or stereo WAV of up to 12 seconds.");
        p.waves[grainSlot]=path;
        p.values["grClip"]=8;p.values["grRoot"]=60;
        p.values["osOn"]=p.values["kitMode"]=p.values["cbOn"]=0;
        if(p.values["role"]==4) p.values["role"]=0;
        if(!p.values["grLevel"]) p.values["grLevel"]=.55f;
        return cli::save(cli::path(args[2]),cli::fullPreset(p,false));
    }
    if(cmd=="shot" && n==3) {
        auto wav=cli::path(args[1]);
        auto path=wav.getFullPathName().toStdString();
        if(!openWave(path) || !cli::path(args[2]).hasFileExtension("json"))
            return cli::fail("Choose a mono or stereo WAV up to 12 seconds and a JSON destination.");
        p=oneShotPreset(externalShot); p.waves[shotSlot]=path;
        p.name="One Shot / "+wav.getFileNameWithoutExtension().substring(0,60).toStdString();
        return cli::save(cli::path(args[2]),cli::fullPreset(p,false));
    }
    if(cmd=="hit" && n==3) {
        if(!readPatch(cli::path(args[1]),p,fx,err)) return cli::fail(err);
        if(fx) return cli::fail("Choose a One Shot preset for Duet Synth.");
        err=printShot(p,cli::path(args[2]),expand(p)["tempo"]);
        if(err.isNotEmpty()) return cli::fail(err);
        std::cout<<cli::path(args[2]).getFullPathName()<<"\n";
        return 0;
    }
    if(cmd=="pad" && n==5) {
        if (!readPatch(cli::path(args[1]),p,fx,err)) return cli::fail(err);
        if (fx || !args[3].containsOnly("0123456789") || args[3].length()>2)
            return cli::fail("Use a synth preset and pad number 1 to 16.");
        int index=args[3].getIntValue()-1;
        if (index<0 || index>=padCount) return cli::fail("Pad number must be 1 to 16.");
        auto file=cli::path(args[4]).getFullPathName().toStdString();
        if(!openWave(file)) return cli::fail("Choose a local mono or stereo WAV of 12 seconds or less.");
        p.waves[index]=file;
        p.values[kitId(index,"Sound")]=userSound;
        p.values["osOn"]=0;
        p.values["kitPad"]=float(index+1);
        if(!p.values["kitMode"]) {p.values["kitMode"]=2;p.values["role"]=4;}
        return cli::save(cli::path(args[2]),cli::fullPreset(p,false));
    }
    if (cmd == "midi" && n == 4)
    {
        if (!readPatch(cli::path(args[1]),p,fx,err)) return cli::fail(err);
        if (args[3] != "part" && args[3] != "band" && args[3] != "song")
            return cli::fail("Choose part, band or song.");
        const auto output = cli::path(args[2]);
        if (output == cli::path(args[1]) || !output.hasFileExtension("mid;midi"))
            return cli::fail("Choose a separate .mid file.");
        const auto v = expand(p);
        if (output.getParentDirectory().createDirectory().failed()
            || !score::saveMidi(output,v,v["tempo"],args[3] != "part",args[3] == "song"))
            return cli::fail("Failed to write " + output.getFullPathName());
        std::cout << output.getFullPathName().toRawUTF8() << '\n';
        return 0;
    }
    if ((cmd == "render" && n == 4) || (cmd == "band" && (n == 3 || n == 7)))
    {
        const bool band = cmd == "band";
        const auto midi = cli::path(args[band ? 1 : 2]);
        const auto output = cli::path(args[band ? 2 : 3]);
        std::vector<Patch> patches;
        if (band && n == 3)
        {
            addSignature(patches);
            if (patches.size() < 4) return cli::fail("Default band presets unavailable.");
            patches.resize(4);
        }
        else
        {
            for (int i = band ? 3 : 1; i < (band ? 7 : 2); ++i)
            {
                if (!readPatch(cli::path(args[i]),p,fx,err)) return cli::fail(args[i] + "  " + err);
                if (fx) return cli::fail("Use a synth preset to render MIDI.");
                if (cli::path(args[i]) == output) return cli::fail("Choose a separate WAV output.");
                patches.push_back(p);
            }
        }
        err = bounce(midi,output,patches,band);
        if (err.isNotEmpty()) return cli::fail(err);
        std::cout << output.getFullPathName().toRawUTF8() << '\n';
        return 0;
    }
    if (cmd == "analyze" && n == 4)
    {
        if (args[2] != "prep" && args[2] != "finish") return cli::fail("Choose prep or finish.");
        return cli::analyze(cli::path(args[1]),args[2] == "finish",cli::path(args[3]));
    }
    return cli::fail("Unknown command or wrong number of arguments. Run Duet help.");
}
} // namespace duet
