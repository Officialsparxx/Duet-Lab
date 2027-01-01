#pragma once
#include "Model.h"
#include "../studio/Studio.h"

namespace studio {
const int16_t* frames();
inline void add(std::vector<Spec>& s) {
    auto page="Studio";
    s.insert(s.end(),{
        {"stModel","CC0 instrument",page,{"Upright","Harp","Pizz cello","Strings","Flute","Marimba"}},
        {"stLevel","Sample level",page,"",0,1,0},
        {"stTune","Tune",page,"st",-36,36,0,1},
        {"stFine","Fine",page,"ct",-100,100,0,.1f},
        {"stPan","Pan",page,"",-1,1,0},
        {"stWidth","Width",page,"%",0,170,100,1},
        {"stMode","Play",page,{"Natural","Sustain","Reverse"}},
        {"stStart","Start",page,"%",0,95,0,.1f,10},
        {"stRise","Swell",page,"ms",0,4000,1,1,320},
        {"stDark","Soften",page,"",0,1,.2f},
        {"stTouch","Touch",page,"",0,1,.4f},
        {"stWander","Variation",page,"",0,1,.16f}
    });
}
struct Voice {
    const Zone* zone=nullptr;
    int mode=-1;
    double pos=0,step=0,target=0;
    float l=0,r=0,gain=0,volume=0,pan=0,side=0,rise=0,lp=0;
    bool ended=false;
};
class Bank {
    const int16_t* data=nullptr;
    int model=0,mode=0;
    float level=0,tune=0,pan=0,width=1,start=0,rise=0,dark=0,touch=0,wander=0,rate=48000,slew=0;
    static const Zone* closest(int model,int note) {
        const Zone* best=nullptr;
        for(auto& z:zones)
            if(z.instrument==model && (!best || std::abs(z.root-note)<std::abs(best->root-note))) best=&z;
        return best;
    }
    // Four-point interpolation with end guards for the original stereo PCM.
    static float interpolate(const int16_t* src,int count,double pos,int ch) {
        const int i=int(pos);
        const float f=float(pos-i);
        const float a=src[2*std::max(0,i-1)+ch], b=src[2*i+ch];
        const float c=src[2*std::min(count-1,i+1)+ch], d=src[2*std::min(count-1,i+2)+ch];
        return (b+.5f*f*((c-a)+f*((2*a-5*b+4*c-d)+f*(3*(b-c)+d-a))))*(1.f/32768);
    }
public:
    void prepare(float sr) {data=frames();rate=sr;slew=1-std::exp(-480/sr);}
    bool enabled() const {return level>0;}
    void set(const Values& v) {
        model=int(v["stModel"]);mode=int(v["stMode"]);level=v["stLevel"];
        tune=v["stTune"]+.01f*v["stFine"];pan=v["stPan"];width=.01f*v["stWidth"];
        start=.01f*v["stStart"];rise=1000.f/std::max(1000.f,rate*v["stRise"]);
        dark=v["stDark"];touch=v["stTouch"];wander=v["stWander"];
    }
    void update(Voice& v,int note,float root,float seed,float velocity,float depth,float globalPan,const float* m) const {
        if(!data) return;
        if(!v.zone || model!=v.zone->instrument || mode!=v.mode) {
            v=Voice{};
            v.zone=closest(model,note+int(std::round(tune)));
            if(!v.zone) return;
            v.mode=mode;
            const float offset=std::clamp(start*(v.zone->length-1)+(.5f+.5f*seed)*wander*240,0.f,float(v.zone->length-1));
            v.pos=mode==2?v.zone->length-1-offset:offset;
        }
        v.target=std::clamp(root*32000./440.*std::exp2((69-v.zone->root+tune+.085f*seed*wander)/12.f),.002,48.);
        if(!v.step) v.step=v.target;
        v.volume=std::clamp(level+m[0],0.f,1.f);
        v.pan=std::clamp(pan*depth+globalPan,-1.f,1.f);
        v.side=width*depth;
        const float shade=std::clamp(dark+touch*(1-velocity)+m[1],0.f,1.f);
        v.lp=1-std::exp(-6.2831853f*std::min(.45f,17000.f*std::exp2(-5*shade)/rate));
    }
    void render(Voice& v,float& left,float& right) const {
        if(!v.zone || v.ended || !data) return;
        v.step+=slew*(v.target-v.step);
        v.rise=std::min(1.f,v.rise+rise);
        v.gain+=slew*(v.volume-v.gain);
        const int len=v.zone->length;
        const auto* pcm=data+2*v.zone->offset;
        const double end=len*.62,overlap=std::min(4800.,len*.16),begin=len*.23;
        if(v.mode==1 && v.pos>=end) v.pos=begin+overlap+std::fmod(v.pos-end,end-begin-overlap);
        float a=interpolate(pcm,len,v.pos,0), b=interpolate(pcm,len,v.pos,1);
        if(v.mode==1) {
            // Loop the stable early body, before natural decay reaches silence.
            if(v.pos>end-overlap) {
                const double f=v.pos-end+overlap;
                const float t=float(f/overlap);
                a=a*(1-t)+interpolate(pcm,len,begin+f,0)*t;
                b=b*(1-t)+interpolate(pcm,len,begin+f,1)*t;
            }
        }
        const float mid=.5f*(a+b),side=.5f*(a-b)*v.side;
        v.l+=v.lp*(mid+side-v.l);v.r+=v.lp*(mid-side-v.r);
        const float gain=v.gain*v.rise*1.45f*float(std::min({1.,v.pos/64.,(len-v.pos)/64.}));
        left+=v.l*gain*std::min(1.f,1-v.pan);
        right+=v.r*gain*std::min(1.f,1+v.pan);
        v.pos+=v.mode==2?-v.step:v.step;
        if(v.pos<0 || v.pos>=len) v.ended=true;
    }
};
}

