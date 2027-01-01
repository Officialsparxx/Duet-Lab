#pragma once
#include "Model.h"
#include "Operators.h"
#include "Multisample.h"

namespace duet {
// Keep every existing host slot and choice scale intact. B duplicates only
// the pitched voice engine. Space, the sequencer and the master are shared.
inline bool engineSpec(const Spec& s) {
    const auto& p=s.page;
    return p.rfind("FM ",0)==0 || p=="Additive" || p=="Partials" || p=="Multisample" || p=="Routing";
}
inline bool voiceSpec(const Spec& s) {
    const auto& p=s.page;
    return engineSpec(s) || p=="Macro" || p=="Voices" || p=="Sources" || p=="Contour" || p=="Motion" ||
           p=="Matrix" || p=="Rhythm" || p=="Acoustic" || p=="Grain" || p=="Studio" ||
           p=="Modulators" || p.rfind("Table ",0)==0 || p.rfind("Envelope ",0)==0;
}
inline bool extraSpec(const Spec& s) {
    return engineSpec(s) || s.page=="Stack" || s.page.rfind("B ",0)==0 || s.page.rfind("Envelope ",0)==0;
}
inline void addStack(std::vector<Spec>& out) {
    for(int i=1;i<=8;++i) {
        const auto id=std::string("route")+std::to_string(i);
        const auto first=2*((i-1)/2)+1;
        const auto page="Envelope "+std::to_string(first)+"-"+std::to_string(first+1);
        // Unique host labels on paired rows. No changes to existing source lists.
        const auto label=std::to_string(i)+" ";
        out.insert(out.end(),{
            {id+"Mode",label+"Mode",page,{"Off","Envelope","Source x Env"}},
            {id+"A",label+"Attack",page,"ms",1,8000,8,1,150},
            {id+"D",label+"Decay",page,"ms",5,9000,330,1,400},
            {id+"S",label+"Sustain",page,"",0,1,.18f},
            {id+"R",label+"Release",page,"ms",5,14000,245,1,550},
            {id+"Curve",label+"Curve",page,"",.25f,4,1,.01f}
        });
    }
    out.insert(out.end(),{
        {"dualOn","Stack","Stack",{"Off","On"}},
        {"dualA","Level A","Stack","",0,1,1},
        {"dualB","Level B","Stack","",0,1,.65f}
    });
    const size_t n=out.size();
    for(size_t i=0;i<n;++i) if(voiceSpec(out[i])) {
        auto b=out[i];
        b.id="b_"+b.id;
        b.page="B "+b.page;
        out.push_back(std::move(b));
    }
}
// Append to the entire 0.6 list (including all B controls), preserving
// the VST3 automation indices and existing choice-label ranges.
inline void addEngines(std::vector<Spec>& out) {
    const size_t start=out.size();
    ops::add(out);
    multi::add(out);
    for(int i=1;i<=8;++i)
        out.push_back({"route"+std::to_string(i)+"Send","Route "+std::to_string(i),"Routing",
             {"Matrix","FM 1 level","FM 2 level","FM 3 level","FM 4 level","FM index","Add level","Add tilt","Map level"}});
    const size_t end=out.size();
    for(size_t i=start;i<end;++i) {
        auto b=out[i];
        b.id="b_"+b.id;
        b.page="B "+b.page;
        out.push_back(std::move(b));
    }
}
inline const std::vector<Spec>& specs();
inline const std::vector<std::pair<size_t,size_t>>& dualSlots() {
    static const auto indices=[]{
        std::vector<std::pair<size_t,size_t>> result;
        Values index(specs());
        for(const auto& s:specs()) if(voiceSpec(s))
            result.emplace_back(index.index(s.id.c_str()),index.index(("b_"+s.id).c_str()));
        return result;
    }();
    return indices;
}
inline bool dualEligible(const Patch& p) {
    auto on=[&](const std::string& k,int n=1) {
        const auto it=p.values.find(k);
        return it!=p.values.end() && it->second>=n;
    };
    return !on("role",4) && !on("kitMode") && !on("osOn") && !on("cbOn");
}
inline void dualLoad(Patch& target,const Patch& source) {
    if(!dualEligible(source) || !dualEligible(target)) return;
    for(const auto& s:specs()) if(voiceSpec(s)) {
        const auto it=source.values.find(s.id);
        target.values["b_"+s.id]=it==source.values.end()?s.init:it->second;
    }
    target.waves[grainBSlot]=source.waves[grainSlot];
    target.waves[mapBSlot]=source.waves[mapSlot];
    target.layerName=source.name;
    target.values["dualOn"]=1;
}
inline void dualSwap(Patch& target) {
    if(!dualEligible(target)) return;
    auto swapPair=[&](const std::string& a,float a0,const std::string& b,float b0) {
        auto& v=target.values;
        auto la=v.try_emplace(a,a0).first;
        auto lb=v.try_emplace(b,b0).first;
        std::swap(la->second,lb->second);
    };
    for(const auto& s:specs()) if(voiceSpec(s))
        swapPair(s.id,s.init,"b_"+s.id,s.init);
    swapPair("dualA",1.f,"dualB",.65f);
    std::swap(target.waves[grainSlot],target.waves[grainBSlot]);
    std::swap(target.waves[mapSlot],target.waves[mapBSlot]);
    if(target.layerName.empty()) target.layerName="Second voice";
    std::swap(target.name,target.layerName);
}
}
