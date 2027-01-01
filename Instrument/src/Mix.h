#pragma once

#include "Model.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

// The instrument shares the entire Space rack. Only inserts advertise the
// channel-strip and vocoder parameters to the host.
inline void addMix(std::vector<Spec>& specs, bool insert)
{
    if (insert)
    {
        specs.insert(specs.end(), {
            Spec("hp",       "Low cut",   "Shape", "Hz",     0, 350, 0, 1, 80),
            Spec("low",      "Low shelf", "Shape", "dB",   -12,  12, 0, .1f),
            Spec("lowHz",    "Low freq",  "Shape", "Hz",    45, 350, 130, 1, 125),
            Spec("mid",      "Bell",      "Shape", "dB",   -12,  12, 0, .1f),
            Spec("midHz",    "Bell freq", "Shape", "Hz",   100, 8500, 850, 1, 1100),
            Spec("midQ",     "Bell Q",    "Shape", "",     .2f,   6, 1, .01f, 1.2f),
            Spec("high",     "Air shelf", "Shape", "dB",   -12,  12, 0, .1f),
            Spec("highHz",   "Air freq",  "Shape", "Hz",  2500, 16000, 8500, 10, 7500),
            Spec("deess",    "De-ess",    "Shape", "",       0,   1, 0),
            Spec("essHz",    "Ess freq",  "Shape", "Hz",  2600, 10500, 5800, 10),
            Spec("gate",     "Gate",      "Shape", "dB",   -85, -20, -85, .1f),
            Spec("hold",     "Gate hold", "Shape", "ms",    20, 800, 125, 1, 160),

            Spec("threshold",   "Threshold", "Dynamics", "dB", -60, 0, -18, .1f),
            Spec("ratio",       "Ratio",     "Dynamics", ":1",   1, 20, 1, .05f, 3),
            Spec("compAttack",  "Attack",    "Dynamics", "ms", .5f, 100, 18, .1f, 12),
            Spec("compRelease", "Release",   "Dynamics", "ms",  20, 900, 150, 1, 170),
            Spec("knee",        "Knee",      "Dynamics", "dB",   0, 18, 6, .1f),
            Spec("makeup",      "Makeup",    "Dynamics", "dB", -12, 18, 0, .1f),
            Spec("parallel",    "Comp mix",  "Dynamics", "",     0, 1, 1),
            Spec("warmth",      "Warmth",    "Dynamics", "",     0, 1, 0),
            Spec("width",       "Width",     "Dynamics", "",     0, 2, 1),
            Spec("monoLow",     "Mono bass", "Dynamics", "Hz",   0, 400, 0, 1, 115),
            Spec("ceiling",     "Ceiling",   "Dynamics", "dB", -12, 0, 0, .1f),
            Spec("limRelease",  "Limit rel", "Dynamics", "ms",  10, 800, 95, 1, 105),

            Spec("vocoder",    "Vocode",    "Vocoder", "",      0, 1, 0),
            Spec("formant",    "Formant",   "Vocoder", "st",  -12, 12, 0, .1f),
            Spec("vocAttack",  "Rise",      "Vocoder", "ms",  .5f, 100, 3, .1f, 9),
            Spec("vocRelease", "Fall",      "Vocoder", "ms",   10, 800, 62, 1, 120),
            Spec("vocQ",       "Band Q",    "Vocoder", "",    1.5f, 12, 5, .1f),
            Spec("vocTilt",    "Tilt",      "Vocoder", "dB",   -9, 9, 1.5f, .1f),
            Spec("vocNoise",   "Whisper",   "Vocoder", "",      0, 1, .08f),
            Spec("vocAir",     "Consonant", "Vocoder", "",      0, 1, .25f),
            Spec("vocSpread",  "Fan",       "Vocoder", "",      0, 1, .16f),
            Spec("vocGate",    "Floor",     "Vocoder", "dB",  -85, -25, -70, .1f),
            Spec("vocGain",    "Vox gain",  "Vocoder", "dB",  -18, 18, 0, .1f),
            Spec("vocFreeze",  "Envelope",  "Vocoder", {"Follow", "Freeze"}, 0)
        });
    }
    specs.insert(specs.end(), {
        Spec("chorus",      "Ensemble",  "Space", "",     0, 1, 0),
        Spec("chorusRate",  "Rate",      "Space", "Hz", .05f, 5, .33f, .01f, .7f),
        Spec("chorusDepth", "Drift",     "Space", "",     0, 1, .38f),
        Spec("delay",       "Echo",      "Space", "",     0, 1, 0),
        Spec("delayTime",   "Division",  "Space", {"1/16", "1/8", "1/8 dot", "1/4", "1/4 dot", "1/2", "1/8 T", "1/4 T"}, 2),
        Spec("feedback",    "Feedback",  "Space", "",     0, .92f, .36f),
        Spec("ping",        "Ping-pong", "Space", "",     0, 1, 1),
        Spec("echoTone",    "Echo LP",   "Space", "Hz", 500, 18000, 5600, 10, 4500),
        Spec("reverb",      "Reverb",    "Space", "",     0, 1, 0),
        Spec("size",        "Decay",     "Space", "",     0, 1, .56f),
        Spec("damp",        "Damping",   "Space", "",     0, 1, .42f),
        Spec("preDelay",    "Pre-delay", "Space", "ms",   0, 140, 18, .1f, 35)
    });
}

