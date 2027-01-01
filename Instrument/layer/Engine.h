#pragma once
#include <juce_audio_utils/juce_audio_utils.h>
#include "Root.h"

namespace carbon {
constexpr double pi = juce::MathConstants<double>::pi;
constexpr double sourceRate = 48000;
constexpr int numBass = 14, numKicks = 7;
static_assert(std::size(bank) == numBass + numKicks);

struct MS {
    float m = 0, s = 0;
    void add(MS x, float g) { m += x.m*g; s += x.s*g; }
};

struct Controls {
    int bass=0, kick=0, tune=0;
    bool gate=false, flip=false, mono=false, follow=false;
    float level=100, texture=0, body=0, soften=0, space=0, kickLevel=0, kickWidth=0;
    float gain=-6, release=55;
};

// Shared immutable fractional-delay kernels. Reduce the cutoff when playing
// faster than the original, including when the host rate is below 48 kHz.
struct Sampler {
    static constexpr int taps=32, phases=256, bands=25;
    using Row = std::array<float,taps>;
    std::array<std::array<Row,phases+1>,bands> kernel{};
    const float* frames;
    explicit Sampler(const float* data) : frames(data) {
        for (int b=0;b<bands;++b) {
            const double cutoff = std::exp2(-b/6.);
            for (int p=0;p<=phases;++p) {
                auto& row=kernel[b][p];
                double sum=0;
                for (int i=0;i<taps;++i) {
                    const double x=i-(taps/2-1)-p/double(phases);
                    const double u=2*pi*x/taps;
                    const double window=.42+.5*std::cos(u)+.08*std::cos(2*u);
                    const double h=x==0 ? cutoff : std::sin(pi*x*cutoff)/(pi*x);
                    sum+=row[i]=float(window*h);
                }
                for (auto& f:row) f=float(f/sum);
            }
        }
    }
    MS read(const Sample& clip,double pos,int band) const noexcept {
        return readFrom(frames,clip,pos,band);
    }
    MS readFrom(const float* data,const Sample& clip,double pos,int band) const noexcept {
        if (!data || pos<0 || pos>=clip.length) return {};
        const auto* src=data+2*clip.start;
        const int base=int(pos);
        const double fraction=pos-base;
        if (fraction==0 && band==0) return {src[2*base],src[2*base+1]};
        const int first=base-taps/2+1;
        const auto& row=kernel[band][int(fraction*phases+.5)];
        MS out;
        for(int i=std::max(0,-first);i<std::min(taps,clip.length-first);++i) {
            const int j=2*(first+i);
            out.m+=src[j]*row[i]; out.s+=src[j+1]*row[i];
        }
        return out;
    }
    static int bandFor(double step) {
        return juce::jlimit(0,bands-1,int(std::ceil(6*std::log2(step)-1.e-9)));
    }
};

// Direct form I retains a transparent path at unity, even after a parameter ramp.
struct Biquad {
    double b0=1,b1=0,b2=0,a1=0,a2=0;
    double x1=0,x2=0,y1=0,y2=0;
    float sample(float x) {
        const double y=b0*x+b1*x1+b2*x2-a1*y1-a2*y2;
        x2=x1; x1=x; y2=y1; y1=y;
        return float(y);
    }
    void clear() { x1=x2=y1=y2=0; }
    void shelf(double freq,double rate,double db,bool high) {
        if (std::abs(db)<1e-6) { b0=1; b1=b2=a1=a2=0; return; }
        const double w=2*pi*freq/rate, a=std::pow(10.,db/40.);
        const double c=std::cos(w)*(high?1:-1), s=std::sin(w)*std::sqrt(2*a);
        const double k=a+1, l=a-1, sign=high?-1.:1.;
        const double norm=1./(k-l*c+s);
        b0=a*(k+l*c+s)*norm;
        b1=sign*2*a*(l+k*c)*norm;
        b2=a*(k+l*c-s)*norm;
        a1=-sign*2*(l-k*c)*norm;
        a2=(k-l*c-s)*norm;
    }
    void highpass(double freq,double rate,double q) {
        const double w=2*pi*freq/rate, c=std::cos(w), alpha=std::sin(w)/(2*q);
        b0=b2=.5*(1+c)/(1+alpha); b1=-2*b0;
        a1=-2*c/(1+alpha); a2=(1-alpha)/(1+alpha);
    }
};

struct Voice {
    int index=0, drum=numBass, note=-1, band=0, drumBand=0;
    double pos=0, drumPos=0, step=1, unbent=1, age=0, drumStep=1, fixedStep=1;
    bool follow=false;
    float velocity=0, env=0, fade=0;
    bool guarded=false;
    std::array<Biquad,4> guard;
    void pitch(double bend) {
        step=juce::jlimit(.0625,16.,unbent*bend);
        band=Sampler::bandFor(step);
        drumStep=follow?step:fixedStep;
        drumBand=Sampler::bandFor(drumStep);
    }
    void start(int key,float vel,const Controls& c,double rate,double bend) {
        note=key; velocity=vel; env=1; fade=0; pos=drumPos=age=0;
        index=c.bass; drum=numBass+c.kick;
        int delta=key-60+rootAtC(index,c.tune)-bank[index].root;
        unbent=sourceRate/rate*std::exp2(delta/12.);
        follow=c.follow; fixedStep=sourceRate/rate;
        pitch(bend);
        // At native pitch the source already has a high-pass at 201 Hz.
        // Protect the bottom again if transposition lowers that cutoff.
        guarded=delta<0;
        if (guarded) for(int i=0;i<4;++i) {
            guard[i].clear();
            guard[i].highpass(172,rate,.5/std::cos(pi*(2*i+1)/16));
        }
    }
    void release(double samples) { fade=std::max(fade,float(env/std::max(1.,samples))); }
};

class Engine {
    const Sampler& sampler;
    double rate=48000, bend=1, glideRatio=1;
    std::array<Voice,4> voices;
    int active=-1;
    using Ramp=juce::SmoothedValue<float>;
    Ramp level,texture,space,body,soften,kickLevel,kickWidth,volume,stereo;
    std::array<Biquad,2> low,high;
    int eqCounter=0, ring=0;
    float oldLow=1000,oldHigh=1000;
    bool first=true;
    Controls state;
    void aim(Ramp& r,float value) {
        if (first) r.setCurrentAndTargetValue(value);
        else r.setTargetValue(value);
    }
    void eq(float bottom,float top) {
        if (bottom!=oldLow) for (auto& f:low) f.shelf(92,rate,bottom,false);
        if (top!=oldHigh) for (auto& f:high) f.shelf(460,rate,top,true);
        oldLow=bottom; oldHigh=top;
    }
public:
    explicit Engine(const Sampler& s) : sampler(s) {}
    bool hasVoices() const noexcept {return active>=0 || ring>0;}
    double remainingSamples() const noexcept {
        double result=0;
        for(const auto& v:voices) if(v.note>=0) {
            double end=std::max((bank[v.index].length-v.pos)/v.step,(bank[v.drum].length-v.drumPos)/v.drumStep);
            if(v.fade>0) end=std::min(end,double(v.env/v.fade));
            result=std::max(result,end);
        }
        return result;
    }
    void prepare(double sr) {
        rate=sr;
        for (auto* r:{&level,&texture,&space,&body,&soften,&kickLevel,&kickWidth,&volume,&stereo})
            r->reset(rate,.012);
        reset();
    }
    void reset() {
        active=-1; bend=glideRatio=1; first=true; ring=eqCounter=0; oldLow=oldHigh=1000;
        for (auto& v:voices) v.note=-1;
        for (auto& f:low) f.clear();
        for (auto& f:high) f.clear();
    }
    void configure(const Controls& c) {
        state=c;
        aim(level,.01f*c.level); aim(texture,.01f*c.texture); aim(space,.01f*c.space);
        aim(body,c.body); aim(soften,-.12f*c.soften);
        aim(kickLevel,(c.flip?-.01f:.01f)*c.kickLevel);
        aim(kickWidth,.01f*c.kickWidth); aim(stereo,c.mono?0.f:1.f);
        aim(volume,juce::Decibels::decibelsToGain(c.gain));
        first=false;
    }
    void play(int key,float velocity) {
        int next=0;
        for (int i=0;i<int(voices.size());++i) {
            auto& v=voices[i];
            if (v.note<0) next=i;
            else {
                v.release(.004*rate);
                if (voices[next].note>=0 && v.env<voices[next].env) next=i;
            }
        }
        active=next; glideRatio=1; voices[next].start(key,velocity,state,rate,bend);
    }
    bool tie(int key,double glideSamples) {
        if(active<0) return false;
        auto& v=voices[active];
        if(v.note<0 || v.index!=state.bass) return false;
        const int delta=key-60+rootAtC(v.index,state.tune)-bank[v.index].root;
        const double target=sourceRate/rate*std::exp2(delta/12.);
        if(bank[v.index].length-v.pos<std::max(v.step,target*bend)*glideSamples) return false;
        v.note=key; v.unbent=target; v.fade=0;
        if(delta<0 && !v.guarded) {
            v.guarded=true;
            for(int i=0;i<4;++i) {
                v.guard[i].clear();
                v.guard[i].highpass(172,rate,.5/std::cos(pi*(2*i+1)/16));
            }
        }
        return true;
    }
    void retune(double ratio) {
        glideRatio=ratio;
        if(active>=0) voices[active].pitch(bend*glideRatio);
    }
    void handle(const juce::MidiMessage& m) {
        if (m.isNoteOn()) play(m.getNoteNumber(),m.getFloatVelocity());
        else if (m.isNoteOff() && state.gate && active>=0 && voices[active].note==m.getNoteNumber())
            voices[active].release(.001*state.release*rate);
        else if (m.isPitchWheel()) {
            bend=std::exp2((m.getPitchWheelValue()-8192)/(8192.*6));
            if (active>=0) voices[active].pitch(bend*glideRatio);
        } else if (m.isAllSoundOff() || m.isAllNotesOff()) {
            for (auto& v:voices) v.release(.004*rate);
        }
    }
    MS frame() {
        const float lev=level.getNextValue(), width=texture.getNextValue(), duck=space.getNextValue();
        const float k=kickLevel.getNextValue(), kw=kickWidth.getNextValue();
        const float bot=body.getNextValue(), top=soften.getNextValue();
        const float gain=volume.getNextValue(), side=stereo.getNextValue();
        if (active<0 && ring==0) return {};
        if (!eqCounter) eq(bot,top);
        eqCounter=(eqCounter+1)&15;
        MS bass, kick;
        bool live=false;
        for (auto& v:voices) {
            if (v.note<0) continue;
            MS src=sampler.read(bank[v.index],v.pos,v.band);
            if (v.guarded) for(auto& f:v.guard) src.s=f.sample(src.s);
            const float g=v.velocity*v.env;
            // Full duck holds for 14 ms, then eases into the 808 over 76 ms.
            const float r=juce::jlimit(0.f,1.f,float((v.age-.014)/.076));
            const float recover=r*r*(3-2*r);
            bass.add(src,g*(1-duck*(1-recover)));
            if (k!=0) kick.add(sampler.read(bank[v.drum],v.drumPos,v.drumBand),g*k);
            v.pos+=v.step; v.drumPos+=v.drumStep; v.age+=1/rate; v.env-=v.fade;
            if (v.env<=0 || (v.pos>=bank[v.index].length && v.drumPos>=bank[v.drum].length))
                v.note=-1;
            else live=true;
        }
        if (live) ring=int(rate*.15);
        else {
            active=-1;
            if (ring>0 && --ring==0) {
                for (auto& f:low) f.clear();
                for (auto& f:high) f.clear();
            }
        }
        const float m=high[0].sample(low[0].sample(bass.m))*lev;
        const float s=high[1].sample(low[1].sample(bass.s))*width*lev;
        return {gain*(m+kick.m),gain*side*(s+kw*kick.s)};
    }
};
} // namespace carbon
