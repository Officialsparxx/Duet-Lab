#pragma once
#include <array>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdint>
#include <map>
#include <string>
#include <vector>
#include <initializer_list>

struct Spec {
    std::string id, label, page, unit;
    float lo, hi, init, step, centre;
    std::vector<std::string> choices;
    Spec(std::string i, std::string n, std::string p, std::string u, float a, float b, float d,
         float s = 0.001f, float c = 0.f)
        : id(i), label(n), page(p), unit(u), lo(a), hi(b), init(d), step(s), centre(c) {}
    Spec(std::string i, std::string n, std::string p, std::initializer_list<std::string> items, int d = 0)
        : id(i), label(n), page(p), lo(0), hi(float(items.size()-1)), init(float(d)),
          step(1), centre(0), choices(items) {}
};

// Preserve the original sixteen Kit paths in preset JSON. The chromatic
// instrument has a separate slot, independent of all MIDI assignments.
namespace duet { inline constexpr int shotSlot=16,grainSlot=17,grainBSlot=18,mapSlot=19,mapBSlot=20; }
struct Patch {
    std::string name, description;
    std::map<std::string, float> values;
    std::array<std::string,duet::mapBSlot+1> waves{};
    // Only the browser needs this metadata.
    std::string collection,section;
    std::string layerName;
};

// Read-only spec strings outlive all snapshots. The fixed open-address table is
// built before playback. No string allocation or container changes in processBlock.
struct Values {
    static constexpr size_t capacity = 2048;
    std::array<const char*,capacity> keys {};
    std::array<float,capacity> data {};
    size_t index(const char* id) const noexcept {
        uint32_t hash = 2166136261u;
        for (auto p = id; *p; ++p) hash = (hash ^ uint32_t(*p))*16777619u;
        size_t i = hash & (capacity-1);
        while (keys[i] && std::strcmp(id,keys[i]) != 0) i=(i+1)&(capacity-1);
        return i;
    }
    Values() = default;
    explicit Values(const std::vector<Spec>& specs) {
        for (auto& s:specs) {
            auto i=index(s.id.c_str());
            keys[i]=s.id.c_str();
            data[i]=s.init;
        }
    }
    float operator[](const char* id) const noexcept { return data[index(id)]; }
    void set(const char* id, float v) noexcept { auto i=index(id); if (keys[i]) data[i]=v; }
};
