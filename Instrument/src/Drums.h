#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

// Self-contained electronic kit. Each lane is a one-shot, so short MIDI gates
// leave the decay intact. Open and closed hats share a natural choke group.
class Drums
{
public:
    void prepare(double sampleRate) noexcept
    {
        constexpr float tau = 6.28318530718f;
        const float sr = std::isfinite(sampleRate) ? float(std::clamp(sampleRate, 8000., 768000.)) : 48000.f;
        dt = 1.f / sr;
        angular = tau * dt;
        // Keep cymbal modes below Nyquist on low-rate hosts.
        const float bandwidth = std::min(1.f, sr / 32000.f);
        for (size_t j = 0; j < modes.size(); ++j)
        {
            constexpr float frequencies[] { 4490.f, 6047.f, 7391.f, 8927.f, 10309.f, 12827.f };
            const float angle = frequencies[j] * angular * bandwidth;
            modes[j].sine = std::sin(angle);
            modes[j].cosine = std::cos(angle);
        }
        auto low = [&](float hz) { return 1.f - std::exp(-angular * hz * bandwidth); };
        snapHP = low(1420.f);
        hatHP = low(6850.f);
        airLP = low(13800.f);
        clapHP = low(690.f);
        clapLP = low(8200.f);
        fade = 1.f - decay(0.00028f);
        click = decay(0.0015f);
        pitchDrop = decay(0.015f);
        wire = decay(0.083f);
        clapBurst = decay(0.0042f);
        flamInterval = int(sr * 0.0104f + 0.5f);
        reset();
    }

    void reset() noexcept
    {
        kick = snare = clap = hat = tom = cymbal = {};
        rng = 0x4ea97129u;
        for (auto& mode : modes) { mode.x = 1.f; mode.y = 0.f; }
    }

    void hit(int pitch, float velocity) noexcept
    {
        if (!std::isfinite(velocity) || velocity <= 0.f || dt <= 0.f) return;
        const float v = std::min(1.f, velocity);
        const float tuning = 1.f + noise() * 0.012f;
        const auto trigger = [&](Voice& voice, float time, float hz, float pan)
        {
            // Preserve the output sample for a very short crossfade on retrigger.
            const float residual = voice.out;
            voice = {};
            voice.out = residual;
            voice.amp = voice.pitch = voice.attack = 1.f;
            voice.gain = v;
            voice.freq = angular * hz * tuning;
            voice.release = decay(time);
            voice.pan = pan;
        };
        switch (pitch)
        {
            case 35: case 36: trigger(kick, 0.126f, pitch == 35 ? 44.f : 51.f, 0.f); break;
            case 37: case 38: case 40:
                trigger(snare, pitch == 37 ? 0.024f : 0.052f, pitch == 37 ? 536.f : pitch == 38 ? 180.f : 214.f, -0.04f);
                snare.wires = pitch == 37 ? 0.18f : 1.f;
                break;
            case 39: trigger(clap, 0.082f, 0.f, 0.07f); break;
            case 42: case 44: case 46:
                trigger(hat, pitch == 46 ? 0.117f : pitch == 44 ? 0.018f : 0.027f, 0.f, 0.17f + noise() * 0.055f);
                break;
            case 41: case 43: case 45: case 47: case 48: case 50:
                trigger(tom, 0.097f, 82.4f * std::exp2(float(pitch - 41) / 12.f), float(46 - pitch) * 0.075f);
                break;
            case 49: case 51: case 52: case 55: case 57: case 59:
                trigger(cymbal, pitch == 51 ? 0.185f : 0.36f, 0.f, -0.23f);
                break;
            default: break;
        }
    }

