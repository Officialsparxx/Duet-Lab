#pragma once

#include "Model.h"
#include "../layer/Root.h"
#include <juce_audio_basics/juce_audio_basics.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

inline void addMusic(std::vector<Spec>& specs)
{
    constexpr auto page = "Compose";
    specs.push_back(Spec("key", "Key", page, {"C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"}, 9));
    specs.push_back(Spec("scale", "Scale", page, {"Minor", "Major", "Dorian", "Phrygian", "Mixolydian", "Harm. minor"}));
    specs.push_back(Spec("style", "Style", page, {"Dream", "House", "Trap", "Pocket", "Broken", "Pulse"}));
    specs.push_back(Spec("progression", "Progression", page, {"Home", "Lift", "Orbit", "Answer", "Descent", "Still"}));
    specs.push_back(Spec("role", "Part", page, {"Chords", "Bass", "Arp", "Lead", "Drums"}, 2));
    specs.push_back(Spec("bars", "Bars", page, {"1", "2", "4", "8", "16"}, 2));
    specs.push_back(Spec("density", "Density", page, "%", 0, 100, 65, 1));
    specs.push_back(Spec("swing", "Swing", page, "%", 0, 100, 12, 1));
    specs.push_back(Spec("variation", "Variation", page, "%", 0, 100, 42, 1));
    specs.push_back(Spec("noteGate", "Gate", page, "%", 15, 100, 86, 1));
    specs.push_back(Spec("octave", "Octave", page, "oct", -2, 2, 0, 1));
    specs.push_back(Spec("seed", "Seed", page, "", 1, 9999, 37, 1));
}

struct Note { double beat, length; int pitch; float velocity; };
struct Phrase { std::array<Note, 1024> notes; int count; double beats; };

namespace score
{
    constexpr int ppq = 960;
    enum Part { chords, bass, arp, lead, drums };
    enum Style { dream, house, trap, pocket, broken, pulse };
    constexpr int scales[][7] {
        {0, 2, 3, 5, 7, 8, 10}, {0, 2, 4, 5, 7, 9, 11}, {0, 2, 3, 5, 7, 9, 10},
        {0, 1, 3, 5, 7, 8, 10}, {0, 2, 4, 5, 7, 9, 10}, {0, 2, 3, 5, 7, 8, 11}
    };

    // One diatonic root per bar. Keep modal colour, avoid diminished roots.
    constexpr int roots[][6][4] {
        {{0,5,2,6}, {5,6,0,2}, {0,3,6,2}, {3,5,0,6}, {0,6,5,4}, {0,0,0,0}},
        {{0,4,5,3}, {3,4,5,0}, {5,1,4,0}, {1,4,0,5}, {5,4,3,2}, {0,0,0,0}},
        {{0,3,0,6}, {6,3,0,2}, {0,1,3,6}, {1,3,0,6}, {0,6,4,3}, {0,0,0,0}},
        {{0,1,5,6}, {5,6,0,1}, {0,3,1,6}, {1,2,1,0}, {3,2,1,0}, {0,0,0,0}},
        {{0,6,3,0}, {3,6,0,4}, {0,1,6,3}, {1,4,0,6}, {5,4,3,1}, {0,0,0,0}},
        {{0,5,3,4}, {5,3,0,4}, {0,3,5,4}, {3,4,0,0}, {5,4,3,4}, {0,0,0,0}}
    };