inline void addMixPresets(std::vector<Patch>& bank)
{
    bank.insert(bank.end(), {
        { "Clean / Sub rumble", "A low cut below the musical range for rumbles and DC offsets.", {{"hp", 19}} },
        { "Clean / Close vocal", "Take out rumble and soften chest resonance. Set the gate by ear between phrases.",
          {{"hp", 76}, {"mid", -1.8f}, {"midHz", 315}, {"midQ", 1.25f}, {"deess", .35f}, {"essHz", 6100},
           {"threshold", -18}, {"ratio", 1.65f}, {"compAttack", 12}, {"compRelease", 135}} },
        { "Clean / Open room", "A gentle gate for noisy pauses with enough hold for the ends of words.",
          {{"gate", -52}, {"hold", 235}, {"hp", 93}, {"mid", -2.8f}, {"midHz", 505}, {"midQ", 1.7f}, {"deess", .26f}} },
        { "Clean / Bass seat", "Keep the fundamental centered and rein in occasional loud notes.",
          {{"hp", 28}, {"monoLow", 115}, {"threshold", -17}, {"ratio", 2.4f}, {"compAttack", 22},
           {"compRelease", 175}, {"knee", 9}, {"midHz", 240}, {"mid", -1.4f}} },
        { "Clean / Soft esses", "Tame a bright microphone without dulling the whole phrase. Sweep Ess freq.",
          {{"hp", 57}, {"deess", .67f}, {"essHz", 5300}, {"high", -.7f}, {"highHz", 9200}} },
        { "Clean / Cut a pocket", "Make space in a synth or guitar layer for the voice.",
          {{"hp", 125}, {"mid", -3.2f}, {"midHz", 2250}, {"midQ", .85f}, {"width", 1.1f}} },
        { "Polish / Silk top", "After your own effects, add presence and a short halo.",
          {{"threshold", -20}, {"ratio", 1.85f}, {"compAttack", 21}, {"compRelease", 95}, {"makeup", 1.2f},
           {"deess", .32f}, {"high", 1.6f}, {"highHz", 9200}, {"warmth", .13f}, {"reverb", .12f}, {"size", .32f},
           {"preDelay", 35}, {"ceiling", -1.5f}} },
        { "Polish / Night air", "A wide, dark tail for vocals, keys and atmospheric recordings.",
          {{"chorus", .19f}, {"chorusRate", .17f}, {"width", 1.16f}, {"delay", .19f}, {"echoTone", 2950},
           {"reverb", .32f}, {"size", .8f}, {"preDelay", 54}, {"damp", .68f}, {"monoLow", 95}, {"ceiling", -1.5f}} },
        { "Polish / Drum room", "Parallel squeeze keeps the hit intact. Add just enough room for depth.",
          {{"threshold", -24}, {"ratio", 6}, {"compAttack", 9}, {"compRelease", 93}, {"parallel", .43f}, {"makeup", 6},
           {"warmth", .24f}, {"mid", -1.7f}, {"midHz", 410}, {"reverb", .16f}, {"preDelay", 7}, {"size", .18f}, {"ceiling", -1}} },
        { "Bus / Light touch", "Gentle glue on a group. Aim for just a dB or two of reduction.",
          {{"threshold", -14}, {"ratio", 1.4f}, {"compAttack", 32}, {"compRelease", 210},
           {"knee", 12}, {"makeup", .5f}, {"monoLow", 78}, {"ceiling", -1.2f}} },
        { "Bus / Amber", "A soft, warm push into a sample-peak guard. Level-match when comparing.",
          {{"low", .8f}, {"lowHz", 90}, {"high", .65f}, {"highHz", 9800}, {"threshold", -15}, {"ratio", 1.7f},
           {"compAttack", 26}, {"compRelease", 135}, {"parallel", .8f}, {"warmth", .32f}, {"monoLow", 105},
           {"ceiling", -1.5f}, {"limRelease", 120}} },
        { "Bus / Peak guard", "Linked sample-peak limiting only. Allow headroom for intersample peaks.",
          {{"ceiling", -2}, {"limRelease", 135}} },
        { "Vox / Play me", "Send MIDI and speak or sing into this insert. Both are needed for this patch.",
          {{"hp", 77}, {"vocoder", 1}, {"vocAir", .37f}, {"vocTilt", 3}, {"vocRelease", 45}, {"ceiling", -1.5f}} },
        { "Vox / Silver choir", "A held C minor seventh carries your voice. Change the root to fit the track.",
          {{"chord", 5}, {"root", 48}, {"vocoder", .92f}, {"vocSpread", .51f}, {"vocNoise", .15f}, {"vocRelease", 105},
           {"waveA", 2}, {"waveB", 3}, {"coarseB", 12}, {"morphB", .56f}, {"stack", 2}, {"detune", 14},
           {"spread", .9f}, {"levelB", .45f}, {"release", 205}, {"chorus", .16f}, {"reverb", .24f}, {"ceiling", -1.5f}} },
        { "Vox / Copper throat", "Low formants and a held A turn speech into a talking lead.",
          {{"chord", 1}, {"root", 57}, {"vocoder", 1}, {"formant", -3}, {"vocTilt", 3}, {"vocQ", 4}, {"vocNoise", .04f},
           {"waveA", 3}, {"waveB", 2}, {"coarseB", -12}, {"morphA", .25f}, {"levelB", .36f}, {"fm", .15f},
           {"playMode", 2}, {"glide", 70}, {"edge", .72f}, {"warmth", .23f}, {"ceiling", -1}} },
        { "Vox / Glass radio", "A held fifth, lifted formants and a long breath trail.",
          {{"chord", 4}, {"root", 50}, {"vocoder", .88f}, {"formant", 5}, {"vocQ", 7}, {"vocSpread", .68f},
           {"vocAttack", 14}, {"vocRelease", 170}, {"vocNoise", .48f}, {"delay", .21f}, {"delayTime", 3},
           {"reverb", .34f}, {"size", .72f}, {"ceiling", -1.5f}} }
    });
}

