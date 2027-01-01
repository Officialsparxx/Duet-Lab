#pragma once

#include "Model.h"

namespace wt {

inline void add(std::vector<Spec>& specs,int pair=0) {
    const char first=char('C'+2*pair);
    const char second=char(first+1);
    for (const bool c : {true, false}) {
        const std::string p = std::string("wt")+(c?first:second);
        const std::string page = std::string("Table ")+(c?first:second);
        specs.insert(specs.end(), {
            {p+"Wave","Table",page,{"Pure","Felt","Wire","Bow","Choir","Breath",
                "Haze","Pulse","Hollow","Brass","Rust","Prism"},c ? 4 : 0},
            {p+"Pos","Position",page,"",0,1,c ? .25f : 0.f},
            {p+"Level","Level",page,"",0,1,0},
            {p+"Pan","Pan",page,"",-1,1,0},
            {p+"Tune","Tune",page,"st",-36,36,0,1},
            {p+"Fine","Fine",page,"ct",-100,100,0,.1f},
            {p+"Ratio","Ratio",page,"x",.25f,12,1,.01f,2},
            {p+"Stack","Unison",page,{"Solo","2 voices","3 voices","5 voices"}},
            {p+"Detune","Detune",page,"ct",0,60,9,.1f},
            {p+"Spread","Spread",page,"",0,1,.73f},
            c ? Spec(p+"Route","Modulator",page,{"Off",std::string("FM ")+second,"FM A","FM B",
                                                   std::string("Ring ")+second,"Ring A","Ring B"})
              : Spec(p+"Route","Modulator",page,{"Off","FM A","FM B","Ring A","Ring B"}),
            {p+"Amount","Amount",page,"",0,1,0}
        });
    }
}

namespace detail {
constexpr float pi = 3.14159265359f;
constexpr int quantum = 16;
inline float mix(float a,float b,float t) { return a+(b-a)*t; }
inline float wrap(float x) { return x-std::floor(x); }
inline float unit(float x) { return std::clamp(x,0.f,1.f); }

// Build adjacent frames from the same partial phases, so moving slowly
// between positions doesn't cancel the root. Formant frequencies here are
// harmonic numbers, so the apparent size of a sound follows the keyboard.
inline float partial(int wave,int n,float t) {
    const float h=float(n);
    const float odd=(n&1)?1.f:0.f;
    auto peak=[h](float center,float width) {
        const float x=(h-center)/width;
        return std::exp(-.5f*x*x);
    };
    auto roll=[h](float width) { return std::exp(-(h-1)/width); };
    if (n==1) return 1;
    switch(wave) {
        case 0: // Organ drawbars, starting from a single sine.
            return t*(n==2?.43f:n==3?.29f:n==4?.21f*t:n==6?.17f*t:n==8?.13f*t:0.f);
        case 1: // Damped hammer and moving strike point.
            return (1.65f+.43f*t)*roll(2.5f+t*10)*std::sin(h*(.51f-.25f*t))/h;
        case 2:
            return (1.44f+peak(8+9*t,3))*std::sin(h*(.75f-.54f*t))*roll(8+32*t)/h;
        case 3:
            return (1.18f+.40f*std::cos(h*2.52f)+1.65f*peak(10+7*t,3.4f)+
                    .96f*peak(25+9*t,5.8f))*roll(9+50*t)/h;
        case 4: { // Rounded vowel through open to a high front vowel.
            const float wide=std::sin(pi*t);
            return .32f*roll(13)/h+.85f*peak(1.18f+2.65f*wide,.78f)+
                .57f*peak(3.35f+8.6f*t*t,1.16f)+.29f*peak(10.9f+3.5f*t,1.55f);
        }
        case 5:
            return (.24f+.56f*t)*roll(3.9f)/h+
                (.03f+.081f*t)*peak(6+12*t,2.1f+2*t)*(.7f+.3f*std::sin(h*4.9f));
        case 6:
            return (.17f+.45f*odd)*roll(5)/h+(.12f+.22f*t)*
                (peak(6+8*t,1.82f)+.47f*peak(12+16*t,3.f))*(.5f+.47f*std::cos(h*2.8f));
        case 7: {
            const float aperture=pi*(.49f-.435f*t);
            return std::sin(h*aperture)/(h*std::sin(aperture))*roll(68);
        }
        case 8:
            return (.12f+1.17f*odd)*(1+3.7f*peak(3+9*t,1.4f))*roll(6+21*t)/h;
        case 9:
            return (1.24f+peak(3+5*t,2)+2.42f*t*peak(8+12*t,5))*roll(2+20*t)/h;
        case 10:
            return (1.24f+.68f*std::cos(h*2.9f)+
                    4.7f*peak(6+23*t,2.52f))*roll(24+36*t)/h;
        default:
            return .34f*roll(4)/h+(.28f+.28f*t)*peak(4+5*t,.55f)+
                   .27f*peak(9+7*t,.8f)+.15f*peak(16+9*t,1.25f);
    }
}

struct Tables {
    static constexpr int size=1024, octaves=8, frames=9, count=12;
    using Cycle=std::array<float,size+1>;
    using Frame=std::array<Cycle,octaves>;
    std::array<std::array<Frame,frames>,count> sets;

