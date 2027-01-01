#pragma once
#include "Model.h"
#include <iterator>

// A struck / continuously excited modal layer. The parent voice supplies
// pitch, note lifetime, the final envelope, velocity gain and stereo filter.
namespace reson {

inline void add(std::vector<Spec>& list)
{
    list.insert(list.end(),{
        {"rsModel","Instrument","Acoustic",{"Felt piano","Stage tine","Nylon harp","Pizzicato",
            "Music box","Temple bell","Bowed silk","Reed flute","Hammer dulcimer","Glass bowls"}},
        {"rsLevel","Level","Acoustic","",0,1,0},
        {"rsTune","Tune","Acoustic","st",-36,36,0,1},
        {"rsFine","Fine","Acoustic","ct",-100,100,0,.1f},
        {"rsBright","Brightness","Acoustic","",0,1,.5f},
        {"rsStrike","Strike","Acoustic","",0,1,.45f},
        {"rsDecay","Ring","Acoustic","x",.15f,3,1,.01f,1},
        {"rsDamp","Damping","Acoustic","",0,1,.5f},
        {"rsBody","Body","Acoustic","",0,1,.45f},
        {"rsAir","Air","Acoustic","",0,1,.3f},
        {"rsWidth","Width","Acoustic","",0,1,.55f},
        {"rsPan","Pan","Acoustic","",-1,1,0}
    });
}

namespace detail {
inline constexpr float pi=3.14159265359f;
inline constexpr int stride=16;
inline constexpr int primary=12, count=primary+4;
inline float unit(float x) { return std::clamp(x,0.f,1.f); }

// Relative mode frequencies, strengths and body resonances are sound design
// choices. Strike, brightness and velocity alter the excited spectrum. Ring
// scales the nominal time for the fundamental to fall 60 dB at middle C.
using Spectrum=std::array<float,primary>;
inline constexpr Spectrum stringModes{1,2,3,4,5,6,7,8,9,10,11,12};
struct Instrument {
    Spectrum ratio, strength;
    float seconds, loss, stiffness, beating, noiseTime, noiseGain;
    float wood, bridge;
    bool sustained=false;
};
inline constexpr Instrument models[]={
    // Felted strings, plucked tines, nylon, damped pizzicato.
    {stringModes,{1,.86f,.48f,.32f,.205f,.082f,.042f,.078f,.127f,.09f,.074f,.041f},
        6.3f,.32f,.00022f,.00215f,.046f,.69f,174,937},
    {{1,2,3,4,5,6.267f,8,9.86f,12,14.4f,17.49f,26.21f},
        {1,.31f,.11f,.062f,.02f,.46f,.038f,.047f,.017f,.026f,.13f,.019f},
        7.2f,.65f,0,.00078f,.015f,.25f,420,2470},
    {stringModes,{1,.43f,.52f,.12f,.2f,.36f,.16f,.17f,.16f,.066f,.063f,.049f},
        3.9f,.23f,.000037f,.0011f,.021f,.47f,189,660},
    {stringModes,{.81f,.73f,.47f,.54f,.34f,.21f,.13f,.26f,.095f,.11f,.05f,.05f},
        1.06f,.38f,.000051f,.0016f,.034f,.66f,232,1028},
    // Toothed comb and temple bell.
    {{1,2.017f,3.18f,4.24f,5.44f,6.281f,7.12f,9.82f,13.27f,17.62f,22.57f,29.1f},
        {1,.12f,.048f,.077f,.042f,.57f,.03f,.058f,.17f,.035f,.04f,.025f},
        2.87f,.14f,0,.00092f,.017f,.72f,854,3520},
    {{1,1.999f,2.405f,3.022f,4.051f,4.84f,5.464f,6.33f,7.107f,9.03f,11.29f,13.42f},
        {1,.55f,.46f,.41f,.18f,.28f,.086f,.13f,.119f,.07f,.053f,.067f},
        8.9f,.26f,0,.0024f,.027f,.23f,512,2740},
    // Continuous bow and air column.
    {stringModes,{.74f,.58f,.55f,.31f,.29f,.25f,.34f,.2f,.17f,.16f,.14f,.13f},
        1,.17f,0,.0037f,.063f,.24f,471,2460,true},
    {stringModes,{1,.26f,.33f,.11f,.093f,.033f,.048f,.02f,.019f,.009f,.006f,.004f},
        1,.19f,0,.00068f,.043f,.49f,730,2870,true},
    // Paired wire strings and uneven glass rim.
    {stringModes,{.72f,.89f,.63f,.52f,.48f,.42f,.36f,.12f,.26f,.26f,.15f,.14f},
        4.94f,.12f,.000146f,.00328f,.021f,.59f,359,1610},
    {{1,2.687f,4.997f,7.81f,10.95f,14.69f,18.01f,20.49f,24.33f,26.57f,29.1f,31.6f},
        {1,.63f,.41f,.21f,.067f,.033f,.041f,.019f,.015f,.014f,.009f,.005f},
        10.7f,.19f,0,.00182f,.035f,.11f,634,1390}
};
struct Ramp {
    float value=0, step=0;
    void to(float target,bool first,float smoothing) {
        if(first || (target==0 && std::abs(value)<1.e-10f)) value=target;
        step=(target-value)*(smoothing/stride);
    }
    float tick() { return value+=step; }
};
struct Mode {
    uint32_t phase=0, step=0;
    float strength=1, side=0;
    Ramp gain;
};

// TPT band-pass, normalized at the resonant peak. Coefficients are constant
// for a particular instrument and host rate, even when playing a glissando.
struct Response {
    float g=0, k=0, scale=0;
    void set(float frequency,float rate,float damping) {
        g=std::tan(pi*std::min(.42f,frequency/rate));
        k=damping;
        scale=1.f/(1.f+g*(g+k));
    }
};
struct Filter {
    float s=0,t=0;
    void snap() {
        if(std::abs(s)+std::abs(t)<1.e-15f) s=t=0;
    }
    float tick(const Response& c,float x) {
        const float b=(s+c.g*(x-t))*c.scale;
        s=2*b-s;
        t+=2*c.g*b;
        return c.k*b;
    }
};
struct Sine {
    float data[2049]{};
    Sine() {
        for(int i=0;i<2048;i++) data[i]=std::sin(pi*i/1024.f);
    }
    float at(uint32_t p) const {
        const unsigned idx=p>>21;
        const float f=float(p&2097151u)*(1.f/2097152.f);
        return data[idx]+f*(data[idx+1]-data[idx]);
    }
};
} // namespace detail

struct Voice {
    std::array<detail::Mode,detail::count> modes{};
    detail::Ramp levelL, levelR, noise, stereo, body;
    detail::Filter wood,bridge,action;
    uint32_t random=0;
    float burst=1,low=0,high=0,vibrato=0,age=0,base=0;
    int shape=-1;
    float scatter() {
        random^=random<<13; random^=random>>17; random^=random<<5;
        return float(random>>8)*(1.f/8388608.f)-1.f;
    }
};

class Bank {
    struct Board { detail::Response wood,bridge; };
    std::array<Board,std::size(detail::models)> boards{};
    detail::Response action;
    const detail::Sine* sine=nullptr;
    float rate=44100, period=0, smooth=0, lowRate=0, highRate=0;
    int shape=0;
    float level=0, tune=1, bright=0, strike=0, ring=1, damping=0, body=0, air=0, width=0, pan=0;
public:
    void prepare(float sampleRate) {
        static const detail::Sine table;
        sine=&table;
        rate=std::max(8000.f,sampleRate);
        period=detail::stride/rate;
        smooth=-std::expm1(-period/.002f);
        lowRate=-std::expm1(-2*detail::pi*850.f/rate);
        highRate=-std::expm1(-2*detail::pi*6100.f/rate);
        action.set(94.f,rate,.14f);
        for(size_t i=0;i<boards.size();++i) {
            boards[i].wood.set(detail::models[i].wood,rate,.27f);
            boards[i].bridge.set(detail::models[i].bridge,rate,.36f);
        }
    }
    void set(const Values& x) {
        shape=std::clamp(int(x["rsModel"]),0,int(boards.size())-1);
        level=x["rsLevel"]; tune=std::exp2((x["rsTune"]+.01f*x["rsFine"])/12.f);
        bright=x["rsBright"]; strike=x["rsStrike"]; ring=std::max(.15f,x["rsDecay"]);
        damping=x["rsDamp"]; body=x["rsBody"]; air=x["rsAir"]; width=x["rsWidth"]; pan=x["rsPan"];
    }
    bool enabled() const { return level>0; }

