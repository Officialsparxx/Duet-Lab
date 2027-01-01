#pragma once
#include "Model.h"
#include "Stock.h"
#include <juce_core/juce_core.h>
#include <atomic>
#include <memory>

// UTF-8 .duetmap v1. Paths are local to the map directory and its children.
// {"duetmap":1,"name":"Reeds","zones":[
//   {"file":"Waves/C4.wav","root":60,"lo":48,"hi":71,"velLo":1,"velHi":127,
//    "gainDb":-2,"tune":-3.5,"start":0,"end":48000,
//    "loopStart":12000,"loopEnd":44000,"xfade":1200}]}
// Only file and root are required in each zone. MIDI limits are inclusive,
// defaulting to keys 0..127 and velocities 1..127. Nearest eligible root wins
// (lower on ties). Repeat a root with identical limits for round robin in file
// order. Tune is a correction in cents. Offsets and crossfades are source
// frames. End and loopEnd are exclusive. Omit both loop points for one pass.
// The crossfade overlaps the loop's head and tail, skipping that head on wrap.
namespace multi {
inline void add(std::vector<Spec>& s) {
    const char* page="Multisample";
    s.insert(s.end(),{
        {"msLevel","Sample level",page,"",0,1,0},
        {"msTune","Tune",page,"st",-36,36,0,1},
        {"msFine","Fine",page,"ct",-100,100,0,.1f},
        {"msPan","Pan",page,"",-1,1,0},
        {"msWidth","Width",page,"%",0,170,100,1},
        {"msStart","Start",page,"%",0,95,0,.1f,10},
        {"msRise","Swell",page,"ms",0,2000,1,1,160},
        {"msTouch","Touch",page,"",0,1,0},
        {"msLoop","Loop",page,{"Map","One pass"}},
        {"msRound","Round robin",page,{"Cycle","First","Seeded"}}
    });
}

inline constexpr size_t maxZones=512;
struct Stereo {float l=0,r=0;};
struct Wave {
    int rate=0;
    std::vector<Stereo> data;
};
struct Region {
    size_t wave=0;
    int root=60,lo=0,hi=127,velLo=1,velHi=127;
    int start=0,end=0,loopStart=0,loopEnd=0,xfade=0;
    float gain=1,cents=0;
};
struct Bank {
    std::string path,name;
    std::vector<Region> regions;
    std::vector<Wave> waves;
    std::vector<std::vector<uint16_t>> groups;
    // Group number plus one. A zero cell is deliberately silent.
    std::array<uint16_t,128*128> lookup{};
    uint64_t serial=0;
};

namespace detail {
using juce::String;
using juce::File;
using juce::DynamicObject;
inline constexpr size_t maxFrames=24u*1024u*1024u;

// Errors only leave helpers on the control thread. A partially decoded bank
// is never published, even if the final referenced file is missing.
inline void check(bool condition,const String& message) {
    if(!condition) throw message;
}
inline const DynamicObject& object(const juce::var& v,std::initializer_list<const char*> allowed) {
    auto* obj=v.getDynamicObject();
    check(obj!=nullptr,"Expected a JSON object.");
    const auto& properties=obj->getProperties();
    for(int i=0;i<properties.size();++i) {
        const auto field=properties.getName(i).toString();
        check(std::any_of(allowed.begin(),allowed.end(),[&](const char* key){return field==key;}),
              "Unknown field: "+field);
    }
    return *obj;
}
inline double number(const DynamicObject& obj,const char* field,double fallback,double lo,double hi) {
    if(!obj.hasProperty(field)) return fallback;
    const auto& value=obj.getProperty(field);
    check(value.isInt() || value.isInt64() || value.isDouble(),String(field)+" must be a number.");
    const double n=double(value);
    check(std::isfinite(n) && n>=lo && n<=hi,String(field)+" is outside its range.");
    return n;
}
inline int integer(const DynamicObject& obj,const char* field,int fallback,int lo,int hi) {
    const auto n=number(obj,field,fallback,lo,hi);
    check(n==std::floor(n),String(field)+" must be an integer.");
    return int(n);
}
inline void checkText(const String& text,int limit) {
    check(text.isNotEmpty() && text.length()<=limit,"Missing or oversized text.");
    for(auto c:text) check(c>=32,"Unexpected control character.");
}
inline File samplePath(const File& folder,const juce::var& value) {
    check(value.isString(),"Missing WAV file name.");
    const String path=value.toString().replaceCharacter('\\','/');
    checkText(path,1024);
    check(path.endsWithIgnoreCase(".wav") && !path.startsWithChar('/') &&
          !path.containsAnyOf(":*?\"<>|") && !path.contains("//"),"Expected a relative WAV file path.");
    File file=folder;
    for(const auto& part:juce::StringArray::fromTokens(path,"/","")) {
        check(part.isNotEmpty() && !part.endsWithChar('.') && !part.endsWithChar(' '),
              "Invalid sample path component.");
#if JUCE_WINDOWS
        const auto stem=part.upToFirstOccurrenceOf(".",false,false).trim().toUpperCase();
        check(stem!="CON" && stem!="PRN" && stem!="AUX" && stem!="NUL" &&
              !(stem.length()==4 && (stem.startsWith("COM") || stem.startsWith("LPT")) &&
                juce::CharacterFunctions::isDigit(stem[3])),"Reserved device name.");
#endif
        file=file.getChildFile(part);
        check(!file.isSymbolicLink(),"Linked sample paths are unsupported.");
    }
    check(file.existsAsFile(),"Missing WAV: "+path);
    const File resolved=file.withSymbolicLinksResolved();
    check(resolved.isAChildOf(folder),"Sample must be inside the map folder.");
    return resolved;
}

// Bounded RIFF/WAVE decoder. Parse only fmt and data, skipping unrelated
// metadata without loading it into memory. Reuse each decoded file per map.
inline uint32_t u16(const uint8_t* p) { return uint32_t(p[0]) | (uint32_t(p[1])<<8); }
inline uint32_t u32(const uint8_t* p) { return u16(p) | (u16(p+2)<<16); }
inline float decode(const uint8_t* p,int bits,bool floating) {
    if(floating) {
        if(bits==32) {
            const uint32_t word=u32(p);
            float value;
            std::memcpy(&value,&word,sizeof(value));
            return value;
        }
        const uint64_t word=u32(p) | (uint64_t(u32(p+4))<<32);
        double value;
        std::memcpy(&value,&word,sizeof(value));
        return float(value);
    }
    if(bits==8) return (int(p[0])-128)/128.f;
    if(bits==16) return (int(u16(p)^0x8000u)-0x8000)/32768.f;
    if(bits==24) {
        const int word=int(u16(p)) | (int(p[2])<<16);
        return ((word^0x800000)-0x800000)/8388608.f;
    }
    return float(int64_t(u32(p)^0x80000000u)-2147483648LL)/2147483648.f;
}
inline Wave readWave(juce::InputStream& input,size_t& remaining) {
    const auto bytes=input.getTotalLength();
    check(bytes>=44 && bytes<=128*1024*1024,"Unreadable or oversized WAV.");
    uint8_t h[40]{};
    auto header=[&](int64_t offset,int n) {
        check(input.setPosition(offset) && input.read(h,n)==n,"Truncated WAV header.");
    };
    header(0,12);
    check(!std::memcmp(h,"RIFF",4) && !std::memcmp(h+8,"WAVE",4),"Expected RIFF WAVE audio.");
    const int64_t end=int64_t(u32(h+4))+8;
    check(end<=bytes && end>=44,"Truncated WAV file.");
    int channels=0,rate=0,bits=0,stride=0,chunks=0;
    bool floating=false;
    int64_t dataOffset=0,dataSize=0;
    for(int64_t pos=12;pos<end;) {
        check(++chunks<=4096 && pos+8<=end,"Invalid WAV chunk list.");
        header(pos,8);
        const int64_t size=u32(h+4);
        pos+=8;
        check(pos+size<=end,"Truncated WAV chunk.");
        if(!std::memcmp(h,"fmt ",4)) {
            check(!channels && size>=16,"Invalid WAV format chunk.");
            header(pos,int(std::min<int64_t>(size,40)));
            uint32_t type=u16(h);
            if(type==0xfffe) {
                constexpr uint8_t suffix[]={0,0,0x10,0,0x80,0,0,0xaa,0,0x38,0x9b,0x71};
                check(size>=40 && u16(h+16)>=22 && !std::memcmp(h+28,suffix,12),
                      "Unsupported extensible WAV format.");
                type=u32(h+24);
            }
            channels=int(u16(h+2));
            bits=int(u16(h+14));
            stride=int(u16(h+12));
            floating=type==3;
            check((type==1 && (bits==8 || bits==16 || bits==24 || bits==32)) ||
                  (floating && (bits==32 || bits==64)),"Expected integer PCM or floating-point WAV.");
            check((channels==1 || channels==2) && stride==channels*(bits/8),"Expected mono or stereo WAV.");
            check(u32(h+4)>=8000 && u32(h+4)<=192000,"WAV rate must be 8000 to 192000 Hz.");
            rate=int(u32(h+4));
        } else if(!std::memcmp(h,"data",4)) {
            check(!dataOffset && size>0,"Invalid WAV data chunk.");
            dataOffset=pos;
            dataSize=size;
        }
        pos+=size+(size&1);
    }
    check(channels && dataOffset && dataSize%stride==0,"Missing format or incomplete WAV frames.");
    const size_t count=size_t(dataSize/stride);
    check(count>=4 && count<=size_t(rate)*60,"WAV must contain 4 frames to 60 seconds of audio.");
    check(count<=remaining,"Bank exceeds 24 Mi stereo frames.");
    check(input.setPosition(dataOffset),"Cannot seek to WAV data.");
    Wave wave;
    wave.rate=rate;
    wave.data.resize(count);
    remaining-=count;
    std::vector<uint8_t> block(2048*size_t(stride));
    for(size_t i=0;i<count;) {
        const size_t n=std::min<size_t>(2048,count-i);
        const int wanted=int(n)*stride;
        check(input.read(block.data(),wanted)==wanted,"Incomplete WAV data.");
        const auto* p=block.data();
        for(size_t j=0;j<n;++j,p+=stride) {
            const float l=decode(p,bits,floating),r=channels==1?l:decode(p+bits/8,bits,floating);
            if(!(std::abs(l)<=16.f && std::abs(r)<=16.f)) throw String("Invalid WAV sample.");
            wave.data[i++]={l,r};
        }
    }
    return wave;
}

inline void addRegion(Bank& bank,const File& folder,const juce::var& v,
                      std::map<String,size_t>& decoded,size_t& remaining) {
    const auto& obj=object(v,{"file","root","lo","hi","velLo","velHi","gainDb","tune",
                              "start","end","loopStart","loopEnd","xfade"});
    Region z;
    z.root=integer(obj,"root",-1,0,127);
    check(z.root>=0,"A MIDI root is required.");
    z.lo=integer(obj,"lo",0,0,127);
    z.hi=integer(obj,"hi",127,z.lo,127);
    z.velLo=integer(obj,"velLo",1,1,127);
    z.velHi=integer(obj,"velHi",127,z.velLo,127);
    z.cents=float(number(obj,"tune",0,-1200,1200));
    z.gain=float(std::pow(10.,number(obj,"gainDb",0,-60,18)/20.));
    const bool embedded=stock::key(bank.path);
    const auto& file=obj.getProperty("file");
    String key;
    if(embedded) {
        check(file.isString() && file.toString().endsWith(".wav"),"Invalid factory WAV.");
        key=String(bank.path).upToLastOccurrenceOf("/",true,false)+file.toString();
    } else {
        key=samplePath(folder,file).getFullPathName();
    }
    const auto added=decoded.emplace(key,bank.waves.size());
    if(added.second) {
        std::unique_ptr<juce::InputStream> source;
        if(embedded) source=stock::stream(key.toStdString());
        else source=File(key).createInputStream();
        check(source!=nullptr,"Missing source "+key);
        bank.waves.push_back(readWave(*source,remaining));
    }
    z.wave=added.first->second;
    const auto& wave=bank.waves[z.wave];
    const int length=int(wave.data.size());
    z.start=integer(obj,"start",0,0,length-4);
    z.end=integer(obj,"end",length,z.start+4,length);
    if(obj.hasProperty("loopStart") || obj.hasProperty("loopEnd") || obj.hasProperty("xfade")) {
        z.loopStart=integer(obj,"loopStart",-1,z.start,z.end-16);
        z.loopEnd=integer(obj,"loopEnd",-1,z.loopStart+16,z.end);
        check(z.loopStart>=0 && z.loopEnd>=0,"A loop needs both loopStart and loopEnd.");
        const int span=z.loopEnd-z.loopStart;
        z.xfade=integer(obj,"xfade",std::min(span/4,wave.rate*12/1000),0,span/2);
    }
    bank.regions.push_back(z);
}

inline void buildLookup(Bank& bank) {
    std::map<std::array<int,5>,uint16_t> groups;
    for(size_t index=0;index<bank.regions.size();++index) {
        const auto& z=bank.regions[index];
        const auto id=std::array<int,5>{z.root,z.lo,z.hi,z.velLo,z.velHi};
        const auto added=groups.emplace(id,uint16_t(groups.size()));
        const uint16_t group=added.first->second;
        if(added.second) {
            // Validate group intersections before root selection. Otherwise
            // an intervening, closer root could hide a malformed overlap.
            for(const auto& members:bank.groups) {
                const auto& other=bank.regions[members.front()];
                if(z.root==other.root && z.lo<=other.hi && other.lo<=z.hi &&
                   z.velLo<=other.velHi && other.velLo<=z.velHi)
                    throw String("Overlapping zones for root ")+String(z.root)+
                        ". Use identical limits for round robin, or separate key and velocity ranges.";
            }
            bank.groups.emplace_back();
        }
        bank.groups[group].push_back(uint16_t(index));
        if(!added.second) continue;
        for(int key=z.lo;key<=z.hi;++key) for(int vel=z.velLo;vel<=z.velHi;++vel) {
            auto& slot=bank.lookup[size_t(128*key+vel)];
            if(slot) {
                const int root=bank.regions[bank.groups[slot-1].front()].root;
                const int old=std::abs(key-root),next=std::abs(key-z.root);
                if(old<next || (old==next && root<z.root)) continue;
            }
            slot=uint16_t(group+1);
        }
    }
}
} // namespace detail

// Call only on a loader thread. Publication and ownership are external, so
// rendering never allocates, locks or releases the last reference to PCM.
inline std::shared_ptr<const Bank> load(const std::string& path,juce::String& error) {
    using namespace detail;
    error.clear();
    try {
        check(!path.empty() && path.size()<=4096 && path.find('\0')==std::string::npos &&
              juce::CharPointer_UTF8::isValidString(path.data(),int(path.size())),"Invalid map path.");
        const String text=String::fromUTF8(path.data(),int(path.size()));
        const bool embedded=stock::key(path);
        check((embedded || File::isAbsolutePath(text)) && text.endsWithIgnoreCase(".duetmap"),
              "Expected a factory map or an absolute path to a .duetmap.");
        File folder;
        std::unique_ptr<juce::InputStream> source;
        if(embedded) {
            source=stock::stream(path);
        } else {
#if JUCE_WINDOWS
            check(juce::CharacterFunctions::isLetter(text[0]) && text[1]==':' &&
                  (text[2]=='/' || text[2]=='\\') && !text.substring(2).containsChar(':'),
                  "Choose a map on a local drive.");
#endif
            const File map(text);
            check(map.existsAsFile() && !map.isSymbolicLink(),"Missing or linked map file.");
            folder=map.getParentDirectory().withSymbolicLinksResolved();
            check(folder.isDirectory() && !folder.getFullPathName().startsWith("\\\\"),"Invalid map directory.");
            source=map.createInputStream();
        }
        check(source!=nullptr,"Unable to open map.");
        auto& input=*source;
        const auto length=input.getTotalLength();
        check(length>0 && length<=1024*1024,"Map must be at most 1 MiB.");
        std::string bytes(size_t(length),'\0');
        check(input.read(bytes.data(),int(length))==length && bytes.find('\0')==std::string::npos &&
              juce::CharPointer_UTF8::isValidString(bytes.data(),int(length)),"Expected readable UTF-8 JSON.");
        const int bom=bytes.compare(0,3,"\xef\xbb\xbf")==0?3:0;
        juce::var json;
        const auto parsed=juce::JSON::parse(String::fromUTF8(bytes.data()+bom,int(length)-bom),json);
        check(parsed.wasOk(),parsed.getErrorMessage());
        const auto& obj=object(json,{"duetmap","name","zones"});
        check(integer(obj,"duetmap",0,1,1)==1,"Expected duetmap version 1.");
        const auto* zones=obj.getProperty("zones").getArray();
        check(zones && zones->size()>0 && zones->size()<=int(maxZones),"Expected 1 to 512 zones.");
        auto bank=std::make_shared<Bank>();
        bank->path=path;
        auto name=stock::label(path).upToLastOccurrenceOf(".",false,false);
        if(obj.hasProperty("name")) {
            check(obj.getProperty("name").isString(),"Expected a text name.");
            name=obj.getProperty("name").toString().trim();
        }
        checkText(name,160);
        bank->name=name.toStdString();
        size_t remaining=maxFrames;
        std::map<String,size_t> decoded;
        for(int i=0;i<zones->size();++i) {
            try {addRegion(*bank,folder,zones->getReference(i),decoded,remaining);}
            catch(const String& why) {throw String("Zone ")+String(i+1)+": "+why;}
        }
        buildLookup(*bank);
        static std::atomic<uint64_t> serial{0};
        bank->serial=serial.fetch_add(1,std::memory_order_relaxed)+1;
        return bank;
    } catch(const juce::String& message) {
        error=message;
    } catch(const std::exception& failure) {
        error="Cannot load multisample bank: "+juce::String::fromUTF8(failure.what());
    }
    return {};
}

namespace detail {
// The windowed sinc stretches with playback speed to attenuate content above
// the new Nyquist limit. Bound the work for extreme pitch bends. Generate one
// shared table during prepare, never on first note or inside processBlock.
struct Sinc {
    static constexpr int radius=8,resolution=1024;
    std::array<float,radius*resolution+1> taps{};
    Sinc() {
        constexpr double pi=3.141592653589793;
        taps[0]=1;
        for(size_t i=1;i<taps.size();++i) {
            const double x=pi*double(i)/resolution;
            const double window=.42+.5*std::cos(x/radius)+.08*std::cos(2*x/radius);
            taps[i]=float(std::sin(x)/x*window);
        }
    }
    Stereo read(const Wave& wave,const Region& z,double pos,double step,bool wrap,bool cycled) const noexcept {
        const int center=int(pos);
        const float fraction=float(pos-center);
        const float stretch=float(std::clamp(step,1.,8.));
        const float scale=float(resolution)/stretch;
        const int width=int(std::ceil(radius*stretch));
        const int loop=z.loopEnd-z.loopStart;
        Stereo result;
        float sum=0;
        for(int i=1-width;i<=width;++i) {
            const float phase=std::abs(i-fraction)*scale;
            const int j=int(phase);
            if(j>=radius*resolution) continue;
            const float w=taps[j]+(phase-j)*(taps[j+1]-taps[j]);
            int k=center+i;
            if(wrap && (k>=z.loopEnd || (cycled && k<z.loopStart)))
                k=z.loopStart+((k-z.loopStart)%loop+loop)%loop;
            const auto& source=wave.data[size_t(std::clamp(k,z.start,z.end-1))];
            result.l+=source.l*w;
            result.r+=source.r*w;
            sum+=w;
        }
        const float norm=1.f/sum;
        return {result.l*norm,result.r*norm};
    }
};
} // namespace detail

// The voice keeps indices only. Its generation must match the current bank
// before either an index or a sample is read. A short residual fades the last
// output on replacement without retaining any reference to the previous PCM.
struct Voice {
    uint64_t generation=0;
    size_t region=0;
    double position=0,step=0,target=0;
    float gainL=0,gainR=0,width=1,goalL=0,goalR=0,goalWidth=1,rise=0;
    Stereo previous,residual;
    float fade=0;
    bool playing=false,loop=false,cycled=false;
    bool active() const noexcept {return playing || fade>0;}
};

class Player {
    const Bank* bank=nullptr;
    const detail::Sinc* interpolation=nullptr;
    uint64_t generation=1,serial=0;
    std::array<uint16_t,maxZones> counters{};
    float sampleRate=48000,slew=.01f,fadeStep=.01f;
    float level=0,tune=0,pan=0,width=1,start=0,riseStep=1,touch=0;
    int round=0,keyShift=0;
    bool useLoops=true;

