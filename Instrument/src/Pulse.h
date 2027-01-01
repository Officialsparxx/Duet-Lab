#pragma once
#include "Model.h"

// An independent rhythm lane follows host PPQ when supplied. In Keys mode
// without transport it starts from the first held note. Per-key mode restarts
// on every new voice. Both clocks use quarter-note units.
namespace pulse {
inline constexpr const char* steps[]={"rh01","rh02","rh03","rh04","rh05","rh06","rh07","rh08",
    "rh09","rh10","rh11","rh12","rh13","rh14","rh15","rh16"};
inline constexpr int patterns[][16]={
    {100,68,0,24, 0,0,79,0, 88,44,0,0, 0,64,0,28},
    {100,0,0,76, 0,0,68,0, 0,0,89,0, 0,72,0,0},
    {100,89,73,38, 0,0,37,55, 92,86,50,0, 0,12,41,75},
    {0,12,47,88, 100,74,47,19, 0,12,47,88, 100,74,47,19},
    {100,0,75,0, 0,31,68,0, 91,0,52,0, 0,0,78,21},
    {100,100,100,100, 100,100,100,100, 100,100,100,100, 100,100,100,100}
};
inline constexpr const char* names[]={"Pocket","Tresillo","Swell","Reverse","Skip","Full"};
inline constexpr const char* from[]={"mx1src","mx2src","mx3src","mx4src","mx5src","mx6src","mx7src","mx8src"};
inline constexpr const char* dest[]={"mx1dst","mx2dst","mx3dst","mx4dst","mx5dst","mx6dst","mx7dst","mx8dst"};
inline constexpr const char* amount[]={"mx1amt","mx2amt","mx3amt","mx4amt","mx5amt","mx6amt","mx7amt","mx8amt"};
inline constexpr int tableStart=9,bodyStart=37,grainStart=40,studioStart=45,numTargets=47;
inline void add(std::vector<Spec>& s) {
    const char* page="Rhythm";
    s.insert(s.end(),{
        {"rhDepth","Depth",page,"",0,1,0},
        {"rhRate","Division",page,{"1/32","1/16 T","1/16","1/8 T","1/8","1/8 D","1/4","1/2"},2},
        {"rhLength","Steps",page,"",1,16,16,1},
        {"rhSwing","Swing",page,"%",0,65,0,1},
        {"rhSmooth","Smooth",page,"ms",1,280,14,1,30},
        {"rhSync","Restart",page,{"Transport","Each key"}},
        {"rhGate","Gate",page,"%",5,100,92,1}
    });
    for(int i=0;i<16;i++)
        s.emplace_back(steps[i],"Step "+std::to_string(i+1),page,"%",0.f,100.f,float(patterns[0][i]),1.f);

    page="Matrix";
    std::vector<std::string> targets={"Pitch","Cutoff","Morph A","Morph B","FM B > A","Amplitude","Pan","Fine B","Resonance"};
    for(char c='C';c<='I';c+=2) {
        const std::string a(1,c),b(1,char(c+1));
        targets.insert(targets.end(),{a+" position",b+" position",a+" level",b+" level",a+b+" FM / ring",a+" pitch",b+" pitch"});
    }
    targets.insert(targets.end(),{"Body level","Brightness","Strike","Grain level","Grain start","Grain pitch","Level A","Level B","Studio level","Studio soften"});
    for(int i=0;i<8;i++) {
        auto n=std::to_string(i+1);
        s.emplace_back(from[i],"Source "+n,page,std::initializer_list<std::string>{"LFO 1","Contour","Velocity","Wheel","Key","Random","Pressure",
            "LFO 2","Envelope 3","Rhythm","Amp env","Tone","Motion","Depth","Edge","Drift"},i==0?1:i==1?7:i==2?8:3);
        Spec d(dest[i],"Target "+n,page,"",0,numTargets-1, i==0?9.f:i==1?10.f:1.f,1);
        d.choices=targets;
        s.push_back(std::move(d));
        s.emplace_back(amount[i],"Amount "+n,page,"",-1.f,1.f,0.f);
    }
    page="Modulators";
    s.insert(s.end(),{
        {"mxWave","LFO 2",page,{"Sine","Triangle","Ramp","Fall","Pulse","Wander","Hold"}},
        {"mxRate","Free rate",page,"Hz",.01f,36,.28f,.01f,2},
        {"mxSync","Sync",page,{"Free","4 bars","2 bars","1 bar","1/2","1/4","1/8","1/16","1/8 T","1/8 D"}},
        {"mxPhase","Phase",page,"",0,1,0},{"mxFade","Fade in",page,"ms",0,4000,0,1,300},
        {"mxSkew","Symmetry",page,"",.05f,.95f,.5f},
        {"mxAttack","Env 3 attack",page,"ms",1,8000,80,1,150},
        {"mxDecay","Env 3 decay",page,"ms",5,9000,680,1,420},
        {"mxSustain","Env 3 sustain",page,"",0,1,.38f},
        {"mxRelease","Env 3 release",page,"ms",5,14000,700,1,550},
        {"mxDelay","Env 3 delay",page,"ms",0,3000,0,1,230},
        {"mxCurve","Env 3 curve",page,"",.25f,4,1,.01f,1}
    });
}

struct Grid {
    float levels[16]{},depth{},slew{},swing{},gate{};
    int count=16;
    bool keySync=false,host=false;
    double clock=0,delta=0,division=1;
    void set(const Values& v,double bpm,float rate) {
        static constexpr double lengths[]={.125,1./6,.25,1./3,.5,.75,1,2};
        division=lengths[int(v["rhRate"])];
        count=int(v["rhLength"]);swing=v["rhSwing"]*.005f;gate=v["rhGate"]*.01f;
        keySync=v["rhSync"]>0;depth=v["rhDepth"];
        delta=std::clamp(bpm,1.,999.)/(60*rate);
        slew=-std::expm1(-48000.f/(v["rhSmooth"]*rate));
        for(int i=0;i<16;i++) levels[i]=v[steps[i]]*.01f;
    }
    void align(bool follow,double ppq) {
        host=follow && std::isfinite(ppq);
        if(host) clock=ppq;
    }
    int step(double beats,float& fraction) const {
        const double n=beats/division;
        const double even=2*std::floor(n*.5);
        const double d=n-even;
        const bool odd=d>=1+swing;
        fraction=float(odd?(d-1-swing)/(1-swing):d/(1+swing));
        const double index=even+int(odd);
        return std::clamp(int(index-count*std::floor(index/count)),0,count-1);
    }
    float target(double beats) const {
        float fraction;
        int i=step(beats,fraction);
        return fraction<gate?levels[i]:0.f;
    }
};
}

