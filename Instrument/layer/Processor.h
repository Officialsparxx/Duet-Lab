#pragma once
#include "Engine.h"

namespace carbon {
using namespace juce;
const Sampler& resources();

enum Param { Bass, Kick, Tune, Level, Texture, Body, Soften, Space, KickLevel, KickWidth,
             Gain, Release, Gate, Flip, Follow, Mono, NumParams };
struct Spec { const char* id; const char* title; float min, max, init, step; const char* unit; };
inline const Spec specs[] = {
    {"bass","808",0,13,0,1,""}, {"kick","Kick",0,6,0,1,""}, {"tune","Tuning",0,2,0,1,""},
    {"level","Bass level",0,100,100,1,"%"}, {"texture","Texture",0,100,0,1,"%"},
    {"body","Body",-6,6,0,.1f,"dB"}, {"soften","Soften",0,100,0,1,"%"},
    {"space","Duck",0,100,0,1,"%"}, {"kickLevel","Kick level",0,100,0,1,"%"},
    {"kickWidth","Kick width",0,100,0,1,"%"}, {"gain","Output",-24,0,-6,.1f,"dB"},
    {"release","Release",5,600,55,1,"ms"}, {"gate","Gate",0,1,0,1,""},
    {"flip","Flip",0,1,0,1,""}, {"follow","Follow",0,1,0,1,""}, {"mono","Mono",0,1,0,1,""}
};
static_assert(std::size(specs)==NumParams);
inline StringArray choices(int i) {
    if (i==Tune) return {"Original","Nearest C","Low C"};
    StringArray names;
    for(int n=0;n<(i==Bass?numBass:numKicks);n++)
        names.add(bank[(i==Bass?0:numBass)+n].name);
    return names;
}
inline AudioProcessorValueTreeState::ParameterLayout makeParams() {
    AudioProcessorValueTreeState::ParameterLayout result;
    for (int i=0;i<NumParams;++i) {
        auto& s=specs[i];
        ParameterID id{s.id,1};
        if (i<=Tune) result.add(std::make_unique<AudioParameterChoice>(id,s.title,choices(i),0));
        else if (i>=Gate) result.add(std::make_unique<AudioParameterBool>(id,s.title,false));
        else result.add(std::make_unique<AudioParameterFloat>(id,s.title,
            NormalisableRange<float>(s.min,s.max,s.step),s.init,AudioParameterFloatAttributes().withLabel(s.unit)));
    }
    return result;
}

struct Processor final : AudioProcessor, private Timer {
    AudioProcessorValueTreeState state{*this,nullptr,"Carbon",makeParams()};
    std::array<std::atomic<float>*,NumParams> raw{};
    Engine engine{resources()};
    std::atomic<int> trigger{0};
    std::atomic<float> peak{0};
    const String token=Uuid().toString().substring(0,10);
    bool linked=false;
    String notice,lastState;
    int ping=0;

    Processor() : AudioProcessor(BusesProperties().withOutput("Output",AudioChannelSet::stereo(),true)) {
        for(int i=0;i<NumParams;++i) raw[i]=state.getRawParameterValue(specs[i].id);
    }
    ~Processor() override { link(false); }
    float value(int i) const { return raw[i]->load(std::memory_order_relaxed); }
    Controls controls() const {
        Controls c;
        c.bass=int(value(Bass)); c.kick=int(value(Kick)); c.tune=int(value(Tune));
        c.level=value(Level); c.texture=value(Texture); c.body=value(Body);
        c.soften=value(Soften); c.space=value(Space); c.kickLevel=value(KickLevel);
        c.kickWidth=value(KickWidth); c.gain=value(Gain); c.release=value(Release);
        c.gate=value(Gate)>.5f; c.flip=value(Flip)>.5f; c.follow=value(Follow)>.5f; c.mono=value(Mono)>.5f;
        return c;
    }
    const String getName() const override {return "Duet Carbon";}
    bool acceptsMidi() const override {return true;}
    bool producesMidi() const override {return false;}
    bool isMidiEffect() const override {return false;}
    bool isBusesLayoutSupported(const BusesLayout& b) const override {
        return b.getMainInputChannelSet().isDisabled() &&
            (b.getMainOutputChannelSet()==AudioChannelSet::stereo() ||
             b.getMainOutputChannelSet()==AudioChannelSet::mono());
    }
    double getTailLengthSeconds() const override {return 12.;}
    int getNumPrograms() override {return 1;}
    int getCurrentProgram() override {return 0;}
    void setCurrentProgram(int) override {}
    const String getProgramName(int) override {return "Carbon";}
    void changeProgramName(int,const String&) override {}
    void prepareToPlay(double rate,int) override {engine.prepare(rate);peak=0;}
    void reset() override {engine.reset();peak=0;}
    void releaseResources() override {reset();trigger=0;}
    bool hasEditor() const override {return true;}
    AudioProcessorEditor* createEditor() override;
    void processBlock(AudioBuffer<float>& b,MidiBuffer& midi) override {
        ScopedNoDenormals denorm;
        b.clear();
        if (!b.getNumChannels()) {midi.clear();return;}
        engine.configure(controls());
        int request=trigger.exchange(0);
        if (request==1) engine.play(60,1);
        if (request==2) engine.handle(MidiMessage::allSoundOff(1));
        auto* l=b.getWritePointer(0);
        auto* r=b.getNumChannels()>1?b.getWritePointer(1):nullptr;
        int pos=0;
        float top=0;
        auto render=[&](int to) {
            for(;pos<to;++pos) {
                auto x=engine.frame();
                l[pos]=r?x.m+x.s:x.m;
                if (r) r[pos]=x.m-x.s;
                top=std::max(top,std::abs(x.m)+std::abs(x.s));
            }
        };
        for(const auto m:midi) {
            render(jlimit(pos,b.getNumSamples(),m.samplePosition));
            if (m.numBytes<=3) engine.handle(m.getMessage());
        }
        render(b.getNumSamples());
        midi.clear();
        peak.store(std::max(top,peak.load(std::memory_order_relaxed)),std::memory_order_relaxed);
    }
    void getStateInformation(MemoryBlock& b) override {
        if(auto xml=state.copyState().createXml()) copyXmlToBinary(*xml,b);
    }
    void setStateInformation(const void* data,int size) override {
        if(auto xml=getXmlFromBinary(data,size)) {
            auto tree=ValueTree::fromXml(*xml);
            if(tree.hasType("Carbon")) state.replaceState(tree);
        }
    }

