#pragma once
#include "Library.h"

namespace duet {
// Owned by Engine, allocated in prepare only. B is an independent instrument
// up to the point where the two dry stereo outputs enter the shared Space rack.
class DualEngine {
    Synth synth;
    Values settings{specs()};
    const std::vector<std::pair<size_t,size_t>>& mapping=dualSlots();
    mix_detail::Ramp gainA, gainB;
    int rampFrames;
    bool enabled=false;

    // Remember press order even while B is bypassed. This lets mono and
    // legato patches restore the most recent key, including pedal-held notes.
    struct Key { int note; float velocity; bool down; };
    std::array<Key,128> keys{};
    size_t count=0;
    float bendValue=0, pressureValue=0, wheelValue=0;
    bool pedal=false;

    void forget(int n,bool sustain) {
        for(size_t i=0;i<count;++i) if(keys[i].note==n) {
            if(sustain) keys[i].down=false;
            else {
                --count;
                for(;i<count;++i) keys[i]=keys[i+1];
            }
            return;
        }
    }
    void resume() {
        synth.bend(bendValue);
        synth.pressure(pressureValue);
        synth.wheel(wheelValue);
        synth.sustain(pedal);
        for(size_t i=0;i<count;++i) {
            const auto& k=keys[i];
            synth.noteOn(k.note,k.velocity);
            if(!k.down) synth.noteOff(k.note);
        }
    }
    bool running() const {
        return enabled || gainA.remaining || gainB.remaining;
    }
public:
    explicit DualEngine(double sr) : rampFrames(std::max(1,int(.008*sr))) {
        synth.prepare(sr);
        gainA.set(1,0);
    }
    void reset() {
        synth.reset();
        count=0;
        bendValue=pressureValue=wheelValue=0;
        pedal=enabled=false;
        gainA.set(1,0);
        gainB.set(0,0);
    }
    void attachMap(const multi::Bank* bank) {synth.attachMap(bank);}
    void clip(int i,cloud::Clip audio) {synth.clip(i,audio);}
    void align(bool playing,double ppq) {synth.align(playing,ppq);}
    int step() const {return running()?synth.step():-1;}
    bool hasVoices() const {return running() && synth.hasVoices();}

    void set(const Values& v,double bpm,const Synth& primary) {
        const bool wasRunning=running();
        enabled=v["dualOn"]>.5f;
        if(!enabled && !wasRunning) return;

        if(enabled) {
            for(const auto& [a,b]:mapping) settings.data[a]=v.data[b];
        }
        // Keep the last B parameters on fade-out, but refresh the current
        // grain file pointer if the host replaced its sample bank this block.
        synth.set(settings,bpm);
        if(!wasRunning) resume();

        const float a=enabled?v["dualA"]:1.f, b=enabled?v["dualB"]:0.f;
        if(a!=gainA.goal || b!=gainB.goal || !enabled) {
            const int ramp=primary.hasVoices() || synth.hasVoices()?rampFrames:0;
            gainA.set(a,ramp);
            gainB.set(b,ramp);
            if(!running()) synth.reset();
        }
    }
    void noteOn(int n,float velocity) {
        forget(n,false);
        keys[count++]={n,velocity,true};
        if(running()) synth.noteOn(n,velocity);
    }
    void noteOff(int n) {
        forget(n,pedal);
        if(running()) synth.noteOff(n);
    }
    void sustain(bool on) {
        if(!on && pedal) {
            size_t j=0;
            for(size_t i=0;i<count;++i) if(keys[i].down) keys[j++]=keys[i];
            count=j;
        }
        pedal=on;
        if(running()) synth.sustain(on);
    }
    void bend(float value) {bendValue=value; if(running()) synth.bend(value);}
    void pressure(float value) {pressureValue=value; if(running()) synth.pressure(value);}
    void wheel(float value) {wheelValue=value; if(running()) synth.wheel(value);}
    void mix(float& left,float& right) {
        if(!running()) return;
        float l,r;
        synth.frame(l,r);
        const float a=gainA.next(), b=gainB.next();
        left=a*left+b*l;
        right=a*right+b*r;
        if(!running()) synth.reset();
    }
};
}
