#pragma once
#include "Carbon.h"
#include "Multisample.h"
#include "../banks05/Audio.h"
#include <mutex>

namespace duet::sessions {
const void* payload();
inline int indexOf(const std::string& path) {
    if(path.rfind("duet:",0)!=0) return -1;
    for(int i=0;i<int(std::size(library));++i) if(path==library[i].key) return i;
    return -1;
}
inline int strikeIndex(const std::string& path) {
    int i=indexOf(path);
    return i>=0 && i<strikeCount?i:-1;
}
}
#include "../layer/kitbank/Kit.h"

namespace carbon { const float* kitFrames(); }

namespace duet {
constexpr int padCount=16, emptySound=50, userSound=51;
static_assert(padCount==shotSlot);
static_assert(std::size(carbon::bank)+std::size(carbon::extra)==emptySound);
inline std::string padNumber(int n) {return (n<9?"0":"")+std::to_string(n+1);}
inline std::string kitId(int n,const std::string& field) {return "pad"+padNumber(n)+field;}
inline const carbon::Sample& kitClip(int i) {
    return i<21 ? carbon::bank[i] : carbon::extra[i-21];
}
inline void addKit(std::vector<Spec>& out) {
    out.push_back({"kitMode","Mode","Kit",{"Off","Single","Kit"}});
    out.push_back({"kitPad","Pad","Kit","",1,padCount,1,1});
    // MIDI 36..51. Closed, pedal and open hats share choke group 1.
    constexpr int initial[]{17,37,21,34,25,39,28,40,29,38,30,41,0,31,10,48};
    constexpr int starts[]{0,14,21,28,33,37,39,42};
    const char* codes[]{"CB","CK","CS","CH","CC","CR","CP","CM"};
    std::vector<std::string> choices;
    for(int i=0,group=0;i<emptySound;i++) {
        if (group<7 && i==starts[group+1]) ++group;
        choices.push_back(codes[group]+padNumber(i-starts[group])+" "+kitClip(i).name);
    }
    choices.push_back("Empty"); choices.push_back("Custom WAV");
    for(int i=0;i<padCount;i++) {
        auto page="Pad "+padNumber(i);
        auto id=[i](const char* suffix){return kitId(i,suffix);};
        Spec sound(id("Sound"),"Sound",page,"",0,userSound,float(initial[i]),1);
        sound.choices=choices;
        out.push_back(std::move(sound));
        out.insert(out.end(),{
            {id("Note"),"Note",page,"",0,127,float(i+36),1},
            {id("Tune"),"Tune",page,"st",-24,24,0,1},
            {id("Level"),"Level",page,"%",0,150,100,1},
            {id("Pan"),"Pan",page,"%",-100,100,0,1},
            {id("Choke"),"Choke",page,{"Off","1","2","3","4"},(i==6 || i==8 || i==10)?1:0}
        });
    }
}
inline Patch defaultKit() {
    return {"Carbon / Drum kit","MIDI 36 to 51. Select a pad to edit it. Drop a WAV onto a pad or choose a Carbon sound.",
         {{"kitMode",2},{"role",4},{"output",-8}}};
}
inline bool samplePage(const std::string& page) {
    return page=="Carbon" || page=="Kit" || page=="One Shot" || page.rfind("Pad ",0)==0;
}

// Read WAVs outside processBlock. The project keeps paths even if a drive is offline.
struct Imported {
    std::string path;
    int strike=-1;
    std::shared_ptr<const multi::Bank> library;
    juce::String mapFailure;
    std::vector<float> samples;
    double rate=0;
    carbon::Sample clip{"Custom WAV",60,0,0};
};
using CustomBank=std::array<std::shared_ptr<const Imported>,mapBSlot+1>;
inline bool wavePath(const juce::String& path) {
    if(path.startsWith("factory:")) return path.endsWith(".wav") && stock::find(path.toStdString())!=nullptr;
    if(path.startsWith("duet:")) return sessions::indexOf(path.toStdString())>=0;
    return path.length()>3 && path.length()<=2048 &&
        juce::CharacterFunctions::isLetter(path[0]) && path[1]==':' &&
        (path[2]=='\\' || path[2]=='/') && path.endsWithIgnoreCase(".wav") &&
        !path.substring(2).containsChar(':');
}
inline std::shared_ptr<const Imported> readWave(const std::string& path,std::unique_ptr<juce::InputStream> input) {
    using namespace juce;
    if(!input) return {};
    WavAudioFormat wav;
    std::unique_ptr<AudioFormatReader> reader(wav.createReaderFor(input.release(),true));
    if(!reader || reader->numChannels<1 || reader->numChannels>2 ||
        !(reader->sampleRate>=8000 && reader->sampleRate<=192000) ||
        reader->lengthInSamples<1 || reader->lengthInSamples>12*reader->sampleRate) return {};
    auto wave=std::make_shared<Imported>();
    wave->path=path; wave->strike=sessions::strikeIndex(path); wave->rate=reader->sampleRate; wave->clip.length=int(reader->lengthInSamples);
    const int count=wave->clip.length;
    wave->samples.resize(2*size_t(count));
    AudioBuffer<float> scratch(2,4096);
    for(int offset=0;offset<count;offset+=4096) {
        int n=std::min(count-offset,4096);
        if(!reader->read(&scratch,0,n,offset,true,true)) return {};
        for(int i=0;i<n;++i) {
            const float left=scratch.getSample(0,i), right=scratch.getSample(reader->numChannels==1?0:1,i);
            if(!std::isfinite(left) || !std::isfinite(right) || std::max(std::abs(left),std::abs(right))>16) return {};
            wave->samples[2*(offset+i)]=.5f*(left+right);
            wave->samples[2*(offset+i)+1]=.5f*(left-right);
        }
    }
    return wave;
}
// Only catalog keys are accepted. No disk access, decoding or locks in processBlock.
template<class Load>
inline std::shared_ptr<const Imported> sharedSource(const std::string& key,Load create) {
    // Immutable attachments can be shared across instances. Weak ownership
    // means scrolling through a collection cannot pin every decoded map.
    static std::mutex guard;
    static std::map<std::string,std::weak_ptr<const Imported>> cache;
    if(!stock::find(key)) return {};
    {
        const std::lock_guard<std::mutex> lock(guard);
        if(auto ptr=cache[key].lock()) return ptr;
    }
    auto ptr=create();
    if(!ptr || (!ptr->library && ptr->samples.empty())) return ptr;
    const std::lock_guard<std::mutex> lock(guard);
    if(auto other=cache[key].lock()) return other;
    cache[key]=ptr;
    return ptr;
}
inline std::shared_ptr<const Imported> openWave(const std::string& path) {
    if(stock::key(path))
        return sharedSource(path,[&] {return readWave(path,stock::stream(path));});
    const int index=sessions::indexOf(path);
    if(index<0) {
        if(!wavePath(juce::String(path))) return {};
        return readWave(path,juce::File(juce::String(path)).createInputStream());
    }
    struct Cache {std::once_flag once;std::shared_ptr<const Imported> sound;};
    static Cache cache[std::size(sessions::library)];
    auto& entry=cache[index];
    std::call_once(entry.once,[&] {
        const auto& item=sessions::library[index];
        if(auto* bytes=static_cast<const char*>(sessions::payload()))
            entry.sound=readWave(path,std::make_unique<juce::MemoryInputStream>(bytes+item.offset,item.length,false));
    });
    return entry.sound;
}
inline bool mapPath(const juce::String& path) {
    if(path.startsWith("factory:")) return path.endsWith(".duetmap") && stock::find(path.toStdString())!=nullptr;
    return path.length()>3 && path.length()<=2048 &&
        juce::CharacterFunctions::isLetter(path[0]) && path[1]==':' &&
        (path[2]=='\\' || path[2]=='/') && path.endsWithIgnoreCase(".duetmap") &&
        !path.substring(2).containsChar(':');
}
inline std::shared_ptr<const Imported> readMap(const std::string& path) {
    auto map=std::make_shared<Imported>();
    map->path=path;
    if(mapPath(juce::String(path))) map->library=multi::load(path,map->mapFailure);
    else map->mapFailure="Choose a local .duetmap file.";
    return map;
}
inline std::shared_ptr<const Imported> openMap(const std::string& path) {
    if(stock::key(path) && mapPath(juce::String(path)))
        return sharedSource(path,[&] {return readMap(path);});
    return readMap(path);
}
inline CustomBank loadWaves(const Patch& patch,const CustomBank& prior={},
                            const std::shared_ptr<const Imported>& refreshed={}) {
    CustomBank next{};
    for(int i=0;i<=mapBSlot;i++) {
        const auto& path=patch.waves[i];
        if(path.empty()) continue;
        // Explicit reloads take priority over cached paths on both layers.
        if(i>=mapSlot && refreshed && refreshed->library && refreshed->path==path) {
            next[i]=refreshed;
            continue;
        }
        for(const auto& existing:prior) if(existing && existing->path==path && (i<mapSlot || existing->library)) {next[i]=existing;break;}
        for(int j=0;j<i && !next[i];j++) if(patch.waves[j]==path) next[i]=next[j];
        if(!next[i]) next[i]=i>=mapSlot ? openMap(path) : openWave(path);
    }
    return next;
}

class KitEngine {
    struct Pad {int sound=0,note=0,tune=0,choke=0; float gain=1,pan=0;};
    struct Strike {
        const float* data=nullptr;
        carbon::Sample clip{};
        int group=0, band=0;
        double position=0, step=1;
        float left=1, right=1, envelope=1, fade=0;
        unsigned long long age=0;
    };
    const carbon::Sampler* sampler=nullptr;
    const float* extra=nullptr;
    std::array<Pad,padCount> pads{};
    std::array<std::array<size_t,6>,padCount> slots{};
    std::array<Strike,32> hits{};
    std::array<const Imported*,padCount> waves{};
    unsigned long long counter=0;
    double rate=48000,singleBase=1;
    Strike* lead=nullptr;
    int leadPad=-1,leadSound=-1;
    int mode=0,selected=0,count=0;
public:
    void prepare(double sr,const Values& layout) {
        sampler=&carbon::resources(); extra=carbon::kitFrames(); rate=sr;
        for(int i=0;i<padCount;i++) {
            int j=0;
            for(auto key:{"Sound","Note","Tune","Level","Pan","Choke"})
                slots[i][j++]=layout.index(kitId(i,key).c_str());
        }
        reset();
    }
    void reset() {for(auto& hit:hits) hit.data=nullptr; count=0;lead=nullptr;}
    void silence() {for(auto& hit:hits) if(hit.data) hit.fade=float(1./(.003*rate));}
    void attach(const CustomBank& bank) {
        reset();
        for(int i=0;i<padCount;i++) waves[i]=bank[i].get();
    }
    void set(const Values& v) {
        mode=int(v["kitMode"]); selected=int(v["kitPad"])-1;
        for(int i=0;i<padCount;i++) {
            auto& s=slots[i];
            pads[i]={int(v.data[s[0]]),int(v.data[s[1]]),int(v.data[s[2]]),
                    int(v.data[s[5]]),.01f*v.data[s[3]],.01f*v.data[s[4]]};
        }
    }
    void note(int key,float vel) {
        if(mode==1) hit(selected,vel,key-60);
        if(mode==2) for(int i=0;i<padCount;i++) if(pads[i].note==key) hit(i,vel);
    }
    void single(int key,float vel,bool legato,double glideSamples) {
        const auto& p=pads[selected];
        if(legato && lead && lead->data && leadPad==selected && leadSound==p.sound) {
            const double source=p.sound==userSound ? waves[selected]->rate : carbon::sourceRate;
            const double target=source/rate*std::exp2((key-60+p.tune)/12.);
            if(lead->clip.length-lead->position>=std::max(lead->step,target)*glideSamples) {
                singleBase=target;
                return;
            }
        }
        for(auto& h:hits) if(h.data) h.fade=float(1./(.003*rate));
        lead=nullptr;
        hit(selected,vel,key-60,true);
    }
    void retune(double ratio) {
        if(lead && lead->data) {
            lead->step=std::clamp(singleBase*ratio,.0625,16.);
            lead->band=carbon::Sampler::bandFor(lead->step);
        }
    }
    void hit(int index,float vel,int delta=0,bool track=false) {
        if(index<0 || index>=padCount || !sampler) return;
        const auto& p=pads[index];
        if(p.sound==emptySound || p.gain==0) return;
        const bool custom=p.sound==userSound;
        auto wave=waves[index];
        if(custom && !wave) return;
        const auto* data=custom?wave->samples.data():(p.sound<21?sampler->frames:extra);
        if(!data) return;
        Strike* use=&hits[0];
        for(auto& h:hits) {
            if(h.data && p.choke && p.choke==h.group) h.fade=float(1./(.003*rate));
            if(!h.data || (use->data && h.age<use->age)) use=&h;
        }
        if(!use->data) ++count;
        *use={}; use->data=data; use->group=p.choke; use->age=++counter;
        use->clip=custom?wave->clip:kitClip(p.sound);
        const double speed=(custom?wave->rate:carbon::sourceRate)/rate;
        use->step=std::clamp(speed*std::exp2((delta+p.tune)/12.),.0625,16.);
        if(track) {lead=use;leadSound=p.sound;leadPad=index;singleBase=use->step;}
        else if(lead==use)lead=nullptr;
        use->band=carbon::Sampler::bandFor(use->step);
        use->left=vel*p.gain*std::min(1.f,1-p.pan);
        use->right=vel*p.gain*std::min(1.f,1+p.pan);
    }
    bool active() const {return count>0;}
    double remainingSamples() const noexcept {
        double result=0;
        for(const auto& h:hits) if(h.data) {
            double end=(h.clip.length-h.position)/h.step;
            if(h.fade>0) end=std::min(end,double(h.envelope/h.fade));
            result=std::max(result,end);
        }
        return result;
    }
    void frame(float& l,float& r) {
        for(auto& h:hits) if(h.data) {
            const auto sample=sampler->readFrom(h.data,h.clip,h.position,h.band);
            // The one-shot bank plays its dry center. The additional stereo
            // drum/tonal sources and imported files retain their recorded width.
            float side=h.data==sampler->frames?0:sample.s;
            l+=(sample.m+side)*h.left*h.envelope;
            r+=(sample.m-side)*h.right*h.envelope;
            h.position+=h.step; h.envelope-=h.fade;
            if(h.position>=h.clip.length || h.envelope<=0) {h.data=nullptr;--count;}
        }
    }
};
} // namespace duet
