#pragma once
#include "Model.h"

// Four patches, one family. Intentionally leave room for a vocal at centre.
inline void addSignature(std::vector<Patch>& bank) {
    bank.insert(bank.end(),{
        {"Afterglow / Felt keys","Soft FM keys with an octave of glass. Raise Edge to bring the hammer forward.",
         {{"waveA",0},{"waveB",1},{"levelA",.88f},{"levelB",.28f},{"coarseB",12},{"fineB",-5},{"fm",.026f},
          {"src1",1},{"dst1",4},{"amt1",.115f},{"envD",255},{"envS",.03f},{"envAmt",1.5f},
          {"attack",8},{"decay",1120},{"sustain",.26f},{"release",620},{"cutoff",2750},{"drift",3.2f},
          {"chorus",.26f},{"sub",0},{"reverb",.21f},{"size",.64f},{"preDelay",28},{"tone",.49f},
          {"noise",.006f},{"colour",.24f},{"delay",.1f},{"feedback",.27f},{"output",-2}}},
        {"Afterglow / Ribbon 808","Rounded glide, a short pitch drop and a quiet octave. Push Edge for small speakers.",
         {{"waveA",0},{"levelA",1},{"waveB",1},{"coarseB",12},{"fineB",0},{"levelB",.17f},
          {"panA",0},{"panB",0},{"phase",1},{"playMode",1},{"glide",49},{"sub",0},{"drift",0},
          {"attack",2},{"decay",1240},{"sustain",.53f},{"release",115},{"cutoff",530},{"envAmt",2.9f},
          {"envA",1},{"envD",52},{"envS",0},{"src1",1},{"dst1",0},{"amt1",.68f},{"edge",.7f},
          {"morphA",.065f},{"res",.04f},{"output",2}}},
        {"Afterglow / Ice drops","A distant pluck answers the keys. Motion bends the shimmer and Tone shortens the shadows.",
         {{"waveA",1},{"waveB",7},{"coarseB",12},{"levelA",.82f},{"levelB",.19f},{"morphB",.41f},{"sub",0},
          {"attack",3},{"decay",280},{"sustain",.04f},{"release",285},{"cutoff",2410},{"res",.31f},
          {"envA",2},{"envD",166},{"envS",.04f},{"envAmt",2.5f},{"fm",.05f},{"lfoRate",.19f},
          {"src1",0},{"dst1",6},{"amt1",.43f},{"chorus",.18f},{"delay",.25f},{"feedback",.37f},
          {"echoTone",4600},{"reverb",.32f},{"size",.71f},{"output",-1}}},
        {"Afterglow / Neon hum","A breathy, sliding hook. Give the mod wheel a push to open the vowel.",
         {{"waveA",6},{"waveB",0},{"levelA",.6f},{"levelB",.76f},{"morphA",.28f},{"sub",.02f},
          {"playMode",2},{"glide",76},{"stack",2},{"detune",6},{"attack",21},{"decay",360},{"sustain",.61f},
          {"release",275},{"envAmt",.85f},{"cutoff",3550},{"res",.25f},{"noise",.025f},{"colour",.31f},
          {"lfoRate",5.4f},{"src1",0},{"dst1",0},{"amt1",.009f},{"src2",3},{"dst2",2},{"amt2",.56f},
          {"delay",.2f},{"reverb",.19f},{"preDelay",34},{"output",-2}}}
    });
}