    Tables() {
        std::array<float,size> sine{};
        for(int i=0;i<size;++i) sine[i]=std::sin(2*pi*i/size);
        for(int w=0;w<count;++w) for(int f=0;f<frames;++f) {
            Cycle sum{};
            auto& frame=sets[w][f];
            int h=1;
            float energy=0;
            for(int level=0;level<octaves;++level) {
                for(;h<=(1<<level);++h) {
                    const float gain=partial(w,h,float(f)/(frames-1));
                    if(std::abs(gain)<1.e-6f) continue;
                    energy+=gain*gain;
                    // Upper partials on the acoustic and airy tables have
                    // individual phases to avoid a sharp saw-like edge.
                    const int offset=(h==1 || w==0 || w==9 || w==10)? 0 :
                        w==7 ? size/4 : (h*h*47+h*w*83)&(size-1);
                    for(int k=0;k<size;++k) sum[k]+=gain*sine[(k*h+offset)&(size-1)];
                }
                const float scale=.93f/std::sqrt(energy);
                auto& cycle=frame[level];
                for(int k=0;k<size;++k) cycle[k]=sum[k]*scale;
                cycle[size]=cycle[0];
            }
        }
    }
    static const Tables& shared() {
        static const Tables tables;
        return tables;
    }
    // Fade partials away during the octave before they would fold.
    static float octave(float step) {
        int i=0;
        while(i<octaves-1 && step<.225f) { ++i; step*=2; }
        return i==0?0.f:float(i)-unit(step/.225f-1);
    }
    float read(int wave,float position,float band,float phase) const {
        const float x=phase*size;
        const int k=int(x)&(size-1);
        const float fraction=x-int(x);
        const int layer=std::min(int(band),octaves-2);
        const int f=std::min(int(position),frames-2);
        auto point=[&](const Cycle& cycle) { return mix(cycle[k],cycle[k+1],fraction); };
        auto at=[&](const Frame& frame) {
            return mix(point(frame[layer]),point(frame[layer+1]),band-layer);
        };
        return mix(at(sets[wave][f]),at(sets[wave][f+1]),position-f);
    }
};

struct Ramp {
    float value=0,delta=0;
    void to(float goal,float smooth) {
        if(smooth==1) { value=goal; delta=0; }
        else delta=(goal-value)*(smooth/quantum);
    }
    float tick() { return value+=delta; }
};
struct Lane {
    float phase=0;
    Ramp step,left,right;
};
struct Osc {
    Lane lane[5];
    int lanes=0,wave=0,oldWave=0;
    float change=1,phaseShift=0;
    Ramp pos,band,frequencyMod[3],ring[3],normal;
};
struct Config {
    int wave,stack,source;
    float pos,tune,level,pan,detune,spread,amount;
    bool ring;
};

// No std::string construction inside the audio callback.
template<size_t N>
inline float param(const Values& x,char letter,const char (&name)[N]) {
    char id[N+3]={'w','t',letter};
    std::memcpy(id+3,name,N);
    return x[id];
}
} // detail

struct Voice {
    detail::Osc osc[2];
    bool active=false;
};

class Bank {
    const detail::Tables* tables=nullptr;
    detail::Config config[2]{};
    float smooth=0,fade=0;
    float inputA=1,inputB=1;
public:
    void prepare(float rate) {
        tables=&detail::Tables::shared();
        smooth=-std::expm1(-detail::quantum/(rate*.0024f));
        fade=1.f/(rate*.006f);
    }
    void set(const Values& x,int pair=0) {
        constexpr int stacks[]={1,2,3,5};
        inputA=std::exp2((x["coarseA"]+x["fineA"]*.01f)/12);
        inputB=std::exp2((x["coarseB"]+x["fineB"]*.01f)/12);
        for(int i=0;i<2;++i) {
            auto& dst=config[i];
            const char letter=char('C'+pair*2+i);
            auto get=[&](const auto& name) { return detail::param(x,letter,name); };
            dst.wave=int(get("Wave"));
            dst.pos=get("Pos");
            dst.tune=get("Ratio")*std::exp2((get("Tune")+get("Fine")*.01f)/12);
            dst.level=get("Level");
            dst.pan=get("Pan");
            dst.stack=stacks[int(get("Stack"))];
            dst.detune=get("Detune");
            dst.spread=get("Spread");
            dst.amount=get("Amount");
            // Each pair can take A or B. Its second oscillator can also
            // feed its first for a chain with no instantaneous feedback.
            const int route=int(get("Route"));
            dst.ring=route>(i?2:3);
            dst.source=route?((route-1)%(i?2:3)+i):-1;
        }
    }
    bool enabled() const { return config[0].level>0 || config[1].level>0; }

