#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <array>
#include <cmath>
#include <map>
#include <process.h>
#include <stdexcept>

namespace rack {
using namespace juce;
constexpr bool keys = JucePlugin_IsSynth != 0;
constexpr int count = 6;
constexpr int maxStateBytes = 128 * 1024 * 1024;
const String role = keys ? "instrument" : "effect";
const String letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
inline bool wantsKeys(int i) { return keys && i == 0; }
inline File root() { return File( SystemStats::getEnvironmentVariable("LOCALAPPDATA", File::getSpecialLocation(File::userApplicationDataDirectory).getFullPathName())).getChildFile("Duet Lab/Rack"); }
inline File presets() { return root().getChildFile("presets").getChildFile(role); }
inline void require(bool valid, String why) { if (!valid) throw std::runtime_error(why.toStdString()); }
inline String uid(const PluginDescription& d) { return d.createIdentifierString(); }
inline String keyName(const PluginDescription& d) {
    return d.name + (d.manufacturerName.containsIgnoreCase("waves") ? "  /  " + d.version : "");
}
inline std::vector<PluginDescription> inventory()
{
    std::vector<PluginDescription> list;
    auto file = root().getChildFile("catalog.xml");
    if (!file.existsAsFile() || file.getSize()>16*1024*1024) return list;
    auto xml = parseXML(file);
    if (!xml || !xml->hasTagName("CATALOG")) return list;
    const auto folder = File::getSpecialLocation(File::globalApplicationsDirectory).getChildFile("Common Files/VST3");
    for(auto* child : xml->getChildIterator())
    {
        PluginDescription d;
        if (!d.loadFromXml(*child) || d.pluginFormatName!="VST3" || d.name.startsWithIgnoreCase("Duet ") ||
            ! File::isAbsolutePath(d.fileOrIdentifier) || d.fileOrIdentifier.contains("..")) continue;
        const File path(d.fileOrIdentifier);
        if (!path.isAChildOf(folder) || !path.hasFileExtension("vst3") ||
            path.getFileName().startsWithIgnoreCase("Duet ")) continue;
        list.push_back(d);
    }
    std::sort(list.begin(),list.end(),[](auto& a,auto& b) { return keyName(a).compareNatural(keyName(b))<0; });
    return list;
}
inline File namedFile(String name)
{
    const StringArray reserved{"CON","AUX","NUL","PRN","COM1","COM2","COM3","COM4","COM5","COM6","COM7","COM8","COM9",
                               "LPT1","LPT2","LPT3","LPT4","LPT5","LPT6","LPT7","LPT8","LPT9"};
    require(name.isNotEmpty() && name==name.trim() && name.length()<=64 && name.containsOnly(letters+" _-")
            && !reserved.contains(name,true),"Name needs 1-64 letters, digits, spaces, dashes or underscores");
    return presets().getChildFile(name+".duetrack");
}

using Param = HostedAudioProcessorParameter;
struct Slot {
    String name, identifier, macroId, waveVersion;
    std::unique_ptr<XmlElement> missingControls;
    bool bypass = false;
    std::unique_ptr<AudioPluginInstance> child;
    MemoryBlock missingState;
    // Wrapper allocation is done before publication to the audio thread.
    AudioBuffer<float> scratch;
    MidiBuffer midi;
    Param* mapped = nullptr;
    float previous = 0;
    double tail = 0;
    bool resetMidi = false;
    ~Slot() { if(child) { child->setPlayHead(nullptr); child->releaseResources(); } }
    void prepare(double rate,int size,bool offline)
    {
        if (!child) return;
        child->setNonRealtime(offline);
        child->prepareToPlay(rate,size);
        scratch.setSize(jmax(2,child->getTotalNumInputChannels(),child->getTotalNumOutputChannels()),size);
        midi.ensureSize(16384);
        tail = child->getTailLengthSeconds();
    }
    std::vector<Param*> params() const
    {
        std::vector<Param*> list;
        if (child)
            for (int i=0;i<child->getParameters().size();++i)
            {
                auto* p=child->getHostedParameter(i);
                if(p && p->isAutomatable() && p!=child->getBypassParameter()) list.push_back(p);
            }
        return list;
    }
    Param* find(const String& id) const
    {
        for (auto* p : params()) if (p->getParameterID()==id) return p;
        return nullptr;
    }
    void process(AudioBuffer<float>& audio, MidiBuffer& notes, bool generator, AudioPlayHead* play, float macro)
    {
        if (!child || bypass) return;
        if (mapped && previous!=macro)
        {
            mapped->setValue(macro);
            previous=macro;
        }
        child->setPlayHead(play);
        const int samples=audio.getNumSamples(), capacity=scratch.getNumSamples();
        if (!capacity) return;
        for (int offset=0;offset<samples;offset+=capacity)
        {
            const int n = jmin(samples-offset,capacity);
            AudioBuffer<float> view(scratch.getArrayOfWritePointers(),scratch.getNumChannels(),n);
            view.clear();
            midi.clear();
            if (generator)
            {
                if (resetMidi)
                {
                    for(int ch=1;ch<=16;++ch) midi.addEvent(MidiMessage::allSoundOff(ch),0);
                    resetMidi=false;
                }
                midi.addEvents(notes,offset,n,-offset);
            }
            else if (child->getTotalNumInputChannels()==1)
            {
                view.copyFrom(0,0,audio.getReadPointer(0,offset),n,0.5f);
                view.addFrom(0,0,audio,1,offset,n,0.5f);
            }
            else
                for (int c=0;c<2;++c) view.copyFrom(c,0,audio,c,offset,n);

            child->processBlock(view,midi);
            for(int c=0;c<2;++c)
                audio.copyFrom(c,offset,view,jmin(c,child->getTotalNumOutputChannels()-1),0,n);
        }
    }
};
using Chain = std::array<std::unique_ptr<Slot>,count>;

struct ChildWindow final : DocumentWindow {
    ChildWindow(const String& name, AudioProcessorEditor* editor)
        : DocumentWindow(name,Colour(0xff191d23),DocumentWindow::closeButton)
    {
        setUsingNativeTitleBar(true);
        setResizable(editor->isResizable(),false);
        setContentOwned(editor,true);
        centreWithSize(getWidth(),getHeight());
        setVisible(true);
    }
    void closeButtonPressed() override { setVisible(false); }
};

struct Rack final : AudioProcessor, private Timer {
    static BusesProperties buses()
    {
        BusesProperties props;
        if (!keys) props.addBus(true,"Input",AudioChannelSet::stereo(),true);
        props.addBus(false,"Output",AudioChannelSet::stereo(),true);
        return props;
    }
    const String id=Uuid().toString();
    const File live=root().getChildFile("live");
    VST3PluginFormat format;
    Chain slots;
    std::array<AudioParameterFloat*,count> macros{};
    AudioParameterBool* link=nullptr;
    std::unique_ptr<ChildWindow> window;
    int openSlot=-1;
    uint64 rev=1, layoutGeneration=1;
    String label, status, lastPublished;
    bool linked=false, busy=false;
    int ticks=0;
    std::atomic<double> sr{44100}, tailSeconds{0};
    std::atomic<int> bs{512};
    std::atomic<float> peak{0};
    bool modified=false;
    File packet(String ext) const { return live.getChildFile(id+ext); }
    Rack() : AudioProcessor(buses())
    {
        for (int i=0;i<count;++i)
        {
            macros[i]=new AudioParameterFloat(ParameterID("macro"+String(i+1),1),"Slot "+String(i+1)+" Macro",0.f,1.f,0.f);
            addParameter(macros[i]);
        }
        link=new AudioParameterBool(ParameterID("link",1),"Link",false,AudioParameterBoolAttributes().withAutomatable(false));
        addParameter(link);
        live.createDirectory();
        startTimer(160);
    }
    ~Rack() override
    {
        stopTimer();
        closeWindow();
        for (String ext:{".cmd",".ack",".json"}) packet(ext).deleteFile();
    }
    const String getName() const override {return JucePlugin_Name;}
    bool acceptsMidi() const override {return true;}
    bool producesMidi() const override {return false;}
    double getTailLengthSeconds() const override {return tailSeconds.load();}
    int getNumPrograms() override {return 1;}
    int getCurrentProgram() override {return 0;}
    void setCurrentProgram(int) override {}
    const String getProgramName(int) override {return "Rack";}
    void changeProgramName(int,const String&) override {}
    bool hasEditor() const override {return true;}
    AudioProcessorEditor* createEditor() override;
    bool isBusesLayoutSupported(const BusesLayout& b) const override
    {
        return b.getMainOutputChannelSet()==AudioChannelSet::stereo()
            && (keys || b.getMainInputChannelSet()==AudioChannelSet::stereo());
    }
    void refreshLatency()
    {
        int latency=0;
        double tail=0;
        for(auto& s:slots)
            if(s && s->child && !s->bypass)
            {
                latency+=jmax(0,s->child->getLatencySamples());
                tail+=s->tail;
            }
        if(latency!=getLatencySamples()) setLatencySamples(latency);
        tailSeconds=tail;
    }
    void prepareToPlay(double rate,int size) override
    {
        MessageManagerLock lock;
        sr = rate>=8000 ? rate : 44100;
        bs = jmax(16,size);
        for(auto& s:slots) if(s) s->prepare(sr.load(),bs.load(),isNonRealtime());
        refreshLatency();
    }
    void releaseResources() override
    {
        const ScopedLock guard(getCallbackLock());
        for(auto& s:slots) if(s && s->child) s->child->releaseResources();
    }
    void reset() override
    {
        const ScopedLock guard(getCallbackLock());
        for(auto& s:slots) if(s && s->child) s->child->reset();
    }
    void processBlock(AudioBuffer<float>& audio, MidiBuffer& midi) override
    {
        ScopedNoDenormals denormals;
        if(keys) audio.clear();
        if(audio.getNumChannels()>=2 && audio.getNumSamples()>0)
        {
            for(int i=0;i<count;++i)
                if(auto* s=slots[i].get())
                    s->process(audio,midi,wantsKeys(i),getPlayHead(),macros[i]->get());
            peak.store(jmax(peak.load()*0.97f,audio.getMagnitude(0,audio.getNumSamples())));
        }
        midi.clear();
    }
    void closeWindow() { window.reset(); openSlot=-1; }
    void showWindow(int i)
    {
        require(slots[i] && slots[i]->child,"Choose a plug-in first");
        if(openSlot==i && window) { window->setVisible(true); window->toFront(true); return; }
        closeWindow();
        auto* ed=slots[i]->child->createEditorAndMakeActive();
        require(ed!=nullptr,"This plug-in has no native editor");
        window=std::make_unique<ChildWindow>(slots[i]->name+"   |   Duet Rack "+id.substring(0,6),ed);
        openSlot=i;
    }
    void changed(bool structure=false)
    {
        ++rev;
        if (structure) ++layoutGeneration;
        modified=true;
    }
    void setLabel(String text)
    {
        require(text.length()<=48 && !text.containsAnyOf("\r\n\t"),"Use a label of up to 48 characters");
        label=text; changed();
    }
    void setBypass(int i,bool value)
    {
        require(slots[i]!=nullptr,"Slot is empty");
        {
            const ScopedLock guard(getCallbackLock());
            slots[i]->bypass=value;
            slots[i]->resetMidi=true;
        }
        refreshLatency(); changed();
    }
    void setMap(int i,String paramId)
    {
        auto& s=slots[i];
        require(s && s->child,"Slot is empty or unavailable");
        auto* p=paramId.isEmpty()?nullptr:s->find(paramId);
        require(paramId.isEmpty() || p,"Unknown parameter for mapping");
        {
            const ScopedLock guard(getCallbackLock());
            s->mapped=nullptr;
        }
        s->macroId=paramId;
        if(p)
        {
            float value=p->getValue();
            macros[i]->setValueNotifyingHost(value);
            const ScopedLock guard(getCallbackLock());
            s->previous=value;
            s->mapped=p;
        }
        changed();
    }
    void adjust(int i, const std::map<String,float>& values)
    {
        auto& slot=slots[i];
        require(slot && slot->child && !values.empty(),"Choose a loaded slot and at least one control");
        std::vector<std::pair<Param*,float>> edits;
        for(auto& [k,v]:values)
        {
            auto* p=slot->find(k);
            require(p && v>=0.f && v<=1.f,"Unknown control or value outside 0 to 1");
            edits.emplace_back(p,v);
        }
        for(auto& [p,v]:edits)
        {
            p->beginChangeGesture(); p->setValueNotifyingHost(v); p->endChangeGesture();
            if(p==slot->mapped) macros[i]->setValueNotifyingHost(v);
        }
        changed();
    }
    #include "Persistence.inc"
    #include "Link.inc"
};
}