    // X anchors survive at every density. 'o' adds the groove and '+' adds detail.
    struct Grid { const char (&step)[17]; };
    struct Rhythm { Grid chord, low, run, hook, kick, snare, hat; };
    constexpr Rhythm patterns[] {
        {{"X.......+......."}, {"X.....+.o.....+."}, {"X.o.X.o.X.o.X.o."}, {"X..o..o...X..+.."},
         {"X.....+.o..+...."}, {"........X......+"}, {"X.o.X.o.X.o.X.o+"}},
        {{"..X...o...X...o."}, {"..X..+X...X...X+"}, {"+oXo.oXo+oXo.oXo"}, {"..X..o.o..X.o..+"},
         {"X...X...X...X..."}, {"....X.......X..+"}, {".+X..oX..+X..oXo"}},
        {{"X.........o...+."}, {"X....+o...X..o.+"}, {"X.o..oX.X.o.+oX."}, {"X.+o..X....o.X.+"},
         {"X....+o...X..o.+"}, {"...+....X......o"}, {"XoXoX+XoXoX+XoXo"}},
        {{"X..o..+..o..X.o."}, {"X..+..X.o..o..+."}, {"X..o.oX.X..o.oX+"}, {"..X.o..o.X..o.+."},
         {"X..+..X.o..+..o."}, {"....X..+....X..+"}, {"X.o.Xoo.X.o.Xoo+"}},
        {{"X.....o..o....X."}, {"X..o..X..o+...X."}, {"X.+o..Xo.X..o.Xo"}, {"X..o..X..o.+..X."},
         {"X..o..o..+X...o."}, {"....X..+...oX..+"}, {"XoX.+oXoXoX.+oXo"}},
        {{"X...o...X...o..."}, {"X.o.X.o.X.o.X.o."}, {"Xoo+Xoo+Xoo+Xoo+"}, {"X..o..X.o...X.o."},
         {"X...o...X...o..+"}, {"....X.......X..."}, {"X.o.X.o.X.o.X.o."}}
    };

    // Indexed draws keep every part reproducible regardless of export order.
    inline unsigned draw(unsigned seed, unsigned index) noexcept
    {
        std::uint32_t x = seed + index * 0x9e3779b9u;
        x = (x ^ (x >> 16)) * 0x7feb352du;
        x = (x ^ (x >> 15)) * 0x846ca68bu;
        return x ^ (x >> 16);
    }

    struct Settings
    {
        int key, scale, style, progression, part, bars, density, swing, variation, gate, transpose;
        unsigned seed;

        explicit Settings(const Values& v, int role) noexcept
        {
            const auto get = [&v](const char* id, int low, int high)
            {
                const float x = v[id];
                return std::isfinite(x) ? static_cast<int>(std::round(std::clamp(x, float(low), float(high)))) : low;
            };
            key = get("key", 0, 11);
            scale = get("scale", 0, 5);
            style = get("style", 0, 5);
            progression = get("progression", 0, 5);
            part = role < 0 ? get("role", 0, 4) : std::min(4, role);
            bars = 1 << get("bars", 0, 4);
            density = get("density", 0, 100);
            swing = get("swing", 0, 100);
            variation = get("variation", 0, 100);
            gate = get("noteGate", 15, 100);
            transpose = 12 * get("octave", -2, 2);
            seed = static_cast<unsigned>(get("seed", 1, 9999));
        }

        int root(int bar) const noexcept { return roots[scale][progression][(bar % bars) % 4]; }
        int tone(int degree) const noexcept
        {
            return key + scales[scale][degree % 7] + 12 * (degree / 7);
        }
        int tick(int step) const noexcept
        {
            // Shift alternate sixteenths from straight to 2:1 at maximum swing.
            return step * (ppq / 4) + (step % 2) * swing * (ppq / 12) / 100;
        }
    };

    inline int inOctave(int pitch, int floor) noexcept
    {
        return floor + (pitch + 120 - floor) % 12;
    }

    struct Harmony
    {
        int count;
        std::array<int, 4> notes {50, 54, 58, 62};

        void move(const Settings& s, int root) noexcept
        {
            // Select the closest inversion and penalise tight semitone clusters.
            int best = 1000;
            const auto previous = notes;
            for (int inversion = 0; inversion < count; ++inversion)
            {
                std::array<int, 4> candidate {};
                int score = 0;
                for (int j = 0; j < count; ++j)
                {
                    const int degree = root + 2 * ((j + inversion) % count);
                    candidate[j] = inOctave(s.tone(degree), j == 0 ? 47 : candidate[j - 1] + 1);
                    score += std::abs(candidate[j] - previous[j]) * 2 + std::abs(candidate[j] - (50 + 4 * j));
                    if (j > 0 && candidate[j] == candidate[j - 1] + 1) score += 12;
                }
                if (score < best) { best = score; notes = candidate; }
            }
        }
    };
}