    void frame(float& left, float& right) noexcept
    {
        left = right = 0.f;
        constexpr float floor = 0.0001f;
        auto mix = [&](Voice& v, float sample)
        {
            const float signal = sample * v.gain;
            v.out += fade * (signal - v.out);
            // Only the pitched drums need de-clicking. Keep transients bright.
            const float x = v.freq > 0.f ? v.out : signal;
            left  += x * (1.f - v.pan);
            right += x * (1.f + v.pan);
            v.amp *= v.release;
            v.pitch = v.pitch > floor ? v.pitch * pitchDrop : 0.f;
            v.attack = v.attack > floor ? v.attack * click : 0.f;
        };
        if (kick.amp > floor)
        {
            auto& k = kick;
            k.phase += k.freq * (1.f + 1.12f * k.pitch + 2.65f * k.attack);
            float body = std::sin(k.phase);
            // A saturated falling sine with a short knock for small speakers.
            body *= 1.38f - 0.42f * body * body;
            mix(k, 0.82f * body * k.amp + 0.23f * noise() * k.attack);
        }
        if (snare.amp > floor || snare.wires > floor)
        {
            auto& n = snare;
            n.phase += n.freq * (1.f + 0.34f * n.pitch);
            const float body = 0.47f * std::sin(n.phase) + 0.21f * std::sin(1.79f * n.phase);
            const float white = noise();
            n.low += snapHP * (white - n.low);
            const float snap = (white - n.low) * n.wires * (0.62f + n.attack * 0.37f);
            n.wires *= wire;
            // Combine smoothed drumhead resonance with the unfiltered wire transient.
            mix(n, n.amp * body);
            left += n.gain * snap;
            right += n.gain * snap;
        }
        if (clap.amp > floor)
        {
            auto& c = clap;
            if (c.age == 0 || c.age == flamInterval || c.age == 2 * flamInterval)
                c.wires = 1.f;
            // Derive both filter outputs from the same excitation.
            const float white = noise();
            c.low += clapHP * (white - c.low);
            c.high += clapLP * (white - c.low - c.high);
            const float burst = c.wires * 0.64f;
            const float tail = c.age < 2 * flamInterval ? 0.08f : 0.56f;
            mix(c, c.high * (burst + tail * c.amp));
            c.wires = c.wires > floor ? c.wires * clapBurst : 0.f;
            ++c.age;
        }
        if (tom.amp > floor)
        {
            tom.phase += tom.freq * (1.f + 0.48f * tom.pitch);
            mix(tom, 0.6f * tom.amp * std::sin(tom.phase) + 0.15f * noise() * tom.attack);
        }
        if (hat.amp > floor || cymbal.amp > floor)
        {
            float ringing = 0.f;
            for (auto& m : modes)
            {
                const float x = m.x * m.cosine - m.y * m.sine;
                m.y = m.y * m.cosine + m.x * m.sine;
                m.x = x;
                // Correct small rotation drift without a square root.
                const float scale = 1.5f - 0.5f * (x * x + m.y * m.y);
                m.x *= scale;
                m.y *= scale;
                ringing += m.y;
            }
            auto metal = [&](Voice& v, float hp, float level)
            {
                const float white = noise() + 0.075f * ringing;
                v.low += hp * (white - v.low);
                v.high += airLP * (white - v.low - v.high);
                mix(v, v.high * level * (v.amp + 0.45f * v.attack));
            };
            if (hat.amp > floor) metal(hat, hatHP, 0.48f);
            if (cymbal.amp > floor) metal(cymbal, hatHP * 0.72f, 0.37f);
        }
        // Preserve ordinary hits exactly and round off coincident peaks.
        const auto limit = [](float x)
        {
            const float over = std::abs(x) - 0.85f;
            return over <= 0.f ? x : std::copysign(0.85f + 0.15f * over / (0.15f + over), x);
        };
        left = limit(left);
        right = limit(right);
    }

private:
    struct Voice
    {
        float gain {}, amp {}, release {}, phase {}, freq {}, pan {}, out {};
        float pitch {}, attack {}, low {}, high {}, wires {};
        int age {};
    };
    struct Mode { float x {}, y {}, cosine {}, sine {}; };
    std::array<Mode, 6> modes {};
    Voice kick, snare, hat, clap, tom, cymbal;
    float dt {}, angular {}, fade {}, click {}, pitchDrop {}, wire {}, clapBurst {};
    float snapHP {}, hatHP {}, airLP {}, clapHP {}, clapLP {};
    int flamInterval {};
    std::uint32_t rng {};

    float decay(float seconds) const noexcept { return std::exp(-dt / seconds); }
    float noise() noexcept
    {
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return float(rng >> 8) * (1.f / 8388608.f) - 1.f;
    }
};
