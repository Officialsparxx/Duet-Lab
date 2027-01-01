#pragma once
#include "Kit.h"

namespace duet {
// The sound indices stay identical to the embedded part of the Kit menu.
// The private external recording comes after those 50, with no Empty slot.
constexpr int externalShot=emptySound;
struct ShotFamily {int first; const char* label; const char* code;};
inline constexpr ShotFamily shotFamilies[]={
    {0,"808","CB"}, {14,"Kick","CK"}, {21,"Snare","CS"}, {28,"Hi-hat","CH"},
    {33,"Clap","CC"}, {37,"Rim","CR"}, {39,"Percussion","CP"}, {42,"Melodic","CM"}
};
inline ShotFamily familyOfShot(int i) {
    for(auto k=std::size(shotFamilies);k>0;--k)
        if(i>=shotFamilies[k-1].first) return shotFamilies[k-1];
    return shotFamilies[0];
}
inline std::string shotLabel(int i) {
    if(i==externalShot) return "Custom WAV";
    auto group=familyOfShot(i);
    return group.code+padNumber(i-group.first)+" "+kitClip(i).name;
}
inline Patch oneShotPreset(int i) {
    const std::string kind=i==externalShot?"One Shot":familyOfShot(i).label;
    return {kind+" / "+shotLabel(i),"One sample across the keyboard. Play MIDI 60 to hear the original pitch.",
        {{"osOn",1},{"osSample",float(i)},{"role",2},{"output",-6}}};
}
inline void addShots(std::vector<Spec>& out) {
    constexpr auto page="One Shot";
    out.push_back({"osOn","Source",page,{"Off","On"}});
    Spec sample("osSample","Sample",page,"",0,externalShot,21,1);
    for(int i=0;i<=externalShot;i++) sample.choices.push_back(shotLabel(i));
    out.push_back(std::move(sample));
    out.insert(out.end(),{
        {"osPunch","Punch",page,"dB",-12,9,0,.1f},
        {"osBody","Body",page,"dB",-9,9,0,.1f},
        {"osTone","Tone",page,"dB",-10,10,0,.1f},
        {"osTail","Tail",page,"%",-100,100,0,1},
        {"osTune","Tune",page,"st",-24,24,0,1},
        {"osFine","Fine",page,"ct",-100,100,0,1},
        {"osStart","Start",page,"%",0,95,0,.1f,10},
        {"osFocus","Focus",page,"Hz",0,10000,0,1,650},
        {"osDrive","Drive",page,"%",0,100,0,1},
        {"osWidth","Width",page,"%",0,200,100,1},
        {"osPlay","Playback",page,{"Poly","Cut self","Gate","Mono gate"}},
        {"osRelease","Release",page,"ms",5,600,55,1,90},
        {"osReverse","Reverse",page,{"Off","On"}}
    });
}

// Body centers and approximate time to 90% of recorded energy, in milliseconds.
// The envelope follows the recording's speed. A 50 ms hat and a long snare
// use quite different time windows even at the same knob setting.
struct HitProfile {float center, decay;};
inline constexpr HitProfile hitProfiles[]={
    {99,310},{98,860},{98,713},{124,1968},{131,558},{130,309},{165,822},
    {98,855},{147,799},{133,221},{98,360},{98,890},{124,2022},{165,797},
    {65,103},{72,98},{68,148},{62,118},{70,147},{90,64},{60,136},
    {315,47},{285,24},{291,19},{357,49},{192,24},{607,19},{247,30},
    {7423,16},{7611,25},{7407,112},{7471,317},{5677,31},
    {1099,58},{687,73},{1094,49},{831,66},{359,22},{304,10},
    {591,42},{823,211},{787,15},{619,1087},{462,1297},{142,215},
    {125,186},{165,778},{196,956},{523,405},{311,3766},{300,120}
};
static_assert(std::size(hitProfiles)==externalShot+1);

inline HitProfile strikeProfile(int i) {
    const auto& x=sessions::library[i];
    return {float(x.center),float(x.decay)};
}
struct ShotEQ : carbon::Biquad {
    void peak(double hz,double db,double rate) {
        if(std::abs(db)<1.e-6) {b0=1; b1=b2=a1=a2=0;return;}
        double w=2*carbon::pi*hz/rate;
        double gain=std::pow(10.,db/40.), alpha=std::sin(w)/(2*1.08);
        const double norm=1./(1.+alpha/gain);
        b0=(1.+alpha*gain)*norm; b1=a1=-2*std::cos(w)*norm;
        b2=(1.-alpha*gain)*norm; a2=(1.-alpha/gain)*norm;
    }
};

class OneShotEngine {
    struct Strike {
        const float* samples=nullptr;
        carbon::Sample clip{};
        int note=0, band=0;
        unsigned source=0;
        bool reverse=false, centerOnly=false, gated=false;
        double pos=0, step=1, base=1, sr=48000;
        float level=0, fade=0, attack=1, rise=0;
        float fast=1,slow=1,fastRate=1,slowRate=1;
        float punch=0,tail=0,trim=1,trimRate=1;
        uint64_t order=0;
        void speed(double ratio) {
            step=std::clamp(base*ratio,.0625,16.);
            band=carbon::Sampler::bandFor(step);
        }
        void stop(double samplesToFade) {
            fade=std::max(fade,float(level/std::max(1.,samplesToFade)));
        }
    };
    using Ramp=juce::SmoothedValue<float>;
    Ramp body,tone,focus,width,drive,brightness;
    ShotEQ bell[2];
    carbon::Biquad shelf[2],air;
    std::array<float,4096> taps{};
    std::array<Strike,32> voices{};
    const carbon::Sampler* sampler=nullptr;
    const float* extra=nullptr;
    const Imported* wave=nullptr;
    double rate=48000,bend=1,ratio=1;
    Strike* lead=nullptr;
    int leadSample=-1;
    uint64_t order=0;
    int sample=21,mode=0,active=0,tailLeft=0,tap=0,tap1=0,tap2=0,tick=0;
    float semi=0,start=0,punch=0,decay=0,release=55,previous[2]{},lastEQ[4]{};
    bool reverse=false,first=true;

