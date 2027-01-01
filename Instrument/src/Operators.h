#pragma once

#include "Model.h"

namespace ops {

inline void add(std::vector<Spec>& specs) {
    for(int i=1;i<=4;++i) {
        const auto id="op"+std::to_string(i);
        const auto page="FM "+std::to_string(i);
        specs.insert(specs.end(),{
            {id+"Wave","Wave",page,{"Sine","Tine","Reed","Brass"}},
            {id+"Ratio","Ratio",page,"x",.25f,16,1,.01f,2},
            {id+"Tune","Tune",page,"st",-36,36,0,1},
            {id+"Fine","Fine",page,"ct",-100,100,0,.1f},
            {id+"Level","Output",page,"",0,1,0},
            {id+"Pan","Pan",page,"",-1,1,0},
            {id+"Source","FM from",page,{"Off","Op 1","Op 2","Op 3","Op 4"}},
            {id+"Index","Index",page,"",0,1,0},
            {id+"Attack","Attack",page,"ms",1,8000,2,1,130},
            {id+"Decay","Decay",page,"ms",5,9000,550,1,400},
            {id+"Sustain","Sustain",page,"",0,1,1},
            {id+"Release","Release",page,"ms",5,14000,500,1,550}
        });
    }
    specs.insert(specs.end(),{
        {"addLevel","Level","Additive","",0,1,0},
        {"addPan","Pan","Additive","",-1,1,0},
        {"addTune","Tune","Additive","st",-36,36,0,1},
        {"addFine","Fine","Additive","ct",-100,100,0,.1f},
        {"addTilt","Tilt","Additive","",-1,1,0},
        {"addStretch","Stretch","Additive","",-1,1,0},
        {"addSpread","Spread","Additive","",0,1,0},
        {"addPhase","Start","Additive",{"Aligned","Dispersed","Random"},1}
    });
    constexpr float initial[]={1,.42f,.24f,.15f,.09f,.06f,.04f,.025f};
    for(int i=1;i<=16;++i) {
        const auto h=std::to_string(i);
        specs.emplace_back("addH"+h,"Partial "+h,i<=4?"Additive":"Partials","",
                           0.f,1.f,i<=8?initial[i-1]:0.f);
    }
}

namespace detail {
constexpr int quantum=16;
constexpr float tau=6.28318530718f;
inline float unit(float x) { return std::clamp(x,0.f,1.f); }
inline float wrap(float x) { return x-std::floor(x); }
inline float rolloff(float step) { return unit((.47f-step)*12.5f); }
inline float tuned(float semitones,float cents) { return std::exp2((semitones+.01f*cents)/12.f); }

struct Sines {
    static constexpr int size=2048;
    float data[size+1]{};
    Sines() {
        for(int i=0;i<size;++i) data[i]=std::sin(tau*i/size);
    }
    float at(float phase) const {
        const float pos=phase*size;
        const int i=int(pos)&(size-1);
        return data[i]+(pos-int(pos))*(data[i+1]-data[i]);
    }
};

struct Ramp {
    float value=0,delta=0;
    void to(float dest,float amount) {
        if(amount>=1.f || (dest==0 && std::abs(value)<1.e-8f)) value=dest;
        delta=(dest-value)*(amount/quantum);
    }
    float tick() { return value+=delta; }
};

struct Tone {
    float phase=0;
    Ramp step,left,right;
    void gain(float level,float pan,float smooth) {
        pan=std::clamp(pan,-1.f,1.f);
        left.to(level*std::sqrt(1-pan),smooth);
        right.to(level*std::sqrt(1+pan),smooth);
    }
    bool fading() const { return left.value+right.value>1.e-6f; }
    void advance() {
        phase+=step.tick();
        if(phase>=1.f) phase-=1.f;
    }
};

struct Config {
    int source=-1,wave=0;
    float tune=1,output=0,pan=0,index=0;
    float attack=0,decay=0,sustain=1,release=0;
    bool feedback=false;
};
struct Operator {
    Tone tone;
    Ramp route[4],harmonics[3],band;
    float shift=0,envelope=0;
    bool rising=true;
    float tick(const Config& c,bool held) {
        if(!held) envelope-=c.release*envelope;
        else if(!rising) envelope+=c.decay*(c.sustain-envelope);
        else {
            envelope+=c.attack;
            if(envelope>=1) { envelope=1; rising=false; }
        }
        if(envelope<1.e-15f) envelope=0;
        return envelope;
    }
};
// Weights of harmonics 2, 3 and 4 relative to the fundamental. Bound
// the phase derivative by the sum of each partial's order times its gain.
struct Shape {
    float h[3];
    float slope() const { return 1+2*std::abs(h[0])+3*std::abs(h[1])+4*std::abs(h[2]); }
};
constexpr Shape shapes[]={{{0,0,0}},{{.06f,-.11f,.4f}},{{0,.48f,0}},{{.48f,.26f,.15f}}};

template<size_t N>
inline float parameter(const Values& x,int i,const char (&suffix)[N]) {
    char name[3+N]={'o','p',char('1'+i)};
    std::memcpy(name+3,suffix,N);
    return x[name];
}
} // detail

struct Voice {
    detail::Operator op[4];
    detail::Tone partial[16];
    float previous[4]{},source[4]{};
    bool active=false,fm=false,additive=false,held=false;
};

class Bank {
    const detail::Sines* sine=nullptr;
    detail::Config config[4]{};
    float rate=44100,smooth=0;
    float level=0,tune=1,pan=0,tilt=0,spread=0;
    float ratio[16]{},weight[16]{};
    int phase=0;
public:
    void prepare(float sampleRate) {
        static const detail::Sines table;
        sine=&table;
        rate=std::max(8000.f,sampleRate);
        smooth=-std::expm1(-detail::quantum/(rate*.0024f));
    }
    void set(const Values& x) {
        using namespace detail;
        for(int i=0;i<4;++i) {
            auto& c=config[i];
            auto get=[&](const auto& suffix) { return parameter(x,i,suffix); };
            c.wave=std::clamp(int(get("Wave")),0,3);
            c.tune=get("Ratio")*tuned(get("Tune"),get("Fine"));
            c.output=get("Level");
            c.pan=get("Pan");
            c.source=std::clamp(int(get("Source"))-1,-1,3);
            c.index=get("Index");
            c.attack=1000.f/(rate*std::max(1.f,get("Attack")));
            c.decay=-std::expm1(-4500.f/(rate*std::max(5.f,get("Decay"))));
            c.sustain=get("Sustain");
            c.release=-std::expm1(-7800.f/(rate*std::max(5.f,get("Release"))));
        }
        // Only links in cycles need the extra feedback index limit.
        for(int i=0;i<4;++i) {
            int j=config[i].source;
            for(int n=0;n<3 && j>=0 && j!=i;++n) j=config[j].source;
            config[i].feedback=j==i;
        }
        level=x["addLevel"];
        pan=x["addPan"];
        tune=tuned(x["addTune"],x["addFine"]);
        tilt=x["addTilt"];
        spread=x["addSpread"];
        phase=int(x["addPhase"]);
        const float stretch=x["addStretch"]*(.1f/225.f);
        for(int i=0;i<16;++i) {
            char id[]="addH10";
            if(i<9) { id[4]=char('1'+i); id[5]=0; }
            else id[5]=char('0'+i-9);
            weight[i]=x[id];
            // Tune the sixteenth partial by up to 120 cents, keeping H1 fixed.
            ratio[i]=(i+1)*(stretch==0?1.f:std::exp2(stretch*i*i));
        }
    }
    bool enabled() const {
        return level>0 || config[0].output>0 || config[1].output>0 ||
               config[2].output>0 || config[3].output>0;
    }
    // The parent also applies the main ADSR and velocity to the summed audio.
    // Modulation offsets are four outputs, global index, additive level and tilt.
    void update(Voice& v,float root,float seed,float velocity,float depth,float panMod,
                const float* mods,bool first,bool held) const {
        using namespace detail;
        const float gainSmooth=first?1.f:smooth;
        const bool startFm=first || !v.fm;
        const bool startAdd=first || !v.additive;
        v.held=held;
        v.fm=false;
        float output[4],freq[4];
        for(int i=0;i<4;++i) {
            output[i]=unit(config[i].output+mods[i]);
            freq[i]=std::clamp(root*config[i].tune,0.f,.49f);
            v.fm|=output[i]>0 || v.op[i].tone.fading();
        }
        if(v.fm) {
            const float init=startFm?1.f:smooth;
            for(int i=0;i<4;++i) {
                const auto& c=config[i];
                auto& o=v.op[i];
                o.tone.step.to(freq[i],init);
                o.tone.gain(output[i],c.pan*depth+panMod,gainSmooth);
                o.band.to(rolloff(freq[i]),init);
                float index=0,band=freq[i];
                if(c.source>=0) {
                    const float mod=freq[c.source];
                    const float slope=shapes[config[c.source].wave].slope();
                    const float amount=unit(c.index+mods[4]);
                    const float margin=std::max(0.f,.45f-freq[i]-mod);
                    // Keep the full knob travel useful on feedback paths.
                    const float range=c.feedback?.14f/slope:.17f+.86f*amount;
                    index=std::min(amount*range*(.75f+.25f*unit(velocity)),
                                   margin/std::max(.001f,tau*mod*slope));
                    band+=tau*mod*slope*index;
                }
                for(int j=0;j<4;++j) o.route[j].to(j==c.source?index:0.f,init);
                for(int h=0;h<3;++h)
                    o.harmonics[h].to(shapes[c.wave].h[h]*rolloff((h+2)*band),init);
            }
        }
        const float gain=unit(level+mods[5]);
        v.additive=gain>0;
        if(!startAdd) for(const auto& p:v.partial) v.additive|=p.fading();
        if(v.additive) {
            const float colour=std::clamp(tilt+mods[6],-1.f,1.f);
            float energy=0,gains[16];
            uint32_t rng=uint32_t(unit(seed*.5f+.5f)*16777216.f);
            for(int i=0;i<16;++i) {
                auto& p=v.partial[i];
                if(startAdd) {
                    rng=1664525u*rng+1013904223u;
                    p.phase=phase==2?float(rng>>8)*(1.f/16777216.f):
                            phase==1?wrap(i*(i+1)*(1.f/32.f)):0.f;
                }
                const float step=root*tune*ratio[i];
                p.step.to(std::clamp(step,0.f,.49f),startAdd?1.f:smooth);
                const float amp=weight[i]*(colour==0?1.f:std::pow(float(i+1),colour));
                energy+=amp*amp;
                gains[i]=amp*rolloff(step);
            }
            const float scale=gain/std::sqrt(std::max(1.f,energy));
            for(int i=0;i<16;++i) {
                const float side=(i&1?-1.f:1.f)*std::sqrt(i/15.f);
                v.partial[i].gain(gains[i]*scale,(pan+side*spread)*depth+panMod,gainSmooth);
            }
        }
        v.active=v.fm || v.additive;
    }
    void render(Voice& v,float& left,float& right) const {
        using namespace detail;
        if(v.fm) {
            float current[4];
            for(int i=0;i<4;++i) {
                auto& o=v.op[i];
                float target=0;
                for(int j=0;j<4;++j) target+=o.route[j].tick()*v.source[j];
                // Limit large phase jumps from a nested or changing FM route.
                const float limit=std::max(0.f,.47f-o.tone.step.value);
                o.shift+=std::clamp(target-o.shift,-limit,limit);
                const float ph=wrap(o.tone.phase+o.shift);
                const float s=sine->at(ph);
                const float c=2*sine->at(wrap(ph+.25f));
                const float h2=s*c;
                const float h3=s*(c*c-1);
                const float h4=h2*(c*c-2);
                const float sample=s+o.harmonics[0].tick()*h2+o.harmonics[1].tick()*h3+
                                     o.harmonics[2].tick()*h4;
                current[i]=sample*o.band.tick()*o.tick(config[i],v.held);
                left+=current[i]*o.tone.left.tick();
                right+=current[i]*o.tone.right.tick();
                o.tone.advance();
            }
            // Delayed, two-sample averaged sends make all routes independent
            // of evaluation order. Output level and pan never mute a modulator.
            for(int i=0;i<4;++i) {
                v.source[i]=.5f*(current[i]+v.previous[i]);
                v.previous[i]=current[i];
            }
        }
        if(v.additive) for(auto& p:v.partial) {
            const float sample=sine->at(p.phase);
            left+=sample*p.left.tick();
            right+=sample*p.right.tick();
            p.advance();
        }
    }
};
} // ops
