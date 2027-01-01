#pragma once
#include "Pulse.h"

// Original Duet voices. Each preset starts with a quiet, empty oscillator
// rack so raising a layer is deliberate. Nothing below needs external audio.
namespace nocturne {
using Params=std::map<std::string,float>;
struct Sound {
    Params& x;
    Sound& body(int model,float level,float bright,float strike,float ring,float damp,float air=0.26f) {
        x["rsLevel"]=level;x["rsModel"]=float(model);x["rsBright"]=bright;x["rsStrike"]=strike;
        x["rsDecay"]=ring;x["rsDamp"]=damp;x["rsAir"]=air;return *this;
    }
    Sound& table(char osc,int wave,float level,float pos,int semis=0,float fine=0,float pan=0,int stack=0,float detune=7) {
        std::string p="wt";p+=osc;
        x[p+"Wave"]=float(wave);x[p+"Level"]=level;x[p+"Pos"]=pos;x[p+"Tune"]=float(semis);
        x[p+"Fine"]=fine;x[p+"Pan"]=pan;x[p+"Stack"]=float(stack);x[p+"Detune"]=detune;return *this;
    }
    Sound& mod(int n,int source,int dest,float amount) {
        x[pulse::from[n-1]]=float(source);x[pulse::dest[n-1]]=float(dest);x[pulse::amount[n-1]]=amount;
        return *this;
    }
    Sound& gate(int pattern,float depth,int speed,int smooth,float swing=0) {
        x["rhDepth"]=depth;x["rhRate"]=float(speed);x["rhSmooth"]=float(smooth);x["rhSwing"]=swing;
        for(int i=0;i<16;i++) x[pulse::steps[i]]=float(pulse::patterns[pattern][i]);
        return *this;
    }
    Sound& add(Params p) {for(auto& a:p) x[a.first]=a.second;return *this;}
};
// Only called for sparse factory entries. Full project snapshots contain
// all defaults, so classify based on active layers rather than their presence.
inline bool member(const Patch& p) {
    for(auto key:{"stLevel","rsLevel","grLevel","wtCLevel","wtDLevel","wtELevel","wtFLevel","wtGLevel","wtHLevel","wtILevel","wtJLevel"}) {
        const auto it=p.values.find(key);
        if(it!=p.values.end() && it->second>0) return true;
    }
    return false;
}
}
inline void addNocturne(std::vector<Patch>& bank) {
    using nocturne::Sound;
    auto voice=[&](std::string name,const char* info,int role,float a,float d,float s,float r,float hz,float room,float echo) {
        bank.push_back({name,info,{
            {"tempo",144},{"key",6},{"style",2},{"role",float(role)},{"attack",a},{"decay",d},{"sustain",s},{"release",r},
            {"cutoff",hz},{"envA",1},{"envD",235},{"envAmt",.38f},{"envS",0},{"res",.11f},
            {"levelA",0},{"levelB",0},{"waveA",0},{"waveB",0},{"sub",0},{"phase",2},
            {"amt1",0},{"amt2",.39f},{"amt3",0},{"reverb",room},{"delay",echo},{"feedback",.29f},{"echoTone",3450},
            {"size",.67f},{"damp",.54f},{"preDelay",32},{"output",0},{"mxCurve",1}}});
        return Sound{bank.back().values};
    };
    // Keys and chord beds
    voice("Keys / Ash Piano","Play low, open fifths. Velocity opens the felt. Wheel brings in the upper strings.",0,5,2250,.53f,1470,2600,.26f,.074f)
      .body(0,.87f,.31f,.25f,1.38f,.42f,.27f).table('C',1,.13f,.37f,0,-4,-.2f)
      .table('D',3,.03f,.08f,12,5,.32f,1).mod(1,2,38,.21f).mod(2,3,12,.19f).mod(3,7,9,.11f)
      .add({{"rsWidth",.85f},{"rsBody",.54f},{"envAmt",1.23f},{"chorus",.11f},{"mxRate",.18f}});
    voice("Keys / Smoke Tine","Hold a minor ninth. Hard notes bark and the wheel adds a quiet octave.",0,7,1800,.38f,1050,2450,.25f,.091f)
      .body(1,.93f,.46f,.63f,1.4f,.38f).table('C',0,.36f,.1f).table('D',0,0,.02f)
      .add({{"wtCRoute",1},{"wtCAmount",.012f},{"wtDRatio",3.01f},{"chorus",.24f},{"chorusRate",.19f},{"edge",.55f},{"rsBody",.59f}})
      .mod(1,1,13,.105f).mod(2,2,38,.14f).mod(3,3,12,.095f);
    voice("Keys / Chapel Dust","Dark organ under a struck key. Add Motion for a slow tremble.",0,14,1860,.57f,750,1740,.3f,.04f)
      .body(0,.43f,.34f,.19f,1.3f,.62f).table('C',0,.57f,.78f,0,-6,-.22f,1)
      .table('D',8,.18f,.09f,12,3,.21f).table('E',0,.12f,.12f,19,-3,.27f)
      .add({{"waveA",5},{"levelA",.19f},{"coarseA",-12},{"lfoRate",4.4f},{"envAmt",.06f},{"damp",.69f},{"chorus",.23f}})
      .mod(1,0,5,.06f).mod(2,7,9,.15f).mod(3,3,17,.42f);
    voice("Keys / Minor Film","One key gives a minor ninth voicing. Leave room between the chord changes.",0,28,2300,.37f,1430,2170,.28f,.095f)
      .body(1,.42f,.6f,.38f,1.6f,.34f).table('C',1,.5f,.31f,0,-5,-.13f)
      .table('D',1,.25f,.17f,7,4,.21f).table('E',6,.19f,.1f,15,-7,-.26f,1)
      .table('F',1,.21f,.22f,10,4,.18f).table('G',0,.12f,.38f,14,-7,.32f)
      .mod(1,7,9,.2f).mod(2,8,18,.1f).add({{"chorus",.12f},{"envAmt",1.18f},{"envD",850},{"mxAttack",440}});
    voice("Keys / Locked Door","A close low piano with a muted pluck. Play short notes around MIDI 48.",0,2,530,.07f,280,1320,.128f,.062f)
      .body(3,.87f,.31f,.56f,.75f,.59f,.42f).table('C',1,.46f,.16f,0,-1)
      .table('D',2,.2f,.27f,12,5,.12f).mod(1,1,9,.6f).mod(2,2,38,.24f)
      .add({{"edge",.63f},{"rsBody",.7f},{"envAmt",2.32f},{"envD",185},{"delayTime",6}});

    // Bells with different attacks, modal spectra and stereo movement
    voice("Bell / Cold Mint","Soft low bell. Space the notes out and use the wheel for a harder strike.",2,3,2000,.11f,1450,3520,.29f,.155f)
      .body(9,.62f,.29f,.21f,1.26f,.56f,.13f).table('C',0,.5f,.08f).table('D',0,.04f,0,0,0,.28f)
      .mod(1,1,13,.124f).mod(2,3,13,.078f).mod(3,1,9,.12f)
      .add({{"wtCRoute",1},{"wtCAmount",.015f},{"wtDRatio",3.52f},{"envD",510},{"feedback",.4f},{"size",.79f},
            {"output",4},{"reverb",.35f},{"delay",.21f},{"chorus",.15f}});
    voice("Bell / Mourning","Low temple metal with an octave shadow. Try two notes a fourth apart.",2,4,2600,.18f,1870,2420,.37f,.11f)
      .body(5,.96f,.48f,.43f,1.15f,.45f,.2f).table('C',0,.26f,.17f,-12)
      .table('D',11,.08f,.21f,0,7,.48f,1,11).mod(1,8,12,.08f)
      .add({{"rsWidth",.88f},{"size",.8f},{"preDelay",54},{"mxAttack",330},{"envAmt",1.24f},{"damp",.58f}});
    voice("Bell / Tiny Teeth","Short toy mechanism with dry clicks. Double the last note an octave up.",2,1,740,.05f,590,4850,.15f,.21f)
      .body(4,.94f,.53f,.61f,.77f,.58f,.43f).table('C',1,.24f,.27f,0,-6,-.24f)
      .table('D',11,.07f,.27f,12,5,.28f).mod(1,5,6,.25f).mod(2,1,10,.32f)
      .add({{"delayTime",1},{"preDelay",8},{"feedback",.25f},{"envD",130},{"chorus",.083f},{"output",3}});
    voice("Bell / Rain Gauge","Plucked chime through a frozen glass tail. Play high and light.",2,5,1820,.16f,1400,4050,.23f,.19f)
      .body(8,.51f,.47f,.22f,.88f,.62f,.14f).table('C',0,.39f,.05f)
      .add({{"grClip",6},{"grMode",2},{"grLevel",.46f},{"grStart",.052f},{"grSize",230},{"grSpray",.35f},
            {"grSpread",.92f},{"grDrift",9},{"mxAttack",330},{"mxDecay",1400},{"echoTone",4400},{"size",.72f}})
      .mod(1,8,40,.33f).mod(2,7,41,.034f).mod(3,5,6,.31f).add({{"output",4}});
    voice("Bell / Black Ice","A sharp inharmonic FM strike over a smooth center. Wheel increases the FM depth.",2,1,1100,.026f,880,3480,.22f,.16f)
      .table('C',0,.78f,.02f).table('D',0,0,.08f).table('E',11,.22f,.19f,0,6,.14f)
      .add({{"wtCRoute",1},{"wtCAmount",.008f},{"wtDRatio",2.71f},{"wtDRoute",1},{"wtDAmount",.13f},
            {"coarseA",12},{"envD",238},{"mxWave",5},{"delayTime",4},{"feedback",.24f}})
      .mod(1,1,13,.206f).mod(2,3,13,.14f).mod(3,7,16,.23f);

    // Fretted and picked sounds
    voice("Pluck / Black String","Low nylon riff. Mix soft and hard notes to hear the pick change.",2,2,1270,.12f,610,2740,.154f,.145f)
      .body(2,.86f,.4f,.62f,.83f,.74f,.29f).table('C',2,.164f,.14f,0,-4,-.28f)
      .table('D',1,.09f,.09f,12,4,.37f).mod(1,2,38,.24f).mod(2,1,9,.42f).mod(3,5,39,.16f)
      .add({{"rsBody",.65f},{"envD",178},{"envAmt",1.27f},{"size",.61f},{"feedback",.26f},{"chorus",.13f},{"reverb",.22f},{"output",2}});
    voice("Pluck / Corner Pizz","Muted low strings. Try repeated notes with alternating velocity.",2,2,430,.015f,310,1490,.175f,.022f)
      .body(3,1,.66f,.29f,.69f,.62f,.53f).table('C',3,.19f,.08f,0,-5,-.12f,1,9)
      .add({{"rsBody",.73f},{"rsWidth",.76f},{"envAmt",2.14f},{"envD",136},{"edge",.57f},{"size",.51f}})
      .mod(1,5,39,.17f).mod(2,2,38,.17f);
    voice("Pluck / East Wire","Twin hammered courses. Alternate a short low note with a long answer.",2,1,1080,.09f,830,3260,.24f,.117f)
      .body(8,.98f,.54f,.51f,1.26f,.42f,.29f).table('C',2,.22f,.21f,0,4,.23f)
      .table('D',2,.11f,.18f,12,-8,-.32f).mod(1,1,9,.39f).mod(2,5,6,.24f)
      .add({{"envD",248},{"envAmt",1.58f},{"rsWidth",.9f},{"chorus",.11f},{"preDelay",19}});
    voice("Pluck / Palm Mute","Filtered electric pluck. Dig into the keys for more edge.",2,1,590,.014f,270,920,.096f,.138f)
      .body(2,.69f,.25f,.73f,.63f,.72f,.54f).table('C',8,.39f,.29f).table('D',2,.18f,.35f,0,-6,-.24f)
      .add({{"rsBody",.78f},{"envD",177},{"envAmt",2.19f},{"res",.29f},{"edge",.65f},{"delayTime",1},{"feedback",.21f}})
      .mod(1,2,1,.18f).mod(2,1,10,.45f);
    voice("Pluck / Off Camera","A hollow synthetic pick. Let the echoes fill the offbeats.",2,3,810,.03f,432,1390,.29f,.31f)
      .table('C',8,.64f,.08f,0,-4,-.24f,1,5).table('D',0,.25f,.07f,12,2,.29f)
      .add({{"wtCRoute",4},{"wtCAmount",.19f},{"envD",210},{"envAmt",1.8f},{"res",.29f},{"feedback",.31f}})
      .mod(1,1,13,.46f).mod(2,1,9,.43f).mod(3,5,6,.18f).add({{"output",3}});

    // Monophonic responses
    voice("Lead / Blue Reed","Breathy reed. Overlap notes for legato bends. Short gaps restart the breath.",3,40,880,.77f,440,3430,.275f,.142f)
      .body(7,.91f,.38f,.39f,1,.43f,.5f).table('C',5,.21f,.24f)
      .add({{"playMode",2},{"glide",93},{"mxRate",5.13f},{"mxFade",420},{"rsBody",.38f},{"envA",89},{"envD",447}})
      .mod(1,7,0,.008f).mod(2,7,38,.086f).mod(3,3,9,.48f).add({{"output",3},{"rsAir",.66f},{"delay",.205f}});
    voice("Lead / Graveside","Filtered whistle with a far octave. Overlap notes to slide.",3,24,1100,.6f,570,1860,.36f,.22f)
      .table('C',0,.65f,.11f).table('D',5,.14f,.08f,12,4,.2f,1).body(7,.24f,.29f,.12f,1,.75f,.27f)
      .add({{"playMode",2},{"glide",170},{"mxRate",4.67f},{"mxFade",610},{"size",.8f},{"feedback",.36f}})
      .mod(1,7,0,.009f).mod(2,8,12,.068f).mod(3,3,9,.46f).add({{"output",2}});
    voice("Lead / Bad Signal","Narrow gliding brass with an FM rasp. The wheel pushes it forward.",3,11,580,.52f,230,1260,.154f,.135f)
      .table('C',9,.61f,.18f,0,-3,-.07f,1,6).table('D',7,.27f,.23f,0,3,.14f)
      .add({{"playMode",2},{"glide",115},{"envAmt",1.04f},{"envD",310},{"edge",.62f},{"wtCRoute",1},{"wtCAmount",.018f},{"res",.27f}})
      .mod(1,1,9,.36f).mod(2,3,13,.14f).mod(3,3,9,.35f);
    voice("Lead / Night Call","An open vowel drifting into a darker one. Play a high, sparse counterline.",3,78,920,.71f,640,3200,.3f,.155f)
      .table('C',4,.68f,.15f,0,-4,-.1f,2,8).table('D',5,.16f,.44f,0,5,.18f)
      .add({{"playMode",2},{"glide",92},{"mxAttack",390},{"mxDecay",600},{"mxSustain",.19f},{"lfoRate",5.2f},{"chorus",.13f}})
      .mod(1,8,9,.45f).mod(2,3,10,.33f).mod(3,0,0,.005f).add({{"cutoff",2220},{"output",1}});
    voice("Lead / Static Bloom","A driven electronic lead. Wheel moves it from soft to rough.",3,6,1100,.64f,315,1940,.16f,.16f)
      .table('C',10,.59f,.08f,0,-3,-.09f,2,7).table('D',7,.32f,.2f,0,4,.17f)
      .table('E',6,.18f,.24f,12,1,.08f,1,12).add({{"wtCRoute",1},{"wtCAmount",.021f},{"playMode",2},{"glide",82},{"envAmt",1.35f},{"edge",.66f},{"res",.28f}})
      .mod(1,1,9,.31f).mod(2,3,13,.21f).mod(3,3,9,.61f);

    // Sustained backgrounds
    voice("Pad / Cold Section","Layered bowed strings. Hold two low notes and let the upper bow arrive late.",0,188,2850,.83f,1970,2420,.29f,.058f)
      .body(6,.72f,.28f,.23f,1.4f,.66f,.38f).table('C',3,.37f,.19f,0,-4,-.21f,2,11)
      .table('D',3,.095f,.28f,12,6,.32f,2,15).table('E',6,.13f,.14f,-12,2,-.14f,1,6)
      .add({{"rsBody",.64f},{"rsWidth",.83f},{"mxAttack",970},{"mxSustain",.74f},{"mxRate",.15f},
            {"mxWave",5},{"envA",520},{"envD",1400},{"chorus",.18f},{"chorusRate",.29f},{"size",.73f}})
      .mod(1,8,12,.14f).mod(2,7,9,.12f).mod(3,3,38,.39f);
    voice("Pad / Stone Choir","Soft vowels behind the melody. Hold a fifth and raise Motion.",0,415,3600,.73f,2600,1910,.38f,.089f)
      .table('C',4,.45f,.19f,0,-5,-.34f,2,13).table('D',4,.38f,.32f,0,4,.28f,2,9)
      .table('E',5,.127f,.29f,12,-5,.24f,1).table('F',6,.105f,.13f,-12,3,-.23f)
      .add({{"mxRate",.11f},{"mxWave",5},{"lfoRate",.21f},{"chorus",.25f},{"size",.81f},{"preDelay",63}})
      .mod(1,7,9,.18f).mod(2,0,10,.23f).mod(3,3,16,.4f);
    voice("Pad / Motel Glass","Frozen chime with two moving harmonics. Slow attack leaves room for a lead.",0,540,3100,.64f,2540,3130,.42f,.17f)
      .table('C',6,.36f,.14f,0,-3,-.25f,2,12).table('D',0,.15f,.08f,0,5,.17f)
      .add({{"grClip",6},{"grMode",2},{"grLevel",.58f},{"grStart",.11f},{"grSize",284},{"grSpread",1},{"grDrift",14},{"grSpray",.49f},
            {"mxRate",.15f},{"mxWave",5},{"size",.84f},{"damp",.5f},{"chorus",.23f}})
      .mod(1,7,41,.12f).mod(2,0,9,.21f).mod(3,3,42,1).add({{"output",3}});
    voice("Pad / South Rim","A single note opens into a dark fifth. Try MIDI 45 to 55.",0,102,1590,.58f,1260,1390,.26f,.107f)
      .table('C',9,.48f,.13f,0,-5,-.29f,2,11).table('D',9,.31f,.25f,7,7,.32f,1,7)
      .table('E',3,.21f,.19f,0,4,.2f,2,13).body(6,.36f,.33f,.3f,1,.6f)
      .add({{"envA",177},{"envAmt",1.27f},{"envD",600},{"edge",.56f},{"chorus",.17f}})
      .mod(1,8,9,.31f).mod(2,1,10,.31f).mod(3,7,16,.19f);
    voice("Pad / Ten Below","All ten oscillators. Hold one note for a changing minor ninth, then inspect Layers.",0,240,3040,.71f,2050,2030,.33f,.141f)
      .table('C',3,.16f,.22f,0,-9,-.44f).table('D',4,.14f,.21f,7,6,.45f)
      .table('E',6,.18f,.16f,15,-6,-.34f).table('F',0,.1f,.24f,14,4,.31f)
      .table('G',5,.09f,.16f,22,-4,-.56f).table('H',4,.1f,.21f,15,5,.64f)
      .table('I',3,.09f,.2f,12,4,-.21f).table('J',1,.12f,.19f,7,-5,.26f)
      .add({{"waveA",1},{"levelA",.25f},{"waveB",2},{"levelB",.13f},{"coarseB",0},{"mxWave",5},{"mxRate",.23f},
            {"mxAttack",1280},{"mxSustain",.75f},{"envA",320},{"chorus",.24f},{"size",.79f}})
      .mod(1,7,9,.18f).mod(2,0,10,.23f).mod(3,8,18,.073f).mod(4,7,24,.14f)
      .mod(5,0,30,.16f).mod(6,8,25,.083f).mod(7,1,31,.45f).mod(8,3,23,.63f).add({{"output",4}});

    // These patterns only shape held notes. They never write or quantize MIDI.
    voice("Pulse / Low Beam","Hold a low fifth. The gaps are part of the hook. Draw your own on Rhythm.",0,21,2200,.77f,740,1470,.19f,.109f)
      .table('C',8,.48f,.17f,0,-4,-.1f,1).table('D',6,.22f,.21f,0,6,.22f,2)
      .body(1,.36f,.35f,.38f,1.6f,.45f).gate(0,.96f,2,26,16)
      .add({{"rhGate",77},{"res",.24f},{"chorus",.11f},{"feedback",.24f}})
      .mod(1,9,1,.17f).mod(2,9,9,.22f).add({{"output",2},{"cutoff",1010},{"delay",.2f},{"reverb",.24f}});
    voice("Pulse / Silk Cut","Breathing choir. Hold across the bar line for a half-time pulse.",0,130,2900,.86f,1680,1710,.32f,.088f)
      .table('C',4,.44f,.23f,0,-6,-.33f,2,9).table('D',6,.29f,.11f,0,5,.27f,2,12)
      .table('E',3,.15f,.26f,12,-7,.12f,1).gate(2,.82f,4,103)
      .add({{"rhGate",100},{"chorus",.25f},{"size",.76f}}).mod(1,9,9,.36f).mod(2,7,10,.12f);
    voice("Pulse / Side Gate","Half-muted offbeat synth. Hold one note. The grain layer answers a fifth above.",2,5,1110,.71f,540,1580,.19f,.22f)
      .table('C',2,.48f,.21f,0,-3,-.14f,1).table('D',0,.19f,.23f,0,4,.11f)
      .gate(1,.97f,2,15,8).add({{"rhGate",59},{"grLevel",.31f},{"grStart",.064f},{"grTune",7},{"grSpray",.52f},
          {"delayTime",2},{"feedback",.24f},{"res",.19f},{"output",3}}).mod(1,9,9,.32f).mod(2,7,40,.14f);
    voice("Pulse / Inhale","Rising strings with a reverse envelope. Release just before the next downbeat.",0,40,2700,.88f,1250,1280,.24f,.067f)
      .body(6,.47f,.35f,.36f,1,.5f).table('C',3,.37f,.22f,0,5,.31f,2,10)
      .table('D',5,.14f,.24f,12,-8,-.29f,1,14).gate(3,.9f,4,95)
      .add({{"rhGate",100},{"chorus",.19f},{"size",.75f}}).mod(1,9,1,.3f).mod(2,9,10,.43f);
    voice("Pulse / Wire Tap","A clipped FM pattern. Turn the wheel to roughen the edge.",2,6,1480,.74f,475,1930,.17f,.135f)
      .table('C',0,.61f,.08f).table('D',8,.11f,.18f).table('E',7,.16f,.18f,0,4,.26f,1)
      .gate(4,.99f,2,12,19).add({{"rhGate",58},{"wtCRoute",1},{"wtCAmount",.017f},{"wtDRatio",2.01f},{"delayTime",6}})
      .mod(1,9,13,.071f).mod(2,3,13,.18f).mod(3,9,1,.19f);

    // Separate hybrid group. These layer the embedded CC0 recordings with
    // our own oscillators. Studio > Sample level isolates their contribution.
    voice("Hybrid / Unlit","Soft upright, lingering sympathetic harmonics. Let low notes overlap.",0,2,3450,.61f,1860,2980,.27f,.082f)
      .body(0,.12f,.28f,.21f,1.45f,.73f,.38f).table('C',1,.064f,.18f,0,-4,-.32f)
      .add({{"stLevel",1},{"stModel",0},{"stDark",.31f},{"stWidth",91},{"stWander",.12f},{"stTouch",.67f},
            {"envAmt",1.6f},{"envD",412},{"chorus",.063f},{"preDelay",42},{"damp",.58f},{"output",2}})
      .mod(1,3,11,.16f).mod(2,7,9,.19f);
    voice("Hybrid / Porcelain","High harp answer. Briefly touch a neighboring key before the downbeat.",2,2,2300,.24f,1240,3270,.28f,.218f)
      .body(9,.14f,.35f,.43f,1.4f,.61f,.17f).table('C',0,.055f,.24f,12,-6,-.24f)
      .add({{"stLevel",.98f},{"stModel",1},{"stWidth",119},{"stDark",.17f},{"stTouch",.48f},{"size",.74f},
            {"feedback",.37f},{"chorus",.076f},{"output",3},{"envAmt",1.36f}})
      .mod(1,2,38,.36f).mod(2,3,11,.18f);
    voice("Hybrid / Footsteps","Low pizzicato. Leave space between strikes or repeat softly for a pickup.",2,2,745,.08f,470,1940,.183f,.091f)
      .body(3,.17f,.27f,.18f,.68f,.68f,.27f).table('C',0,.134f,.1f,0,-2)
      .add({{"stLevel",.94f},{"stModel",2},{"stDark",.21f},{"envAmt",2.1f},{"envD",171},{"stWander",.54f},
            {"edge",.58f},{"stWidth",115},{"feedback",.2f},{"size",.47f},{"output",1}})
      .mod(1,5,6,.14f).mod(2,1,9,.43f);
    voice("Hybrid / Back Row","Close the strings over two bars. The wheel opens a second section above.",0,147,2600,.86f,1510,2900,.29f,.058f)
      .body(6,.126f,.36f,.19f,1.2f,.51f,.43f).table('C',3,.045f,.17f,12,-4,-.21f,2,9)
      .add({{"stLevel",.96f},{"stModel",3},{"stMode",1},{"stWidth",122},{"stStart",1.3f},{"stDark",.24f},
            {"envA",460},{"envD",840},{"mxAttack",860},{"mxSustain",.56f},{"chorus",.098f},{"size",.72f},{"output",2}})
      .mod(1,3,11,.187f).mod(2,8,9,.25f).mod(3,7,46,.083f);
    voice("Hybrid / Night Air","Flute over a breath layer. Leave short rests for fresh attacks.",3,23,1100,.75f,570,4180,.31f,.196f)
      .body(7,.18f,.29f,.21f,1,.54f,.62f).table('C',5,.05f,.08f,0,-4,.18f)
      .add({{"stLevel",.92f},{"stModel",4},{"stDark",.14f},{"playMode",1},{"glide",24},{"stWander",.26f},
            {"mxFade",620},{"mxRate",4.9f},{"echoTone",3670},{"output",2},{"preDelay",42}})
      .mod(1,7,0,.005f).mod(2,3,9,.54f);
    voice("Hybrid / Ebony","Marimba with a quiet, pitched FM strike. Play in the middle register.",2,1,1250,.14f,510,2930,.226f,.17f)
      .table('C',0,.18f,.05f).table('D',0,0,.1f).add({{"wtCRoute",1},{"wtDRatio",3.98f},{"stModel",5},
            {"stLevel",1},{"stDark",.16f},{"stWander",.15f},{"envAmt",1.8f},{"envD",196},{"output",3},{"chorus",.08f}})
      .mod(1,1,13,.118f).mod(2,5,6,.09f);
    voice("Hybrid / Downstairs","Upright in reverse. Hold a note and hear its attack rise out of the chord.",0,167,1800,.76f,1070,1570,.33f,.178f)
      .table('C',6,.13f,.11f,0,4,-.24f,1,8).table('D',4,.055f,.27f,12,-6,.3f,1,8)
      .add({{"stLevel",1},{"stMode",2},{"stModel",0},{"stDark",.26f},{"stStart",58},{"stRise",280},
            {"chorus",.24f},{"envA",670},{"envAmt",1.38f},{"output",3}}).mod(1,7,10,.27f);
    voice("Hybrid / Silk Thread","A held string part with a staggered gate. Start low and let the pattern breathe.",0,48,2370,.82f,1170,2060,.34f,.127f)
      .table('C',4,.14f,.17f,0,-5,-.21f,2).table('D',6,.09f,.13f,12,6,.27f,1,11)
      .add({{"stLevel",.89f},{"stModel",3},{"stMode",1},{"stWidth",126},{"stStart",5.3f},{"stDark",.2f},{"output",2},
            {"rhGate",89},{"chorus",.127f},{"preDelay",31}}).gate(0,.88f,2,49,7)
      .mod(1,9,9,.31f).mod(2,9,46,-.14f);
}

