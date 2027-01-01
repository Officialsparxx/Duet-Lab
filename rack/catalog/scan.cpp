#include <juce_audio_processors_headless/juce_audio_processors_headless.h>
#include <iostream>
#include "WaveShell.h"

using namespace juce;

namespace {
int scan(const File& module, const File& destination, bool metadataOnly)
{
    if (!module.existsAsFile() || !module.hasFileExtension("vst3") ||
        module.getFileName().startsWithIgnoreCase("Duet")) return 2;
    VST3PluginFormatHeadless format;
    OwnedArray<PluginDescription> classes;
    if (metadataOnly) shell::describe(module,classes);
    else format.findAllTypesForFile(classes, module.getFullPathName());
    XmlElement root("CATALOG");
    for (const auto* desc : classes)
    {
        if (desc->manufacturerName.equalsIgnoreCase("Duet Lab") ||
            desc->name.startsWithIgnoreCase("Duet Rack")) continue;
        auto row = desc->createXml();
        if (metadataOnly) row->setAttribute("factoryOnly",1);
        row->setAttribute("identifier", desc->createIdentifierString());
        root.addChildElement(row.release());
    }
    if (root.getNumChildElements()==0) return 3;
    return root.writeTo(destination) ? 0 : 4;
}

int test(const File& catalog, const String& id)
{
    auto root = parseXML(catalog);
    if (!root || !root->hasTagName("CATALOG")) return 5;
    PluginDescription d;
    auto* node = root->getChildByAttribute("identifier",id);
    if (!node || !d.loadFromXml(*node) || d.createIdentifierString()!=id || d.isInstrument) return 6;
    VST3PluginFormatHeadless format;
    constexpr int n=512, rate=48000;
    String error;
    const auto start=Time::getMillisecondCounterHiRes();
    auto timing=[&](const char* operation) {
        std::cout << operation << "_ms=" << (int)(Time::getMillisecondCounterHiRes()-start) << std::endl;
    };
    auto p = format.createInstanceFromDescription(d,rate,n,error);
    if (!p) {std::cerr << error << std::endl; return 7;}
    timing("load");
    p->setRateAndBufferSizeDetails(rate,n);
    p->prepareToPlay(rate,n);
    timing("prepared");
    auto* mm = MessageManager::getInstance();
    mm->runDispatchLoopUntil(250);
    const int in=p->getTotalNumInputChannels(), out=p->getTotalNumOutputChannels();
    AudioBuffer<float> audio(jmax(2,in,out),n);
    MidiBuffer midi;
    float peak=0,delta=0;
    int count=0;
    for (auto* param : p->getParameters())
        if (param->isAutomatable() && param != p->getBypassParameter()) ++count;
    std::cout << p->getName() << " inputs=" << in << " outputs=" << out << " midi=" << p->acceptsMidi() << " controls=" << count
              << " latency=" << p->getLatencySamples() << std::endl;
    AudioBuffer<float> dry(2,n);
    for (int b=0;b<188;++b)
    {
        audio.clear();
        midi.clear();
        for(int c=0;c<jmin(2,in);++c)
        {
            for(int i=0;i<n;++i)
            {
                const double t=(b*n+i)/(double)rate;
                audio.setSample(c,i,(float)(0.29*std::sin(MathConstants<double>::twoPi*440*t) +
                                            0.15*std::sin(MathConstants<double>::twoPi*50*t)));
            }
        }
        dry.copyFrom(0,0,audio,0,0,n);
        dry.copyFrom(1,0,audio,1,0,n);
        p->processBlock(audio,midi);
        for (int c=0;c<jmin(2,out);++c)
            for(int i=0;i<n;++i)
            {
                const float v=audio.getSample(c,i);
                if (!std::isfinite(v)) {p->releaseResources(); return 8;}
                peak=jmax(peak,std::abs(v));
                delta=jmax(delta,std::abs(v-dry.getSample(c,i)));
            }
        if (b%8==0) mm->runDispatchLoopUntil(1);
    }
    timing("processed");
    MemoryBlock state;
    p->getStateInformation(state);
    p->releaseResources();
    timing("released");
    std::cout << "peak=" << peak << " max_delta=" << delta << " snapshot=" << state.getSize() << std::endl;
    p.reset();
    timing("unloaded");
    return peak>0.001f && !state.isEmpty() ? 0 : 9;
}
}

int wmain(int argc, wchar_t** argv)
{
    ScopedJuceInitialiser_GUI init;
    if (argc==4)
    {
        auto path=[](const String& s) { return File::getCurrentWorkingDirectory().getChildFile(s); };
        if (String(argv[1])=="scan") return scan(path(argv[2]),path(argv[3]),false);
        if (String(argv[1])=="factory") return scan(path(argv[2]),path(argv[3]),true);
        if (String(argv[1])=="test") return test(path(argv[2]),argv[3]);
    }
    std::cerr << "Use Refresh.py to run the scanner." << std::endl;
    return 1;
}