    // Modulation offsets: level, brightness, strike and pan, in panel units.
    void update(Voice& v,float root,float seed,float velocity,float depth,const float* mods,bool first) const {
        using namespace detail;
        first=first || v.shape<0;
        const bool changed=shape!=v.shape;
        const auto& m=models[shape];
        if(first) v.random=0xc97f37b5u ^ uint32_t(unit(seed*.5f+.5f)*16777216.f);
        if(changed) {
            v.shape=shape;
            v.burst=1;
            v.age=0;
            v.low=v.high=0;
            v.wood={};v.bridge={};v.action={};
        }
        const float hit=unit(strike+mods[2]+.36f*(velocity-.72f)+.028f*seed);
        const float tilt=unit(bright+mods[1]+.24f*(velocity-.75f));
        const float spread=unit(width*depth);
        const float gain=unit(level+mods[0]);
        const float position=std::clamp(pan*depth+mods[3],-1.f,1.f);
        if(first) v.base=root*tune;
        else v.base+=(root*tune-v.base)*smooth;
        const float hz=std::max(1.f,v.base*rate);
        const float vibrato=std::sin(2*pi*v.vibrato);
        v.vibrato+=(5.11f+.57f*seed+.23f*v.scatter())*period;
        if(v.vibrato>1) v.vibrato-=1;
        // Breath takes a moment to stabilize. A struck string starts sharp
        // and relaxes as the initial displacement dies away.
        float bend=m.sustained ? -.013f*v.burst+unit((v.age-.07f)*3.f)*vibrato*(shape==6?.004f:.0022f) :
                                  v.burst*hit*hit*(shape==3?.009f:.002f);
        const float pitch=v.base*(1.f+bend);
        const float decay=6.907755f*period*std::clamp(std::sqrt(hz/261.63f),.51f,3.5f)/(ring*m.seconds);
        const float loss=m.loss*(.19f+3.24f*damping*damping);
        const float colour=std::exp2((tilt-.5f)*4.2f+(hit-.48f)*1.45f);
        static constexpr float doubling[]={1.25f,.38f,.47f,.63f,.48f,1.f,1.46f,.15f,1.58f,1.f};
        const float doublet=(.08f+body*.68f)*doubling[shape];
        const float attack=air*m.noiseGain*(.3f+hit*1.4f)*(v.burst+(m.sustained?.35f:0.f));
        v.noise.to(attack,first,smooth);
        v.body.to(body,first,smooth);
        v.stereo.to(spread,first,smooth);
        v.burst*=std::exp(-period/(m.noiseTime*std::sqrt(ring)));
        if(v.burst<1.e-9f) v.burst=0;
        if(std::abs(v.low)+std::abs(v.high)<1.e-15f) v.low=v.high=0;
        v.wood.snap();v.bridge.snap();v.action.snap();
        v.age=std::min(2.f,v.age+period);

        // Four split modes supply natural beating and stereo differences.
        // The main fundamental stays centered. Phase offsets drift a little
        // between attacks but repeat for each deterministic note seed.
        static constexpr float split[]={1.f,-.82f,.77f,-1.04f};
        static constexpr float field[]={0,.35f,-.41f,.66f,-.78f,-.26f,.82f,-.66f,.42f,-.9f,.47f,.51f,
                                        -.86f,.95f,.76f,-.55f};
        float energy=0;
        for(int i=0;i<count;++i) {
            auto& p=v.modes[i];
            const bool pair=i>=primary;
            const int j=pair ? i-primary : i;
            if(changed) {
                p.strength=1;
                p.side=field[i]*(.85f+.15f*v.scatter());
                if(first) {
                    const float phase=shape==0 ? .43f+.09f*v.scatter()+(pair?.11f:0.f) :
                                                 .5f+.28f*v.scatter()+(pair?.12f:0.f);
                    p.phase=uint32_t(phase*4294967296.f);
                }
            }
            const float ratio=m.ratio[j], overtone=ratio-1.f;
            float f=pitch*ratio*std::sqrt(1.f+m.stiffness*(ratio*ratio-1.f));
            if(pair) f*=1.f+m.beating*split[j]*(1.f+.18f*seed+.085f*vibrato);
            p.step=uint32_t(std::clamp(f,0.f,.49f)*4294967296.f);
            const float tiltGain=(1.f+overtone*colour)/(1.f+overtone);
            const float force=1.f+unit(overtone)*(.35f*std::cos(j*(.57f+hit*1.2f))+.14f*hit);
            // A bridge pluck excites considerably more high modes in its
            // first cycles. A felted hammer starts with the knock and takes
            // longer to feed energy into the lowest strings.
            float transient=1;
            if(shape==0) transient+=v.burst*(.34f*overtone*hit-.75f/ratio);
            if(shape==1) transient+=v.burst*.9f*hit*unit(overtone);
            if(shape==2 || shape==3)
                transient+=v.burst*hit*std::min(5.f,.73f*overtone);
            if(shape==9) transient-=.72f*v.burst;
            const float nominal=m.strength[j]*tiltGain*force*(pair?doublet:1.f)*unit((.47f-f)*13.f);
            const float target=nominal*transient;
            energy+=std::max(nominal*nominal,.72f*target*target);
            if(m.sustained) {
                const float breath=1.f+(.032f+.015f*j)*vibrato+.32f*v.scatter();
                p.strength+=(breath-p.strength)*(.093f+.04f*hit);
                p.gain.to(target*p.strength/(1.f+.095f*loss*overtone),first,smooth);
            } else if(p.strength>0) {
                p.gain.to(target*p.strength,first,smooth);
                const float fade=decay*(pair?.84f:1.f)*(1.f+loss*overtone*(1.f+.045f*overtone));
                p.strength*=std::exp(-fade);
                if(p.strength<1.e-8f) p.strength=0;
            } else p.gain.to(0,false,smooth);
        }
        const float scale=gain*.62f/std::sqrt(.38f+energy);
        v.levelL.to(scale*std::sqrt(1.f-position),first,smooth);
        v.levelR.to(scale*std::sqrt(1.f+position),first,smooth);
    }

