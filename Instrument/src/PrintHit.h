#pragma once
#include "Engine.h"
namespace duet {
// Same MIDI 60 trigger as Play hit. Preserve the original length before
// checking for additional EQ and Space tails, and never normalize quiet hits up.
inline String printShot(const Patch& patch,const File& file,double bpm,std::atomic<bool>* cancel=nullptr) {
    auto v=expand(patch);
    if(!v["osOn"]) return "Enable One Shot before printing.";
    if(!file.hasFileExtension("wav") || file.exists()) return "Choose a new WAV filename.";
    if(file.getParentDirectory().createDirectory().failed()) return "Could not create the destination folder.";
    constexpr int rate=48000;
    ScopedNoDenormals quiet;
    CustomBank files{};
    if(int(v["osSample"])==externalShot) {
        files[shotSlot]=openWave(patch.waves[shotSlot]);
        if(!files[shotSlot]) return "Load the missing One Shot WAV before printing.";
    }
    Engine e;
    e.prepare(rate,false);e.attach(files);e.set(v,bpm,false);e.auditionShot();
    const int samples=e.finishScore();
    if(samples<=0 || samples>rate*60) return "Hit is silent or exceeds 60 seconds.";
    const bool fx=v["reverb"]>0 || v["delay"]>0 || v["chorus"]>0;
    const int maxFrames=samples+(fx?rate*30:rate/5);
    const int quietLimit=v["delay"]>0?rate*7:rate;
    AudioBuffer<float> audio(2,maxFrames);
    float peak=0;
    int last=samples;
    for(int i=0;i<maxFrames;++i) {
        if(!(i&1023) && cancel && cancel->load()) return "Export cancelled.";
        float l=0,r=0;e.frame(l,r);
        float m=std::max(std::abs(l),std::abs(r));
        peak=std::max(peak,m);
        if(m>1.e-6f) last=std::max(last,i+1);
        audio.setSample(0,i,l);audio.setSample(1,i,r);
        if(i-last>quietLimit || (!fx && !e.hasVoices())) break;
    }
    if(peak<1.e-7f) return "Nothing audible to print.";
    if(last==maxFrames) audio.applyGainRamp(last-2400,2400,1,0);
    if(peak>=1) audio.applyGain(0,last,.89125094f/peak);
    TemporaryFile temp(file);
    std::unique_ptr<OutputStream> output=temp.getFile().createOutputStream();
    if(!output) return "Cannot create the WAV.";
    auto options=AudioFormatWriterOptions{}.withSampleRate(rate).withNumChannels(2).withBitsPerSample(24);
    WavAudioFormat format;
    auto writer=format.createWriterFor(output,options);
    if(!writer || !writer->writeFromAudioSampleBuffer(audio,0,last) || !writer->flush()) return "WAV write failed.";
    writer.reset();
    if(cancel && cancel->load()) return "Export cancelled.";
    if(file.exists() || !temp.overwriteTargetFileWithTemporary()) return "Choose a new WAV filename.";
    return {};
}
}