inline void compose(Phrase& dst, const Values& v, int role = -1) noexcept
{
    using namespace score;
    const Settings s(v, role);
    const int transpose808 = s.part==bass && v["role"]==bass && v["cbOn"]>.5f && v["kitMode"]==0 && v["osOn"]==0
        ? 60-carbon::rootAtC(int(v["cbBass"]),int(v["cbTune"])) : 0;
    const auto& rhythm = patterns[s.style];
    const bool extended = s.style == dream || s.style == pocket || s.style == broken;
    Harmony chord { extended ? 4 : 3 };
    dst.count = 0;
    dst.beats = s.bars * 4.0;

    // Contours repeat as a call and response, voiced against each chord.
    constexpr int contours[][8] {
        {0,1,2,1, 3,2,1,0}, {2,1,0,1, 2,3,4,2}, {0,2,1,3, 0,2,4,3},
        {3,1,2,0, 1,3,2,1}, {1,1,3,2, 1,0,2,1}, {2,3,4,3, 1,2,0,1}
    };
    const auto& contour = contours[draw(s.seed, s.part + 1) % 6];
    for (int bar = 0; bar < s.bars; ++bar)
    {
        const int root = s.root(bar);
        chord.move(s, root);
        const bool ending = bar % 4 == 3 || bar + 1 == s.bars;
        const unsigned salt = draw(s.seed, 101 * (s.part + 1));
        const auto vary = [&](unsigned i)
        {
            return bar > 0 && int(draw(salt, 500 + bar * 32 + i) % 100) < s.variation;
        };
        const auto plays = [&](const Grid& grid, int step, int layer = 0)
        {
            const char mark = grid.step[step];
            if (mark == 'X') return true;
            if (mark == '.') return false;
            const int threshold = mark == 'o' ? s.density * 3 / 2 : s.density * 2 - 100;
            const unsigned index = step + layer * 16 + (vary(step) ? 64 * bar : 0);
            return int(draw(salt, index) % 100) < threshold;
        };

        const auto& grid = s.part == chords ? rhythm.chord : s.part == bass ? rhythm.low :
                           s.part == arp ? rhythm.run : rhythm.hook;
        bool on[16] {};
        if (s.part != drums)
            for (int i = 0; i < 16; ++i) on[i] = plays(grid, i);
        int hit = 0;
        for (int i = 0; i < 16; ++i)
        {
            if (s.part != drums && !on[i]) continue;
            const int start = s.tick(i);
            const float accent = (i % 4 == 0 ? 0.065f : i % 2 == 0 ? 0.0f : -0.055f)
                               + (int(draw(salt, 2000 + bar * 16 + i) % 11) - 5) * 0.009f;
            auto write = [&](int pitch, int at, int to, float velocity)
            {
                // A one-tick guard prevents note-off/retrigger ordering differences across hosts.
                const int span = to - at;
                const int ticks = std::min(span - 1, span * s.gate / 100);
                if (s.part != drums) pitch += s.transpose + transpose808;
                dst.notes[static_cast<size_t>(dst.count++)] = {
                    bar * 4.0 + double(at) / ppq, double(ticks) / ppq,
                    std::clamp(pitch, 0, 127), std::clamp(velocity + accent, 0.12f, 1.0f)
                };
            };
            auto emit = [&](int pitch, int until, float velocity)
            {
                write(pitch, start, s.tick(until), velocity);
            };
            // At most four simultaneous events per sixteenth in any part.
            if (s.part == drums)
            {
                if (plays(rhythm.kick, i)) emit(36, i + 1, 0.87f);
                const bool fill = ending && i >= 12 && vary(i);
                if (plays(rhythm.snare, i, 1)) emit(s.style == house || s.style == trap ? 39 : 38,
                                                   i + 1, i % 4 == 0 ? 0.82f : 0.49f);
                else if (fill && i % 2 == 1) emit(s.style == trap ? 38 : 47 - (i - 13), i + 1, 0.65f);
                if (s.style == trap && fill)
                {
                    const int end = s.tick(i + 1);
                    const int mid = (start + end) / 2;
                    write(42, start, mid, 0.63f);
                    write(42, mid, end, 0.44f);
                }
                else if (plays(rhythm.hat, i, 2) || fill)
                    emit(i % 4 == 2 && (s.style == house || i == 14) ? 46 : 42, i + 1, i % 2 == 0 ? 0.59f : 0.43f);
                continue;
            }

            int next = i + 1;
            while (next < 16 && !on[next]) ++next;
            if (s.part == chords)
            {
                const int stop = s.style == house ? std::min(next, i + 2) :
                                 s.style == pocket ? std::min(next, i + 3) : next;
                for (int j = 0; j < chord.count; ++j)
                    emit(chord.notes[j], stop, 0.57f + j * 0.035f);
            }
            else if (s.part == bass)
            {
                int pitch = inOctave(s.tone(root), 30);
                if (i >= 13 && next == 16 && vary(i))
                    pitch = inOctave(s.tone(s.root(bar + 1) + 6), 31);
                else if (hit > 0 && (i % 4 != 0 || s.style == house))
                {
                    const unsigned move = draw(salt, 700 + i + (vary(i) ? 16 * bar : 0)) % 5;
                    if (move == 0) pitch += 12;
                    if (move == 1) pitch += s.tone(root + 4) - s.tone(root);
                }
                emit(pitch, s.style == house || s.style == pocket ? std::min(next, i + 3) : next, 0.81f);
            }
            else
            {
                const bool melody = s.part == lead;
                const int pos = s.style == dream && !melody ? i / 2 : hit;
                int n = contour[pos % 8];
                if (bar % 2 == 1 && vary(i)) n = 4 - n;
                int pitch = chord.notes[n % chord.count] + 12 * (n / chord.count);
                if (melody)
                {
                    // A short diatonic neighbour can anticipate a stronger chord tone.
                    pitch += 12;
                    if (ending && next == 16)
                        pitch = inOctave(s.tone(root), 67);
                    else if (next - i <= 2 && i % 4 != 0 && vary(i))
                        pitch = inOctave(s.tone(root + (i < 8 ? 1 : 5)), 65);
                }
                else pitch += 12;
                emit(pitch, std::min(next, i + (melody ? 6 : 2)), melody ? 0.78f : 0.65f);
            }
            ++hit;
        }
    }
}

