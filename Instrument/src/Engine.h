#pragma once
#include "Library.h"
#include "DualEngine.h"
#include "Drums.h"
#include "SampleGlide.h"
#include <memory>
#include <optional>

namespace duet {
class Engine {
    Synth synth;
    std::unique_ptr<DualEngine> dual;
    Mix mix;
    Drums drums;
    std::optional<carbon::Engine> bass;
    KitEngine kit;
    OneShotEngine shot;
    SampleGlide slide;
    static constexpr int chromatic=3;
    int mode=0,transposeLayer=0;
    float layer=0,layerGoal=0;
    bool usingBass=false;
    std::array<int,128> oscNotes{};
    std::array<float,128> velocities{};
    std::array<unsigned,128> down{};
    bool insert=false, percussion=false, first=true;
    int held=-1, root=-1;
    float gain=1, trim=1, blend=1, targetGain=1, targetTrim=1, targetBlend=1, smoothing=.005f;
public:
    void prepare(double sr, bool fx) {
        insert=fx; slide.clear(); slide.rate=sr;
        dual.reset();
        if(!fx) {
            dual=std::make_unique<DualEngine>(sr);
            bass.emplace(carbon::resources());
            bass->prepare(sr);
            kit.prepare(sr,Values(specs()));
            shot.prepare(sr);
            for(int i=0;i<8;i++) {
                auto& clip=kitClip(i+42);
                const auto* frames=carbon::kitFrames();
                const cloud::Clip source{frames?frames+2*clip.start:nullptr,clip.length,carbon::sourceRate};
                synth.clip(i,source);
                dual->clip(i,source);
            }
        }
        mode=0;usingBass=false;
        synth.prepare(sr); drums.prepare(sr); mix.prepare(sr);
        smoothing=float(1-std::exp(-1./(.008*sr)));
        first=true; held=root=-1; down.fill(0);
    }
    void clear() {
        down.fill(0); held=root=-1;
        synth.reset(); drums.reset(); mix.reset(); first=true;
        if(dual) dual->reset();
        if(bass) bass->reset();
        kit.reset(); shot.reset(); slide.clear();
    }
    void attach(const CustomBank& files) {
        kit.attach(files);shot.attach(files);slide.clear();
        const auto clip=[&files](int i) {
            const auto& wave=files[i];
            return wave?cloud::Clip{wave->samples.data(),wave->clip.length,wave->rate}:cloud::Clip{};
        };
        synth.clip(8,clip(grainSlot));
        if(dual) dual->clip(8,clip(grainBSlot));
        const auto map=[&files](int slot) {
            return files[slot]?files[slot]->library.get():nullptr;
        };
        synth.attachMap(map(mapSlot));
        if(dual) dual->attachMap(map(mapBSlot));
    }
    void align(bool playing,double ppq) {
        synth.align(playing,ppq);
        if(dual) dual->align(playing,ppq);
    }
    int rhythmStep() const {
        const int a=synth.step();
        return a<0 && dual?dual->step():a;
    }
    void preview(int pad) {kit.hit(pad,1);}
    void auditionShot() { if(mode==chromatic) shot.noteOn(60,1,keys,true); }
    enum Source : unsigned { midi=1, pattern=2, latch=4, keys=8 };
    void pitchSample() {
        if(mode==chromatic) shot.retune(slide.ratio);
        else if(mode==1) kit.retune(slide.ratio);
        else if(usingBass) bass->retune(slide.ratio);
    }
    void playSample(int n,float vel,unsigned source) {
        const bool tie=slide.start(n,vel,source);
        if(mode==chromatic) {
            if(!tie || !shot.tie(n,source,slide.length)) shot.noteOn(n,vel,source,false,true);
        } else if(mode==1) kit.single(n,vel,tie,slide.length);
        else if(usingBass && (!tie || !bass->tie(n,slide.length))) bass->play(n,vel);
        pitchSample();
    }
    void sampleNote(int n,float vel,unsigned source) {
        if(vel>0) {
            down[n]|=source;
            velocities[n]=vel;
            playSample(n,vel,source);
            if(usingBass) {
                oscNotes[n]=jlimit(0,127,n+transposeLayer);
                if(layerGoal>0) synth.noteOn(oscNotes[n],vel);
            }
        } else if(down[n]&source) {
            if(slide.consumePriorOff(n,source)) return;
            down[n]&=~source;
            if(down[n]) return;
            if(usingBass) synth.noteOff(oscNotes[n]);
            auto prior=slide.held[n].source;
            int next=slide.release(n);
            if(next>=0) playSample(next,slide.held[next].velocity,slide.held[next].source);
            else if(mode==chromatic) shot.noteOff(n,prior?prior:source);
            else if(usingBass) bass->handle(MidiMessage::noteOff(1,n));
        }
    }
    void note(int n,float vel,unsigned source) {
        if (n<0 || n>127) return;
        if(slide.mode) {sampleNote(n,vel,source);return;}
        if(mode==chromatic) {
            if(vel>0) {down[n]|=source; shot.noteOn(n,vel,source);}
            else {down[n]&=~source; shot.noteOff(n,source);}
            return;
        }
        if (vel>0) {
            if (mode) {kit.note(n,vel); return;}
            if (percussion && (source==pattern || !insert)) { drums.hit(n,vel); return; }
            if (usingBass) bass->play(n,vel);
            down[n]|=source;
            velocities[n]=vel;
            oscNotes[n]=jlimit(0,127,n+transposeLayer);
            if (!usingBass || layerGoal>0) synth.noteOn(oscNotes[n],vel);
            if (dual && !usingBass) dual->noteOn(n,vel);
        } else if (down[n]&source) {
            down[n]&=~source;
            if (!down[n]) {
                synth.noteOff(oscNotes[n]);
                if (dual && !usingBass) dual->noteOff(n);
                if (usingBass) bass->handle(MidiMessage::noteOff(1,n));
            }
        }
    }
    void stop(unsigned source) {
        for (int n=0;n<128;++n) if (down[n]&source) note(n,0,source);
    }
    void sustain(bool on) {
        synth.sustain(on);
        if(dual) dual->sustain(on);
    }
    // The end of a file releases held keys. Only an explicit MIDI panic
    // should cut off the rest of a one-shot.
    int finishScore() {
        sustain(false);stop(midi);
        double remaining=kit.remainingSamples();
        if(usingBass) remaining=std::max(remaining,bass->remainingSamples());
        if(mode==chromatic) remaining=std::max(remaining,shot.remainingSamples());
        return int(std::ceil(remaining));
    }
    void event(const MidiMessage& m) {
        if (m.isAllNotesOff() || m.isAllSoundOff()) {kit.silence();shot.silence();slide.clear();}
        if (mode==chromatic && m.isPitchWheel()) shot.wheel(m.getPitchWheelValue());
        if (usingBass && !m.isNoteOnOrOff()) bass->handle(m);
        if (m.isNoteOnOrOff()) note(m.getNoteNumber(),m.isNoteOn()?m.getFloatVelocity():0.f,midi);
        else if (m.isPitchWheel()) {
            const float value=(m.getPitchWheelValue()-8192)/8192.f;
            synth.bend(value);
            if(dual) dual->bend(value);
        } else if (m.isChannelPressure()) {
            const float value=m.getChannelPressureValue()/127.f;
            synth.pressure(value);
            if(dual) dual->pressure(value);
        } else if (m.isAllNotesOff() || m.isAllSoundOff()) {sustain(false); stop(midi);}
        else if (m.isController()) {
            if (m.getControllerNumber()==1) {
                const float value=m.getControllerValue()/127.f;
                synth.wheel(value);
                if(dual) dual->wheel(value);
            }
            if (m.getControllerNumber()==64) sustain(m.getControllerValue()>=64);
        }
    }
    void set(const Values& v,double bpm,bool useDrums) {
        const int kitMode=insert?0:v["osOn"]>.5f?chromatic:int(v["kitMode"]);
        const bool useBass=!insert && !kitMode && v["cbOn"]>.5f;
        if (kitMode || useBass) useDrums=false;
        const bool switching=mode!=kitMode || usingBass!=useBass;
        if (percussion!=useDrums || switching) {
            down.fill(0); synth.reset(); drums.reset();
            if(dual) dual->reset();
            if(bass) bass->reset();
            kit.reset();shot.reset();slide.clear();
        }
        mode=kitMode;usingBass=useBass;
        const bool pitched=mode==chromatic || mode==1 || usingBass;
        const int oldMode=slide.mode;
        slide.configure(pitched?int(v["playMode"]):0,v["glide"]);
        if(oldMode!=slide.mode && oldMode) pitchSample();
        if(!insert) kit.set(v);
        if(mode==chromatic) shot.set(v);
        transposeLayer=0;
        if(usingBass) {
            auto c=carbonControls(v);
            bass->configure(c);
            transposeLayer=carbon::rootAtC(c.bass,c.tune)-carbon::rootAtC(c.bass,c.tune==2?2:1);
        }
        const float previousGoal=layerGoal;
        layerGoal=useBass?.01f*v["cbSynth"]:0;
        if(first || switching) layer=layerGoal;
        synth.set(v,bpm); mix.set(v,bpm);
        if(dual && !kitMode && !useDrums && !useBass) dual->set(v,bpm,synth);
        if(usingBass && layerGoal>0 && previousGoal==0 && !switching) {
            for(int n=0;n<128;++n) if(down[n]) synth.noteOn(oscNotes[n],velocities[n]);
        }
        percussion=useDrums;
        targetTrim=Decibels::decibelsToGain(v["input"]);
        targetGain=Decibels::decibelsToGain(v["output"]);
        targetBlend=v["wet"];
        if (first) {
            trim=targetTrim; gain=targetGain; blend=targetBlend; first=false;
        }
        if (insert && (held!=int(v["chord"]) || root!=int(v["root"]))) {
            stop(latch); held=int(v["chord"]); root=int(v["root"]);
            static constexpr int intervals[][4]={{-1,-1,-1,-1},{0,-1,-1,-1},{0,3,7,-1},
                {0,4,7,-1},{0,7,-1,-1},{0,3,7,10},{0,4,7,11}};
            for (int i:intervals[held]) if (i>=0) note(root+i,.8f,latch);
        }
    }
    float reduction() const {return mix.reduction();}
    bool hasVoices() const {
        return kit.active() || shot.playing() || (usingBass && bass->hasVoices()) ||
            (!mode && (!usingBass || layer>0) && synth.hasVoices()) || (dual && dual->hasVoices());
    }
    void frame(float& l,float& r) {
        float a=0,b=0;
        if(slide.mode && slide.advance()) pitchSample();
        if (percussion) drums.frame(a,b);
        else if(mode==chromatic) shot.frame(a,b);
        else if(usingBass) {
            layer+=smoothing*(layerGoal-layer);
            if(layer>0 && layer<1.e-6f && !layerGoal) {layer=0;synth.reset();}
            if(layer>0) {
                synth.followBass(slide.mode ? slide.ratio : 0.);
                synth.frame(a,b); a*=layer;b*=layer;
            }
            auto x=bass->frame();
            a+=x.m+x.s; b+=x.m-x.s;
        } else if(!mode) {
            synth.frame(a,b);
            if(dual) dual->mix(a,b);
        }
        if (kit.active()) kit.frame(a,b);
        gain+=smoothing*(targetGain-gain);
        if (insert) {
            trim+=smoothing*(targetTrim-trim); blend+=smoothing*(targetBlend-blend);
            const float dryL=l, dryR=r;
            l*=trim; r*=trim;
            mix.frame(l,r,a,b);
            l=blend*l+(1-blend)*dryL; r=blend*r+(1-blend)*dryR;
        } else {
            l=a; r=b;
            mix.frame(l,r,0,0);
        }
        l*=gain; r*=gain;
        if (!std::isfinite(l) || !std::isfinite(r)) l=r=0;
    }
};

// Block-rate transport with sample-accurate note edges. Only rebuild when a
// composition control changes. The host may reposition between any two blocks.
struct Sequencer {
    Phrase phrase{};
    std::array<double,128> end{};
    std::array<float,17> last{};
    double cursor{},delta{},nextOff=1.e20;
    int index{},mode=-1;
    bool running=false;
    void release(Engine& e) {
        e.stop(Engine::pattern);
        end.fill(0); nextOff=1.e20;
    }
    void startBlock(Engine& e,const Values& v,double sr,double bpm,bool playing,Optional<double> ppq) {
        const std::array<float,17> args{v["key"],v["scale"],v["style"],v["progression"],
            v["role"],v["bars"],v["density"],v["swing"],v["variation"],v["noteGate"],v["octave"],v["seed"],
            v["cbOn"],v["cbBass"],v["cbTune"],v["kitMode"],v["osOn"]};
        const int clock=int(v["clock"]);
        const bool run=clock==1 || (clock==2 && playing);
        bool seek=(run!=running || mode!=clock || last!=args);
        running=run; mode=clock;
        if (last!=args) {last=args; compose(phrase,v);}
        delta=bpm/(60*sr);
        double position=cursor;
        if (clock==2 && ppq && std::isfinite(*ppq)) {
            position=std::fmod(*ppq,phrase.beats);
            if (position<0) position+=phrase.beats;
            if (std::abs(cursor-position)>delta*2) seek=true;
        } else if (seek) position=0;
        if (seek) {
            release(e); cursor=position; index=0;
            while (running && index<phrase.count && phrase.notes[index].beat<cursor-delta*.5) {
                const auto& n=phrase.notes[index++];
                if (n.beat+n.length>cursor && v["role"]!=4) trigger(e,n);
            }
        }
    }
    void trigger(Engine& e,const Note& n) {
        e.note(n.pitch,n.velocity,Engine::pattern);
        end[n.pitch]=n.beat+n.length;
        nextOff=std::min(nextOff,end[n.pitch]);
    }
    void tick(Engine& e) {
        if (!running) return;
        if (cursor+delta*.5>=phrase.beats) {
            release(e); cursor-=phrase.beats; index=0;
        }
        if (cursor+delta*.5>=nextOff) {
            nextOff=1.e20;
            for (int i=0;i<128;++i) if (end[i]>0) {
                if (end[i]<=cursor+delta*.5) {e.note(i,0,Engine::pattern); end[i]=0;}
                else nextOff=std::min(nextOff,end[i]);
            }
        }
        while (index<phrase.count && phrase.notes[index].beat<=cursor+delta*.5)
            trigger(e,phrase.notes[index++]);
        cursor+=delta;
    }
};
}
