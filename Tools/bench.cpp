// Compare the incremental costs of real VST3 instances. No audio device or DAW.
// Run on a quiet machine for repeatable timings. This is a serial host test.
#include <juce_audio_processors_headless/juce_audio_processors_headless.h>
#include <array>
#include <stdexcept>
#include <iostream>
#include <cmath>
#if JUCE_WINDOWS
 #ifndef NOMINMAX
  #define NOMINMAX
 #endif
 #include <windows.h>
 #include <psapi.h>
 #pragma comment(lib, "Psapi.lib")
#endif
using namespace juce;
namespace {
constexpr int rate=48000, block=256, instances=16;
void require(bool ok, String problem) {
    if (!ok) throw std::runtime_error(problem.toStdString());
}
double ms() { return Time::getMillisecondCounterHiRes(); }
double privateMb() {
    PROCESS_MEMORY_COUNTERS_EX info{};
    require(GetProcessMemoryInfo(GetCurrentProcess(),reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&info),
                                 sizeof(info))!=0, "Cannot measure memory");
    return double(info.PrivateUsage)/1048576.;
}
double workMs() {
    FILETIME created,quit,kernel,user;
    require(GetThreadTimes(GetCurrentThread(),&created,&quit,&kernel,&user)!=0,"Cannot measure thread");
    auto ticks=[](const FILETIME& t){return double(t.dwHighDateTime)*4294967296.+double(t.dwLowDateTime);};
    return (ticks(kernel)+ticks(user))*.0001;
}
struct Clock final:AudioPlayHead {
    PositionInfo info;
    Optional<PositionInfo> getPosition() const override { return info; }
    void tick(int at) {
        info.setBpm(144.);
        info.setPpqPosition(double(at)*144./(60.*rate));
        info.setTimeInSamples(at);info.setTimeInSeconds(double(at)/rate);
        info.setIsPlaying(true);
    }
};
struct Track {
    std::unique_ptr<AudioPluginInstance> plugin;
    int pitch=60;
    double peak=0;
    ~Track(){
        if(plugin){plugin->setPlayHead(nullptr);plugin->releaseResources();}
    }
};
int test(const File& manifest){
    auto job=JSON::parse(manifest);
    auto* presets=job["presets"].getArray();
    require(presets && presets->size()>=instances,"Need 16 instruments");
    VST3PluginFormatHeadless host;OwnedArray<PluginDescription> types;
    Clock clock;
    const double base=privateMb(),t0=ms();
    host.findAllTypesForFile(types,job["plugin"].toString());
    require(types.size()==1 && types[0]->name=="Duet Synth" && types[0]->isInstrument,"Expected Duet Synth");
    std::cout<<"Duet "<<types[0]->version<<" scan ms "<<ms()-t0<<std::endl;
    std::array<Track,instances> tracks;
    double first=0;
    const double start=ms();
    for(int i=0;i<instances;++i){
        auto& row=tracks[i];String error;
        row.plugin=host.createInstanceFromDescription(*types[0],rate,block,error);
        require(row.plugin && row.plugin->getTotalNumOutputChannels()==2,"Cannot open: "+error);
        row.plugin->setPlayHead(&clock);row.plugin->setNonRealtime(false);
        row.plugin->prepareToPlay(rate,block);
        if(i==0){
            first=privateMb();
            std::cout<<"First init ms "<<ms()-start<<" private MiB "<<first-base<<std::endl;
        }
    }
    const double empty=privateMb();
    std::cout<<"16 prepared in ms "<<ms()-start<<" private MiB "<<empty-base
             <<" additional instance average MiB "<<(empty-first)/(instances-1)<<std::endl;
    auto load=[&](bool same) {
        const auto then=ms();
        for(int i=0;i<instances;++i){
            auto& row=tracks[i];const auto& sound=presets->getReference(same?0:i);
            MemoryBlock data;
            require(File(sound["preset"].toString()).loadFileAsData(data) && data.getSize()>60,"Bad test data");
            row.plugin->releaseResources();
            auto* client=row.plugin->getVST3Client();
            require(client && client->setPreset(data),"Failed to load a VST3 preset");
            MemoryBlock state;
            row.plugin->getStateInformation(state);
            require(!state.isEmpty(),"Empty component state");
            row.plugin->setStateInformation(state.getData(),int(state.getSize()));
            row.plugin->prepareToPlay(rate,block);
            const auto saved=client->getPreset();
            const auto expected="Wildcards / "+sound["name"].toString();
            require(std::string_view(static_cast<const char*>(saved.getData()),saved.getSize())
                        .find(expected.toStdString())!=std::string_view::npos,"Unexpected loaded sound "+expected);
            row.pitch=int(sound["key"]);row.peak=0;
        }
        std::cout<<(same?"16 sharing one patch":"16 distinct sounds")<<" load ms "<<ms()-then
                 <<" private MiB over empty "<<privateMb()-empty<<std::endl;
    };
    AudioBuffer<float> buffer(2,block);MidiBuffer midi;midi.ensureSize(4096);
    int sample=0;
    auto render=[&](int nBlocks,bool notes) {
        const auto then=ms(),before=workMs();
        for(int i=0;i<nBlocks;++i){
            clock.tick(sample);sample+=block;
            for(auto& t:tracks){
                midi.clear();buffer.clear();
                if(notes && i==0)midi.addEvent(MidiMessage::noteOn(1,t.pitch,juce::uint8(108)),0);
                if(notes && i==nBlocks-1)midi.addEvent(MidiMessage::noteOff(1,t.pitch),block-1);
                t.plugin->processBlock(buffer,midi);
                const auto value=buffer.getMagnitude(0,block);
                require(std::isfinite(value)&&value<3.f,"Invalid output");
                t.peak=juce::jmax(t.peak,double(value));
            }
        }
        std::cout<<(notes?"Key down ":"Idle ")<<"audio ms "<<1000.*nBlocks*block/rate
                 <<" CPU thread ms "<<workMs()-before<<" wall ms "<<ms()-then<<std::endl;
        if(notes)for(auto& row:tracks)require(row.peak>.0001,"Silent note");
    };
    render(375,false);
    load(true);render(375,true);
    load(false);render(375,true);
    std::cout<<"Total private delta MiB "<<privateMb()-base<<std::endl;
    return 0;
}
}
int main(int argc,char** argv) {
    try{
        ScopedJuceInitialiser_GUI gui;
        ScopedNoDenormals noDenormals;
        require(argc==2,"Use DuetBench.exe manifest.json");
        return test(File(String::fromUTF8(argv[1])));
    }catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
}
