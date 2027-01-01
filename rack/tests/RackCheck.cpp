#include <juce_audio_processors_headless/juce_audio_processors_headless.h>
#include <process.h>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <stdexcept>

using namespace juce;

namespace {
constexpr int sampleRate = 48000;
constexpr int blockSize = 512;

void require(bool condition, String message)
{
    if (!condition) throw std::runtime_error(message.toStdString());
}

void logCheck(String text) { std::cout << text.toRawUTF8() << std::endl; }

File root()
{
    return File(SystemStats::getEnvironmentVariable("LOCALAPPDATA", ""))
               .getChildFile("Duet Lab/Rack");
}

File live() { return root().getChildFile("live"); }

String findUid(const String& name)
{
    auto xml = XmlDocument::parse(root().getChildFile("catalog.xml"));
    require(xml != nullptr, "The local rack catalog must exist");
    String uid;
    for (auto* e : xml->getChildIterator())
    {
        PluginDescription d;
        if (d.loadFromXml(*e) && (d.name == name || d.createIdentifierString() == name))
        {
            require(uid.isEmpty(), "Ambiguous catalog name, use full identifier for " + name);
            uid = d.createIdentifierString();
        }
    }
    require(uid.isNotEmpty(), "Catalog entry missing for " + name);
    return uid;
}

var slot(const var& status, int index)
{
    const auto& slots = status["slots"];
    require(index > 0 && slots.size() >= index, "Missing slot " + String(index));
    return slots[index-1];
}

var parameter(const var& status, int index, String nameOrId)
{
    auto s = slot(status, index);
    if (auto* params = s["parameters"].getArray())
        for (const auto& item : *params)
            if (item["name"].toString().equalsIgnoreCase(nameOrId) || item["id"].toString() == nameOrId)
                return item;
    throw std::runtime_error(("No parameter " + nameOrId + " on slot " + String(index)).toStdString());
}

struct Probe
{
    int frames = 0;
    double squares = 0, dryDelta = 0, peak = 0;

    double rms() const { return std::sqrt(squares / frames); }
    double error() const { return std::sqrt(dryDelta / frames); }
    void add(float x, float origin)
    {
        if (!std::isfinite(x)) throw std::runtime_error("Non-finite output");
        ++frames;
        peak = std::max(peak, std::abs(double(x)));
        squares += double(x) * x;
        dryDelta += double(x-origin) * (x-origin);
    }
};

// Exercise a compiled VST3 exclusively through its public host API and disk protocol.
// Never address a window, launch the DAW, or issue commands to pre-existing instances.
class Session
{
    std::unique_ptr<AudioPluginInstance> plugin;
    AudioBuffer<float> audio{2,blockSize};
    MidiBuffer midi;
    AudioProcessorParameter* link = nullptr;
    String uuid;

    static bool ours(const var& state) { return (int)state["pid"] == _getpid(); }
    File location(String extension) const
    {
        require(uuid.isNotEmpty() && uuid.containsOnly("0123456789abcdefABCDEF-"), "Invalid rack UUID");
        return live().getChildFile(uuid + extension);
    }

    void tick()
    {
        audio.clear();
        midi.clear();
        plugin->processBlock(audio, midi);
        MessageManager::getInstance()->runDispatchLoopUntil(12);
    }

    template <typename Predicate>
    void until(Predicate predicate, const String& description)
    {
        auto start = Time::getMillisecondCounterHiRes();
        while (!predicate())
        {
            require(Time::getMillisecondCounterHiRes()-start < 90000, "Timeout waiting for " + description);
            tick();
        }
    }

public:
    const bool instrument;
    const String role;