namespace mix_detail
{
constexpr float pi = 3.14159265358979323846f;
inline float gain(float dB) { return std::exp2(dB * .166096405f); }
inline float peak(float l, float r) { return std::max(std::abs(l), std::abs(r)); }
inline float blend(float a, float b, float mix) { return a + mix * (b - a); }

struct Rate
{
    float hz = 44100;
    float ms(float time) const { return time * (.001f * hz); }
    float follow(float time) const { return -std::expm1(-1.f / ms(time)); }
    float pole(float frequency) const { return -std::expm1(-2.f * pi * frequency / hz); }
    float warp(float frequency) const { return std::tan(pi * std::min(.455f, frequency / hz)); }
};

// Finish finite ramps exactly at zero or unity. Repeated identical block
// snapshots must not restart a transition partway through.
struct Ramp
{
    float now = 0, goal = 0, step = 0;
    int remaining = 0;

    void set(float value, int samples)
    {
        if (samples == 0) { now = goal = value; remaining = 0; }
        else if (value != goal)
        {
            goal = value;
            remaining = samples;
            step = (goal - now) / float(samples);
        }
    }

    float next()
    {
        if (remaining != 0)
            now = (--remaining == 0) ? goal : now + step;
        return now;
    }
};

struct Pole
{
    float y = 0;
    float low(float x, float coefficient)
    {
        const float next = y + coefficient * (x - y);
        y = next == y ? x : next;
        return y;
    }
    float env(float x, float attack, float release) { return low(x, x > y ? attack : release); }
};

// Trapezoidal integrators keep state continuous as the frequency changes.
// See A. Simper's linear SVF papers, https://cytomic.com/technical-papers/
struct OnePole
{
    float state = 0;
    float low(float x, float k)
    {
        const float d = (x - state) * k;
        const float y = state + d;
        state = y + d;
        return y;
    }
};

struct SVF
{
    float s1 = 0, s2 = 0;
    float band(float x, float g, float k)
    {
        const float base = x - s2;
        const float b = (s1 + g * base) / (1.f + g * (g + k));
        s1 = b + (b - s1);
        s2 += 2.f * g * b;
        return k * b;
    }
    float high(float x, float g)
    {
        const float base = x - s2;
        const float b = band(x, g, 1.41421356f);
        return base - b * (1.f + g * .70710678f);
    }
};

struct Shelf
{
    OnePole filter[2];
    Ramp coefficient, amount;
    void set(float g, float dB, bool high, int n)
    {
        const float amplitude = gain(dB);
        const float w = g * std::sqrt(high ? amplitude : 1.f / amplitude);
        coefficient.set(w / (1.f + w), n);
        amount.set(amplitude - 1.f, n);
    }

