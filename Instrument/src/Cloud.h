#pragma once
#include "Model.h"

// Source storage is owned by the processor. Grains keep fractional positions,
// never pointers into a former patch. A new file can replace it between blocks.
namespace cloud {
inline void add(std::vector<Spec>& s) {
    auto page="Grain";
    s.insert(s.end(),{
        {"grClip","Recording",page,{"Foundry","Night Watch","Switchblade","Valet","Hotel Key","Dusk","Chime","Smoked Glass","User WAV"},6},
        {"grMode","Playback",page,{"One pass","Reverse","Freeze","Travel","Backwards"},2},
        {"grLevel","Grain level",page,"",0,1,0},
        {"grStart","Position",page,"",0,1,.16f},
        {"grRoot","Root MIDI",page,"",0,127,72,1},
        {"grTune","Transpose",page,"st",-36,36,0,1},
        {"grSize","Grain size",page,"ms",18,600,160,1,115},
        {"grScan","Travel speed",page,"",.01f,2,.2f,.01f,.35f},
        {"grSpray","Scatter",page,"",0,1,.18f},
        {"grSpread","Spread",page,"",0,1,.55f},
        {"grDrift","Detune",page,"ct",0,50,5,.1f},
        {"grPan","Balance",page,"",-1,1,0}
    });
}
struct Grain {
    double pos=0,ratio=1;
    float x=1,inc=0,l=1,r=1;
};
struct Voice {
    Grain voices[4];
    unsigned rng=1,index=0;
    double cursor{},step{},stepEnd{},start{};
    int countdown=0;
    float level{},goal{},pan{};
    bool running=false;
    int source=-1,mode=-1;
    float randSigned() {
        rng=rng*1664525U+1013904223U;
        return float(rng>>8)*(2.f/16777216)-1;
    }
};
struct Clip {const float* data{};int frames{};double rate=48000;};
struct Bank {
    Clip clips[9]{};
    Clip file{};
    float rate=48000,level{},tune{},spray{},width{},drift{},pan{},position{},speed{},slew{};
    int source{},mode{},size{};
    void set(const Values& v,float sr) {
        source=int(v["grClip"]);mode=int(v["grMode"]);rate=sr;file=clips[source];
        level=v["grLevel"];tune=v["grTune"]+69-v["grRoot"];position=v["grStart"];
        size=std::max(16,int(sr*.001f*v["grSize"]));speed=v["grScan"];spray=v["grSpray"];
        width=v["grSpread"];drift=v["grDrift"];pan=v["grPan"];slew=1-std::exp(-600/sr);
    }
    void update(Voice& v,float root,float seed,float globalPan,const float* m) const {
        const float goal=std::clamp(level+m[0],0.f,1.f);
        if(!file.data || file.frames<2 || (!v.running && goal==0)) { v.running=false;return; }
        v.start=std::clamp(position+m[1],0.f,1.f)*(file.frames-1.);
        v.stepEnd=std::clamp(root*file.rate/440.*std::exp2((tune+m[2]*12)/12.),.004,64.);
        if(!v.running || v.source!=source || v.mode!=mode) {
            const double pitch=v.stepEnd, start=v.start;
            v=Voice{};v.running=true;v.source=source;v.mode=mode;
            v.cursor=mode==1?file.frames-1-start:mode<2?start:0;
            v.start=start;v.step=v.stepEnd=pitch;v.level=goal;
            v.rng=1+unsigned((seed+1)*100000.f);
        }
        v.goal=goal; v.pan=std::clamp(pan+globalPan,-1.f,1.f);
    }
    void read(double p,float l,float r,float& left,float& right) const {
        if(p<0 || p>=file.frames) return;
        int i=int(p),j=std::min(i+1,file.frames-1);
        const auto a=file.data+2*i,b=file.data+2*j;
        const float t=float(p-i);
        const float mid=a[0]+t*(b[0]-a[0]),side=a[1]+t*(b[1]-a[1]);
        left+=(mid+side)*l;right+=(mid-side)*r;
    }
    void render(Voice& v,float& l,float& r) const {
        if(!v.running || !file.data || file.frames<2) return;
        v.level+=slew*(v.goal-v.level);v.step+=slew*(v.stepEnd-v.step);
        if(!v.goal && v.level<1.e-5f){ v.running=false;return; }
        float a=0,b=0;
        if(mode<2) {
            read(v.cursor,1,1,a,b);v.cursor+=(mode==1?-v.step:v.step);
        } else {
            if(--v.countdown<=0) {
                auto& g=v.voices[v.index++ & 3];
                g.x=0;g.inc=1.f/size;
                g.ratio=std::exp2(v.randSigned()*drift/1200.f);
                const auto start=v.start+v.cursor+v.randSigned()*spray*.12*file.rate;
                g.pos=std::clamp(start,0.,std::max(0.,file.frames-size*v.step*g.ratio));
                const float side=v.randSigned()*width;
                g.l=std::sqrt(1-side);g.r=std::sqrt(1+side);
                v.countdown=(size+3)/4;
            }
            for(auto& g:v.voices) if(g.x<1) {
                const float y=g.x*(1-g.x), w=8*y*y;
                read(g.pos,g.l*w,g.r*w,a,b);
                g.pos+=v.step*g.ratio;g.x+=g.inc;
            }
            if(mode==3 || mode==4) {
                v.cursor+=(mode==3?1:-1)*speed*file.rate/rate;
                if(v.start+v.cursor>=file.frames) v.cursor=-v.start;
                if(v.start+v.cursor<0) v.cursor=file.frames-1-v.start;
            }
        }
        l+=a*v.level*std::min(1.f,1-v.pan);
        r+=b*v.level*std::min(1.f,1+v.pan);
    }
};
}

