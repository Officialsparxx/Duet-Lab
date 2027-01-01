#pragma once

#include "Model.h"
#include "Pulse.h"
#include "Operators.h"
#include "Multisample.h"
#include "Cloud.h"
#include "Wavetable.h"
#include "Resonator.h"
#include "StudioLayer.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

inline void addSynth(std::vector<Spec>& specs)
{
    auto add = [&specs](Spec s) { specs.push_back(std::move(s)); };
    const char* page = "Sources";
    for (bool a : {true, false})
    {
        add(Spec(a ? "waveA" : "waveB", a ? "Wave A" : "Wave B", page,
                 {"Sine", "Triangle", "Saw", "Pulse", "Reed", "Organ", "Vowel", "Metal"}, 2));
        add(Spec(a ? "morphA" : "morphB", a ? "Morph A" : "Morph B", page, "", 0, 1, a ? 0.f : .19f));
        add(Spec(a ? "coarseA" : "coarseB", a ? "Tune A" : "Tune B", page, "st", -36, 36, 0, 1));
        add(Spec(a ? "fineA" : "fineB", a ? "Fine A" : "Fine B", page, "ct", -100, 100, a ? 0.f : 6.f, .1f));
        add(Spec(a ? "levelA" : "levelB", a ? "Level A" : "Level B", page, "", 0, 1, a ? .8f : .58f));
        add(Spec(a ? "panA" : "panB", a ? "Pan A" : "Pan B", page, "", -1, 1, a ? -.16f : .16f));
    }

    page = "Voices";
    add(Spec("stack", "Unison", page, {"Solo","2 voices","3 voices","5 voices","7 voices"}));
    add(Spec("detune", "Detune", page, "ct", 0, 70, 9, .1f));
    add(Spec("spread", "Spread", page, "", 0, 1, .72f));
    add(Spec("drift", "Drift", page, "ct", 0, 20, 1.2f, .1f));
    add(Spec("phase", "Start", page, {"Random","Reset","Scatter"}));
    add(Spec("glide", "Glide", page, "ms", 0, 1800, 0, 1, 120));
    add(Spec("fm", "FM B > A", page, "", 0, 1, 0));
    add(Spec("sub", "Sub", page, "", 0, 1, .06f));
    add(Spec("noise", "Noise", page, "", 0, 1, 0));
    add(Spec("colour", "Noise tone", page, "", 0, 1, .5f));
    add(Spec("bendRange", "Bend range", page, "st", 1, 24, 2, 1));
    add(Spec("playMode", "Playing", page, {"Poly","Mono","Legato"}));

    page = "Contour";
    add(Spec("attack", "Attack", page, "ms", 1, 8000, 5, 1, 150));
    add(Spec("decay", "Decay", page, "ms", 5, 9000, 550, 1, 400));
    add(Spec("sustain", "Sustain", page, "", 0, 1, .85f));
    add(Spec("release", "Release", page, "ms", 5, 14000, 135, 1, 550));
    add(Spec("cutoff", "Cutoff", page, "Hz", 20, 20000, 14000, 1, 950));
    add(Spec("res", "Resonance", page, "", 0, 1, .14f));
    add(Spec("envA", "Mod attack", page, "ms", 1, 8000, 4, 1, 150));
    add(Spec("envD", "Mod decay", page, "ms", 5, 9000, 380, 1, 400));
    add(Spec("envS", "Mod sustain", page, "", 0, 1, .2f));
    add(Spec("envR", "Mod release", page, "ms", 5, 14000, 270, 1, 550));
    add(Spec("envAmt", "To cutoff", page, "oct", -8, 8, .5f, .01f));
    add(Spec("filter", "Filter", page, {"Low 12","Low 24","High 12","Band","Notch"}));

    page = "Motion";
    add(Spec("lfoShape", "LFO wave", page, {"Sine","Triangle","Rising","Falling","Square","Random"}));
    add(Spec("lfoRate", "Free rate", page, "Hz", .02f, 30, .47f, .01f, 2));
    add(Spec("sync", "LFO sync", page, {"Free","4 bars","2 bars","1 bar","1/2","1/4","1/8","1/16","1/8 T","1/8 D"}));
    const char* src[] = {"src1","src2","src3"};
    const char* dst[] = {"dst1","dst2","dst3"};
    const char* amt[] = {"amt1","amt2","amt3"};
    const int sources[] = {0,3,6}, targets[] = {2,1,4};
    const float amounts[] = {.06f,.45f,.12f};
    for (int i = 0; i < 3; ++i)
    {
        add(Spec(src[i], i == 0 ? "Source 1" : i == 1 ? "Source 2" : "Source 3", page,
                 {"LFO","Contour","Velocity","Wheel","Key","Random","Pressure"}, sources[i]));
        add(Spec(dst[i], i == 0 ? "Target 1" : i == 1 ? "Target 2" : "Target 3", page,
                 {"Pitch","Cutoff","Morph A","Morph B","FM","Level","Pan","Fine B","Resonance"}, targets[i]));
        add(Spec(amt[i], i == 0 ? "Amount 1" : i == 1 ? "Amount 2" : "Amount 3", page, "", -1, 1, amounts[i]));
    }
}

// One immutable table set is shared by every instance in a process. Construction
// runs during prepare, never inside a render call. Each successive level adds
// only one octave of partials. Both the pitch and morph dimensions interpolate.
namespace synth_detail
{
constexpr float pi = 3.14159265359f;
inline float unit(float v) { return std::clamp(v, 0.f, 1.f); }
inline float mix(float a, float b, float t) { return a + (b - a) * t; }
inline float wrap(float phase) { return phase - std::floor(phase); }

struct Tables
{
    static constexpr int length = 2048, maxLevel = 9;
    using Wave = std::array<float,length+1>;
    std::array<std::array<Wave, maxLevel+1>,16> data{};
    Wave sine{};