    void frame(float& l, float& r, bool high)
    {
        const float k = coefficient.next(), a = amount.next();
        const float xl = filter[0].low(l, k), xr = filter[1].low(r, k);
        l += a * (high ? l - xl : xl);
        r += a * (high ? r - xr : xr);
    }
};

struct Shape
{
    SVF cut[2], bell[2];
    Shelf bass, treble;
    OnePole ess[2];
    Pole total, high, gateOpen {1}, essGain {1};
    Ramp gateFloor, cutG, cutMix, midG, midK, midAmount, essK, deess;
    float open = 0, close = 0, essAttack = 0, essRelease = 0;
    int hold = 0, count = 0;
    bool active = false;

    void set(const Values& v, Rate sr, int n)
    {
        const bool on = v["gate"] > -85 || v["hp"] > 0 || v["low"] != 0 || v["mid"] != 0
                        || v["high"] != 0 || v["deess"] > 0;
        if (!on && !active) return;
        if (!active) { *this = {}; active = true; }
        gateFloor.set(v["gate"] > -85 ? gain(v["gate"]) : 0, n);
        hold = int(sr.ms(v["hold"]));
        open = sr.follow(.85f);
        close = sr.follow(62);
        cutG.set(sr.warp(std::max(8.f, v["hp"])), n);
        cutMix.set(v["hp"] > 0 ? 1.f : 0.f, n);
        bass.set(sr.warp(v["lowHz"]), v["low"], false, n);
        midG.set(sr.warp(v["midHz"]), n);
        const float bellGain = gain(v["mid"]);
        midK.set(1.f / (std::max(.2f, v["midQ"]) * std::sqrt(bellGain)), n);
        midAmount.set(bellGain - 1.f, n);
        treble.set(sr.warp(v["highHz"]), v["high"], true, n);
        const float g = sr.warp(v["essHz"]);
        essK.set(g / (1.f + g), n);
        deess.set(v["deess"], n);
        essAttack = sr.follow(1.2f);
        essRelease = sr.follow(52);
    }

    void frame(float& l, float& r)
    {
        if (!active) return;
        const float threshold = gateFloor.next();
        const float p = peak(l, r);
        if (p >= threshold * (count ? .67f : 1.f)) count = hold;
        else if (count > 0) --count;
        const float gate = gateOpen.env(count ? 1.f : 0.f, open, close);
        l *= gate;
        r *= gate;

        const float g = cutG.next(), mix = cutMix.next();
        l = blend(l, cut[0].high(l, g), mix);
        r = blend(r, cut[1].high(r, g), mix);
        bass.frame(l, r, false);
        const float f = midG.next(), k = midK.next(), boost = midAmount.next();
        l += boost * bell[0].band(l, f, k);
        r += boost * bell[1].band(r, f, k);
        treble.frame(l, r, true);

        // Attenuate the high component only when it makes up a large share
        // of the signal. A fixed minimum keeps quiet room tone from pumping.
        const float split = essK.next(), depth = deess.next();
        const float hl = l - ess[0].low(l, split), hr = r - ess[1].low(r, split);
        const float broad = total.env(peak(l, r), essAttack, essRelease);
        const float hiss = high.env(peak(hl, hr), essAttack, essRelease);
        const float ratio = std::min(1.f, (.003f + (.36f - .24f * depth) * broad) / (1e-8f + hiss));
        const float reduction = (1.f - essGain.env(ratio, essRelease, essAttack)) * depth;
        l -= reduction * hl;
        r -= reduction * hr;

        if (threshold == 0 && !gateFloor.remaining && gate > .99998f && mix == 0 && !cutMix.remaining
            && bass.amount.now == 0 && !bass.amount.remaining && treble.amount.now == 0 && !treble.amount.remaining
            && boost == 0 && !midAmount.remaining && depth == 0 && !deess.remaining)
            active = false;
    }
};

struct Dynamics
{
    Ramp threshold, slope, knee, makeup, parallel, warmth, width, sideG, sideCut;
    SVF bass;
    Pole detector, compressor {1};
    float attack = 0, release = 0, peakFall = 0, ceiling = 0, limiter = 1, recover = 0;
    bool active = false;

    void set(const Values& v, Rate sr, int n)
    {
        ceiling = v["ceiling"] < 0 ? gain(v["ceiling"]) : 0;
        recover = sr.follow(std::max(10.f, v["limRelease"]));
        const bool on = v["ratio"] > 1 || v["makeup"] != 0 || v["warmth"] > 0
                        || v["width"] != 1 || v["monoLow"] > 0;
        if (!on && !active) return;
        if (!active)
        {
            threshold.set(v["threshold"], 0);
            makeup.set(1, 0);
            width.set(1, 0);
            parallel.set(v["parallel"], 0);
            compressor.y = 1;
            detector.y = 0;
            bass = {};
            active = true;
        }
        threshold.set(v["threshold"], n);
        slope.set(1.f - 1.f / std::max(1.f, v["ratio"]), n);
        knee.set(v["knee"], n);
        makeup.set(gain(v["makeup"]), n);
        parallel.set(v["parallel"], n);
        warmth.set(v["warmth"], n);
        width.set(v["width"], n);
        sideG.set(sr.warp(std::max(8.f, v["monoLow"])), n);
        sideCut.set(v["monoLow"] > 0 ? 1.f : 0.f, n);
        attack = sr.follow(std::max(.5f, v["compAttack"]));
        release = sr.follow(std::max(20.f, v["compRelease"]));
        peakFall = sr.follow(14);
    }