    void render(Voice& v,float& left,float& right) const {
        if(v.shape<0) return;
        float mid=0, side=0;
        for(auto& p:v.modes) {
            const float sample=sine->at(p.phase)*p.gain.tick();
            p.phase+=p.step;
            mid+=sample;
            side+=sample*p.side;
        }
        const auto& board=boards[size_t(v.shape)];
        const float hit=v.scatter()*v.noise.tick();
        v.high+=highRate*(hit-v.high);
        v.low+=lowRate*(v.high-v.low);
        const bool felt=v.shape==0;
        const float box=mid+(felt?14.f:6.f)*v.high;
        const float wood=v.wood.tick(board.wood,box);
        const float bridge=v.bridge.tick(board.bridge,box);
        const float amount=v.body.tick();
        if(felt) {
            // A key-bed knock under the note, independent of string pitch.
            const float actionSound=v.action.tick(action,48.f*v.low);
            mid+=.66f*v.low+amount*(1.35f*wood+.29f*bridge+.92f*actionSound-.33f*mid);
        }
        else
            mid+=(v.high-v.low)+amount*(.64f*wood+.57f*bridge-.26f*mid);
        side=v.stereo.tick()*(side+.22f*amount*(bridge-wood));
        left+=(mid+side)*v.levelL.tick();
        right+=(mid-side)*v.levelR.tick();
    }
};
} // namespace reson
