#pragma once
#include "Engine.h"
#include "Session.h"

namespace duet {
struct Processor final : AudioProcessor, private Timer {
    static BusesProperties buses(bool fx) {
        BusesProperties b;
        if (fx) b.addBus(true,"Input",AudioChannelSet::stereo(),true);
        b.addBus(false,"Output",AudioChannelSet::stereo(),true);
        return b;
    }
    const bool insert;
    const std::vector<Patch>& bank;
    struct Binding { const Spec& spec; RangedAudioParameter* param; size_t slot; };
    std::vector<Binding> params;
    CriticalSection meta;
    std::string name,description,layerName;
    std::atomic<unsigned> version {0};
    Values current{specs()},scratch{specs()};
    Engine engine;
    Sequencer seq;
    double preparedRate=44100;
    RangedAudioParameter* power=nullptr;
    bool sleeping=false, silent=true;
    int64_t quietFrames=0;
    std::atomic<int> audition{-1};
    std::atomic<int> rhStep{-1};
    std::atomic<int> padPreview{-1},lastMidi{-1},learnMidi{-2};
    std::atomic<bool> shotPreview{false};
    int noteSerial=0;
    decltype(Patch::waves) wavePaths{};
    // Only swap references on the audio thread. Old buffers are released
    // on the next control-thread edit, never by a sounding voice.
    CustomBank loaded{},pending{},activeFiles{};
    std::atomic<bool> newFiles{false};
    std::atomic<bool> panic{false};
    int activeKey=-1;
    std::atomic<float> inPeak{0},outPeak{0},gr{0},playPos{-1},bpmNow{104};
    std::array<std::atomic<float>,512> trace{};
    std::atomic<unsigned> write{0};
    unsigned subSample{};
    std::atomic<int> learn{0}; // 0 idle, 1 requested, 2 collecting, 3 complete, 4 cancel
    Probe probe;
    Reading reading;
    Probe spectrum;
    std::atomic<float> lowEnergy{-120},highEnergy{-120},corr{0};
    Room room;
    std::vector<Peer> peers;
    String group="Studio", track;
    int mode=0;
    bool hub=false, localLink=false, linked=false;
    const String id=Uuid().toString().substring(0,8);
    String activity;
    int tick=0;
    std::atomic<unsigned> edits{0};
    Patch previous;
    std::atomic<float> progress{};
    explicit Processor(bool fx) : AudioProcessor(buses(fx)), insert(fx), bank(factory(fx)) {
        for (auto& x:trace) x.store(0);
        for (auto& s:specs()) if (visible(s,insert)) {
            ParameterID id{String(s.id),1};
            String title=String(s.page)+" "+String(s.label);
            RangedAudioParameter* param=nullptr;
            if (!s.choices.empty()) {
                StringArray choices;
                for (auto& c:s.choices) choices.add(String(c));
                param=new AudioParameterChoice(id,title,choices,int(s.init));
            } else {
                auto attrs=AudioParameterFloatAttributes().withLabel(String(s.unit));
                param=new AudioParameterFloat(id,title,range(s),s.init,attrs);
            }
            addParameter(param);
            params.push_back({s,param,current.index(s.id.c_str())});
        }
        power=&param("power");
        name=bank.front().name; description=bank.front().description;
        if (!insert) {
            apply(bank[1],false);
            param("role").setValue(0);
            param("key").setValue(param("key").convertTo0to1(6));
            param("style").setValue(param("style").convertTo0to1(2));
            param("tempo").setValue(param("tempo").convertTo0to1(144));
        }
        startTimerHz(5);
    }
    ~Processor() override {stopTimer();unlink();}
    void configure(String groupID,String label,int syncMode) {
        const ScopedLock guard(meta);
        group=groupName(groupID);track=safeTag(label,38);mode=jlimit(0,2,syncMode);
    }
    Peer self() {
        Peer me{};
        const ScopedLock guard(meta);
        auto v=values();
        id.copyToUTF8(me.id,sizeof(me.id));group.copyToUTF8(me.room,sizeof(me.room));
        track.copyToUTF8(me.label,sizeof(me.label));String(name).copyToUTF8(me.patch,sizeof(me.patch));
        me.insert=insert;me.leader=mode==1;me.follow=mode==2;me.hub=hub;me.linked=linked;
        me.tempo=v["tempo"];me.hostBpm=bpmNow.load();me.key=v["key"];me.scale=v["scale"];
        me.style=v["style"];me.progression=v["progression"];me.bars=v["bars"];me.seed=v["seed"];
        me.density=v["density"];me.swing=v["swing"];me.variation=v["variation"];me.noteGate=v["noteGate"];
        me.role=v["role"];me.root=int(v["root"]);me.chord=int(v["chord"]);me.clock=int(v["clock"]);
        me.inputDb=Decibels::gainToDecibels(inPeak.load(),-120.f);me.outputDb=Decibels::gainToDecibels(outPeak.load(),-120.f);
        me.gr=gr.load();me.lowDb=lowEnergy.load();me.highDb=highEnergy.load();me.correlation=corr.load();
        return me;
    }
    File packet(const String& type) const {return links().getChildFile(id+"."+type+".json");}
    void unlink() {
        if (linked) {packet("state").deleteFile();packet("room").deleteFile();}
        linked=false;
    }
    void exchange() {
        if (!linked) {
            if (links().createDirectory().failed()) {activity="Local link folder unavailable.";return;}
            for (String kind:{"set","apply"}) if (packet(kind).existsAsFile()) {
                activity="Stale edit present. Refusing to link.";return;
            }
            linked=true;
        }
        for (String key:{"apply","set"}) {
            auto file=packet(key); if (!file.existsAsFile()) continue;
            Patch patch;bool fx=false;String err;
            bool valid=readPatch(file,patch,fx,err);
            if (!file.deleteFile()) {unlink();activity="Cannot clear incoming edit.";return;}
            if (!valid || fx!=insert) {activity=err.isEmpty()?"Wrong plug-in type.":err;continue;}
            previous=getPatch();
            if (key=="set") {
                auto merged=previous;
                for (auto& [k,f]:patch.values) merged.values[k]=f;
                patch=merged;
            }
            apply(patch);
            ++edits;activity="Local edit received. Swap to compare.";
        }
        if (!packet("state").replaceWithText(encode(getPatch(),insert))
            || !packet("room").replaceWithText(context(self(),peers))) {
            unlink();activity="Local link could not write state.";
        }
    }
    // Message thread only. Sharing is independent of editor lifetime. Hosts
    // remain responsible for audio routing, transport and sample alignment.
    void timerCallback() override {
        auto me=self();
        if (!room.update(me,peers)) return;
        const Peer* leader=nullptr;
        int leaders=0;
        bool enabled=localLink || hub;
        for (auto& peer:peers) {
            if (peer.leader) {++leaders;leader=&peer;}
            enabled|=peer.hub!=0;
        }
        if (enabled && (!linked || ++tick%3==0)) exchange();
        if (!enabled) unlink();
        if (me.follow && leaders==1 && leader) {
            auto follow=[&](const char* key,float a,float b){
                if (std::isfinite(b) && std::abs(a-b)>.001f) change(key,b);
            };
            follow("tempo",me.tempo,leader->tempo);follow("key",me.key,leader->key);
            follow("scale",me.scale,leader->scale);follow("style",me.style,leader->style);
            follow("progression",me.progression,leader->progression);follow("bars",me.bars,leader->bars);
            follow("swing",me.swing,leader->swing);follow("variation",me.variation,leader->variation);
            follow("seed",me.seed,leader->seed);
        }
    }
    RangedAudioParameter& param(const std::string& id) const {
        for (auto& b:params) if (b.spec.id==id) return *b.param;
        throw std::logic_error("Unknown parameter: "+id);
    }
    void read(Values& target) const {
        for (const auto& b:params) target.data[b.slot]=b.param->convertFrom0to1(b.param->getValue());
    }
    Values values() const {Values v(specs()); read(v); return v;}
    void change(const std::string& id,float f) {
        auto& p=param(id);
        p.beginChangeGesture(); p.setValueNotifyingHost(p.convertTo0to1(f)); p.endChangeGesture();
    }
    Patch getPatch() {
        const ScopedLock lock(meta);
        auto result=snapshot(values(),insert,name,description);
        result.waves=wavePaths;
        result.layerName=layerName;
        return result;
    }
    bool hasMap(bool second=false) {
        const ScopedLock lock(meta);
        const auto& entry=loaded[second?mapBSlot:mapSlot];
        return entry && entry->library;
    }
    String mapError(bool second=false) {
        const ScopedLock lock(meta);
        const auto& entry=loaded[second?mapBSlot:mapSlot];
        return entry?entry->mapFailure:String("No sample map selected.");
    }
    int strikeIndex(int slot) {
        const ScopedLock lock(meta);
        return slot>=0 && slot<=grainBSlot?sessions::strikeIndex(wavePaths[slot]):-1;
    }
    String customName(int index) {
        const ScopedLock lock(meta);
        if(index<0 || index>grainBSlot || wavePaths[index].empty()) return {};
        const auto key=sessions::indexOf(wavePaths[index]);
        if(key>=0 && loaded[index]) return String(sessions::library[key].name);
        return String(loaded[index]?"":"Missing - ")+stock::label(wavePaths[index]);
    }
    std::array<float,160> shotPeaks() {
        std::array<float,160> peaks{};
        std::shared_ptr<const Imported> wav;
        int index=0;
        {
            const ScopedLock lock(meta);
            index=int(values()["osSample"]);
            wav=loaded[shotSlot];
        }
        const bool user=index==externalShot;
        if(user && !wav) return peaks;
        const auto clip=user?wav->clip:kitClip(index);
        const auto* data=user?wav->samples.data():index<21?carbon::resources().frames:carbon::kitFrames();
        if(!data) return peaks;
        for(int i=0;i<int(peaks.size());++i) {
            const int first=clip.length*i/int(peaks.size());
            const int end=clip.length*(i+1)/int(peaks.size());
            for(int n=first;n<end;++n) {
                int j=2*(clip.start+n);
                peaks[i]=std::max(peaks[i],std::abs(data[j])+(index>=21?std::abs(data[j+1]):0.f));
            }
        }
        return peaks;
    }
    bool loadFileOnPad(int i,const File& file) {
        return assignPad(i,file.getFullPathName().toStdString(),true);
    }
    bool assignPad(int i,const std::string& path,bool activate) {
        if(insert || i<0 || i>=padCount) return false;
        auto audio=openWave(path);
        if(!audio) return false;
        const ScopedLock lock(meta);
        version.fetch_add(1);
        loaded[i]=std::move(audio);
        wavePaths[i]=path;
        pending=loaded; newFiles=true;
        change(kitId(i,"Sound"),float(userSound));
        if(activate) {change("osOn",0);change("kitPad",float(i+1));}
        if(activate && param("kitMode").getValue()==0) {
            change("kitMode",1);
            change("output",-6);
            change("role",1);
        }
        version.fetch_add(1);
        updateHostDisplay(ChangeDetails().withNonParameterStateChanged(true));
        return true;
    }
    // Factory sound changes preserve the arrangement and transport. A saved
    // project or exchanged full preset restores the complete instance.
    void apply(const Patch& patch,bool notify=true,bool keepSong=false,
               const std::shared_ptr<const Imported>& refreshed={}) {
        const ScopedLock lock(meta);
        auto next=loadWaves(patch,loaded,refreshed);
        version.fetch_add(1);
        if(next!=loaded || patch.waves!=wavePaths) {
            wavePaths=patch.waves;loaded=next;
            pending=next;newFiles=true;
        }
        for (auto& b:params) {
            if (keepSong && (b.spec.page=="Compose" || b.spec.page=="Transport")) continue;
            auto it=patch.values.find(b.spec.id);
            float value=it==patch.values.end()?b.spec.init:it->second;
            auto& p=*b.param;
            float norm=p.convertTo0to1(value);
            if (p.getValue()==norm) continue;
            if (notify) {p.beginChangeGesture(); p.setValueNotifyingHost(norm); p.endChangeGesture();}
            else p.setValue(norm);
        }
        name=patch.name; description=patch.description; layerName=patch.layerName;
        version.fetch_add(1);
    }
    const String getName() const override {return insert?"Duet Insert":"Duet Synth";}
    bool acceptsMidi() const override {return true;}
    bool producesMidi() const override {return false;}
    bool isMidiEffect() const override {return false;}
    double getTailLengthSeconds() const override {
        if (power && power->getValue()>.5f) return 0;
        auto v=values();
        double tail=insert?0.:v["release"]*.001;
        if(!insert && v["dualOn"]>.5f) tail=std::max(tail,v["b_release"]*.001);
        if(!insert && (v["cbOn"]>0 || v["kitMode"]>0 || v["osOn"]>0)) tail=std::max(tail,12.);
        if (v["reverb"]>0) tail+=.5+9*v["size"]*v["size"];
        if (v["chorus"]>0) tail+=.05;
        if (v["delay"]>0) {
            static constexpr double beats[]{.25,.5,.75,1,1.5,2,1./3,2./3};
            auto seconds=60*beats[int(v["delayTime"])]/std::max(20.f,bpmNow.load());
            tail+=seconds*(1+std::ceil(std::log(.001)/std::log(std::max(.001f,v["feedback"]))));
        }
        return tail;
    }
    int getNumPrograms() override {return 1;}
    int getCurrentProgram() override {return 0;}
    void setCurrentProgram(int) override {}
    const String getProgramName(int) override {return {};}
    void changeProgramName(int,const String&) override {}
    void getStateInformation(MemoryBlock& block) override {
        const ScopedLock guard(meta);
        auto doc=JSON::parse(encode(getPatch(),insert));
        doc.getDynamicObject()->setProperty("room",group);
        doc.getDynamicObject()->setProperty("track",track);
        doc.getDynamicObject()->setProperty("mode",mode);
        auto text=JSON::toString(doc,false,7);
        block.replaceAll(text.toRawUTF8(),text.getNumBytesAsUTF8());
    }
    void setStateInformation(const void* bytes,int length) override {
        Patch p; bool fx=false; String error;
        if (length>0 && length<=262144 && bytes && CharPointer_UTF8::isValidString(static_cast<const char*>(bytes),length)
            && decode(String::fromUTF8(static_cast<const char*>(bytes),length),p,fx,error) && fx==insert) {
            auto doc=JSON::parse(String::fromUTF8(static_cast<const char*>(bytes),length));
            configure(doc["room"].toString(),doc["track"].toString(),int(doc["mode"]));
            apply(p,false);
        }
    }
    bool isBusesLayoutSupported(const BusesLayout& l) const override {
        const auto out=l.getMainOutputChannelSet();
        if (out!=AudioChannelSet::stereo() && out!=AudioChannelSet::mono()) return false;
        return !insert || l.getMainInputChannelSet()==out;
    }
    void prepareToPlay(double rate,int) override {
        preparedRate=rate; silent=true;quietFrames=0;sleeping=false;
        engine.prepare(rate,insert); seq=Sequencer{}; activeKey=-1; read(current);spectrum.start(rate);
        engine.attach(activeFiles);
        if (learn==2) learn=1;
    }
    void reset() override {engine.clear(); seq=Sequencer{}; activeKey=-1; silent=true;quietFrames=0;}
    void releaseResources() override {}
    void recordNote(int n) {
        noteSerial=(noteSerial+1)&0x7fffff;
        lastMidi=(noteSerial<<7)|n;
        int armed=-1;
        learnMidi.compare_exchange_strong(armed,n);
    }
    bool hasEditor() const override {return true;}
    AudioProcessorEditor* createEditor() override;
    void processBlock(AudioBuffer<float>& audio,MidiBuffer& midi) override {
        ScopedNoDenormals noDenormals;
        if (power->getValue()>.5f) {
            if (!sleeping) {
                reset();sleeping=true;playPos=-1;rhStep=-1;outPeak=0;inPeak=0;gr=0;
                lowEnergy=-120;highEnergy=-120;corr=0;
                for (auto& sample:trace) sample=0;
            }
            if (learn!=0) learn=0;
            if (!insert) audio.clear();
            midi.clear();return;
        }
        sleeping=false;
        auto revision=version.load();
        if (!(revision&1)) {
            read(scratch);
            if(newFiles.load()) {
                const ScopedTryLock guard(meta);
                if(guard.isLocked() && revision==version.load()) {
                    activeFiles.swap(pending);
                    engine.attach(activeFiles);
                    newFiles=false;
                    current.data=scratch.data;
                }
            } else if (revision==version.load()) current.data=scratch.data;
        }
        const auto sr=preparedRate;
        double bpm=current["tempo"];
        bool playing=false; Optional<double> ppq;
        if (auto ph=getPlayHead()) if (auto pos=ph->getPosition()) {
            playing=pos->getIsPlaying(); ppq=pos->getPpqPosition();
            if (auto tempo=pos->getBpm(); tempo && current["clock"]!=1 && std::isfinite(*tempo))
                bpm=jlimit(20.,400.,*tempo);
        }
        bpmNow=float(bpm);
        if (panic.exchange(false)) reset();
        const bool run=current["clock"]==1 || (current["clock"]==2 && playing);
        const int pad=padPreview.exchange(-1);
        const bool previewShot=shotPreview.exchange(false);
        if (!insert && silent && pad<0 && !previewShot && !run && !seq.running && midi.isEmpty() && audition.load()<0) {
            audio.clear();playPos=-1;rhStep=-1;outPeak=0;return;
        }
        engine.set(current,bpm,!insert && current["role"]==4);
        engine.align(playing && ppq.hasValue() && current["clock"]!=1,ppq.orFallback(0.));
        if(pad>=0) engine.preview(pad);
        if(previewShot) engine.auditionShot();
        seq.startBlock(engine,current,sr,bpm,playing,ppq);
        int key=audition.load();
        if (key!=activeKey) {
            if (activeKey>=0) engine.note(activeKey,0,Engine::keys);
            if (key>=0) {
                if(!insert) recordNote(key);
                engine.note(key,(current["cbOn"]>0 || current["kitMode"]>0 || current["osOn"]>0)?1.f:.78f,Engine::keys);
            }
            activeKey=key;
        }
        if (learn==4) {learn=0; progress=0;}
        if (learn==1) {probe.start(sr); progress=0; learn=2;}
        bool measuring=learn==2;
        if (!insert) audio.clear();
        const int n=audio.getNumSamples();
        if (audio.getNumChannels()<1) {midi.clear();return;}
        auto* l=audio.getWritePointer(0);
        auto* r=audio.getNumChannels()>1?audio.getWritePointer(1):nullptr;
        auto it=midi.begin();
        auto w=write.load();
        float pk1=0,pk2=0;
        for (int i=0;i<n;++i) {
            while (it!=midi.end() && (*it).samplePosition<=i) {
                auto msg=*it++;
                if (msg.numBytes<=3) {
                    auto event=msg.getMessage();
                    if(!insert && event.isNoteOn()) recordNote(event.getNoteNumber());
                    engine.event(event);
                }
            }
            seq.tick(engine);
            float a=l[i],b=r?r[i]:a;
            if (!std::isfinite(a) || !std::isfinite(b)) a=b=0;
            pk1=std::max(pk1,std::max(std::abs(a),std::abs(b)));
            if (measuring) probe.push(a,b);
            engine.frame(a,b);
            spectrum.push(a,b);
            if (r) {l[i]=a; r[i]=b;} else l[i]=(a+b)*.5f;
            pk2=std::max(pk2,std::max(std::abs(a),std::abs(b)));
            if ((++subSample&3)==0) trace[(w++)&511].store((a+b)*.5f,std::memory_order_relaxed);
        }
        midi.clear();
        rhStep=engine.rhythmStep();
        // A long silent gap also covers sparse echoes. Never suspend a held
        // voice even if its filter or current gain makes it inaudible.
        if (!insert) {
            quietFrames=pk2<1.e-7f?quietFrames+n:0;
            silent=quietFrames>sr*(current["delay"]>0?6.2:.55) && !engine.hasVoices();
        }
        if (spectrum.count>=sr*.5) {
            const auto result=spectrum.read();
            lowEnergy=result.bass;highEnergy=result.treble;corr=result.correlation;
            spectrum.start(sr);
        }
        if (measuring) {
            progress=float(probe.count/(sr*4));
            if (probe.count>=sr*4) {
                reading=probe.read();
                int collecting=2;
                learn.compare_exchange_strong(collecting,3);
            }
        }
        write.store(w);
        const float decay=float(std::exp(-n/(sr*.33)));
        inPeak=std::max(inPeak.load()*decay,pk1);
        outPeak=std::max(outPeak.load()*decay,pk2);
        gr=std::max(gr.load()*decay,engine.reduction());
        playPos=seq.running?float(seq.cursor/seq.phrase.beats):-1.f;
    }
};
}