    void aim(Ramp& r,float x) {
        if(first || !playing()) r.setCurrentAndTargetValue(x);
        else r.setTargetValue(x);
    }
    void updateEq(float f,float g,float h,float t) {
        if(f!=lastEQ[0] || g!=lastEQ[1]) {
            for(auto& q:bell) q.peak(f,g,rate);
            lastEQ[0]=f; lastEQ[1]=g;
        }
        if(h!=lastEQ[2] || t!=lastEQ[3]) {
            for(auto& q:shelf) q.shelf(h,rate,t,true);
            lastEQ[2]=h; lastEQ[3]=t;
        }
    }
    // Average the soft clipping curve over the input interval. Only add
    // its nonlinear residual, so the dry sound has no delay or HF roll-off.
    static float saturate(float x,float& last,float amount) {
        const float y=last;last=x;
        if(amount<=0) return x;
        float k=1.6f+34*amount*amount;
        float wet=(x+y)/(std::sqrt(1+k*x*x)+std::sqrt(1+k*y*y));
        return x+amount*(wet*(1+.48f*amount)-.5f*(x+y));
    }
    void clearEffects() {
        for(auto& q:bell) q.clear();
        for(auto& q:shelf) q.clear();
        previous[0]=previous[1]=0;
        air.clear();taps.fill(0);tap=tick=0;
    }
public:
    void prepare(double sr) {
        sampler=&carbon::resources();extra=carbon::kitFrames();rate=sr;
        tap1=std::clamp(int(rate*.00273),1,4095); tap2=std::clamp(int(rate*.00619),1,4095);
        air.highpass(std::min(850.,rate*.25),rate,.707);
        for(auto* r:{&body,&tone,&focus,&width,&drive,&brightness}) r->reset(sr,.009);
        reset();
    }
    void reset() {
        for(auto& v:voices) v.samples=nullptr;
        first=true;active=tailLeft=0;bend=ratio=1;lead=nullptr;
        clearEffects();lastEQ[0]=lastEQ[2]=-1;
    }
    void attach(const CustomBank& files) {
        if(wave!=files[shotSlot].get()) {reset();wave=files[shotSlot].get();}
    }
    bool playing() const {return active>0 || tailLeft>0;}
    void set(const Values& v) {
        sample=int(v["osSample"]);mode=int(v["osPlay"]);
        semi=v["osTune"]+.01f*v["osFine"];start=.01f*v["osStart"];
        reverse=v["osReverse"]>.5f;release=v["osRelease"];
        punch=juce::Decibels::decibelsToGain(v["osPunch"])-1;
        decay=.01f*v["osTail"];
        const float center=v["osFocus"]?std::max(60.f,v["osFocus"]):sample==externalShot && wave && wave->strike>=0?
            strikeProfile(wave->strike).center:hitProfiles[sample].center;
        const float top=sample<14?540.f:sample<21?1900.f:sample>=28 && sample<33?8700.f:4100.f;
        aim(focus,std::min(center,float(rate*.44))); aim(brightness,std::min(top,float(rate*.45)));
        aim(body,v["osBody"]); aim(tone,v["osTone"]);
        aim(width,.01f*v["osWidth"]);aim(drive,.01f*v["osDrive"]);first=false;
    }
    void noteOn(int n,float vel,unsigned source,bool preview=false,bool exclusive=false) {
        if(!sampler || (sample==externalShot && !wave)) return;
        const bool custom=sample==externalShot;
        auto* data=custom?wave->samples.data():sample<21?sampler->frames:extra;
        if(!data) return;
        Strike* next=&voices.front();
        for(auto& v:voices) {
            if(v.samples && (exclusive || mode==1 || mode==3 || (v.gated && v.note==n && v.source==source))) v.stop(rate*.002);
            if(!v.samples || (next->samples && v.order<next->order)) next=&v;
        }
        if(!next->samples) ++active;
        auto& v=*next; v={};
        if(!preview) {lead=next;leadSample=sample;ratio=1;}
        else if(lead==next) lead=nullptr;
        v.samples=data;v.clip=custom?wave->clip:kitClip(sample);v.centerOnly=sample<21;
        v.note=n;v.source=source;v.gated=!preview && mode>=2;v.reverse=reverse;
        v.sr=custom?wave->rate:carbon::sourceRate;
        v.base=v.sr/rate*std::exp2((n-60+semi)/12.);
        v.speed(bend);v.level=vel;v.order=++order;
        v.pos=std::floor(start*(v.clip.length-1));
        if(v.pos>0) {v.attack=0;v.rise=float(1./(.0006*rate));}
        const double ms=!custom?hitProfiles[sample].decay:wave->strike>=0?strikeProfile(wave->strike).decay:
            std::clamp(320.*v.clip.length/v.sr,15.,320.);
        const double dt=1000*v.step/v.sr;
        v.fastRate=float(std::exp(-dt/std::clamp(ms*.15,2.,23.)));
        v.slowRate=float(std::exp(-dt/(.47*ms)));
        v.punch=punch;
        if(decay<0) v.trimRate=float(std::exp(-dt*4.5*decay*decay/ms));
        else v.tail=decay*2.2f;
    }
    bool tie(int n,unsigned source,double glideSamples) {
        if(!lead || !lead->samples || leadSample!=sample || lead->reverse!=reverse) return false;
        const double target=lead->sr/rate*std::exp2((n-60+semi)/12.);
        // Re-strike before the end of a short recording, still gliding from
        // the instantaneous previous pitch rather than dropping the note.
        if(lead->clip.length-lead->pos<std::max(lead->step,target*bend)*glideSamples) return false;
        lead->note=n; lead->source=source; lead->fade=0; lead->base=target;
        return true;
    }
    void retune(double value) {
        ratio=value;
        if(lead && lead->samples) lead->speed(bend*ratio);
    }
    void noteOff(int key,unsigned source) {
        for(auto& v:voices) if(v.samples && v.gated && key==v.note && source==v.source)
            v.stop(rate*.001*release);
    }
    void wheel(int position) {
        bend=std::exp2((position-8192)/(8192.*6));
        for(auto& v:voices) if(v.samples) v.speed(&v==lead?bend*ratio:bend);
    }
    void silence() {for(auto& v:voices) if(v.samples) v.stop(.003*rate);}
    double remainingSamples() const {
        double end=0;
        for(const auto& v:voices) if(v.samples) {
            double length=(v.clip.length-v.pos)/v.step;
            end=std::max(end,v.fade>0?std::min(length,double(v.level/v.fade)):length);
        }
        return end;
    }
    void frame(float& l,float& r) {
        if(!playing()) return;
        carbon::MS mix;
        for(auto& v:voices) if(v.samples) {
            auto x=sampler->readFrom(v.samples,v.clip,v.reverse?v.clip.length-1-v.pos:v.pos,v.band);
            if(v.centerOnly) x.s=0;
            float shape=v.trim*(1+v.punch*v.fast+v.tail*(1-v.slow));
            mix.add(x,v.level*v.attack*shape);
            v.fast*=v.fastRate;v.slow*=v.slowRate;v.trim*=v.trimRate;v.level-=v.fade;
            v.pos+=v.step;v.attack=std::min(1.f,v.attack+v.rise);
            if(v.pos>=v.clip.length || v.level<=0 || v.trim<1.e-7f) {v.samples=nullptr;--active;}
        }
        float f=focus.getNextValue(),g=body.getNextValue(),h=brightness.getNextValue(),t=tone.getNextValue();
        if(!tick) updateEq(f,g,h,t);
        tick=(tick+1)&15;
        float d=drive.getNextValue(),w=width.getNextValue();
        float a=saturate(shelf[0].sample(bell[0].sample(mix.m+mix.s)),previous[0],d);
        float b=saturate(shelf[1].sample(bell[1].sample(mix.m-mix.s)),previous[1],d);
        const float mid=.5f*(a+b);
        taps[tap]=air.sample(mid);
        if(w==1.f) {l+=a;r+=b;}
        else {
            float side=.5f*(a-b)*w;
            if(w>1) side+=(w-1)*(.24f*taps[(tap+4096-tap1)&4095]-.17f*taps[(tap+4096-tap2)&4095]);
            l+=mid+side;r+=mid-side;
        }
        tap=(tap+1)&4095;
        if(active) tailLeft=int(rate*.14);
        else if(tailLeft==0 || --tailLeft==0) clearEffects();
    }
};
} // namespace duet