    // Presets are data only. Partial edits can arrive only via an explicitly
    // enabled session mailbox. Invalid patches never alter any parameters.
    String snapshot() const {
        auto* obj=new DynamicObject;
        var patch(obj);
        obj->setProperty("format","DuetCarbon1");
        for(int i=0;i<NumParams;++i) {
            const float v=value(i);
            obj->setProperty(specs[i].id,std::round(v*10.)/10.);
        }
        return JSON::toString(patch);
    }
    bool load(const String& text,bool partial=false) {
        auto data=JSON::parse(text);
        auto* obj=data.getDynamicObject();
        if (!obj || obj->getProperty("format").toString()!="DuetCarbon1") return false;
        std::array<float,NumParams> vals{};
        int count=0;
        for(int i=0;i<NumParams;++i) {
            const auto& spec=specs[i];
            if (!obj->hasProperty(spec.id)) { vals[i]=partial?value(i):spec.init; continue; }
            const auto& v=obj->getProperty(spec.id);
            if (!(v.isDouble() || v.isInt() || v.isInt64())) return false;
            const double x=double(v);
            if(!std::isfinite(x) || x<spec.min || x>spec.max ||
                 (spec.step==1 && std::round(x)!=x)) return false;
            vals[i]=float(x); ++count;
        }
        if(count+1!=obj->getProperties().size()) return false;
        for(int i=0;i<NumParams;++i) {
            if (std::abs(value(i)-vals[i])<.0001f) continue;
            auto* p=state.getParameter(specs[i].id);
            p->beginChangeGesture();
            p->setValueNotifyingHost(p->convertTo0to1(vals[i]));
            p->endChangeGesture();
        }
        return true;
    }
    static File folder() {
        return File::getSpecialLocation(File::userApplicationDataDirectory).getChildFile("Duet Lab/Carbon");
    }
    File packet(String tag) const {return folder().getChildFile("Links/"+token+"."+tag+".json");}
    void link(bool enable) {
        stopTimer();
        if(linked) packet("state").deleteFile();
        linked=false;
        if(!enable) return;
        if(packet("state").getParentDirectory().createDirectory().failed() ||
           packet("set").exists() || packet("load").exists()) {
            notice="Link folder unavailable";return;
        }
        linked=true; lastState.clear(); ping=0;
        startTimer(300);
        timerCallback();
    }
    void timerCallback() override {
        if (!linked) return;
        for(auto kind:{"load","set"}) {
            const auto file=packet(kind);
            if (!file.existsAsFile()) continue;
            const String data=file.getSize()<=16384?file.loadFileAsString():String();
            if (!file.deleteFile()) {link(false);notice="Link stopped";return;}
            notice=load(data,String(kind)=="set")?"Linked edit applied":"Invalid linked edit";
        }
        auto file=packet("state");
        auto text=snapshot();
        if (lastState!=text || !file.existsAsFile()) {
            if (!file.replaceWithText(text)) {link(false);notice="Link stopped";return;}
            lastState=text; ping=0;
        } else if(++ping==10) {
            file.setLastModificationTime(Time::getCurrentTime());
            ping=0;
        }
    }
};
} // namespace carbon
