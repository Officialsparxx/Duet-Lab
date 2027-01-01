#pragma once

#include <juce_core/juce_core.h>
#include <cstdint>
#include <cstring>
#include <cwchar>
#include <type_traits>
#include <vector>

#if JUCE_WINDOWS
 #pragma push_macro("NOMINMAX")
 #pragma push_macro("WIN32_LEAN_AND_MEAN")
 #pragma push_macro("NOGDI")
 #pragma push_macro("NOUSER")
 #ifndef NOMINMAX
  #define NOMINMAX 1
 #endif
 #ifndef WIN32_LEAN_AND_MEAN
  #define WIN32_LEAN_AND_MEAN 1
 #endif
 #ifndef NOGDI
  #define NOGDI 1
 #endif
 #ifndef NOUSER
  #define NOUSER 1
 #endif
 #include <windows.h>
 #pragma pop_macro("NOUSER")
 #pragma pop_macro("NOGDI")
 #pragma pop_macro("WIN32_LEAN_AND_MEAN")
 #pragma pop_macro("NOMINMAX")
#endif

namespace duet {

// Fixed-width payload shared by separate Synth and Insert DLLs. Change the
// object-name version below whenever the layout or its interpretation changes.
struct Peer {
    char id[16]{}, room[24]{}, label[48]{}, patch[128]{};
    int insert{}, leader{}, follow{}, linked{}, clock{}, chord{}, root{}, hub{};
    float tempo{}, hostBpm{}, key{}, scale{}, style{}, progression{}, bars{}, density{},
          swing{}, variation{}, noteGate{}, seed{}, role{}, inputDb{}, outputDb{}, gr{},
          lowDb{}, highDb{}, correlation{};
};

class Room final {
public:
    Room() = default;
    Room(const Room&) = delete;
    Room& operator=(const Room&) = delete;

    ~Room() {
#if JUCE_WINDOWS
        if (bytes && index < capacity && tryLock()) {
            // A processor suspended longer than the timeout may have lost its slot.
            if (read(index).owner == owner) write(index, {});
            ::ReleaseMutex(mutex);
        }
        close();
#endif
    }

    // Called by the processor's message-thread timer, independent of its editor.
    // A busy or unavailable registry leaves the previous snapshot untouched.
    bool update(const Peer& me, std::vector<Peer>& others) noexcept {
#if JUCE_WINDOWS
        if (!me.id[0] || (!bytes && !open())) return false;
        try { others.reserve(capacity - 1); }
        catch (...) { return false; }
        if (!tryLock()) return false;
        const auto now = ::GetTickCount64();
        if (index == capacity || read(index).owner != owner) {
            index = 0;
            while (index < capacity && fresh(read(index), now)) ++index;
            if (index == capacity) {
                ::ReleaseMutex(mutex);
                return false;
            }
            // The serial is part of the mapping, so IDs remain unique across DLLs.
            std::memcpy(&owner, bytes, sizeof(owner));
            if (++owner == 0) ++owner;
            std::memcpy(bytes, &owner, sizeof(owner));
        }
        const Slot mine {owner, now, terminated(me)};
        write(index, mine);
        others.clear();
        for (size_t i = 0; i < capacity; ++i) {
            if (i == index) continue;
            auto entry = read(i);
            if (!fresh(entry, now)) continue;
            const Peer p = terminated(entry.peer);
            if (p.id[0] && std::strcmp(p.room, mine.peer.room) == 0
                        && std::strcmp(p.id, mine.peer.id) != 0)
                others.push_back(p);
        }
        ::ReleaseMutex(mutex);
        return true;
#else
        juce::ignoreUnused(me, others);
        return false;
#endif
    }

private:
#if JUCE_WINDOWS
    struct Slot { std::uint64_t owner, tick; Peer peer; };
    static_assert(sizeof(Peer) == 324 && sizeof(Slot) == 344 && std::is_trivially_copyable_v<Slot>);
    static constexpr size_t capacity = 128;
    static constexpr size_t header = sizeof(std::uint64_t);
    static constexpr size_t extent = header + capacity * sizeof(Slot);
    HANDLE mutex{}, mapping{};
    unsigned char* bytes{};
    size_t index = capacity;
    std::uint64_t owner{};

    bool open() noexcept {
        wchar_t name[96]{};
        const auto pid = ::GetCurrentProcessId();
        std::swprintf(name, 96, L"Local\\DuetLab.Room.v1.%lu.lock", pid);
        mutex = ::CreateMutexW(nullptr, FALSE, name);
        if (!mutex) return false;
        std::swprintf(name, 96, L"Local\\DuetLab.Room.v1.%lu.data", pid);
        mapping = ::CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0,
                                       static_cast<DWORD>(extent), name);
        if (mapping)
            bytes = static_cast<unsigned char*>(::MapViewOfFile(mapping, FILE_MAP_WRITE, 0, 0, extent));
        if (!bytes) { close(); return false; }
        return true;
    }
    void close() noexcept {
        if (bytes) ::UnmapViewOfFile(bytes);
        if (mapping) ::CloseHandle(mapping);
        if (mutex) ::CloseHandle(mutex);
        bytes = nullptr;
        mapping = mutex = nullptr;
    }
    bool tryLock() noexcept {
        const auto result = ::WaitForSingleObject(mutex, 0);
        if (result == WAIT_ABANDONED) {
            // A terminated writer may have left a torn record. Keep the serial,
            // discard the records and let live timers republish their state.
            std::memset(bytes + header, 0, extent - header);
            return true;
        }
        return result == WAIT_OBJECT_0;
    }
    static bool fresh(const Slot& s, std::uint64_t now) noexcept {
        return s.owner != 0 && now - s.tick < 6000;
    }
    static Peer terminated(Peer p) noexcept {
        p.id[sizeof(p.id) - 1] = p.room[sizeof(p.room) - 1] = 0;
        p.label[sizeof(p.label) - 1] = p.patch[sizeof(p.patch) - 1] = 0;
        return p;
    }
    Slot read(size_t i) const noexcept {
        Slot s;
        std::memcpy(&s, bytes + header + i * sizeof(Slot), sizeof(Slot));
        return s;
    }
    void write(size_t i, const Slot& s) noexcept {
        std::memcpy(bytes + header + i * sizeof(Slot), &s, sizeof(Slot));
    }
#endif
};

} // namespace duet