namespace score
{
// Four-bar sections. Name only the downbeats that begin a new named section.
enum Section { intro, verse, answer, chorus, chorusB, breakdown, reprise, outro };
struct Scene { const char* marker; int densityOffset, seedOffset; float trim; };
constexpr Scene scenes[] {
    {"Intro", -28, 0, 0.82f}, {"Verse", -12, 1, 0.92f}, {"", -6, 1, 0.96f},
    {"Chorus", 4, 0, 1.f}, {"", 12, 0, 1.f}, {"Break", -30, 2, 0.83f},
    {"Return", 13, 0, 1.f}, {"Outro", -15, 0, 0.88f}
};

inline void writeNote(juce::MidiMessageSequence& track, int channel, const Note& n)
{
    track.addEvent(juce::MidiMessage::noteOn(channel, n.pitch, n.velocity), n.beat * ppq);
    track.addEvent(juce::MidiMessage::noteOff(channel, n.pitch), (n.beat + n.length) * ppq);
}

inline void arrange(juce::MidiMessageSequence& track, int channel, int part, const Values& v)
{
    const Settings s(v, part);
    Phrase phrase {};
    for (int section = intro; section <= outro; ++section)
    {
        const auto& scene = scenes[section];
        const double offset = section * 16.0;
        auto sectionValues = v;
        sectionValues.set("bars", 2);
        sectionValues.set("density", float(s.density + scene.densityOffset));
        sectionValues.set("seed", float(1 + (s.seed - 1 + scene.seedOffset * s.variation) % 9999));
        compose(phrase, sectionValues, part);

        const bool chorusPart = section == chorus || section == chorusB || section == reprise;
        if (part == drums && (section == chorus || section == reprise))
            writeNote(track, channel, {offset, 0.5, 49, 0.75f});

        for (int i = 0; i < phrase.count; ++i)
        {
            auto n = phrase.notes[static_cast<size_t>(i)];
            const int bar = int(n.beat / 4);
            const bool hat = part == drums && (n.pitch == 42 || n.pitch == 46);
            if (section == intro)
            {
                if (part == bass || part == lead || (part == arp && bar < 2)) continue;
                if (part == drums && !(hat && bar >= 2) && n.beat < 15) continue;
            }
            else if (section == verse || section == answer)
            {
                // Leave alternate bars open for a vocal. The lead answers the arp.
                if (part == arp && bar % 2 == 1) continue;
                if (part == lead && (bar % 2 == 0 || (section == verse && bar == 1))) continue;
                if (section == answer && n.beat >= 15 && part != drums) continue;
                if (section == answer && n.beat < 15) n.length = std::min(n.length, 15 - n.beat);
            }
            else if (chorusPart)
            {
                if (part == arp)
                {
                    if (section == chorus && bar % 2 == 0) continue;
                    n.velocity *= 0.70f;
                }
                if (part == lead && section == chorusB && bar == 3 && n.pitch <= 115) n.pitch += 12;
            }
            else if (section == breakdown)
            {
                if (part == bass || part == arp || (part == lead && bar >= 2)) continue;
                if (part == drums && (!hat || bar != 2)) continue;
            }
            else if (section == outro)
            {
                if (part == lead || bar == 3 || (part == bass && bar >= 2)) continue;
                if (part == drums && (bar >= 2 || (!hat && n.pitch != 36))) continue;
                n.velocity *= 1.f - 0.12f * bar;
            }
            n.beat += offset;
            n.velocity *= scene.trim;
            writeNote(track, channel, n);
        }
        if (section == breakdown && part == drums)
        {
            // Quarter, eighth and sixteenth roll, with a short rest before the drop.
            for (int step = 0; step < 15; step += step < 4 ? 4 : step < 8 ? 2 : 1)
                writeNote(track, channel, {offset + 12 + double(s.tick(step)) / ppq, 0.10,
                                           38, 0.34f + step * 0.039f});
        }
        if (section == outro && part == chords)
        {
            Harmony tonic {3};
            tonic.move(s, 0);
            for (int j = 0; j < tonic.count; ++j)
                writeNote(track, channel, {offset + 12, 3.5, tonic.notes[j] + s.transpose, 0.55f});
        }
    }
}

// Message thread only. Keep the conductor and all tracks the full loop length.
inline bool saveMidi(const juce::File& file, const Values& v, double bpm, bool multiTrack, bool song)
{
    using M = juce::MidiMessage;
    const Settings s(v, -1);
    const double end = double((song ? 32 : s.bars) * 4 * ppq);
    juce::MidiFile midi;
    midi.setTicksPerQuarterNote(ppq);
    juce::MidiMessageSequence track;
    const auto finish = [&]()
    {
        track.addEvent(M::endOfTrack(), end);
        midi.addTrack(track);
        track.clear();
    };
    const double tempo = std::isfinite(bpm) ? std::clamp(bpm, 4.0, 999.0) : 120.0;
    track.addEvent(M::tempoMetaEvent(static_cast<int>(std::round(60000000.0 / tempo))));
    track.addEvent(M::timeSignatureMetaEvent(4, 4));
    if (song)
        for (int section = intro; section <= outro; ++section)
            if (*scenes[section].marker)
                track.addEvent(M::textMetaEvent(6, scenes[section].marker), section * 16.0 * ppq);
    if (multiTrack) finish();

    constexpr const char* names[] {"Chords", "Bass", "Arp", "Lead", "Drums"};
    Phrase phrase {};
    for (int part = 0; part < 5; ++part)
    {
        if (!multiTrack && part != s.part) continue;
        const int channel = part == drums ? 10 : multiTrack ? part + 1 : 1;
        track.addEvent(M::textMetaEvent(3, names[part]));
        if (song) arrange(track, channel, part, v);
        else
        {
            compose(phrase, v, part);
            for (int i = 0; i < phrase.count; ++i)
                writeNote(track, channel, phrase.notes[static_cast<size_t>(i)]);
        }
        finish();
    }

    juce::TemporaryFile temp(file);
    {
        juce::FileOutputStream out(temp.getFile());
        if (out.failedToOpen() || !midi.writeTo(out, multiTrack ? 1 : 0)) return false;
        out.flush();
        if (out.getStatus().failed()) return false;
    }
    return temp.overwriteTargetFileWithTemporary();
}
}

inline bool exportMidi(const juce::File& file, const Values& v, double bpm, bool multiTrack)
{
    return score::saveMidi(file, v, bpm, multiTrack, false);
}

inline bool exportSong(const juce::File& file, const Values& v, double bpm)
{
    return score::saveMidi(file, v, bpm, true, true);
}