    Session(VST3PluginFormatHeadless& format, const PluginDescription& desc, const MemoryBlock* saved = nullptr)
        : instrument(desc.isInstrument), role(instrument ? "instrument" : "effect")
    {
        StringArray existing;
        for (const auto& f : live().findChildFiles(File::findFiles, false, "*.json"))
            existing.add(f.getFileNameWithoutExtension());
        String error;
        plugin = format.createInstanceFromDescription(desc, sampleRate, blockSize, error);
        require(plugin != nullptr, "Instance creation failed " + error);
        require(plugin->getTotalNumOutputChannels()==2 &&
                plugin->getTotalNumInputChannels()==(instrument ? 0 : 2), "Unexpected I/O layout");
        plugin->setRateAndBufferSizeDetails(sampleRate, blockSize);
        if (saved != nullptr)
            plugin->setStateInformation(saved->getData(), int(saved->getSize()));
        plugin->prepareToPlay(sampleRate, blockSize);
        for (auto* p : plugin->getParameters())
            if (p->getName(80).equalsIgnoreCase("Link")) link = p;
        require(link != nullptr, "Rack is missing the Link parameter");
        until([&] {
            for (const auto& f : live().findChildFiles(File::findFiles, false, "*.json"))
            {
                if (existing.contains(f.getFileNameWithoutExtension())) continue;
                auto s = JSON::parse(f);
                if (!ours(s) || s["role"].toString() != role) continue;
                require(f.getFileNameWithoutExtension() == s["id"].toString(), "Invalid live state file");
                require(uuid.isEmpty(), "Ambiguous rack identity");
                uuid = s["id"].toString();
            }
            return uuid.isNotEmpty();
        }, "a new " + role + " instance in process " + String(_getpid()));
        logCheck("  " + role + " " + uuid);
        auto s = status();
        require(!bool(s["linked"]) && link->getValue()<0.5f, "Link must start off, including after restore");
        require(s["slots"].size()==6, "Expected six slots");
    }

    ~Session() { plugin->releaseResources(); }
    AudioPluginInstance& processor() { return *plugin; }
    var status() const
    {
        const auto s = JSON::parse(location(".json"));
        require(ours(s) && s["id"].toString()==uuid, "Unexpected/missing live state");
        return s;
    }

    void enable(bool on)
    {
        link->setValueNotifyingHost(on ? 1.0f : 0.0f);
        until([&]{return bool(status()["linked"]) == on;}, "Link " + String(on ? "on":"off"));
    }

    void warmUp()
    {
        // Disk-streaming instruments may need both elapsed time and active
        // processing before accepting the first test note.
        for (int i=0;i<110;++i) tick();
    }

    void listen(int seconds)
    {
        require(seconds>0 && seconds<=600,"Listen duration must be 1-600 seconds");
        enable(true);
        logCheck("READY " + uuid + " " + String(_getpid()));
        const auto deadline = Time::getMillisecondCounterHiRes() + seconds*1000.0;
        while (Time::getMillisecondCounterHiRes()<deadline) tick();
        enable(false);
    }

    void automate(int index, String name, float target)
    {
        String macroName = "Slot " + String(index) + " Macro";
        for(auto* macro:plugin->getParameters())
            if(macro->getName(80)==macroName)
            {
                require(macro->isAutomatable(), "Macro hidden from host automation");
                macro->setValueNotifyingHost(target);
                until([&] { return std::abs(double(parameter(status(),index,name)["value"])-target)<0.0002; },
                      "host automation of " + macroName);
                return;
            }
        require(false,"Missing " + macroName);
    }

    var send(String op, int index, var value = {}, var values = {}, bool expectOk = true, String revision = {})
    {
        auto s = status();
        require((bool)s["linked"], "Will not send a command to an unlinked instance");
        auto token = Uuid().toString();
        var command(new DynamicObject);
        auto& obj = *command.getDynamicObject();
        obj.setProperty("id",uuid);
        obj.setProperty("token",token);
        obj.setProperty("revision",revision.isEmpty() ? s["revision"].toString() : revision);
        obj.setProperty("op",op);
        obj.setProperty("slot",index);
        if (!value.isVoid()) obj.setProperty("value",value);
        if (!values.isVoid()) obj.setProperty("values",values);
        const auto dest = location(".cmd");
        require(!dest.exists(), "An unexpected command is pending");
        require(dest.replaceWithText(JSON::toString(command, true)), "Unable to submit command");
        var ack;
        until([&] {
            ack = JSON::parse(location(".ack"));
            return ack["token"].toString()==token;
        }, op + " acknowledgement");
        logCheck("  " + op + " " + String(index) + "   " + ack["message"].toString());
        require(ack["ok"].isBool() && (bool)ack["ok"]==expectOk,
                op + (expectOk ? " unexpectedly rejected" : " unexpectedly accepted"));
        return status();
    }

