#pragma once
#include "Model.h"
#include "../layer/Engine.h"

namespace carbon { const Sampler& resources(); }

namespace duet {
// Append-only host parameters. An omitted Carbon block selects the legacy engine.
inline void addCarbon(std::vector<Spec>& out) {
    constexpr auto page="Carbon";
    auto sounds=[&](const char* id,const char* label,int first,int n) {
        Spec s(id,label,page,"",0,float(n-1),0,1);
        for(int i=first;i<first+n;++i) s.choices.emplace_back(carbon::bank[i].name);
        out.push_back(std::move(s));
    };
    out.push_back({"cbOn","Source",page,{"Off","On"}});
    sounds("cbBass","808",0,carbon::numBass);
    sounds("cbKick","Kick",carbon::numBass,carbon::numKicks);
    out.insert(out.end(),{
        {"cbTune","Tuning",page,{"Original","Nearest C","Low C"}},
        {"cbLevel","Bass level",page,"%",0,100,100,1},
        {"cbTexture","Texture",page,"%",0,100,0,1},
        {"cbBody","Body",page,"dB",-6,6,0,.1f},
        {"cbSoften","Soften",page,"%",0,100,0,1},
        {"cbDuck","Duck",page,"%",0,100,0,1},
        {"cbKickLevel","Kick level",page,"%",0,100,0,1},
        {"cbKickWidth","Kick width",page,"%",0,100,0,1},
        {"cbRelease","Release",page,"ms",5,600,55,1,80},
        {"cbGate","Gate",page,{"Off","On"}},
        {"cbFlip","Flip",page,{"Off","On"}},
        {"cbFollow","Follow",page,{"Off","On"}},
        {"cbMono","Mono",page,{"Off","On"}},
        {"cbSynth","Synth layer",page,"%",0,100,0,1}
    });
}
inline carbon::Controls carbonControls(const Values& v) {
    carbon::Controls c;
    c.bass=int(v["cbBass"]); c.kick=int(v["cbKick"]); c.tune=int(v["cbTune"]);
    c.level=v["cbLevel"]; c.texture=v["cbTexture"]; c.body=v["cbBody"];
    c.soften=v["cbSoften"]; c.space=v["cbDuck"]; c.kickLevel=v["cbKickLevel"];
    c.kickWidth=v["cbKickWidth"]; c.release=v["cbRelease"];
    c.gate=v["cbGate"]>.5f; c.flip=v["cbFlip"]>.5f; c.follow=v["cbFollow"]>.5f;
    c.mono=v["cbMono"]>.5f; c.gain=0; // shared Duet master is the only output trim
    return c;
}
inline Patch carbonDry(int index) {
    const std::string name=carbon::bank[index].name;
    return {"Carbon / "+name, "Original 808 at MIDI 60. Raise Texture for stereo harmonics or Kick level for a separate hit.",
        {{"cbOn",1},{"cbBass",float(index)},{"role",1},{"output",-6}}};
}
inline void addCarbonPresets(std::vector<Patch>& out) {
    for(int i=0;i<carbon::numBass;++i) out.push_back(carbonDry(i));
    out.insert(out.end(),{
        {"Carbon / Quick Cut + Texture","Subtle stereo harmonics. Turn Texture down to compare with the original.",
            {{"cbOn",1},{"role",1},{"output",-6},{"cbTexture",23}}},
        {"Carbon / Quick Cut + Tack","A little width on the kick attack. The 808 is completely dry.",
            {{"cbOn",1},{"role",1},{"output",-6},{"cbKick",3},{"cbKickLevel",34},{"cbKickWidth",40}}},
        {"Carbon / Crosswalk + Underpass","Heavy low hit at MIDI 60. Try Follow pitch to keep the kick aligned across notes.",
            {{"cbOn",1},{"role",1},{"output",-6},{"cbBass",10},{"cbKick",6},{"cbKickLevel",49}}},
        {"Carbon / Skip Trace + Knuckle","Short, round hit with the kick polarity flipped. Try it on repeated notes.",
            {{"cbOn",1},{"role",1},{"output",-6},{"cbBass",9},{"cbKickLevel",54},{"cbFlip",1}}}
    });
}
} // namespace duet