    // Harmonic amplitudes of each pair of morph endpoints. Pulse uses two
    // phase-shifted, band-limited saws so its duty cycle can move continuously.
    static float harmonic(int w, int n)
    {
        const float saw = 1.f/n;
        const bool odd = (n & 1) != 0;
        switch (w)
        {
            case 0: return n == 1 ? 1.f : 0.f;
            case 1: return n == 1 ? .79f : n == 3 ? .52f : n == 5 ? .32f : n == 7 ? .13f : 0.f;
            case 2: return odd ? (n % 4 == 1 ? 1.f : -1.f)*saw*saw : 0.f;
            case 3: return n == 1 ? .87f : (odd ? -.84f : 1.28f) * saw*saw;
            case 4: return .8f*saw;
            case 5: return (odd ? .34f : 1.5f)*saw;
            case 8: return (odd ? .86f : .07f)*saw*(n >= 5 && n <= 9 ? 1.65f : 1.f);
            case 9: return (odd ? .65f : .44f)*saw*(n >= 7 && n <= 12 ? 3.2f : 1.f);
            case 10: return n == 1 ? .83f : n == 2 ? .44f : n == 3 ? .25f : n == 4 ? .14f : n == 6 ? .08f : 0.f;
            case 11: return n == 1 ? .67f : n == 2 ? .38f : n == 4 ? .43f : n == 8 ? .32f : n == 12 ? .27f : 0.f;
            case 12: return n == 1 ? .56f : n == 2 ? .29f : n == 3 ? .52f : n == 4 ? .26f :
                            n == 7 ? .31f : n == 8 ? .28f : n == 9 ? .18f : n == 15 ? .1f : 0.f;
            case 13: return n == 1 ? .61f : n == 2 ? .46f : n == 11 ? .11f : n == 12 ? .33f :
                            n == 13 ? .34f : n == 14 ? .24f : n == 17 ? .15f : n == 18 ? .13f : 0.f;
            case 14: return n == 1 ? .68f : n == 3 ? .52f : n == 7 ? .38f : n == 11 ? -.29f : n == 19 ? .14f : 0.f;
            case 15: return n == 1 ? .53f : n == 4 ? .5f : n == 9 ? -.42f : n == 16 ? .29f : n == 25 ? -.2f : 0.f;
            default: return 0;
        }
    }

    Tables()
    {
        for (int i = 0; i < length; ++i)
            sine[i] = std::sin(2*pi*i/length);
        for (int w = 0; w < 16; ++w)
        {
            Wave sum{};
            int n = 1;
            for (int level = 0; level <= maxLevel; ++level)
            {
                for (; n <= (1 << level); ++n)
                {
                    float gain = harmonic(w,n);
                    if (gain != 0.f)
                        for (int j = 0; j < length; ++j)
                            sum[j] += gain*sine[(n*j)&(length-1)];
                }
                data[w][level] = sum;
            }
        }
    }

    static const Tables& instance()
    {
        static const Tables tables;
        return tables;
    }

    static float at(const Wave& table, float x)
    {
        const float i = x*length;
        const int k = static_cast<int>(i) & (length - 1);
        return mix(table[k], table[k+1], i-static_cast<int>(i));
    }

    struct Band
    {
        int level = 0;
        float blend = 0, gain = 1;

        void update(float increment, float bandwidth)
        {
            level = 0;
            gain = unit((.49f-increment)*16.f);
            while (bandwidth <= .235f && level < maxLevel)
            {
                bandwidth *= 2;
                ++level;
            }
            blend = level == 0 ? 1.f : unit(2.f - bandwidth / .235f);
        }
    };

    float sample(int wave, float phase, float shape, const Band& b) const
    {
        auto read = [&](int w, float x)
        {
            const auto& layers = data[w];
            const float current = at(layers[b.level],x);
            if (b.blend >= 1) return current;
            return mix(at(layers[b.level-1],x), current, b.blend);
        };
        if (wave == 3)
        {
            const float shifted = phase + .5f - .42f*shape;
            return (read(4,phase) - read(4,shifted >= 1.f ? shifted-1.f : shifted))*(.55f + .22f*shape)*b.gain;
        }
        const float a = read(wave*2, phase);
        return (shape > 0 ? mix(a, read(wave*2+1,phase),shape) : a)*b.gain;
    }
};

struct EnvelopeTime
{
    float attack, decay, sustain, release;
    void set(float a, float d, float s, float r, float rate)
    {
        attack = 1000.f/(rate*a);
        decay = -std::expm1(-4500.f/(rate*d));
        sustain = s;
        release = -std::expm1(-7800.f/(rate*r));
    }
};

struct Envelope
{
    float value = 0;
    bool rising = true;
    float tick(const EnvelopeTime& t, bool held)
    {
        if (!held) value -= t.release*value;
        else if (!rising) value += t.decay*(t.sustain-value);
        else
        {
            value += t.attack;
            if (value >= 1.f) { value = 1.f; rising = false; }
        }
        return value;
    }
};

// Zero-delay-feedback state variable filter, using the trapezoidal integrator.
struct Filter
{
    float s1 = 0, s2 = 0;
    float tick(float x, float g, float k, float& band)
    {
        band = (s1 + g*(x-s2)) / (1.f + g*(g+k));
        const float low = s2 + g*band;
        s1 = 2.f*band - s1;
        s2 = 2.f*low - s2;
        return low;
    }
};

struct Ramp
{
    float value = 0, delta = 0;
    void to(float target, float rate, int frames)
    {
        if (rate >= 1.f) { value = target; delta = 0; }
        else delta = (target-value)*(rate/frames);
    }
    float tick() { value += delta; return value; }
};
} // namespace synth_detail