    var change(int index, String name, double value, bool expected = true, String revision = {})
    {
        auto p = parameter(status(), index, name);
        var values(new DynamicObject);
        values.getDynamicObject()->setProperty(Identifier(p["id"].toString()),value);
        return send("set",index,{},values,expected,revision);
    }

    MemoryBlock snapshot()
    {
        MemoryBlock data;
        plugin->getStateInformation(data);
        require(data.getSize()>0, "Empty VST host state");
        return data;
    }

    // Repeatable two-tone input or MIDI phrase. Exercise variable block sizes.
    Probe render(String name)
    {
        Probe probe;
        int offset = 0;
        for (int bi=0;bi<120;++bi)
        {
            const int size = (bi % 3 == 2) ? 193 : blockSize;
            AudioBuffer<float> sub(audio.getArrayOfWritePointers(),2,size);
            audio.clear();
            midi.clear();
            if (instrument)
            {
                if (bi==2) midi.addEvent(MidiMessage::noteOn(1,60,0.87f),3);
                if (bi==80) midi.addEvent(MidiMessage::noteOff(1,60),17);
            }
            else
            {
                for (int i=0;i<size;++i)
                {
                    const float x = input(offset+i);
                    for (int c=0;c<2;++c) sub.setSample(c,i,x);
                }
            }
            plugin->processBlock(sub,midi);
            if (bi>=8)
                for (int i=0;i<size;++i)
                    for (int c=0;c<2;++c)
                        probe.add(sub.getSample(c,i), instrument ? 0 : input(offset+i));
            if (bi%4==0) MessageManager::getInstance()->runDispatchLoopUntil(3);
            offset += size;
        }
        logCheck("    " + name + " RMS " + String(probe.rms(),7) + ", peak " + String(probe.peak,6) +
                 ", dry delta " + String(probe.error(),7) + ", latency " + String(plugin->getLatencySamples()));
        return probe;
    }

private:
    static float input(int pos)
    {
        const double phase = MathConstants<double>::twoPi * pos / sampleRate;
        return float(0.15*std::sin(60*phase) + 0.03*std::sin(2200*phase));
    }
};

class ScratchPreset
{
    File target;
public:
    String name = "RackTest " + Uuid().toString();
    explicit ScratchPreset(const Session& session)
    {
        auto dir = root().getChildFile("presets/" + session.role);
        target = dir.getChildFile(name + ".duetrack");
        require(!target.exists() && target.getParentDirectory()==dir, "Invalid temporary preset path");
    }
    ~ScratchPreset()
    {
        if (target.existsAsFile() && !target.deleteFile())
            logCheck("  Could not remove temporary preset " + target.getFullPathName());
    }
    bool exists() const { return target.existsAsFile(); }
};

void checkParameter(const Session& r, int index, String name, double value)
{
    const auto observed = double(parameter(r.status(),index,name)["value"]);
    require(std::abs(observed-value)<0.0002, "Expected " + name + " " + String(value,6)
             + ", observed " + String(observed,6));
}

void checkEmpty(const Session& r, int index)
{
    auto s = slot(r.status(),index);
    require(s["name"].toString().isEmpty() && s["uid"].toString().isEmpty(),
            "Expected empty slot " + String(index));
}

void checkSignal(Probe baseline, Probe after, bool instrument)
{
    require(baseline.rms()>0.0001 && after.rms()>0.000001, "Unexpected silence");
    if (instrument)
        require(after.rms()<baseline.rms()*0.65, "Expected a quieter synth");
    else
        require(after.rms()>baseline.rms()*1.45, "Expected a louder low shelf");
}

void checkSuite(VST3PluginFormatHeadless& format, const PluginDescription& desc)
{
    Session r(format,desc);
    const auto synth = r.instrument;
    auto mainUid = findUid(synth ? "Baervaag":"Focusrite Red 2 EQ");
    auto otherUid = findUid(synth ? "Focusrite Red 2 EQ":"Baervaag");
    auto secondUid = findUid("FreeAMP");
    const String knob = synth ? "Volume" : "LowShelfGain";
    const double value = synth ? 0.16 : 0.8;
    const String label = "RackCheck";
    const String drive = "Drive";
    ScratchPreset scratch(r);

    require(r.render("empty").error()<1e-6,"Empty rack did not pass dry or silence");
    r.enable(true);
    r.send("label",1,label);
    require(r.status()["label"].toString()==label,"Label did not stick");
    r.send("load",1,otherUid,{},false);
    checkEmpty(r,1);
    r.send("load",1,"Invalid catalog UID",{},false);
    checkEmpty(r,1);
    auto oldRevision = r.status()["revision"].toString();
    r.send("load",1,mainUid);
    require(r.status()["revision"].toString()!=oldRevision,"Load did not advance revision");
    require(slot(r.status(),1)["uid"].toString()==mainUid, "Loaded wrong catalog class");
    auto original = double(parameter(r.status(),1,knob)["value"]);
    r.change(1,knob,0.45,false,oldRevision);
    r.change(1,knob,2.0,false);
    checkParameter(r,1,knob,original);
    var badBatch(new DynamicObject);
    badBatch.getDynamicObject()->setProperty(Identifier(parameter(r.status(),1,knob)["id"].toString()),0.25);
    badBatch.getDynamicObject()->setProperty("MissingParameter",0.2);
    r.send("set",1,{},badBatch,false);
    checkParameter(r,1,knob,original);

    auto before = r.render("initial");
    r.change(1,knob,value);
    checkParameter(r,1,knob,value);
    checkSignal(before,r.render("modified"),synth);
    r.send("map",1,parameter(r.status(),1,knob)["id"].toString());
    r.automate(1,knob,float(original));
    auto baseline = r.render("host macro reset");
    r.automate(1,knob,float(value));
    checkSignal(baseline,r.render("host macro modified"),synth);
    r.send("bypass",1,true);
    require((bool)slot(r.status(),1)["bypass"], "Bypass flag missing");
    require(r.render("bypass").error()<1e-6,"Bypass signal did not pass dry or silence");
    r.send("bypass",1,false);
    r.send("load",2,secondUid);
    r.change(2,drive,0.38);
    checkParameter(r,2,drive,0.38);
    r.send("save",1,scratch.name);
    require(scratch.exists(),"Chain preset missing");
    const auto saved = r.snapshot();
    auto chain = r.render("two slots");
    require(chain.rms()>0.00001,"Chain silent");
    r.send("remove",2);
    checkEmpty(r,2);
    r.send("remove",1);
    checkEmpty(r,1);
    require(r.render("removed").error()<1e-6,"Remove did not restore clean pass-through or silence");
    r.send("recall",1,scratch.name);
    checkParameter(r,1,knob,value);
    checkParameter(r,2,drive,0.38);
    require(r.render("chain recall").rms()>0.00001,"Chain recall silent");

    // Host-state restoration must generate an independent, unlinked ID.
    Session second(format,desc,&saved);
    second.enable(true);
    checkParameter(second,1,knob,value);
    checkParameter(second,2,drive,0.38);
    auto restored = second.render("new host instance");
    require(restored.rms()>0.00001,"Host recall silent");
    require(std::abs(chain.rms()-restored.rms())<chain.rms()*0.25,"Host recall gain mismatch");
    second.automate(1,knob,float(original));
    checkParameter(r,1,knob,value);
    second.change(2,drive,0.9);
    checkParameter(second,2,drive,0.9);
    checkParameter(r,2,drive,0.38);
    second.enable(false);
    r.enable(false);
    logCheck("  Host-state bytes " + String(saved.getSize()));
}

void checkOne(VST3PluginFormatHeadless& format, const PluginDescription& desc, String name,
              String knob, double value)
{
    Session r(format,desc);
    const String uid = findUid(name);
    r.enable(true);
    r.send("load",1,uid);
    require(slot(r.status(),1)["uid"].toString()==uid,"Wrong class loaded");
    if (name=="UVI Player")
    {
        r.send("import",1,"DX Keys");
        MessageManager::getInstance()->runDispatchLoopUntil(1200);
    }
    if (name=="Addictive Keys") r.warmUp();
    auto baseline = r.render("initial");
    require(baseline.rms()>1e-6,"Unexpected initial silence");
    auto params = slot(r.status(),1)["parameters"];
    require(params.size()>0,"No controls exposed");
    logCheck("  " + String(params.size()) + " controls");
    if (knob.isEmpty())
    {
        for (int i=0;i<jmin(18,params.size());++i)
        {
            const auto& p = params[i];
            logCheck("    " + p["id"].toString() + "  " + p["name"].toString()+"  "
                     +p["value"].toString()+"  "+p["display"].toString());
        }
        require(baseline.rms()>1e-6,"Unexpected silence");
        return;
    }
    r.change(1,knob,value);
    checkParameter(r,1,knob,value);
    auto changed = r.render("modified");
    require(std::abs(changed.rms()-baseline.rms()) > 0.001,"Change did not affect RMS enough");
    MessageManager::getInstance()->runDispatchLoopUntil(1250);
    logCheck("    after 1.25 s " + parameter(r.status(),1,knob)["value"].toString());
    auto saved = r.snapshot();
    Session fresh(format,desc,&saved);
    fresh.enable(true);
    MessageManager::getInstance()->runDispatchLoopUntil(1250);
    if (name=="Addictive Keys") fresh.warmUp();
    auto recalled = fresh.render("host recall");
    checkParameter(fresh,1,knob,value);
    require(recalled.rms()>0.00001 && std::abs(recalled.rms()-changed.rms())<changed.rms()*0.25,
            "Recall changed gain too much");
}
}