    void frame(float& l, float& r)
    {
        if (!active) return;
        const float level = detector.env(peak(l, r), 1.f, peakFall);
        const float slopeNow = slope.next(), k = knee.next(), t = threshold.next();
        float target = 1;
        if (slopeNow > 0 && level > 1.e-6f)
        {
            float over = 20.f * std::log10(level) - t;
            if (over > -.5f * k)
            {
                if (over < .5f * k)
                {
                    const float x = over + .5f * k;
                    over = x * x / (2.f * k);
                }
                target = gain(-slopeNow * over);
            }
        }
        const float mult = blend(1.f, compressor.env(target, release, attack) * makeup.next(), parallel.next());
        l *= mult;
        r *= mult;
        const float color = warmth.next();
        if (color > 0)
        {
            const float drive = 1.f + 3.f * color;
            const float compensation = (1.f + .6f * color) / drive;
            l = blend(l, std::tanh(l * drive) * compensation, color);
            r = blend(r, std::tanh(r * drive) * compensation, color);
        }
        const float w = width.next(), amount = sideCut.next();
        const float side = .5f * (l - r);
        const float shift = blend(side, bass.high(side, sideG.next()), amount) * w - side;
        l += shift;
        r -= shift;
        if (slopeNow == 0 && !slope.remaining && makeup.now == 1 && !makeup.remaining
            && color == 0 && !warmth.remaining && w == 1 && !width.remaining
            && amount == 0 && !sideCut.remaining && compressor.y > .9998f)
            active = false;
    }

    // Final linked sample-peak guard. No lookahead, no latency compensation.
    void limit(float& l, float& r)
    {
        const float p = peak(l, r);
        const float wanted = ceiling > 0 && p > ceiling ? ceiling / p : 1.f;
        if (wanted < limiter) limiter = wanted;
        else if (limiter < 1.f)
        {
            const float newGain = limiter + recover * (wanted - limiter);
            limiter = newGain == limiter ? wanted : newGain;
        }
        l *= limiter;
        r *= limiter;
    }

    float reduction() const
    {
        const float comp = active ? blend(1.f, compressor.y, parallel.now) : 1.f;
        return -20.f * std::log10(std::max(1.e-6f, comp * limiter));
    }
};

struct Vocoder
{
    static constexpr int bands = 24;
    struct Band
    {
        SVF modL, modR, synL, synR;
        Pole envelope;
        float frequency = 0, analysis = 0;
        Ramp pitch, level;
    };
    std::array<Band, bands> band {};
    Pole carrier, level;
    OnePole airL, airR;
    Ramp mix, bandwidth, whisper, air, fan, trim, floor;
    float attack = 0, release = 0, rise = 0, fall = 0, split = 0;
    float lastFormant = 100, lastTilt = 100;
    int arm = 0, capture = 0;
    bool freeze = false, latched = false;
    uint32_t seed = 0xf2ea5123;

    void set(const Values& v, Rate sr, int n)
    {
        if (v["vocoder"] == 0 && mix.now == 0) { mix = {}; return; }
        const bool start = mix.now == 0 && !mix.remaining;
        if (start)
        {
            *this = {};
            rise = sr.follow(2);
            fall = sr.follow(32);
            const float c = sr.warp(4850);
            split = c / (1.f + c);
            const float highHz = std::min(9900.f, sr.hz * .41f);
            const float spacing = std::pow(highHz / 90.f, 1.f / (bands - 1));
            float hz = 90;
            for (auto& b : band)
            {
                b.frequency = hz;
                b.analysis = sr.warp(hz);
                hz *= spacing;
            }
        }
        mix.set(v["vocoder"], n);
        if (start) n = 0;
        attack = sr.follow(v["vocAttack"]);
        release = sr.follow(v["vocRelease"]);
        bandwidth.set(1.f / v["vocQ"], n);
        whisper.set(v["vocNoise"], n);
        air.set(v["vocAir"], n);
        fan.set(v["vocSpread"], n);
        trim.set(gain(v["vocGain"]), n);
        floor.set(gain(v["vocGate"]), n);
        freeze = v["vocFreeze"] > .5f;
        capture = int(sr.ms(55));
        if (lastFormant != v["formant"] || lastTilt != v["vocTilt"])
        {
            lastFormant = v["formant"];
            lastTilt = v["vocTilt"];
            const float shift = std::exp2(lastFormant / 12.f);
            for (int i = 0; i < bands; ++i)
            {
                auto& b = band[size_t(i)];
                const float hz = b.frequency * shift;
                b.pitch.set(sr.warp(hz), n);
                // Fade bands approaching Nyquist instead of stacking them.
                const float taper = std::clamp((.456f - hz / sr.hz) * 15.f, 0.f, 1.f);
                b.level.set(taper * gain(lastTilt * (2.f * float(i) / (bands - 1) - 1.f)), n);
            }
        }
    }