class Synth
{
    using Tables = synth_detail::Tables;
    using Envelope = synth_detail::Envelope;
    using Ramp = synth_detail::Ramp;
    static constexpr int quantum = 16;
    static constexpr int maxStack = 7;
    struct Lane
    {
        float phase[2]{};
        Ramp step[2], left[2], right[2];
    };
    struct Voice
    {
        int key = -1, counter = 0, stack = 0;
        bool sounding = false, down = false;
        uint64_t age = 0;
        float velocity = 0, pitch = 0, lastL = 0, lastR = 0;
        float seed = 0, lfo = 0, heldRandom = 0, driftPhase = 0;
        float subPhase = 0, noiseState = 0;
        Envelope amp, mod;
        ops::Voice operators;
        multi::Voice sample;
        Envelope extra;
        Envelope routed[8]{};
        wt::Voice tables[4];
        reson::Voice body;
        cloud::Voice grains;
        studio::Voice recording;
        double beat=0;
        float lfo2=0,ageSec=0,prev=0,next=0,step=0;
        uint32_t rng=1;
        int gateStep=0;
        bool rhythm=false;
        Lane lanes[maxStack];
        Tables::Band bands[2];
        Ramp morph[2], fm, subStep, level, g, k;
        synth_detail::Filter first[2], second[2];
    };
    struct Route { int source, target; float amount; };
    struct Osc { int wave; float morph, tune, gain, pan; };
    // A short crossfade for switched controls. Keep one transition in flight.
    struct Switch
    {
        int from = 0, to = 0;
        float progress = 1;
        void set(int next, bool initial)
        {
            if (initial) { from = to = next; progress = 1; }
            else if (next != to) { if (progress >= .5f) from = to; to = next; progress = 0; }
        }
        void tick(float step)
        {
            progress = std::min(progress+step,1.f);
            if (progress == 1) from = to;
        }
    };
    struct Key { uint64_t order = 0; float velocity = 0; };
    const Tables* tables = nullptr;
    std::array<Voice,16> voices{};
    std::array<Key,128> keys{};
    Osc osc[2]{};
    Route routes[3]{};
    struct EnvelopeRoute {
        int source=0, target=0, index=0, mode=0;
        float amount=0, curve=1;
        synth_detail::EnvelopeTime time{};
    };
    EnvelopeRoute matrix[8]{};
    int routeCount=0;
    wt::Bank wavetables[4];
    reson::Bank acoustic;
    cloud::Bank grain;
    studio::Bank studioBank;
    ops::Bank operators;
    multi::Player sampler;
    pulse::Grid grid;
    synth_detail::EnvelopeTime extraTime{};
    float width=1,macro[4]{},lfo2Delta=0,lfo2Phase=0,lfo2Fade=0,skew=.5f,envDelay=0,curve=1;
    int shape2=0;
    bool rhythmNeeded=false;
    synth_detail::EnvelopeTime ampTime{}, modTime{};
    int mode = 0, stack = 1, phase = 0, shape = 0, previousNote = -1;
    double bassRatio = 0;
    float rate = 44100, smoothing = 0, fade = 0, residueL = 0, residueR = 0;
    float lfoDelta = 0, bendAmount = 0, modWheel = 0, aftertouch = 0, bendRange = 2;
    float detune = 0, spread = 0, drift = 0, glide = 1, fm = 0, sub = 0, noise = 0;
    float colour = 0, cutoff = 0, res = 0, envAmt = 0, movement = 1, edge = 0;
    float drive = 0, dcL = 0, dcR = 0, dcRate = 0, noiseRate = 0;
    float driveTarget = 0, subTarget = 0, noiseTarget = 0, colourTarget = 0;
    float controlStep = 0, switchStep = 0;
    Switch filter, waveA, waveB;
    uint64_t count = 0;
    uint32_t randomState = 1;
    bool pedal = false, initial = true;

    float random()
    {
        randomState ^= randomState << 13;
        randomState ^= randomState >> 17;
        randomState ^= randomState << 5;
        return static_cast<float>(randomState >> 8) * (1.f / 16777216.f);
    }
    float bipolar() { return random()*2 - 1; }

    // Preserve continuity if a busy voice is stolen at a nonzero crossing.
    void retire(Voice& v)
    {
        residueL += v.lastL;
        residueR += v.lastR;
        v = Voice{};
    }

    Voice& nextVoice()
    {
        Voice* best = &voices[0];
        for (auto& v : voices)
        {
            if (v.key < 0) return v;
            if (v.sounding != best->sounding ? !v.sounding :
                v.sounding ? v.age < best->age : v.amp.value < best->amp.value)
                best = &v;
        }
        return *best;
    }

    void trigger(Voice& v, int key, float velocity)
    {
        const bool tied = mode == 2 && v.sounding;
        if (!tied)
        {
            const float from = v.key >= 0 && mode != 0 ? v.pitch :
                               static_cast<float>(previousNote < 0 ? key : previousNote);
            retire(v);
            v.pitch = glide >= 1.f ? static_cast<float>(key) : from;
            v.seed = bipolar();
            v.heldRandom = bipolar();
            v.driftPhase = random();
            for (int i = 0; i < maxStack; ++i)
                for (int j = 0; j < 2; ++j)
                    v.lanes[i].phase[j] = phase == 1 ? 0.f :
                                           phase == 2 ? synth_detail::wrap(i*.618034f + j*.25f) : random();
        }
        v.key = previousNote = key;
        v.age = keys[key].order;
        v.velocity = velocity;
        v.down = v.sounding = true;
    }

    float lfoValue(Voice& v)
    {
        const float p = v.lfo;
        v.lfo += lfoDelta;
        const float hold = v.heldRandom;
        if (v.lfo >= 1) { v.lfo -= 1; v.heldRandom = bipolar(); }
        switch (shape)
        {
            case 1: return 1 - 4*std::abs(p-.5f);
            case 2: return p*2 - 1;
            case 3: return 1 - p*2;
            case 4: return p < .5f ? 1.f : -1.f;
            case 5: return hold;
            default: return Tables::at(tables->sine,p);
        }
    }