#include "Print.inc"
int wmain(int argc,wchar_t** argv)
{
    try
    {
        bool listen = argc==4 && String(argv[2])=="--listen";
        bool batch = argc==4 && String(argv[2])=="--print";
        require(argc==2 || argc==3 || argc==5 || listen || batch, "Usage: RackCheck.exe path-to-rack.vst3 [catalog-name-or-id [knob value] | --listen seconds | --print job.json]");
        ScopedJuceInitialiser_GUI init;
        VST3PluginFormatHeadless format;
        auto path = File::getCurrentWorkingDirectory().getChildFile(String(argv[1]));
        OwnedArray<PluginDescription> types;
        format.findAllTypesForFile(types,path.getFullPathName());
        require(types.size()==1 && types[0]->name.startsWith("Duet Rack"),"Expected a single Duet Rack VST3");
        logCheck("Checking " + types[0]->name + " in test PID " + String(_getpid()));
        if (batch) printRack(format,*types[0],File(String(argv[3])));
        else if (listen) Session(format,*types[0]).listen(String(argv[3]).getIntValue());
        else if (argc==2) checkSuite(format,*types[0]);
        else checkOne(format,*types[0],argv[2],argc==5 ? String(argv[3]):String(),
                      argc==5 ? String(argv[4]).getDoubleValue() : 0.0);
        logCheck("PASS " + types[0]->name);
        return 0;
    }
    catch(const std::exception& e)
    {
        std::cerr << "FAIL " << e.what() << std::endl;
        return 1;
    }
}