    float noise()
    {
        seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
        return float(seed >> 8) * (2.f / 16777216.f) - 1.f;
    }

    void frame(float& l, float& r, float cl, float cr)
    {
        const float wet = mix.next();
        if (wet == 0) return;
        const float k = bandwidth.next(), stereo = fan.next(), breath = whisper.next();
        const float minimum = floor.next();
        const float voice = level.env(peak(l, r), rise, fall);
        if (!freeze) { latched = false; arm = voice > minimum ? capture : 0; }
        else if (!latched && voice > minimum && ++arm >= capture) latched = true;
        const float drive = carrier.env(peak(cl, cr), rise, fall);
        const float hiss = drive * breath * .96f;
        cl = cl * (1.f - breath) + noise() * hiss;
        cr = cr * (1.f - breath) + noise() * hiss;
        float vl = 0, vr = 0, pan = stereo * .76f;
        for (auto& b : band)
        {
            const float ml = b.modL.band(l, b.analysis, k);
            const float mr = b.modR.band(r, b.analysis, k);
            if (!latched)
            {
                const float strength = .5f * (std::abs(ml) + std::abs(mr));
                b.envelope.env(std::max(0.f, strength - minimum), attack, release);
            }
            const float pitch = b.pitch.next(), amplitude = b.envelope.y * b.level.next();
            vl += b.synL.band(cl, pitch, k) * amplitude * (1.f + pan);
            vr += b.synR.band(cr, pitch, k) * amplitude * (1.f - pan);
            pan = -pan;
        }
        // The carrier detector makes different patches more consistent but
        // never generates a note. Its release also gates the consonant path.
        const float scale = (1.1f / k) / (.08f + drive * 1.7f);
        const float s = air.next() * std::min(1.f, 20.f * drive) * (latched ? 0.f : 1.f);
        const float gainNow = trim.next();
        const float outL = (vl * scale + (l - airL.low(l, split)) * s) * gainNow;
        const float outR = (vr * scale + (r - airR.low(r, split)) * s) * gainNow;
        l = blend(l, outL, wet);
        r = blend(r, outR, wet);
    }
};

// Constant-time clears invalidate old samples without writing to the whole
// ring on transport resets. Only prepare() changes buffer sizes.
struct DelayLine
{
    std::vector<float> data;
    int write = 0, valid = 0;

    void clear() { write = valid = 0; }
    void prepare(float maxLength)
    {
        data.resize(size_t(maxLength) + 4);
        clear();
    }
    void push(float value)
    {
        data[size_t(write)] = value;
        if (++write == int(data.size())) write = 0;
        if (valid < int(data.size())) ++valid;
    }
    float read(float delay) const
    {
        const int offset = int(delay);
        if (offset > valid || offset < 1) return 0;
        int i = write - offset;
        if (i < 0) i += int(data.size());
        const int j = i == 0 ? int(data.size()) - 1 : i - 1;
        return blend(data[size_t(i)], offset < valid ? data[size_t(j)] : 0.f, delay - float(offset));
    }
};

struct Ensemble
{
    DelayLine left, right;
    Ramp wet, speed, amount;
    float a = 1, b = 0, base = 0;

    void prepare(Rate sr)
    {
        left.prepare(sr.ms(36)); right.prepare(sr.ms(36));
        base = sr.ms(14);
    }
    void reset()
    {
        left.clear(); right.clear(); a = 1; b = 0;
    }
    void set(const Values& v, Rate sr, int n)
    {
        wet.set(v["chorus"], n);
        speed.set(v["chorusRate"] * 2.f * pi / sr.hz, n);
        amount.set(sr.ms(.45f + 5.8f * v["chorusDepth"]), n);
    }
    void frame(float& l, float& r)
    {
        const float mix = wet.next();
        if (mix == 0) { reset(); return; }
        const float rotation = speed.next(), depth = amount.next();
        // Symplectic quadrature oscillator, bounded even at the slowest rates.
        a -= b * rotation; b += a * rotation;
        const float v1 = depth * a, v2 = depth * b;
        const float sl = left.read(base + v1) + left.read(1.44f * base - .5f * v1 + .866f * v2)
                         + right.read(1.75f * base - .5f * v1 - .866f * v2);
        const float sr = right.read(1.08f * base + v2) + right.read(1.38f * base - .5f * v2 - .866f * v1)
                         + left.read(1.83f * base - .5f * v2 + .866f * v1);
        left.push(l); right.push(r);
        l = blend(l, .42f * sl, .76f * mix);
        r = blend(r, .42f * sr, .76f * mix);
    }
};

struct Echo
{
    DelayLine left, right;
    Pole lowL, lowR, dcL, dcR;
    Ramp wet, feedback, ping, tone;
    float oldTap = 0, tap = 0, requested = 0, fade = 1, increment = 0, dc = 0;