    void invalidate(Voice& v) const noexcept {
        if(!v.generation || v.generation==generation) return;
        const auto tail=v.previous;
        v=Voice{};
        v.residual=tail;
        if(tail.l!=0 || tail.r!=0) v.fade=1;
    }
    void trigger(Voice& v,int note,float seed,float velocity) noexcept {
        // Mark even an unmapped note as attempted, so it costs no lookup
        // on subsequent control ticks and an ended sample never restarts.
        v.generation=generation;
        const int key=std::clamp(note+keyShift,0,127);
        const int vel=std::clamp(int(127.f*velocity+.5f),1,127);
        const uint16_t slot=bank->lookup[size_t(key*128+vel)];
        if(!slot) return;
        const size_t id=slot-1;
        const auto& group=bank->groups[id];
        size_t index=0;
        if(round==0) {
            index=counters[id];
            counters[id]=uint16_t(index+1<group.size()?index+1:0);
        } else if(round==2) {
            const float unit=.5f*(std::clamp(seed,-1.f,1.f)+1.f);
            index=std::min(group.size()-1,size_t(unit*float(group.size())));
        }
        v.region=group[index];
        const auto& z=bank->regions[v.region];
        v.loop=useLoops && z.loopEnd>0;
        const int limit=v.loop?z.loopEnd-z.xfade:z.end;
        v.position=z.start+double(start)*(limit-z.start-1);
        v.playing=true;
    }
public:
    // The engine holds the shared_ptr. Only exchange the raw view at the
    // audio block boundary, while the newly published bank is still owned.
    void attach(const Bank* next) noexcept {
        const auto id=next?next->serial:0;
        if(next!=bank || id!=serial) {
            bank=next;
            serial=id;
            reset();
        }
    }
    void prepare(float sr) {
        static const detail::Sinc table;
        interpolation=&table;
        sampleRate=std::max(8000.f,sr);
        slew=-std::expm1(-520.f/sampleRate);
        fadeStep=1.f/(.003f*sampleRate);
        reset();
    }
    void reset() noexcept {
        counters.fill(0);
        ++generation;
    }
    bool enabled() const noexcept {return bank && level>0;}
    void set(const Values& v) noexcept {
        level=v["msLevel"];
        keyShift=int(std::round(v["msTune"]));
        tune=keyShift+.01f*v["msFine"];
        pan=v["msPan"];
        width=.01f*v["msWidth"];
        start=.01f*v["msStart"];
        riseStep=1.f/std::max(1.f,.001f*sampleRate*v["msRise"]);
        touch=v["msTouch"];
        useLoops=v["msLoop"]<.5f;
        round=int(v["msRound"]);
    }
    void update(Voice& v,int note,float root,float seed,float velocity,float depth,float globalPan,
                const float* mods,bool first) noexcept {
        if(first) v=Voice{};
        else invalidate(v);
        if(!bank || !interpolation || !std::isfinite(root)) return;
        const float volume=std::clamp(level+(mods?mods[0]:0.f),0.f,1.f);
        if(!v.generation && volume>0) trigger(v,note,seed,velocity);
        if(!v.playing) return;
        const auto& z=bank->regions[v.region];
        const auto& wave=bank->waves[z.wave];
        // root is cycles per output frame, and already includes bend, slide
        // and pitch modulation. Retain the active zone during legato slides.
        const double ratio=root*(wave.rate/440.)*std::exp2((69.-z.root+tune+.01*z.cents)/12.);
        v.target=std::clamp(ratio,.00001,512.);
        const float balance=std::clamp(pan*depth+globalPan,-1.f,1.f);
        const float gain=z.gain*volume*(1-touch*(1-velocity));
        v.goalL=gain*std::min(1.f,1-balance);
        v.goalR=gain*std::min(1.f,1+balance);
        v.goalWidth=width*depth;
        if(v.step==0) {
            v.step=v.target;
            v.gainL=v.goalL;
            v.gainR=v.goalR;
            v.width=v.goalWidth;
        }
    }
    void render(Voice& v,float& left,float& right) const noexcept {
        invalidate(v);
        Stereo out;
        if(v.fade>0) {
            out={v.residual.l*v.fade,v.residual.r*v.fade};
            v.fade=std::max(0.f,v.fade-fadeStep);
        }
        if(v.playing) {
            const auto& z=bank->regions[v.region];
            const auto& wave=bank->waves[z.wave];
            v.step+=slew*(v.target-v.step);
            v.gainL+=slew*(v.goalL-v.gainL);
            v.gainR+=slew*(v.goalR-v.gainR);
            v.width+=slew*(v.goalWidth-v.width);
            v.rise=std::min(1.f,v.rise+riseStep);
            auto x=interpolation->read(wave,z,v.position,v.step,v.loop && !z.xfade,v.cycled);
            if(v.loop && z.xfade && v.position>=z.loopEnd-z.xfade) {
                const double offset=v.position-(z.loopEnd-z.xfade);
                const auto y=interpolation->read(wave,z,z.loopStart+offset,v.step,false,false);
                const float t=float(offset/z.xfade);
                const float f=t*t*(3-2*t);
                x.l+=f*(y.l-x.l);
                x.r+=f*(y.r-x.r);
            }
            const float mid=.5f*(x.l+x.r),side=.5f*(x.l-x.r)*v.width;
            const double edge=std::min(.0015*sampleRate*v.step,.2*(z.end-z.start));
            const float amp=v.rise*(v.loop?1.f:float(std::min(1.,(z.end-v.position)/edge)));
            out.l+=(mid+side)*amp*v.gainL;
            out.r+=(mid-side)*amp*v.gainR;
            v.position+=v.step;
            if(v.loop && v.position>=z.loopEnd) {
                const int next=z.loopStart+z.xfade;
                v.position=next+std::fmod(v.position-z.loopEnd,double(z.loopEnd-next));
                v.cycled=true;
            } else if(v.position>=z.end) v.playing=false;
        }
        v.previous=out;
        left+=out.l;
        right+=out.r;
    }
};
} // namespace multi
