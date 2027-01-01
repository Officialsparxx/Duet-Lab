#pragma once
#include <juce_core/juce_core.h>
#include <algorithm>
#include <string_view>
#include "../generated/AudioIndex.h"

// Embedded factory keys never fall through to the filesystem. Resolve them only
// while a patch is loaded. On Windows each raw resource shares the DLL mapping.
namespace stock {
const void* data(const Record& entry) noexcept;
inline bool key(const std::string& path) { return path.rfind("factory:", 0)==0; }
inline const Record* find(const std::string& path) {
    if(!key(path)) return nullptr;
    auto item=std::lower_bound(std::begin(records),std::end(records),std::string_view(path),
                               [](const Record& r,std::string_view v){return r.key<v;});
    return item!=std::end(records) && path==item->key ? item : nullptr;
}
inline std::unique_ptr<juce::InputStream> stream(const std::string& path) {
    if(auto* item=find(path))
        if(auto* bytes=data(*item))
            return std::make_unique<juce::MemoryInputStream>(bytes,item->bytes,false);
    return {};
}
inline juce::String label(const std::string& path) {
    return juce::String(path).replaceCharacter('\\','/').fromLastOccurrenceOf("/",false,false);
}
}
