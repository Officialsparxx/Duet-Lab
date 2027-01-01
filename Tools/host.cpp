// Headless VST3 pull renderer for an installed Duet Synth. No DAW, sound device, or GUI.
#include <juce_audio_processors_headless/juce_audio_processors_headless.h>
#include <iostream>
#include <stdexcept>
#include <vector>
#include <cmath>

using namespace juce;
namespace {
void require(bool ok, String message) {
    if (!ok) throw std::runtime_error(message.toStdString());
}
struct Transport final : AudioPlayHead {
    PositionInfo pos;
    Optional<PositionInfo> getPosition() const override {return pos;}
    void update(double bpm, double ppq, int elapsed, double rate) {
        pos.setTimeInSamples(elapsed);
        pos.setTimeInSeconds(elapsed/rate);
        pos.setBpm(bpm);
        pos.setTimeSignature(TimeSignature{4,4});
        pos.setPpqPosition(ppq);
        pos.setPpqPositionOfLastBarStart(4*std::floor(ppq/4));
        pos.setIsPlaying(true);
    }
};
struct Stamped {int sample; MidiMessage m;};
struct Renderer {
    VST3PluginFormatHeadless format;
    Transport clock;
    std::unique_ptr<AudioPluginInstance> plug;
    String loaded;
    explicit Renderer(const String& dll) {
        OwnedArray<PluginDescription> list;
        format.findAllTypesForFile(list,dll);
        require(list.size()==1 && list[0]->isInstrument && list[0]->name=="Duet Synth","Expected Duet Synth x64");
        String error;
        plug=format.createInstanceFromDescription(*list[0],48000,256,error);
        require(plug && plug->getTotalNumOutputChannels()==2,"Cannot create Duet " + error);
        std::cout<<list[0]->name<<" "<<list[0]->version<<std::endl;
        plug->setNonRealtime(true);
        plug->setPlayHead(&clock);
    }
    ~Renderer() {
        plug->releaseResources();
        plug->setPlayHead(nullptr);
    }
    void perform(const var& j,const File& dest) {
        const int block=int(j["block"]), count=int(j["samples"]);
        const double sr=double(j["rate"]);
        double ppq=double(j["ppq"]),bpm=double(j["tempo"]);
        const int change=int(j["change"]);
        const double bpm2=double(j["bpm2"]);
        require(sr>=32000 && sr<=192000 && block>0 && block<=4096 && count>0 && count<=30*sr,"Invalid render bounds");
        require(bpm>20 && bpm<400 && (change<=0 || (bpm2>20 && bpm2<400)),"Invalid tempo");
        const auto state=j["preset"].toString();
        const auto id=j["id"].toString();
        require(id.isNotEmpty() && !id.containsAnyOf("/\\:") && !id.contains(".."),"Invalid render id");
        const File file=dest.getChildFile(id+".f32");
        require(!file.exists(),"Duplicate output "+file.getFullPathName());
        std::vector<Stamped> events;
        auto* messages=j["events"].getArray();
        require(messages!=nullptr,"Expected MIDI messages");
        for(const auto& message:*messages) {
            auto* bytes=message.getArray();
            require(bytes && (bytes->size()==4 || bytes->size()==3),"Expected MIDI frame and bytes");
            uint8 data[3]{};
            for(int k=1;k<bytes->size();++k) data[k-1]=uint8(int(bytes->getReference(k)));
            const int at=int(bytes->getReference(0));
            require(at>=0 && at<count && (events.empty()||at>=events.back().sample),"MIDI out of order");
            events.push_back({at,MidiMessage(data,bytes->size()-1,0.)});
        }
        clock.update(bpm,ppq,0,sr);
        if(loaded!=state) {
            MemoryBlock blockData;
            require(File(state).loadFileAsData(blockData),"Missing state "+state);
            auto* client=plug->getVST3Client();
            require(client && client->setPreset(blockData),"VST3 state failed "+state);
            // Synchronise the host-visible parameter cache with the controller.
            MemoryBlock copy;
            plug->getStateInformation(copy);
            require(!copy.isEmpty(),"Empty component state");
            plug->setStateInformation(copy.getData(),int(copy.getSize()));
            loaded=state;
        }
        plug->prepareToPlay(sr,block);
        plug->reset();
        AudioBuffer<float> buf(2,count);
        buf.clear();
        MidiBuffer midi;
        size_t next=0;
        for(int base=0;base<count;){
            const int end=std::min(count,base+block);
            const int n=change>base && change<end?change-base:end-base;
            if(base>0 && base==change)bpm=bpm2;
            clock.update(bpm,ppq,base,sr);
            AudioBuffer<float> view(buf.getArrayOfWritePointers(),2,base,n);
            midi.clear();
            while(next<events.size() && events[next].sample<base+n) {
                midi.addEvent(events[next].m,events[next].sample-base);
                ++next;
            }
            plug->processBlock(view,midi);
            ppq+=double(n)*bpm/(sr*60.);
            base+=n;
        }
        plug->releaseResources();
        FileOutputStream output(file);
        require(output.openedOk(),"File open failed");
        for(int i=0;i<2;i++)
            require(output.write(buf.getReadPointer(i),sizeof(float)*size_t(count)),"Write failed");
        output.flush();
        require(output.getStatus().wasOk(),"Flush failed");
    }
};
}
int main(int argc,char** argv) {
    try {
        ScopedJuceInitialiser_GUI init;
        ScopedNoDenormals denormals;
        require(argc==2,"Expected one JSON manifest");
        const auto request=JSON::parse(File(String::fromUTF8(argv[1])));
        auto* jobs=request["jobs"].getArray();
        require(jobs!=nullptr && !jobs->isEmpty(),"Empty job list");
        const File folder(request["output"].toString());
        require(folder.createDirectory().wasOk(),"Make output folder failed");
        Renderer renderer(request.getProperty("plugin",R"(C:\Program Files\Common Files\VST3\Duet Synth.vst3)").toString());
        int n=0;
        for (const auto& job:*jobs) {
            renderer.perform(job,folder);
            if(++n%24==0)std::cout<<"Rendered "<<n<<" out of "<<jobs->size()<<std::endl;
        }
        std::cout<<"Done. "<<n<<" stereo outputs"<<std::endl;
        return 0;
    }catch(const std::exception& e) {
        std::cerr<<e.what()<<std::endl;
        return 1;
    }
}
