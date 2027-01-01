#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace duet {
// Chromatic sample sources share one last-held-note controller. A pitch ramp
// scales playback speed rather than replacing the recording with a carrier.
// Per-sample multiplication produces a constant distance in semitones per ms.
struct SampleGlide {
    struct Key { uint64_t order=0; float velocity=0; unsigned source=0; };
    std::array<Key,128> held{};
    uint64_t serial=0;
    double rate=48000, ratio=1, factor=1;
    int mode=0, length=0, remaining=0, current=-1, grace=0;
    unsigned priorOff=0;

    void clear() {
        held.fill({});
        serial=0; current=-1; grace=remaining=0; priorOff=0; ratio=factor=1;
    }
    void configure(int playing,float ms) {
        const int next=ms>0 ? playing : 0;
        if(mode!=next) {clear();mode=next;}
        length=std::max(1,int(std::round(.001*rate*ms)));
    }
    // A note-off can arrive immediately before the next attack, even in the
    // preceding buffer. Permit two milliseconds of event quantisation. The
    // ordinary gate still releases immediately when no next note arrives.
    int release(int note) {
        held[note]={};
        if(note!=current) return -1;
        int last=-1;
        for(int i=0;i<128;++i)
            if(held[i].order && (last<0 || held[last].order<held[i].order)) last=i;
        // An immediate return to a still-held key also needs the connection.
        // start() consumes it on this sample when last is valid.
        grace=int(std::round(.002*rate))+1;
        return last;
    }
    bool start(int key,float velocity,unsigned source) {
        const bool heldBefore=current>=0 && held[current].order;
        const bool connected=current>=0 && current!=key && (heldBefore || grace>0);
        priorOff=current==key && heldBefore && held[key].source==source ? source : 0;
        held[key]={++serial,velocity,source};
        // Mono gives every key a fresh attack and slides from the last key.
        // Legato requires connected keys. Same-key rolls always hit again.
        if(connected || (mode==1 && current>=0 && current!=key)) {
            ratio*=std::exp2((current-key)/12.);
            remaining=length;
            factor=std::pow(1/ratio,1./remaining);
        } else {ratio=1;remaining=0;}
        current=key; grace=0;
        return mode==2 && connected;
    }
    // A host can put the retrigger before the old note-off at the same
    // sample offset. Discard just that old off, never a later release.
    bool consumePriorOff(int note,unsigned source) {
        if(note!=current || source!=priorOff) return false;
        priorOff=0;
        return true;
    }
    bool advance() {
        priorOff=0;
        if(grace) --grace;
        if(!remaining) return false;
        ratio=--remaining ? ratio*factor : 1.;
        return true;
    }
};
} // namespace duet
