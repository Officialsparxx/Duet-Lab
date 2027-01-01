#pragma once
#include "Library.h"
namespace duet {
// Local vocabulary-based sketches. Free-form requests can also be translated
// into exact patches by a collaborator through the JSON interchange.
inline bool sketch(String words,bool fx,Patch& result,String& err) {
    auto w=words.trim().toLowerCase();
    auto has=[&](const char* token){return w.containsWholeWord(token);};
    String sound;
    if (fx) {
        if (has("vocoder") || has("robot") || has("choir")) sound=has("midi")?"Play me":"Silver choir";
        else if (has("master") || has("bus") || has("glue")) sound="Light touch";
        else if (has("drums")) sound="Drum room";
        else if (has("polish") || has("finish")) sound="Silk top";
        else if (has("air") || has("space")) sound="Night air";
        else if (has("bass")) sound="Bass seat";
        else if (has("clean") || has("vocal") || has("rap") || has("voice")) sound="Close vocal";
    } else {
        if (has("growl") || has("dubstep") || has("wobble")) sound="Wrecking Jaw";
        else if (has("808") || has("bass")) sound=has("dirty")?"Redline 808":"Ribbon 808";
        else if (has("sub")) sound="Root Cellar";
        else if ((has("real") || has("realistic") || has("hybrid") || has("sampled")) && (has("gated") || has("rhythm"))) sound="Silk Thread";
        else if (has("upright") || (has("piano") && (has("real") || has("realistic") || has("hybrid") || has("dark"))))
            sound=has("reverse")?"Downstairs":"Unlit";
        else if (has("harp") && !has("synthetic")) sound="Porcelain";
        else if (has("marimba")) sound="Ebony";
        else if ((has("real") || has("realistic") || has("hybrid") || has("sampled")) && has("flute")) sound="Night Air";
        else if ((has("real") || has("realistic") || has("hybrid") || has("sampled")) && (has("strings") || has("cello")))
            sound=has("pizzicato") || has("pizz")?"Footsteps":"Back Row";
        else if (has("gated") || has("rhythm") || has("pulse") || has("rhythmic"))
            sound=has("choir")?"Silk Cut":has("strings")?"Inhale":has("fm")?"Wire Tap":has("pluck")?"Side Gate":"Low Beam";
        else if (has("pizzicato") || has("pizz")) sound="Corner Pizz";
        else if (has("strings") || has("violin") || has("cello") || has("bowed")) sound="Cold Section";
        else if (has("flute") || has("reed")) sound="Blue Reed";
        else if (has("whistle")) sound="Graveside";
        else if (has("choir") || has("vowel")) sound=has("lead")?"Night Call":"Stone Choir";
        else if (has("brass")) sound=has("pad")?"South Rim":"Bad Signal";
        else if (has("granular") || has("grain")) sound=has("bell")?"Rain Gauge":"Motel Glass";
        else if (has("guitar") || has("harp") || has("nylon")) sound=has("muted")?"Palm Mute":"Black String";
        else if (has("dulcimer")) sound="East Wire";
        else if (has("fm")) sound=has("keys")?"Smoke Tine":has("lead")?"Static Bloom":"Black Ice";
        else if (has("tine") || has("electric")) sound="Smoke Tine";
        else if (has("bell") || has("bells") || has("mallet")) sound=has("temple")?"Mourning":has("toy")?"Tiny Teeth":"Cold Mint";
        else if ((has("dark") || has("trap")) && (has("pad") || has("ambient"))) sound="Motel Glass";
        else if ((has("dark") || has("trap")) && (has("keys") || has("piano") || has("chords"))) sound=has("short")?"Locked Door":"Ash Piano";
        else if ((has("dark") || has("trap")) && (has("lead") || has("hook"))) sound="Graveside";
        else if ((has("dark") || has("trap")) && (has("pluck") || has("arp"))) sound="Black String";
        else if (has("pad") || has("ambient")) sound=has("icy")?"Pixel Snow":"Blue Hour";
        else if (has("lead") || has("hook")) sound=has("pop")?"Flashbulb":"Neon hum";
        else if (has("pluck") || has("arp")) sound=has("pop")?"Lemon Drop":"Ice drops";
        else if (has("keys") || has("piano") || has("chords")) sound=has("tape")?"Night Bus":"Felt keys";
        else if (has("organ")) sound="Honeycomb";
        else if (has("drums") || has("beat")) sound="Felt keys";
        else if (has("riser")) sound="Runway";
    }
    const auto& bank=factory(fx);
    // An exact preset request wins over descriptive keywords like "glass".
    // Only match the short title if it is unambiguous.
    const Patch* match=nullptr;
    int matches=0;
    for(const auto& entry:bank) {
        String name(entry.name);
        if(name.equalsIgnoreCase(w)) {result=entry;return true;}
        if(name.fromFirstOccurrenceOf(" / ",false,false).equalsIgnoreCase(w)) {match=&entry;++matches;}
    }
    if(matches==1) {result=*match;return true;}
    for (auto& preset:bank) {
        if(preset.values.count("osOn") || !preset.collection.empty()) continue;
        String title(preset.name);
        if (w.contains(title.fromFirstOccurrenceOf(" / ",false,false).toLowerCase())) {
            sound=title.fromFirstOccurrenceOf(" / ",false,false); break;
        }
    }
    int single=-1;
    if(!fx && !has("kit")) {
        if(has("snare") || has("snares")) single=21;
        else if(has("hat") || has("hats") || has("hihat") || has("hihats")) single=28;
        else if(has("kick")) single=17;
        else if(has("clap")) single=34;
        else if(has("rim")) single=37;
        else if(has("percussion") || has("perc")) single=39;
        for(int i=0;i<externalShot;i++) {
            auto code=String(shotLabel(i)).substring(0,4).toLowerCase();
            if(w.containsWholeWord(code)) {single=i;break;}
            if((single>=0 || w.contains("one shot") || w.contains("one-shot")) &&
                w.containsWholeWord(String(kitClip(i).name).toLowerCase())) single=i;
        }
    }
    if(!fx && !has("kit")) {
        for(int i=0;i<sessions::strikeCount;i++) {
            String label(sessions::library[i].name);
            if(w.containsWholeWord(label.substring(0,4).toLowerCase()) ||
               (has("snare") && w.containsWholeWord(label.substring(5).toLowerCase()))) {
                single=externalShot+1+i;break;
            }
        }
    }
    if(single>externalShot) sound=String(sessions::library[single-externalShot-1].name);
    else if(single>=0) sound=String(shotLabel(single));
    else if(!fx && has("carbon")) {
        sound=has("kit") || has("drums")?"Drum kit":"Quick Cut";
        for (auto& preset:bank) {
            String title(preset.name);
            auto label=title.fromFirstOccurrenceOf(" / ",false,false);
            if (title.startsWith("Carbon /") && w.contains(label.toLowerCase())) sound=label;
        }
    }
    if (sound.isEmpty()) {
        err=fx?"Try clean rap vocal, wide vocoder, warm bus or bright polish."
              :"Try a bass, pad, pluck, keys, lead, drums, bell, riser or growl.";
        return false;
    }
    auto it=std::find_if(bank.begin(),bank.end(),[&](auto& p){
        String name(p.name);
        if(single<=externalShot && !p.collection.empty()) return false;
        if(single>=0) return name.endsWithIgnoreCase(sound) && p.values.count("osOn")>0;
        return !p.values.count("osOn") && (!has("carbon") || sound=="Carbon Wire" || name.startsWith("Carbon /"))
            && name.endsWithIgnoreCase(sound);
    });
    if (it==bank.end()) {err="Sound unavailable";return false;}
    result=*it;
    result.name=("Sketch / "+words.trim().substring(0,45)).toStdString();
    auto& v=result.values;
    if (!fx) {
        auto category=String(it->name);
        v["role"]=nocturne::member(*it)?it->values.at("role"):(has("drums") || has("beat")) ? 4 :
            (category.startsWith("Bass") || sound=="Ribbon 808")?1:
            (category.startsWith("Lead") || sound=="Neon hum")?3:
            (category.startsWith("Pluck") || has("arp") || sound=="Ice drops")?2:0;
        if(category.startsWith("Carbon /")) {
            v["role"]=v["kitMode"]?4.f:1.f;
            if(has("dark")) v["cbSoften"]=30;
            if(has("warm")) v["cbBody"]=1.5f;
            if(has("texture") || has("wide")) v["cbTexture"]=23;
            if(has("dry")) {v["cbTexture"]=0;v["cbKickLevel"]=0;}
        }
        if (has("bright")) v["tone"]=.71f;
        if (has("dark")) v["tone"]=.32f;
        if (has("warm")) {v["tone"]=.41f;v["edge"]=.61f;}
        if (has("gritty") || has("distorted")) v["edge"]=.85f;
        if (has("soft")) {v["edge"]=.3f; v["attack"]=34;}
        if (has("moving")) v["motion"]=.76f;
        if (has("wide")) {v["depth"]=.87f;v["stack"]=2;v["spread"]=.88f;}
        if (has("slow")) v["attack"]=340;
        if (has("short")) {v["release"]=82;v["sustain"]=.03f;v["decay"]=160;}
        if (has("long")) v["release"]=1550;
        if (has("slide") || has("glide")) {v["playMode"]=2; v["glide"]=88;}
        if (has("tape") || has("lofi")) {v["drift"]=7;v["noise"]=.014f;}
        if(single>=0) {
            v["role"]=2;
            if(has("punchy") || has("hard")) v["osPunch"]=2.5f;
            if(has("soft")) v["osPunch"]=-3;
            if(has("bright")) v["osTone"]=2;
            if(has("dark")) v["osTone"]=-3;
            if(has("warm") || has("thick")) v["osBody"]=2;
            if(has("tight") || has("short")) v["osTail"]=-44;
            if(has("long")) v["osTail"]=36;
            if(has("gritty") || has("distorted")) v["osDrive"]=34;
            if(has("wide")) v["osWidth"]=134;
            if(has("roll")) v["osPlay"]=1;
            if(has("reverse")) v["osReverse"]=1;
        }
    } else {
        if (has("warm")) v["warmth"]=.23f;
        if (has("wide")) v["width"]=1.2f;
        if (has("bright")) v["high"]=1.7f;
        if (has("dark")) v["high"]=-2;
        if (has("tight")) {v["compRelease"]=80; v["ratio"]=2.2f;}
    }
    if (has("lush") || has("spacious") || has("wet")) {v["reverb"]=.34f;v["size"]=.8f;}
    if (has("echo") || has("delay")) v["delay"]=.24f;
    if (has("dry")) {v["reverb"]=0; v["delay"]=0; v["chorus"]=0;}
    if (has("trap") || has("rap")) {v["style"]=2; v["tempo"]=144;}
    if (has("pop")) {v["style"]=3;v["tempo"]=105;}
    if (has("house")) {v["style"]=1;v["tempo"]=124;}
    if (has("broken")) v["style"]=4;
    if (has("minor")) v["scale"]=0;
    if (has("major")) v["scale"]=1;
    if (has("sparse")) v["density"]=38;
    if (has("busy")) v["density"]=84;
    auto tokens=StringArray::fromTokens(w," ,",String());
    for (int i=0;i<tokens.size();++i) {
        auto t=tokens[i];
        int num=t.getIntValue();
        if (num>=40 && num<=240 && (t.endsWith("bpm") || tokens[i+1]=="bpm")) v["tempo"]=float(num);
        if (tokens[i+1]=="minor" || tokens[i+1]=="major") {
            StringArray names{"c","c#","d","eb","e","f","f#","g","ab","a","bb","b"};
            StringArray alts{"c","db","d","d#","e","f","gb","g","g#","a","a#","b"};
            int key=std::max(names.indexOf(t),alts.indexOf(t));
            if (key>=0) v["key"]=float(key);
        }
    }
    return true;
}
}
