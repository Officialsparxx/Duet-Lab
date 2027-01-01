#pragma once
#include <juce_audio_utils/juce_audio_utils.h>
#include "Model.h"
#include "Stack.h"
#include "Signature.h"
#include "Synth.h"
#include "Mix.h"
#include "Music.h"
#include "OneShot.h"
#include "Nocturne.h"
#include <stdexcept>
#include "../banks05/Catalog.h"
#include "../generated/Catalog.h"

namespace duet {
using namespace juce;
inline const std::vector<Spec>& specs() {
    static const auto all = [] {
        std::vector<Spec> s {
            {"tone","Tone","Macro","",0,1,.5f}, {"motion","Motion","Macro","",0,1,.5f},
            {"depth","Depth","Macro","",0,1,.5f}, {"edge","Edge","Macro","",0,1,.5f},
            {"output","Output","Master","dB",-36,6,0,.1f},
            {"input","Input","Insert","dB",-24,18,0,.1f},
            {"wet","Blend","Insert","",0,1,1},
            {"chord","Hold","Insert",{"Off","Note","Minor","Major","Fifth","Minor 7","Major 7"}},
            {"root","Root","Insert","",24,84,48,1},
            {"clock","Clock","Transport",{"Keys","Loop","Host"}},
            {"tempo","Tempo","Transport","bpm",40,240,104,1}
        };
        addSynth(s); addMix(s,true); addMusic(s);
        s.push_back({"power","Power","Master",{"Live","Sleep"}});
        addCarbon(s); addKit(s); addShots(s);
        for(int pair=0;pair<4;pair++) wt::add(s,pair);
        reson::add(s);cloud::add(s);pulse::add(s);studio::add(s);
        addStack(s);
        addEngines(s);
        if(s.size()>=Values::capacity) throw std::logic_error("Duet parameter capacity exceeded");
        return s;
    }();
    return all;
}
inline bool visible(const Spec& s, bool insert) {
    if(s.page.rfind("Table ",0)==0 || s.page=="Acoustic" || s.page=="Grain" || s.page=="Modulators"
        || s.page=="Matrix" || s.page=="Rhythm" || s.page=="Studio") return !insert;
    if (extraSpec(s)) return !insert;
    if (samplePage(s.page)) return !insert;
    return insert || (s.page!="Shape" && s.page!="Dynamics" && s.page!="Vocoder" && s.page!="Insert");
}
inline const Spec* findSpec(const std::string& id) {
    for (const auto& s:specs()) if (s.id==id) return &s;
    return nullptr;
}
inline NormalisableRange<float> range(const Spec& s) {
    NormalisableRange<float> r(s.lo,s.hi,s.step);
    if (s.centre!=0 && s.centre>s.lo && s.centre<s.hi) r.setSkewForCentre(s.centre);
    return r;
}
inline String display(const Spec& s, float f) {
    if (((s.id=="hp" || s.id=="monoLow" || s.id=="ceiling") && f==0) || (s.id=="gate" && f<=-85)) return "Off";
    if (!s.choices.empty()) return String(s.choices[size_t(jlimit(0,int(s.hi),roundToInt(f)))]);
    if (s.id=="root") return MidiMessage::getMidiNoteName(roundToInt(f),true,true,4);
    if (s.lo==0 && s.hi==1 && s.unit.empty()) return String(roundToInt(f*100))+"%";
    if (s.unit=="Hz" && f>=1000) return String(f/1000,2)+" kHz";
    if (s.unit=="ms" && f>=1000) return String(f/1000,2)+" s";
    const int digits = s.step>=1 || std::abs(f)>=100 ? 0 : s.step>=.1f || std::abs(f)>=10 ? 1 : 2;
    return String(f,digits)+(s.unit.empty() ? "" : " "+String(s.unit));
}
inline bool decode(const String&,Patch&,bool&,String&);
inline std::vector<Patch> buildFactory(bool fx) {
    std::vector<Patch> bank;
    if (fx) {
        bank.push_back({"Init / Through","Unprocessed stereo. Play a passage and choose Listen to measure the input.",{}});
        addMixPresets(bank);
    } else {
        bank.push_back({"Init / Open circuit","Play a note or start Loop. Open Sources to blend the two oscillators.",{}});
        addSignature(bank);
        addSynthPresets(bank);
        addCarbonPresets(bank);
        bank.push_back(defaultKit());
        // Keep all existing program indices. The browser groups these by family.
        for(int i=0;i<externalShot;i++) bank.push_back(oneShotPreset(i));
        addNocturne(bank);
    }
    for (const auto& item:sessions::catalog) if(item.effect==fx) {
        Patch next; String error; bool kind=false;
        if(!decode(String::fromUTF8(item.json),next,kind,error) || kind!=fx) {
            jassertfalse; // A missing row also fails the bank-count test.
            continue;
        }
        next.collection=item.menu;next.section=item.section;
        bank.push_back(std::move(next));
    }
    if(!fx) for (const auto& item:stock::programs) {
        Patch next; String error; bool kind=false;
        if(!decode(String::fromUTF8(item.json),next,kind,error) || kind) {
            jassertfalse;
            continue;
        }
        next.collection=item.menu;
        next.section=item.section;
        bank.push_back(std::move(next));
    }
    return bank;
}
// Share one immutable catalog between instances. Only initialize the requested kind.
inline const std::vector<Patch>& factory(bool fx) {
    if(fx) {static const auto insertBank=buildFactory(true);return insertBank;}
    static const auto synthBank=buildFactory(false);return synthBank;
}
inline Values expand(const Patch& p) {
    Values v(specs());
    for (auto& [id,value]:p.values) v.set(id.c_str(),value);
    return v;
}
inline Patch snapshot(const Values& v,bool fx,std::string name="My patch",std::string desc={}) {
    Patch p {name,desc,{}};
    for (auto& s:specs()) if (visible(s,fx)) p.values[s.id]=v[s.id.c_str()];
    return p;
}
inline String encode(const Patch& p,bool fx) {
    auto doc=new DynamicObject();
    var result(doc);
    auto values=new DynamicObject();
    doc->setProperty("duet",1);
    doc->setProperty("kind",fx?"insert":"synth");
    doc->setProperty("name",String(p.name));
    doc->setProperty("description",String(p.description));
    doc->setProperty("values",var(values));
    if(!fx && !p.waves[shotSlot].empty()) doc->setProperty("oneShotFile",String(p.waves[shotSlot]));
    if(!fx && !p.waves[grainSlot].empty()) doc->setProperty("grainFile",String(p.waves[grainSlot]));
    if(!fx && !p.waves[grainBSlot].empty()) doc->setProperty("grainFileB",String(p.waves[grainBSlot]));
    if(!fx && !p.waves[mapSlot].empty()) doc->setProperty("sampleMap",String(p.waves[mapSlot]));
    if(!fx && !p.waves[mapBSlot].empty()) doc->setProperty("sampleMapB",String(p.waves[mapBSlot]));
    if(!fx && !p.layerName.empty()) doc->setProperty("layerName",String(p.layerName));
    if (!fx && std::any_of(p.waves.begin(),p.waves.begin()+padCount,[](const auto& s){return !s.empty();})) {
        Array<var> files;
        for (int i=0;i<padCount;i++) files.add(String(p.waves[i]));
        doc->setProperty("waves",files);
    }
    for (auto& [id,f]:p.values) values->setProperty(Identifier(String(id)),double(f));
    return JSON::toString(result,false,7);
}
inline bool decode(const String& json,Patch& p,bool& fx,String& error) {
    var doc;
    auto fail=[&](String msg){error=msg; return false;};
    if (json.length()>262144 || JSON::parse(json,doc).failed() || !doc.isObject())
        return fail("Expected a Duet v1 JSON preset.");
    if (doc["format"].toString()=="DuetCarbon1") {
        // Original listening desk and prototype patches share this format.
        static const std::map<String,String> names{
            {"bass","cbBass"},{"kick","cbKick"},{"tune","cbTune"},{"level","cbLevel"},
            {"texture","cbTexture"},{"body","cbBody"},{"soften","cbSoften"},{"space","cbDuck"},
            {"kickLevel","cbKickLevel"},{"kickWidth","cbKickWidth"},{"gain","output"},
            {"release","cbRelease"},{"gate","cbGate"},{"flip","cbFlip"},{"follow","cbFollow"},{"mono","cbMono"}};
        auto imported=carbonDry(0);
        for(auto& prop:doc.getDynamicObject()->getProperties()) {
            if(prop.name.toString()=="format") continue;
            auto it=names.find(prop.name.toString());
            if(it==names.end()) return fail("Unknown Carbon field.");
            const auto& value=prop.value;
            if(!value.isInt() && !value.isDouble() && !value.isInt64()) return fail("Expected numeric Carbon values.");
            imported.values[it->second.toStdString()]=float(value);
        }
        if(!decode(encode(imported,false),p,fx,error)) return false;
        int bass=int(p.values.at("cbBass"));
        p.name=carbonDry(bass).name;
        if(p.values["cbKickLevel"]>0)
            p.name+=" + "+std::string(carbon::bank[14+int(p.values["cbKick"])].name);
        p.description="Imported Carbon settings. Use Texture and Kick level to compare the two layers.";
        return true;
    }
    if(!doc["duet"].isInt() || int(doc["duet"])!=1) return fail("Expected a Duet v1 JSON preset.");
    auto kind=doc["kind"].toString();
    if (kind!="synth" && kind!="insert") return fail("Unknown preset kind.");
    fx=kind=="insert";
    auto obj=doc["values"].getDynamicObject();
    if (!obj || obj->getProperties().size()==0) return fail("No values in preset.");
    Patch out{doc["name"].toString().substring(0,90).toStdString(),
              doc["description"].toString().substring(0,300).toStdString(),{}};
    if (out.name.empty()) out.name="Shared patch";
    if(doc.hasProperty("oneShotFile")) {
        const auto& path=doc["oneShotFile"];
        if(fx || !path.isString() || !wavePath(path.toString())) return fail("Expected a local One Shot WAV.");
        out.waves[shotSlot]=path.toString().toStdString();
    }
    if(doc.hasProperty("grainFile")) {
        const auto& path=doc["grainFile"];
        if(fx || !path.isString() || !wavePath(path.toString())) return fail("Expected a local Grain WAV.");
        out.waves[grainSlot]=path.toString().toStdString();
    }
    if(doc.hasProperty("grainFileB")) {
        const auto& path=doc["grainFileB"];
        if(fx || !path.isString() || !wavePath(path.toString())) return fail("Expected a local layer B Grain WAV.");
        out.waves[grainBSlot]=path.toString().toStdString();
    }
    if(!fx && doc["layerName"].isString()) out.layerName=doc["layerName"].toString().substring(0,90).toStdString();
    for(int i=0;i<2;++i) {
        const Identifier key(i?"sampleMapB":"sampleMap");
        if(!doc.hasProperty(key)) continue;
        const auto& path=doc[key];
        if(fx || !path.isString() || !mapPath(path.toString())) return fail("Expected a local .duetmap.");
        out.waves[i?mapBSlot:mapSlot]=path.toString().toStdString();
    }
    if(doc.hasProperty("waves")) {
        auto* files=doc["waves"].getArray();
        if(fx || !files || files->size()!=padCount) return fail("Invalid Kit sample list.");
        for(int i=0;i<padCount;i++) {
            auto& file=files->getReference(i);
            auto path=file.toString();
            if(!file.isString() || (path.isNotEmpty() && !wavePath(path))) return fail("Expected a local WAV path.");
            out.waves[i]=path.toStdString();
        }
    }
    for (auto& prop:obj->getProperties()) {
        auto id=prop.name.toString(); auto s=findSpec(id.toStdString()); auto value=prop.value;
        if (!s || !visible(*s,fx)) return fail("Unknown parameter  /  "+id);
        if (!(value.isDouble() || value.isInt() || value.isInt64()))
            return fail("Expected a numeric value for "+id);
        const auto n=float(value);
        if (!std::isfinite(n) || n<s->lo || n>s->hi || (s->step==1 && std::round(n)!=n))
            return fail("Out of range  /  "+id);
        out.values[s->id]=range(*s).snapToLegalValue(n);
    }
    p=std::move(out);
    return true;
}
inline bool readPatch(File file,Patch& p,bool& fx,String& err) {
    if (!file.existsAsFile() || file.getSize()>262144) {err="Preset missing or over 256 KB."; return false;}
    return decode(file.loadFileAsString(),p,fx,err);
}
#ifdef DUET_CONSOLE
inline File testRoot;
#endif
inline File home() {
#ifdef DUET_CONSOLE
    if (testRoot!=File()) return testRoot;
#endif
    return File::getSpecialLocation(File::userDocumentsDirectory).getChildFile("Duet Lab");
}
inline File links() {return home().getChildFile("Sessions");}
inline String schema(bool fx) {
    Array<var> rows;
    for (auto& s:specs()) if (visible(s,fx)) {
        auto row=new DynamicObject(); rows.add(var(row));
        row->setProperty("id",String(s.id)); row->setProperty("label",String(s.label));
        row->setProperty("page",String(s.page)); row->setProperty("unit",String(s.unit));
        row->setProperty("min",s.lo); row->setProperty("max",s.hi);
        row->setProperty("step",s.step); row->setProperty("default",s.init);
        if (!s.choices.empty()) {
            Array<var> options;
            for (auto& o:s.choices) options.add(String(o));
            row->setProperty("choices",options);
        }
    }
    return JSON::toString(var(rows),false,7);
}

// Broadband guidance uses input before trim. Energies are first-order
// crossovers for coarse comparisons only; no loudness or true-peak claims.
struct Reading {
    float peak{}, rms{}, bass{}, treble{}, correlation{};
    String describe() const {
        return "Peak "+String(peak,1)+" dBFS     RMS "+String(rms,1)+" dBFS     L/R "+String(correlation,2);
    }
    Patch suggest(bool polish) const {
        Patch p;
        p.name=polish?"Listen / Finish":"Listen / Prep";
        p.description=describe().toStdString();
        auto& v=p.values;
        if (rms < -66) { p.description="Too quiet. Play a representative section and listen again."; return p; }
        if (!polish) {
            v["input"]=jlimit(-12.f,9.f,std::min(-19.f-rms,-5.f-peak));
            v["hp"]=bass>-9.f ? 22.f:38.f;
            if (treble>-9) v["deess"]=.2f;
            if (bass>-4) v["low"]=-1.25f;
            if (peak-rms>13) {
                v["threshold"]=jlimit(-42.f,-6.f,rms+v["input"]+6.f);
                v["ratio"]=1.8f; v["compAttack"]=18; v["compRelease"]=130;
                v["parallel"]=.8f;
            }
        } else {
            v["threshold"]=jlimit(-43.f,-7.f,rms+4.f);
            v["ratio"]=1.45f; v["compAttack"]=26; v["compRelease"]=160;
            v["parallel"]=.75f; v["warmth"]=.11f;
            v["width"]=correlation<.1f?.88f:1.0f;
            v["high"]=treble < -24?.7f:0.f;
            v["makeup"]=jlimit(0.f,2.f,-2.f-peak);
            v["ceiling"]=-1.2f;
        }
        return p;
    }
};
struct Probe {
    double energy{},cross{},el{},er{},bass{},top{},prevL{},prevR{},lowL{},lowR{},a{},b{};
    float peak{};
    int64_t count{};
    void start(double sr) {
        *this={}; a=1-std::exp(-6.283185307*125/sr); b=1-std::exp(-6.283185307*6200/sr);
    }
    void push(float l,float r) noexcept {
        peak=std::max(peak,std::max(std::abs(l),std::abs(r)));
        el+=l*l; er+=r*r; cross+=l*r;
        lowL+=a*(l-lowL); lowR+=a*(r-lowR);
        prevL+=b*(l-prevL); prevR+=b*(r-prevR);
        bass+=lowL*lowL+lowR*lowR;
        top+=(l-prevL)*(l-prevL)+(r-prevR)*(r-prevR);
        ++count;
    }
    Reading read() const {
        auto db=[](double power){return float(10*std::log10(std::max(1.e-12,power)));};
        auto e=std::max(1.e-12,el+er);
        return {db(peak*peak),db(e/(2*std::max<int64_t>(1,count))),db(bass/e),db(top/e),
            float(cross/std::max(1.e-12,std::sqrt(el*er)))};
    }
};
}
