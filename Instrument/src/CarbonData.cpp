#include "../layer/Engine.h"
#include "../layer/kitbank/Kit.h"
#include "../studio/Studio.h"
#include "../banks05/Audio.h"
#include "../generated/AudioIndex.h"
#include <windows.h>

extern "C" IMAGE_DOS_HEADER __ImageBase;
namespace stock {
const void* data(const Record& entry) noexcept {
    const auto dll=reinterpret_cast<HMODULE>(&__ImageBase);
    const auto res=FindResourceW(dll,MAKEINTRESOURCEW(entry.id),MAKEINTRESOURCEW(10));
    if(!res) return nullptr;
    const auto available=SizeofResource(dll,res);
    if(entry.offset>available || entry.bytes>available-entry.offset) return nullptr;
    const auto loaded=LoadResource(dll,res);
    const auto* ptr=loaded?static_cast<const char*>(LockResource(loaded)):nullptr;
    return ptr?ptr+entry.offset:nullptr;
}
}
namespace duet::sessions {
const void* payload() {
    auto dll=reinterpret_cast<HMODULE>(&__ImageBase);
    auto res=FindResourceW(dll,MAKEINTRESOURCEW(244),MAKEINTRESOURCEW(10));
    constexpr auto last=library[std::size(library)-1];
    if(!res || SizeofResource(dll,res)!=last.offset+last.length) return nullptr;
    auto loaded=LoadResource(dll,res);
    return loaded?LockResource(loaded):nullptr;
}
} // namespace duet::sessions
namespace carbon {
static const float* readBank(int id,Sample last) {
    auto dll=reinterpret_cast<HMODULE>(&__ImageBase);
    auto res=FindResourceW(dll,MAKEINTRESOURCEW(id),MAKEINTRESOURCEW(10));
    if(!res || SizeofResource(dll,res)!=sizeof(float)*2*(last.start+last.length)) return nullptr;
    auto data=LoadResource(dll,res);
    return data ? static_cast<const float*>(LockResource(data)) : nullptr;
}
const Sampler& resources() {
    static const Sampler samples(readBank(241,bank[std::size(bank)-1]));
    return samples;
}
const float* kitFrames() {
    static const float* frames=readBank(242,extra[std::size(extra)-1]);
    return frames;
}
} // namespace carbon

namespace studio {
const int16_t* frames() {
    auto dll=reinterpret_cast<HMODULE>(&__ImageBase);
    const auto res=FindResourceW(dll,MAKEINTRESOURCEW(243),MAKEINTRESOURCEW(10));
    constexpr auto last=zones[std::size(zones)-1];
    if(!res || SizeofResource(dll,res)!=sizeof(int16_t)*2*(last.offset+last.length)) return nullptr;
    auto data=LoadResource(dll,res);
    return data?static_cast<const int16_t*>(LockResource(data)):nullptr;
}
}
