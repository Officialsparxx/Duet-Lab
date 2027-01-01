// Offline, isolated effects printing. One child chain per pass. Frames are
// planar float32 stereo at 48 kHz. The caller supplies the preroll and tail.
namespace {
struct PrintClock : AudioPlayHead {
    PositionInfo pos;
    Optional<PositionInfo> getPosition() const override { return pos; }
    void set(int at, double bpm) {
        double ppq = at*bpm/(60.*sampleRate);
        pos.setBpm(bpm);
        pos.setTimeSignature(TimeSignature{4,4});
        pos.setTimeInSamples(at);
        pos.setTimeInSeconds(double(at)/sampleRate);
        pos.setPpqPosition(ppq);
        pos.setPpqPositionOfLastBarStart(4*std::floor(ppq/4));
        pos.setIsPlaying(true);
    }
};

void printFile(AudioPluginInstance& proc, PrintClock& clock, File folder, const var& item, int latency) {
    const String name=item["id"].toString();
    require(name.isNotEmpty() && name.containsOnly("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"),"Invalid source id");
    const File source = folder.getChildFile(name+".dry");
    const File dest = folder.getChildFile(name+".wet");
    const double bpm = item.getProperty("bpm",144.0);
    require(bpm>25. && bpm<320. && !dest.exists(),"Bad tempo or output already present");
    FileInputStream in(source);
    const auto bytes=in.getTotalLength();
    require(in.openedOk() && bytes>8 && bytes%8==0 && bytes<=sampleRate*8*90,"Bad stereo source");
    const int n=int(bytes/8);
    AudioBuffer<float> audio(2,n+latency);
    audio.clear();
    for(int c=0;c<2;++c)
        require(in.read(audio.getWritePointer(c),4*n)==4*n,"Error reading "+name);
    proc.reset();
    MidiBuffer midi;
    for(int i=0;i<n+latency;i+=blockSize) {
        clock.set(i,bpm);
        const int count=std::min(n+latency-i,blockSize);
        AudioBuffer<float> block(audio.getArrayOfWritePointers(),2,i,count);
        midi.clear();
        proc.processBlock(block,midi);
    }
    FileOutputStream out(dest);
    require(out.openedOk(),"Cannot write "+name);
    for(int c=0;c<2;++c) {
        const auto* samples=audio.getReadPointer(c,latency);
        for (int i=0;i<n;++i)
            require(std::isfinite(samples[i]) && std::abs(samples[i])<32.f,"Invalid result "+name);
        require(out.write(samples,4*n),"Failed writing "+name);
    }
    out.flush();require(out.getStatus().wasOk(),"Write failed");
}

void printRack(VST3PluginFormatHeadless& fmt,const PluginDescription& desc,const File& ticket) {
    require(desc.name=="Duet Rack FX" && !desc.isInstrument, "FX rack required");
    const auto group=JSON::parse(ticket);
    const auto folder=ticket.getParentDirectory();
    require(folder.getChildFile("Duet Lab/Rack")==root(),"Use a temporary LOCALAPPDATA under the job folder");
    auto* passes=group["passes"].getArray();
    require(passes && !passes->isEmpty(),"Missing jobs");
    ScopedNoDenormals nn;
    MemoryBlock hostState;
    for(const auto& pass:*passes) {
        const auto key=pass["id"].toString();
        require(key.isNotEmpty() && key.containsOnly("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-"),"Bad chain id");
        PrintClock clock;
        clock.set(0,144);
        const bool reopen=bool(pass["reopen"]);
        require(!reopen || (!hostState.isEmpty() && pass["recall"].toString().isEmpty()),"Unexpected host restore");
        Session s(fmt,desc,reopen?&hostState:nullptr);
        auto& proc=s.processor();
        proc.setNonRealtime(true);
        proc.setPlayHead(&clock);
        s.enable(true);
        auto* fx=pass["fx"].getArray();
        require(fx && !fx->isEmpty() && fx->size()<=6,"Expected 1 to 6 slots");
        const auto recall=pass["recall"].toString();
        var restored;
        if (recall.isNotEmpty()) {
            require(!bool(pass["save"]),"Recall and save are mutually exclusive");
            restored=s.send("recall",1,recall);
        }
        if (reopen) restored=s.status();
        int n=0;
        for(const auto& effect:*fx) {
            auto id=findUid(effect["name"].toString());
            ++n;
            auto loaded=recall.isEmpty() && !reopen?s.send("load",n,id):restored;
            require(slot(loaded,n)["uid"].toString()==id,"Loaded a different effect");
            if (recall.isNotEmpty() || reopen) {
                require(!bool(slot(loaded,n)["bypass"]),"Recalled a bypassed slot");
                continue;
            }
            if(const auto* changes=effect["controls"].getDynamicObject()) {
                var values(new DynamicObject);
                for(const auto& entry:changes->getProperties()) {
                    const auto ctrl=parameter(loaded,n,entry.name.toString());
                    const double target=double(entry.value);
                    require(target>=0 && target<=1,"Invalid normalised value");
                    values.getDynamicObject()->setProperty(Identifier(ctrl["id"].toString()),target);
                }
                if(!changes->getProperties().isEmpty()) s.send("set",n,{},values);
            }
        }
        proc.releaseResources();
        proc.prepareToPlay(sampleRate,blockSize);
        MessageManager::getInstance()->runDispatchLoopUntil(250);
        const int latency=proc.getLatencySamples();
        require(latency>=0 && latency<sampleRate*4,"Unexpected latency");
        auto saved=s.status();
        saved.getDynamicObject()->setProperty("compensatedSamples",latency);
        require(folder.getChildFile(key+".json").replaceWithText(JSON::toString(saved)),"State write failed");
        if(auto* jobs=pass["files"].getArray()) {
            for(const auto& job:*jobs) printFile(proc,clock,folder,job,latency);
        }
        if(bool(pass["save"]) || bool(pass["capture"])) {
            // Some VST3s accept edits in the controller before the DSP sees its
            // first process block. A snapshot then mixes new UI with old DSP.
            // Flush after printing so warm-up never changes a recorded take.
            AudioBuffer<float> silence(2,blockSize);
            MidiBuffer midi;
            for(int at=0; at<sampleRate/4; at+=blockSize) {
                clock.set(at,144.);
                silence.clear();
                midi.clear();
                proc.processBlock(silence,midi);
            }
            MessageManager::getInstance()->runDispatchLoopUntil(120);
            if(bool(pass["save"]))s.send("save",1,key);
            if(bool(pass["capture"]))hostState=s.snapshot();
        }
        proc.setPlayHead(nullptr);
        s.enable(false);
        logCheck("Printed "+key+" with "+String(latency)+" samples compensation");
    }
}
}
