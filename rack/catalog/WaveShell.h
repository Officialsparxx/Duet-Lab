#include <pluginterfaces/base/ipluginbase.h>
#include <pluginterfaces/vst/ivstaudioprocessor.h>

// A large WaveShell can block opening an unrelated sample library during the
// full JUCE probe. Read the shell's VST3 factory descriptors without opening a
// single processor. As in JUCE's moduleinfo fast path, unknown bus counts are
// zero. A host must query the real layout on instantiation.
namespace shell {
template<class Items>
int juceId(const Items& items)
{
    // Match JUCE 8's VST3PluginFormatImpl normalized and legacy class keys.
    std::uint32_t value = 0;
    for (const auto item : items) value = value*31u + static_cast<std::uint32_t>(item);
    return static_cast<int>(value);
}

void describe(const juce::File& module, juce::OwnedArray<juce::PluginDescription>& classes)
{
    juce::DynamicLibrary lib;
    if (!lib.open(module.getFullPathName())) return;
    using InitExit = bool (PLUGIN_API*)();
    using GetFactory = Steinberg::IPluginFactory* (PLUGIN_API*)();
    auto init = reinterpret_cast<InitExit>(lib.getFunction("InitDll"));
    auto close = reinterpret_cast<InitExit>(lib.getFunction("ExitDll"));
    auto getFactory = reinterpret_cast<GetFactory>(lib.getFunction("GetPluginFactory"));
    if (!getFactory || (init && !init())) return;
    if (auto* factory = getFactory())
    {
        Steinberg::PFactoryInfo vendor{};
        factory->getFactoryInfo(&vendor);
        Steinberg::IPluginFactory2* f2 = nullptr;
        factory->queryInterface(Steinberg::IPluginFactory2_iid, reinterpret_cast<void**>(&f2));
        int count = factory->countClasses();
        for (int n=0; n<count; ++n)
        {
            Steinberg::PClassInfo info{};
            if (factory->getClassInfo(n,&info) != Steinberg::kResultOk ||
                std::strcmp(info.category,kVstAudioEffectClass)!=0) continue;
            const Steinberg::FUID uid(info.cid);
            std::array<std::uint32_t,4> parts{uid.getLong1(),uid.getLong2(),uid.getLong3(),uid.getLong4()};
            auto* d = classes.add(new juce::PluginDescription);
            d->fileOrIdentifier = module.getFullPathName();
            d->lastFileModTime = module.getLastModificationTime();
            d->lastInfoUpdateTime = juce::Time::getCurrentTime();
            d->name = juce::String::fromUTF8(info.name,sizeof info.name).trim();
            d->descriptiveName = d->name;
            d->manufacturerName = juce::String::fromUTF8(vendor.vendor,sizeof vendor.vendor).trim();
            d->pluginFormatName = "VST3";
            d->hasSharedContainer = true;
            d->uniqueId = juceId(parts);
            d->deprecatedUid = juceId(info.cid);
            Steinberg::PClassInfo2 extra{};
            if (f2 && f2->getClassInfo2(n,&extra)==Steinberg::kResultOk)
            {
                d->version = juce::String::fromUTF8(extra.version,sizeof extra.version).trim();
                d->category = juce::String::fromUTF8(extra.subCategories,sizeof extra.subCategories).trim();
                d->isInstrument = d->category.containsIgnoreCase("Instrument");
            }
        }
        if(f2) f2->release();
        factory->release();
    }
    if (close) close();
}
}