    // Evaluate modulation at control rate. Linear ramps between updates avoid
    // a stair-step at the audio outputs, even with variable host block sizes.
    float secondLfo(Voice& v,bool first) const {
        if(first) {
            v.rng=1+uint32_t((v.seed+1)*100000);
            v.prev=v.seed;v.next=v.heldRandom;v.lfo2=lfo2Phase;
        }
        const float x=v.lfo2;
        const float p=x<skew?.5f*x/skew:1-.5f*(1-x)/(1-skew);
        float y;
        switch(shape2) {
            case 1: y=1-4*std::abs(p-.5f);break;
            case 2: y=p*2-1;break;
            case 3: y=1-p*2;break;
            case 4: y=p<.5f?1.f:-1.f;break;
            case 5: y=synth_detail::mix(v.prev,v.next,p*p*(3-2*p));break;
            case 6: y=v.prev;break;
            default:y=Tables::at(tables->sine,p);
        }
        v.lfo2+=lfo2Delta;
        if(v.lfo2>=1) {
            v.lfo2-=1;v.prev=v.next;v.rng=v.rng*1664525U+1013904223U;
            v.next=float(v.rng>>8)*(2.f/16777216)-1;
        }
        return y*(lfo2Fade>0?std::min(1.f,v.ageSec/lfo2Fade):1.f);
    }
    void update(Voice& v)
    {
        using namespace synth_detail;
        const bool first = v.stack == 0;
        const float smooth = first ? 1.f : smoothing;
        auto to = [&](Ramp& r, float target) { r.to(target,smooth,quantum); };
        const float lfo = lfoValue(v);
        const float keyTrack = std::clamp((v.key-60)/36.f,-1.f,1.f);
        const float source[] = { lfo*movement, v.mod.value, v.velocity, modWheel, keyTrack, v.seed, aftertouch };
        float mod[pulse::numTargets+8]{};
        for (const auto& route : routes)
            mod[route.target] += source[route.source]*route.amount;
        if(rhythmNeeded) {
            float fraction;
            v.gateStep=grid.step(grid.keySync?v.beat:grid.clock,fraction);
            const float target=fraction<grid.gate?grid.levels[v.gateStep]:0;
            v.step=v.rhythm?v.step+grid.slew*(target-v.step):target;
            v.rhythm=true;
        }
        v.beat+=grid.delta*quantum;
        if(routeCount) {
            const float value=v.ageSec>=envDelay?v.extra.tick(extraTime,v.sounding):0;
            const float more[]={secondLfo(v,first)*movement,std::pow(unit(value),curve),v.step,v.amp.value,
                macro[0],macro[1],macro[2],macro[3],Tables::at(tables->sine,v.driftPhase)};
            for(int i=0;i<routeCount;i++) {
                const auto& route=matrix[i];
                float intensity=route.source<7 ? source[route.source] : more[route.source-7];
                if(route.mode) {
                    auto& envelope=v.routed[route.index];
                    const float tick=unit(envelope.tick(route.time,v.sounding));
                    const float scale=route.curve==1.f ? tick : std::pow(tick,route.curve);
                    intensity=route.mode==1 ? scale : intensity*scale;
                }
                mod[route.target]+=intensity*route.amount;
            }
        }
        v.ageSec+=quantum/rate;
        const float sweep = std::max(0.f,movement-1.f)*lfo;
        to(v.morph[0], unit(osc[0].morph + mod[2] + sweep*.32f + edge*.34f));
        to(v.morph[1], unit(osc[1].morph + mod[3] - sweep*.23f + edge*.26f));
        to(v.level, (.12f + .88f*v.velocity)*std::clamp(1.f + mod[5],0.f,2.f)*(1+grid.depth*(v.step-1)));

        const float resonance = unit(res + mod[8]);
        const float octaves = mod[1]*5 + v.mod.value*envAmt + sweep*.56f;
        const float hz = std::clamp(cutoff*std::exp2(octaves), 15.f, rate*.43f);
        to(v.g,std::tan(pi*hz/rate));
        to(v.k,1.4142f - 1.31f*resonance);

        // A Carbon layer and its 808 must trace the same pitch contour.
        // Ordinary synth patches keep their original glide response.
        if (bassRatio>0 && mode!=0) v.pitch=float(v.key+12.*std::log2(bassRatio));
        else v.pitch += (v.key-v.pitch)*glide;
        v.driftPhase = wrap(v.driftPhase + (.21f + v.seed*.13f)*quantum/rate);
        const float wander = drift*Tables::at(tables->sine,v.driftPhase);
        const float pitch = v.pitch + bendAmount*bendRange + mod[0]*12;
        const float root = 440.f/rate*std::exp2((pitch - 69.f)/12.f);
        for(int i=0;i<4;i++) {
            const auto m=mod+pulse::tableStart+7*i;
            if(wavetables[i].enabled() || v.tables[i].active || m[2]>0 || m[3]>0) {
                const float offsets[]={m[0],m[1],m[2],m[3],m[4],mod[6],m[5]*12,m[6]*12};
                wavetables[i].update(v.tables[i],root,v.seed,width,offsets,first);
            }
        }
        if(acoustic.enabled() || mod[pulse::bodyStart]>0 || v.body.shape>=0) {
            const auto m=mod+pulse::bodyStart;
            const float offsets[]={m[0],m[1],m[2],mod[6]};
            if(!acoustic.enabled() && m[0]<=0 && v.body.levelL.value+v.body.levelR.value<1.e-6f)
                v.body.shape=-1;
            else acoustic.update(v.body,root,v.seed,v.velocity,width,offsets,first);
        }
        if(grain.level>0 || mod[pulse::grainStart]>0 || v.grains.running)
            grain.update(v.grains,root,v.seed,mod[6],mod+pulse::grainStart);
        if(!studioBank.enabled() && mod[pulse::studioStart]<=0 && v.recording.gain<1.e-6f)
            v.recording.zone=nullptr;
        else
            studioBank.update(v.recording,v.key,root,v.seed,v.velocity,width,mod[6],mod+pulse::studioStart);
        const auto* ext=mod+pulse::numTargets;
        if(operators.enabled() || v.operators.active || ext[0]>0 || ext[1]>0 || ext[2]>0 ||
           ext[3]>0 || ext[5]>0)
            operators.update(v.operators,root,v.seed,v.velocity,width,mod[6],ext,first,v.sounding);
        if(sampler.enabled() || v.sample.active() || ext[7]>0)
            sampler.update(v.sample,v.key,root,v.seed,v.velocity,width,mod[6],ext+7,first);
        to(v.subStep,std::min(.49f,root*.5f));
        const float a = root*std::exp2((osc[0].tune + wander*.01f)/12.f);
        const float b = root*std::exp2((osc[1].tune + mod[7] - wander*.007f)/12.f);
        // Phase modulation uses a sinusoid at B's pitch. Restrict the index
        // as the carrier and modulator approach Nyquist.
        const float index = std::min(unit(fm + mod[4])*.94f,
                                     std::max(0.f,.44f-a-b) / std::max(.001f,2*pi*b));
        to(v.fm,index);
        const float margin = 1.f + detune*.00062f;
        v.bands[0].update(a, margin*(a + index*2*pi*b));
        v.bands[1].update(b, margin*b);

        static constexpr float positions[] = {0,-1,1,-.53f,.53f,-.26f,.26f};
        const float normalise = 1.f/std::sqrt(static_cast<float>(stack));
        const int lanes = std::max(stack,v.stack);
        v.stack = stack;
        for (int i = 0; i < lanes; ++i)
        {
            auto& lane = v.lanes[i];
            const float pos = stack == 2 && i < 2 ? (i == 0 ? -1.f : 1.f) : positions[i];
            const float tune = std::exp2(pos*detune/1200.f);
            const float pitchSmooth = lane.step[0].value == 0 ? 1.f : smooth;
            lane.step[0].to(std::min(.49f,a*tune),pitchSmooth,quantum);
            lane.step[1].to(std::min(.49f,b*tune),pitchSmooth,quantum);
            for (int j = 0; j < 2; ++j)
            {
                const float pan = std::clamp(osc[j].pan + pos*spread + mod[6], -1.f,1.f);
                const float level = i >= stack ? 0.f : unit(osc[j].gain+mod[43+j])*normalise;
                to(lane.left[j],level*std::sqrt(1.f-pan));
                to(lane.right[j],level*std::sqrt(1.f+pan));
                if (i >= stack && lane.left[j].value + lane.right[j].value > .0001f)
                    v.stack = i+1;
            }
        }
    }