    void prepare(Rate sr)
    {
        left.prepare(sr.hz * 6.f); right.prepare(sr.hz * 6.f);
        dc = sr.pole(60);
        increment = 1.f / sr.ms(48);
    }
    void reset()
    {
        left.clear(); right.clear();
        lowL = lowR = dcL = dcR = {};
        tap = oldTap = requested;
        fade = 1;
    }
    void set(const Values& v, Rate sr, int n, double bpm)
    {
        constexpr float lengths[] { .25f, .5f, .75f, 1.f, 1.5f, 2.f, 1.f/3.f, 2.f/3.f };
        const float beats = lengths[std::clamp(int(v["delayTime"]), 0, 7)];
        const double tempo = std::isfinite(bpm) && bpm > 0 ? std::clamp(bpm, 20., 999.) : 120.;
        requested = float(sr.hz * 60. * beats / tempo);
        if (n == 0 || wet.now == 0) { tap = oldTap = requested; fade = 1; }
        wet.set(v["delay"], n);
        feedback.set(v["feedback"], n);
        ping.set(v["ping"], n);
        tone.set(sr.pole(v["echoTone"]), n);
    }
    void frame(float& l, float& r)
    {
        const float mix = wet.next();
        if (mix == 0) { if (left.valid) reset(); return; }
        if (fade >= 1 && std::abs(requested - tap) >= .1f)
        {
            oldTap = tap; tap = requested; fade = 0;
        }
        float dl = left.read(tap), dr = right.read(tap);
        if (fade < 1)
        {
            dl = blend(left.read(oldTap), dl, fade);
            dr = blend(right.read(oldTap), dr, fade);
            fade += increment;
        }
        const float cutoff = tone.next(), strength = feedback.next(), cross = ping.next();
        dl = lowL.low(dl - dcL.low(dl, dc), cutoff);
        dr = lowR.low(dr - dcR.low(dr, dc), cutoff);
        left.push(blend(l, .5f * (l + r), cross) + strength * blend(dl, dr, cross));
        right.push(r * (1.f - cross) + strength * blend(dr, dl, cross));
        l = blend(l, dl, mix);
        r = blend(r, dr, mix);
    }
};

struct Diffuser
{
    DelayLine line;
    float lag = 0;
    void prepare(float length)
    {
        lag = std::round(length);
        line.prepare(lag);
    }
    float process(float x)
    {
        constexpr float coefficient = .61f;
        const float y = line.read(lag) - coefficient * x;
        line.push(x + coefficient * y);
        return y;
    }
};

// A modulated eight-line feedback delay network. The normalized Hadamard
// matrix conserves energy and the per-line decay/damping filters remove it.
// See Julius O. Smith, Physical Audio Signal Processing, FDN Reverberation.
struct Hall
{
    struct Path
    {
        DelayLine line;
        Pole filter;
        Ramp decay;
        float samples = 0;
    };
    DelayLine preL, preR;
    std::array<Diffuser, 4> scatter;
    std::array<Path, 8> paths;
    Pole bassL, bassR;
    Ramp wet, damp, pre;
    float hp = 0, lfoA = 1, lfoB = 0, speed = 0, depth = 0;
    static constexpr std::array<float, 8> times { 23.21f, 27.43f, 30.29f, 33.13f, 37.79f, 40.51f, 45.47f, 51.37f };