    // Modulation inputs are position C/D, gain C/D, common modulation
    // amount, bipolar pan and pitch offsets C/D in semitones.
    void update(Voice& voice,float root,float seed,float width,const float* mods,bool first) const {
        using namespace detail;
        const float levels[]={unit(config[0].level+mods[2]),unit(config[1].level+mods[3])};
        if(!voice.active && !levels[0] && !levels[1]) return;
        const float freq[]={root*config[0].tune*std::exp2(mods[6]/12),
                            root*config[1].tune*std::exp2(mods[7]/12)};
        const float modFreq[]={freq[1],root*inputA,root*inputB};
        voice.active=false;
        for(int i=0;i<2;++i) {
            const auto& c=config[i];
            auto& osc=voice.osc[i];
            const bool start=osc.lanes==0;
            const float level=levels[i];
            const bool needed=level>0 || (i && voice.osc[0].lanes && (
                (config[0].source==0 && config[0].amount+mods[4]>0) ||
                voice.osc[0].frequencyMod[0].value>.00001f || voice.osc[0].ring[0].value>.00001f));
            if(!needed && start) continue;
            const float s=first?1.f:smooth;
            const float init=start?1.f:s;
            if(start) {
                osc.oldWave=osc.wave=c.wave;
                for(int k=1;k<5;++k)
                    osc.lane[k].phase=wrap(k*.618034f+seed*(i?.71f:.37f));
            } else if(c.wave!=osc.wave) {
                if(osc.change>=.5f) osc.oldWave=osc.wave;
                osc.wave=c.wave;
                osc.change=0;
            }
            const float rate=freq[i]*(1.f+.00062f*c.detune);
            const float audible=unit((.47f-rate)*20.f);
            osc.pos.to(unit(c.pos+mods[i])*(Tables::frames-1),init);
            const float amt=c.source<0 ? 0.f : unit(c.amount+mods[4]);
            const float mod=c.source<0 ? 0.f : modFreq[c.source];
            const float margin=std::max(0.f,.44f-rate-mod);
            const float index=c.ring?0.f:std::min(amt*(.28f+.65f*amt),
                margin/std::max(.001f,2*pi*mod));
            const float ring=c.ring?amt*unit(margin*20):0.f;
            for(int j=0;j<3;++j) {
                osc.frequencyMod[j].to(j==c.source?index:0.f,init);
                osc.ring[j].to(j==c.source?ring:0.f,init);
            }
            const float band=Tables::octave(rate+mod*(2*pi*index+ring));
            osc.band.to(band,init);
            osc.normal.to(audible/std::sqrt(float(c.stack)),init);
            const int old=osc.lanes;
            osc.lanes=needed?c.stack:0;
            for(int k=0;k<std::max(old,c.stack);++k) {
                auto& lane=osc.lane[k];
                constexpr float positions[]={0,-1,1,-.47f,.47f};
                const float side=c.stack==2 && k<2 ? (k?1.f:-1.f) : positions[k];
                const float pitch=freq[i]*std::exp2(side*c.detune/1200);
                lane.step.to(std::min(pitch,.49f),k>=old?1.f:s);
                const float pan=std::clamp((c.pan+side*c.spread)*width+mods[5],-1.f,1.f);
                const float amp=k<c.stack ? level : 0.f;
                lane.left.to(amp*std::sqrt(1-pan),s);
                lane.right.to(amp*std::sqrt(1+pan),s);
                if(k>=osc.lanes && lane.left.value+lane.right.value>.00001f)
                    osc.lanes=k+1;
            }
            voice.active|=osc.lanes>0;
        }
    }
    void render(Voice& voice,float a,float b,float& left,float& right) const {
        using namespace detail;
        float in[]={0,a,b};
        for(int i=1;i>=0;--i) {
            auto& osc=voice.osc[i];
            if(!osc.lanes) continue;
            float pm=0,scale=1;
            for(int j=i;j<3;++j) {
                pm+=osc.frequencyMod[j].tick()*in[j];
                scale+=osc.ring[j].tick()*(in[j]-1);
            }
            // Slew-limit large phase discontinuities from harmonically
            // rich FM sources in addition to reducing carrier bandwidth.
            osc.phaseShift+=std::clamp(.84f*(pm-osc.phaseShift),-.28f,.28f);
            const float pos=std::clamp(osc.pos.tick(),0.f,float(Tables::frames-1));
            const float band=std::clamp(osc.band.tick(),0.f,float(Tables::octaves-1));
            const float gain=osc.normal.tick()*scale;
            osc.change=std::min(1.f,osc.change+fade);
            for(int k=0;k<osc.lanes;++k) {
                auto& lane=osc.lane[k];
                const float phase=wrap(lane.phase+osc.phaseShift);
                lane.phase=wrap(lane.phase+lane.step.tick());
                float sample=tables->read(osc.wave,pos,band,phase);
                if(osc.change<1)
                    sample=mix(tables->read(osc.oldWave,pos,band,phase),sample,osc.change);
                sample*=gain;
                left+=sample*lane.left.tick();
                right+=sample*lane.right.tick();
                if(i) in[0]+=sample;
            }
        }
    }
};
} // wt