    void render(Voice& v)
    {
        using namespace synth_detail;
        if (v.counter == 0) { update(v); v.counter = quantum; }
        --v.counter;
        const float amplitude = v.amp.tick(ampTime, v.sounding);
        v.mod.tick(modTime,v.sounding);
        if (!v.sounding && amplitude < .0001f) { retire(v); return; }
        const float morphA = v.morph[0].tick(), morphB = v.morph[1].tick();
        const float phaseMod = v.fm.tick();
        float l = 0, r = 0,mainA=0,mainB=0;
        for (int i = 0; i < v.stack; ++i)
        {
            auto& lane = v.lanes[i];
            const float bPhase = lane.phase[1];
            const float aPhase = phaseMod > 0 ? wrap(lane.phase[0] + phaseMod*Tables::at(tables->sine,bPhase)) : lane.phase[0];
            const auto sample = [&](const Switch& wave, float p, float m, const Tables::Band& band)
            {
                float y = tables->sample(wave.to,p,m,band);
                if (wave.from != wave.to)
                    y = mix(tables->sample(wave.from,p,m,band),y,wave.progress);
                return y;
            };
            const float a = sample(waveA,aPhase,morphA,v.bands[0]);
            const float b = sample(waveB,bPhase,morphB,v.bands[1]);
            if(i==0) {mainA=a;mainB=b;}
            l += a*lane.left[0].tick() + b*lane.left[1].tick();
            r += a*lane.right[0].tick() + b*lane.right[1].tick();
            for (int j = 0; j < 2; ++j)
            {
                lane.phase[j] += lane.step[j].tick();
                if (lane.phase[j] >= 1) lane.phase[j] -= 1;
            }
        }
        for(int i=0;i<4;i++) if(v.tables[i].active)
            wavetables[i].render(v.tables[i],mainA,mainB,l,r);
        if(v.operators.active) operators.render(v.operators,l,r);
        if(v.sample.active()) sampler.render(v.sample,l,r);
        if(v.body.shape>=0) acoustic.render(v.body,l,r);
        if(v.grains.running) grain.render(v.grains,l,r);
        if(v.recording.zone) studioBank.render(v.recording,l,r);
        float centre = sub*Tables::at(tables->sine,v.subPhase);
        v.subPhase += v.subStep.tick();
        if (v.subPhase >= 1) v.subPhase -= 1;
        if (noise > .000001f)
        {
            const float n = bipolar();
            v.noiseState += noiseRate*(n-v.noiseState);
            centre += noise*(colour < 0 ? mix(n, v.noiseState*3, -colour) : n-colour*v.noiseState);
        }
        const float g = v.g.tick(), k = v.k.tick();
        const float gain = .193f*v.level.tick()*amplitude;
        auto process = [&](float x, int channel)
        {
            x += centre;
            x *= (1.f + drive*.85f)/std::sqrt(1.f + drive*x*x);
            float band, ignored;
            const float low = v.first[channel].tick(x,g,k,band);
            const float low24 = v.second[channel].tick(low,g,1.4142f,ignored);
            const float taps[] = {low, low24, x-k*band-low, band, x-k*band};
            return mix(taps[filter.from],taps[filter.to],filter.progress)*gain;
        };
        v.lastL = process(l,0);
        v.lastR = process(r,1);
    }

public:
    void attachMap(const multi::Bank* bank) {sampler.attach(bank);}
    void clip(int i,cloud::Clip audio) {grain.clips[i]=audio;}
    void align(bool playing,double ppq) {grid.align(playing,ppq);}
    void followBass(double ratio) {bassRatio=ratio;}
    int step() const {
        for(const auto& v:voices) if(v.sounding && v.rhythm) return v.gateStep;
        return -1;
    }
    void prepare(double sampleRate)
    {
        tables = &Tables::instance();
        rate = static_cast<float>(std::max(8000., sampleRate));
        for(auto& bank:wavetables) bank.prepare(rate);
        operators.prepare(rate);sampler.prepare(rate);
        acoustic.prepare(rate);
        studioBank.prepare(rate);
        smoothing = -std::expm1(-quantum/(rate*.0024f));
        controlStep = -std::expm1(-1.f/(rate*.004f));
        switchStep = 1.f/(rate*.006f);
        fade = std::exp(-1.f/(rate*.0012f));
        dcRate = -std::expm1(-2.f*synth_detail::pi*8.f/rate);
        noiseRate = -std::expm1(-2.f*synth_detail::pi*1400.f/rate);
        reset();
    }
    void reset()
    {
        sampler.reset();
        grid.clock=0;grid.host=false;bassRatio=0;
        for (auto& v : voices) v = Voice{};
        keys.fill(Key{});
        randomState = 0xe294a12b;
        count = 0;
        previousNote = -1;
        pedal = false;
        initial = true;
        residueL = residueR = dcL = dcR = bendAmount = modWheel = aftertouch = 0;
    }
    void set(const Values& x, double bpm)
    {
        const int play = int(x["playMode"]);
        const float depth = x["depth"]*2.f;
        width=depth;
        for(int i=0;i<4;i++) wavetables[i].set(x,i);
        operators.set(x);sampler.set(x);
        acoustic.set(x);grain.set(x,rate);studioBank.set(x);
        grid.set(x,bpm,rate);
        rhythmNeeded=grid.depth>0;
        routeCount=0;
        for(int i=0;i<8;i++) if(const float amount=x[pulse::amount[i]];amount!=0) {
            auto& row=matrix[routeCount++];
            row.source=int(x[pulse::from[i]]);
            row.target=int(x[pulse::dest[i]]);
            char send[]="route1Send";
            send[5]=char('1'+i);
            if(int alternate=int(x[send])) row.target=pulse::numTargets+alternate-1;
            row.index=i;
            row.amount=amount;
            // Construct identifiers in fixed buffers, with no per-block allocation.
            char key[]="route1Mode";
            key[5]=char('1'+i);
            row.mode=int(x[key]);
            if(row.mode) {
                key[7]=0;
                auto get=[&](char field){ key[6]=field; return x[key]; };
                row.time.set(get('A'),get('D'),get('S'),get('R'),rate/quantum);
                char shapeKey[]="route1Curve";
                shapeKey[5]=char('1'+i);
                row.curve=x[shapeKey];
            }
            rhythmNeeded|=row.source==9 && row.mode!=1;
        }
        macro[0]=x["tone"];macro[1]=x["motion"];macro[2]=x["depth"];macro[3]=x["edge"];
        extraTime.set(x["mxAttack"],x["mxDecay"],x["mxSustain"],x["mxRelease"],rate/quantum);
        curve=x["mxCurve"];envDelay=.001f*x["mxDelay"];
        shape2=int(x["mxWave"]);skew=x["mxSkew"];lfo2Phase=x["mxPhase"];lfo2Fade=.001f*x["mxFade"];
        edge = x["edge"]-.5f;
        driveTarget = .035f + std::max(0.f,edge)*5.f;
        movement = x["motion"]*2.f;
        osc[0] = {int(x["waveA"]),x["morphA"],x["coarseA"] + x["fineA"]*.01f,x["levelA"],x["panA"]*depth};
        osc[1] = {int(x["waveB"]),x["morphB"],x["coarseB"] + x["fineB"]*.01f,x["levelB"],x["panB"]*depth};
        waveA.set(osc[0].wave,initial);
        waveB.set(osc[1].wave,initial);
        static constexpr int stacks[] = {1,2,3,5,7};
        stack = stacks[int(x["stack"])];
        detune = x["detune"]*(.2f + depth*.8f);
        spread = x["spread"]*depth;
        drift = x["drift"];
        phase = int(x["phase"]);
        glide = x["glide"] <= 0 ? 1.f : -std::expm1(-4000.f*quantum/(rate*x["glide"]));
        fm = x["fm"];
        subTarget = x["sub"];
        noiseTarget = x["noise"];
        colourTarget = x["colour"]*2.f - 1.f;
        bendRange = x["bendRange"];
        ampTime.set(x["attack"],x["decay"],x["sustain"],x["release"],rate);
        modTime.set(x["envA"],x["envD"],x["envS"],x["envR"],rate);
        cutoff = x["cutoff"]*std::exp2((x["tone"]-.5f)*6.f);
        res = x["res"];
        filter.set(int(x["filter"]),initial);
        envAmt = x["envAmt"];
        shape = int(x["lfoShape"]);
        static constexpr float beats[] = {1,16,8,4,2,1,.5f,.25f,1.f/3,.75f};
        const int sync = int(x["sync"]);
        const int second=int(x["mxSync"]);
        lfo2Delta=(second?float(std::clamp(bpm,1.,999.))/(60*beats[second]):x["mxRate"])*quantum/rate;
        const float hz = sync ? static_cast<float>(std::clamp(bpm,1.,999.))/(60.f*beats[sync]) : x["lfoRate"];
        lfoDelta = hz*quantum/rate;
        routes[0] = {int(x["src1"]),int(x["dst1"]),x["amt1"]};
        routes[1] = {int(x["src2"]),int(x["dst2"]),x["amt2"]};
        routes[2] = {int(x["src3"]),int(x["dst3"]),x["amt3"]};
        if (initial)
        {
            drive = driveTarget; sub = subTarget;
            noise = noiseTarget; colour = colourTarget;
            initial = false;
        }
        if (mode != play)
        {
            // Revoice held keys, including the insert's latched chord.
            for (auto& v : voices) retire(v);
            previousNote = -1;
            mode = play;
            int latest = -1;
            for (int i = 0; i < 128; ++i)
            {
                if (!keys[i].order) continue;
                if (latest < 0 || keys[i].order > keys[latest].order) latest = i;
                if (mode == 0) trigger(nextVoice(),i,keys[i].velocity);
            }
            if (mode != 0 && latest >= 0) trigger(voices[0],latest,keys[latest].velocity);
        }
    }
    void noteOn(int note, float velocity01)
    {
        if (note < 0 || note >= 128) return;
        if (velocity01 <= 0) { noteOff(note); return; }
        if(rhythmNeeded && !grid.host && std::none_of(keys.begin(),keys.end(),[](const Key& k){return k.order!=0;}))
            grid.clock=0;
        keys[note] = {++count, synth_detail::unit(velocity01)};
        if (mode == 0)
            for (auto& v : voices)
                if (v.key == note && v.down) v.down = v.sounding = false;
        trigger(mode == 0 ? nextVoice() : voices[0],note,keys[note].velocity);
    }
    void noteOff(int note)
    {
        if (note < 0 || note >= 128) return;
        keys[note] = Key{};
        if (mode != 0 && voices[0].key == note)
        {
            int fallback = -1;
            for (int i = 0; i < 128; ++i)
                if (keys[i].order && (fallback < 0 || keys[i].order > keys[fallback].order)) fallback = i;
            if (fallback >= 0)
            {
                trigger(voices[0],fallback,keys[fallback].velocity);
                return;
            }
        }
        for (auto& v : voices)
            if (v.key == note && v.down) { v.down = false; v.sounding = pedal; }
    }
    void bend(float value) { bendAmount = std::clamp(value,-1.f,1.f); }
    bool hasVoices() const noexcept {
        for (auto& voice:voices) if (voice.key>=0) return true;
        return false;
    }
    void wheel(float value) { modWheel = synth_detail::unit(value); }
    void pressure(float value) { aftertouch = synth_detail::unit(value); }
    void sustain(bool on)
    {
        pedal = on;
        if (!on) for (auto& v : voices) if (!v.down) v.sounding = false;
    }
    void frame(float& left, float& right)
    {
        drive += (driveTarget-drive)*controlStep;
        sub += (subTarget-sub)*controlStep;
        noise += (noiseTarget-noise)*controlStep;
        colour += (colourTarget-colour)*controlStep;
        waveA.tick(switchStep); waveB.tick(switchStep); filter.tick(switchStep);
        float l = 0, r = 0;
        for (auto& v : voices)
            if (v.key >= 0) { render(v); l += v.lastL; r += v.lastR; }
        grid.clock+=grid.delta;
        l += residueL;
        r += residueR;
        residueL *= fade;
        residueR *= fade;
        dcL += dcRate*(l-dcL);
        dcR += dcRate*(r-dcR);
        // The voice sum remains linear through normal operating levels.
        // Catch coherent peaks before sending the sound to the Space rack.
        auto soften = [](float x)
        {
            const float over = std::abs(x) - .8f;
            return over <= 0.f ? x : std::copysign(.8f + over/(1.f+5.f*over),x);
        };
        left = soften(l-dcL);
        right = soften(r-dcR);
    }
};