    void prepare(Rate sr)
    {
        preL.prepare(sr.ms(145)); preR.prepare(sr.ms(145));
        const float spread[] {2.71f, 4.03f, 7.31f, 9.17f};
        for (size_t i = 0; i < scatter.size(); ++i) scatter[i].prepare(sr.ms(spread[i]));
        for (size_t i = 0; i < paths.size(); ++i)
        {
            auto& p = paths[i];
            p.samples = std::round(sr.ms(times[i]));
            p.line.prepare(p.samples + sr.ms(1.f));
        }
        hp = sr.pole(118);
        speed = 2.f * pi * .31f / sr.hz;
        depth = sr.ms(.43f);
    }
    void reset()
    {
        preL.clear(); preR.clear();
        bassL = bassR = {};
        for (auto& d : scatter) d.line.clear();
        for (auto& p : paths) { p.line.clear(); p.filter = {}; }
        lfoA = 1; lfoB = 0;
    }
    void set(const Values& v, Rate sr, int n)
    {
        wet.set(v["reverb"], n);
        const float room = v["size"];
        const float decayMs = 290.f + 8300.f * room * room;
        damp.set(sr.pole(17800.f * std::exp2(-4.3f * v["damp"])), n);
        pre.set(std::max(1.f, sr.ms(v["preDelay"])), n);
        for (size_t i = 0; i < paths.size(); ++i)
            paths[i].decay.set(gain(-60.f * times[i] / decayMs), n);
    }

    void frame(float& l, float& r)
    {
        const float mix = wet.next();
        if (mix == 0) { if (preL.valid) reset(); return; }
        const float pd = pre.next(), damping = damp.next();
        float a = preL.read(pd), b = preR.read(pd);
        preL.push(l - bassL.low(l, hp));
        preR.push(r - bassR.low(r, hp));
        a = scatter[2].process(scatter[0].process(a));
        b = scatter[3].process(scatter[1].process(b));

        lfoA -= speed * lfoB;
        lfoB += speed * lfoA;
        float d[8];
        for (size_t i = 0; i < 8; ++i)
        {
            auto& p = paths[i];
            const float movement = i == 0 ? depth * lfoA : (i == 5 ? depth * lfoB : 0.f);
            d[i] = p.line.read(p.samples + movement);
        }
        const float left = d[0] + d[3] - d[4] + d[7], right = d[1] - d[2] + d[5] + d[6];
        for (int half = 1; half < 8; half *= 2)
            for (int base = 0; base < 8; base += 2 * half)
                for (int i = base; i < base + half; ++i)
                {
                    const float x = d[i], y = d[i + half];
                    d[i] = x + y;
                    d[i + half] = x - y;
                }
        const float seed[] {a, b, -a, b, a, -b, -a, -b};
        for (size_t i = 0; i < 8; ++i)
        {
            auto& p = paths[i];
            const float feedback = p.filter.low(d[i] * .35355339f, damping) * p.decay.next();
            p.line.push(seed[i] * .43f + feedback);
        }
        l = blend(l, .58f * left + .18f * a, mix);
        r = blend(r, .58f * right + .18f * b, mix);
    }
};
} // namespace mix_detail

class Mix
{
public:
    void prepare(double sampleRate)
    {
        rate.hz = std::isfinite(sampleRate) && sampleRate > 0
            ? float(std::clamp(sampleRate, 4000., 768000.)) : 44100.f;
        ensemble.prepare(rate);
        echo.prepare(rate);
        hall.prepare(rate);
        reset();
    }

    void reset() noexcept
    {
        shape = {};
        dynamics = {};
        vocoder = {};
        ensemble.reset();
        echo.reset();
        hall.reset();
        first = true;
    }

    void set(const Values& v, double bpm) noexcept
    {
        const int n = first ? 0 : int(rate.ms(16));
        first = false;
        const bool strip=v["hp"]>0 || v["low"]!=0 || v["mid"]!=0 || v["high"]!=0 ||
            v["deess"]>0 || v["gate"]>-85 || v["vocoder"]>0 || v["ratio"]>1 ||
            v["makeup"]!=0 || v["warmth"]>0 || v["width"]!=1 || v["monoLow"]>0 || v["ceiling"]<0;
        // Keep processing any previous non-neutral strip until reset so
        // automation ramps and release envelopes always have time to finish.
        if (n==0) stripActive=false;
        stripActive=stripActive || (strip && v["ratio"]>=1);
        if (stripActive)
        {
            shape.set(v, rate, n);
            dynamics.set(v, rate, n);
            vocoder.set(v, rate, n);
        }
        ensemble.set(v, rate, n);
        echo.set(v, rate, n, bpm);
        hall.set(v, rate, n);
    }

    void frame(float& left, float& right, float carrierL, float carrierR) noexcept
    {
        if (stripActive) {
            shape.frame(left, right);
            vocoder.frame(left, right, carrierL, carrierR);
            dynamics.frame(left, right);
        }
        ensemble.frame(left, right);
        echo.frame(left, right);
        hall.frame(left, right);
        if (stripActive) dynamics.limit(left, right);
    }

    float reduction() const noexcept { return dynamics.reduction(); }

private:
    bool first = true, stripActive = false;
    mix_detail::Rate rate;
    mix_detail::Shape shape;
    mix_detail::Dynamics dynamics;
    mix_detail::Vocoder vocoder;
    mix_detail::Ensemble ensemble;
    mix_detail::Echo echo;
    mix_detail::Hall hall;
};