inline void addSynthPresets(std::vector<Patch>& bank)
{
    bank.insert(bank.end(), {
        {"Bass / 808 Longbed", "Play around MIDI 31-42. Overlap two notes to slide without another hit.", {
            {"waveA",0},{"waveB",0},{"levelA",1},{"levelB",.23f},{"coarseB",12},{"fineB",0},
            {"sub",0},{"depth",0},{"phase",1},{"drift",0},{"playMode",2},{"glide",102},
            {"attack",2},{"decay",4200},{"sustain",.43f},{"release",480},{"cutoff",480},
            {"envA",1},{"envD",82},{"envS",0},{"envAmt",2},{"src1",1},{"dst1",0},{"amt1",.93f},
            {"src2",3},{"dst2",4},{"amt2",.12f},{"edge",.58f},{"bendRange",12}}},
        {"Bass / Redline 808", "Short, gritty octave bite. Turn Edge down for a softer transient.", {
            {"waveA",0},{"waveB",2},{"levelA",1},{"levelB",.38f},{"coarseB",12},{"fineB",0},
            {"sub",0},{"depth",0},{"phase",1},{"drift",0},{"playMode",1},{"glide",26},
            {"attack",1},{"decay",1680},{"sustain",.33f},{"release",252},{"cutoff",1050},
            {"envA",1},{"envD",95},{"envS",0},{"envAmt",1.8f},{"src1",1},{"dst1",0},{"amt1",1},
            {"src3",1},{"dst3",4},{"amt3",.18f},{"edge",.84f},{"bendRange",12}}},
        {"Bass / Root Cellar", "A centred sub for layering. The wheel brings out harmonics.", {
            {"waveA",0},{"levelA",1},{"levelB",0},{"sub",0},{"phase",1},{"drift",0},{"depth",0},
            {"attack",9},{"decay",750},{"sustain",.94f},{"release",152},{"playMode",2},{"glide",52},
            {"amt1",0},{"src2",3},{"dst2",2},{"amt2",.66f},{"cutoff",680},{"envAmt",0}}},
        {"Bass / Side Street", "Muted bass guitar shape with a bright pluck that follows your touch.", {
            {"waveA",1},{"waveB",3},{"coarseB",12},{"morphB",.38f},{"levelA",.94f},{"levelB",.31f},
            {"playMode",1},{"phase",2},{"depth",0},{"sub",.13f},{"attack",2},{"decay",940},
            {"sustain",.35f},{"release",125},{"cutoff",290},{"filter",1},{"envD",206},{"envS",0},
            {"envAmt",3.2f},{"res",.39f},{"src1",2},{"dst1",1},{"amt1",.23f},{"edge",.62f}}},
        {"Bass / Wrecking Jaw", "Hold a low note. The wheel opens the growl. Change LFO sync to switch the rhythm.", {
            {"waveA",6},{"waveB",2},{"coarseB",12},{"morphA",.46f},{"levelB",.36f},{"levelA",.93f},
            {"sub",.61f},{"playMode",2},{"glide",76},{"fm",.36f},{"attack",3},{"release",124},
            {"sustain",.96f},{"cutoff",810},{"res",.44f},{"envAmt",.4f},{"sync",6},
            {"src1",0},{"dst1",1},{"amt1",.53f},{"src2",3},{"dst2",4},{"amt2",.38f},
            {"src3",0},{"dst3",2},{"amt3",.49f},{"edge",.78f},{"depth",.18f}}},
        {"Bass / Dark Current", "Sliding detuned saws. Raise Tone and move the wheel to reveal the upper rasp.", {
            {"stack",2},{"detune",18},{"spread",.42f},{"fineB",-11},{"sub",.49f},{"playMode",2},
            {"glide",147},{"cutoff",492},{"res",.32f},{"attack",9},{"release",245},{"envAmt",1.2f},
            {"lfoRate",.29f},{"src1",0},{"dst1",1},{"amt1",.15f},{"edge",.69f},{"chorus",.11f}}},
        {"Keys / Satin Tines", "Soft electric keys. Play harder for a bell at the front of each chord.", {
            {"waveA",0},{"waveB",0},{"coarseB",19},{"fineB",1.9f},{"levelA",.94f},{"levelB",.09f},
            {"sub",0},{"fm",.012f},{"attack",4},{"decay",2900},{"sustain",.27f},{"release",940},
            {"cutoff",2850},{"envD",660},{"envS",0},{"envAmt",1.5f},{"src1",1},{"dst1",4},
            {"amt1",.16f},{"src2",2},{"dst2",2},{"amt2",.22f},{"src3",0},{"dst3",6},
            {"amt3",.23f},{"lfoRate",2.8f},{"chorus",.18f},{"reverb",.22f},{"size",.48f}}},
        {"Keys / Night Bus", "Blurry cassette chords with a short, dark slap. Raise Drift for loose tuning.", {
            {"waveA",1},{"waveB",5},{"morphA",.27f},{"levelB",.38f},{"drift",8},{"fineB",-7},
            {"attack",24},{"decay",1800},{"sustain",.46f},{"release",812},{"cutoff",935},
            {"noise",.028f},{"colour",.18f},{"envAmt",1.6f},{"envD",500},{"lfoRate",.39f},
            {"dst1",0},{"amt1",.007f},{"chorus",.21f},{"delay",.12f},{"delayTime",0},
            {"feedback",.22f},{"echoTone",2350},{"reverb",.18f},{"damp",.68f}}},
        {"Keys / Skylight", "Glass mallets with a metallic octave. Leave space for the dotted repeats.", {
            {"waveA",0},{"waveB",7},{"morphB",.18f},{"coarseB",12},{"fineB",4},{"sub",0},
            {"levelB",.22f},{"attack",2},{"decay",1760},{"sustain",.05f},{"release",1330},
            {"cutoff",2700},{"envD",460},{"envS",0},{"envAmt",2.2f},{"src1",1},{"dst1",4},
            {"amt1",.14f},{"src2",2},{"dst2",1},{"amt2",.14f},{"delay",.23f},{"reverb",.31f}}},
        {"Keys / Honeycomb", "Warm drawbars with a pulsing stereo image. The wheel adds upper stops.", {
            {"waveA",5},{"waveB",0},{"morphA",.22f},{"levelB",.32f},{"coarseB",7},{"sub",.14f},
            {"attack",13},{"decay",380},{"sustain",.81f},{"release",241},{"cutoff",3200},
            {"lfoRate",4.7f},{"dst1",6},{"amt1",.37f},{"dst2",2},{"amt2",.65f},
            {"src3",0},{"dst3",5},{"amt3",.11f},{"chorus",.3f},{"chorusRate",1.9f},{"reverb",.18f}}},
        {"Pluck / Lemon Drop", "A crisp pop ostinato. Use the wheel to lengthen the bright part of each note.", {
            {"waveA",3},{"waveB",2},{"morphA",.28f},{"coarseB",12},{"levelB",.33f},{"phase",2},
            {"stack",2},{"detune",7},{"sub",0},{"attack",2},{"decay",880},{"sustain",.08f},
            {"release",414},{"cutoff",490},{"filter",1},{"res",.3f},{"envD",389},{"envS",0},
            {"envAmt",4.6f},{"dst1",2},{"amt1",.27f},{"delay",.19f},{"reverb",.16f}}},
        {"Pluck / Carbon Wire", "Thin, woody stabs. The first few milliseconds rise into pitch.", {
            {"waveA",4},{"waveB",1},{"coarseB",-12},{"morphA",.31f},{"levelB",.41f},{"sub",0},
            {"noise",.058f},{"phase",1},{"attack",1},{"decay",586},{"sustain",0},{"release",283},
            {"cutoff",1510},{"envA",1},{"envD",86},{"envS",0},{"envAmt",3.4f},{"res",.33f},
            {"src1",1},{"dst1",0},{"amt1",-.09f},{"delay",.14f},{"delayTime",6},{"reverb",.19f}}},
        {"Pad / Blue Hour", "Hold open chords for two bars. The vowel layer moves against a soft triangle.", {
            {"waveA",6},{"waveB",1},{"morphA",.48f},{"levelA",.51f},{"levelB",.64f},{"drift",6},
            {"stack",2},{"detune",10},{"attack",680},{"decay",3400},{"sustain",.75f},{"release",4210},
            {"cutoff",1490},{"envA",1900},{"envD",5400},{"envS",.32f},{"envAmt",1.64f},{"sync",2},
            {"amt1",.47f},{"src3",5},{"dst3",6},{"amt3",.3f},{"chorus",.22f},{"reverb",.39f},{"size",.84f}}},
        {"Pad / Half Light", "A wide saw bed that opens slowly. Lower Depth to centre the stack.", {
            {"waveB",3},{"morphB",.52f},{"levelB",.31f},{"stack",3},{"detune",13},{"spread",.83f},
            {"drift",4.5f},{"attack",372},{"decay",2800},{"sustain",.68f},{"release",3190},
            {"cutoff",627},{"filter",1},{"envA",872},{"envD",3600},{"envAmt",2.3f},{"res",.26f},
            {"lfoRate",.18f},{"dst1",3},{"amt1",.4f},{"chorus",.18f},{"reverb",.35f},{"size",.76f}}},
        {"Pad / Pixel Snow", "Moving, icy overtones. Random modulation changes the harmonic balance each eighth note.", {
            {"waveA",7},{"waveB",0},{"levelA",.35f},{"levelB",.63f},{"coarseA",12},{"morphA",.49f},
            {"drift",8},{"noise",.034f},{"attack",271},{"release",3130},{"cutoff",4770},
            {"lfoShape",5},{"sync",6},{"amt1",.47f},{"src3",0},{"dst3",6},{"amt3",.47f},
            {"delay",.26f},{"feedback",.46f},{"reverb",.43f},{"size",.87f},{"preDelay",26}}},
        {"Lead / Paper Plane", "A soft, gliding whistle. Lean on the wheel to add a brassy edge.", {
            {"waveA",0},{"waveB",1},{"coarseB",12},{"levelA",.93f},{"levelB",.22f},{"sub",0},
            {"playMode",2},{"glide",132},{"attack",31},{"release",356},{"cutoff",2750},
            {"lfoRate",5.3f},{"dst1",0},{"amt1",.012f},{"dst2",2},{"amt2",.57f},
            {"delay",.23f},{"delayTime",1},{"reverb",.21f},{"bendRange",5}}},
        {"Lead / Flashbulb", "Wide pop hook. Stack octaves with the right hand and automate Tone on the way in.", {
            {"stack",3},{"detune",15},{"spread",.9f},{"coarseB",12},{"levelB",.44f},{"attack",7},
            {"decay",880},{"sustain",.7f},{"release",371},{"cutoff",4400},{"envAmt",1.45f},
            {"envD",292},{"edge",.62f},{"delay",.15f},{"reverb",.23f},{"preDelay",21}}},
        {"Lead / Sour Candy", "Bouncy, nasal lead with a resonant filter. Join notes to connect the sweep.", {
            {"waveA",3},{"morphA",.39f},{"levelB",.54f},{"coarseB",-12},{"playMode",2},{"glide",74},
            {"attack",6},{"release",183},{"cutoff",820},{"filter",1},{"res",.64f},{"envAmt",2.87f},
            {"envD",405},{"lfoRate",1.7f},{"amt1",.27f},{"delay",.17f},{"reverb",.14f}}},
        {"Pulse / After Hours", "A sixteenth-note gate with eighth-note answers. Turn Motion down for sustained chords.", {
            {"waveA",5},{"waveB",2},{"levelA",.54f},{"levelB",.23f},{"stack",2},{"detune",9},{"attack",64},
            {"release",741},{"cutoff",1500},{"envAmt",1.1f},{"lfoShape",4},{"sync",7},
            {"dst1",5},{"amt1",.84f},{"src3",0},{"dst3",1},{"amt3",.26f},
            {"delay",.22f},{"delayTime",1},{"reverb",.27f}}},
        {"FX / Runway", "Hold a note for the full rise. Play higher to move the final shimmer up.", {
            {"waveA",7},{"waveB",2},{"levelA",.29f},{"levelB",.24f},{"noise",.47f},{"colour",.82f},
            {"sub",0},{"attack",1180},{"release",2260},{"cutoff",257},{"res",.52f},{"envA",3440},
            {"envD",600},{"envS",.88f},{"envAmt",5.7f},{"src1",1},{"dst1",0},{"amt1",1},
            {"src3",0},{"dst3",6},{"amt3",.52f},{"sync",5},{"delay",.23f},{"reverb",.41f},{"size",.74f}}}
    });
}

