#pragma once
#include "Controls.h"
#include "Browser.h"
#include "Ideas.h"
#include "RoomPanel.h"
#include "CarbonPanel.h"
#include "KitPanel.h"
#include "ShotPanel.h"
#include "RhythmPanel.h"
#include "DualPanel.h"
#include "PrintHit.h"
#include "SongKit.h"
#include <thread>

namespace duet {
struct Panel final : Component, Timer, FileDragAndDropTarget {
    Processor& p;
    Skin skin;
    Monitor monitor;
    Keys keys;
    TooltipWindow tips{this,720};
    TextButton prev,next,preset,compare,capture,vary,open,save,link,listen,roll,midi,make,stop;
    TextButton power;
    ComboBox clock;
    Slider tempo;
    TextEditor prompt;
    std::unique_ptr<ComboBoxParameterAttachment> sync;
    std::unique_ptr<SliderParameterAttachment> speed;
    std::vector<std::unique_ptr<TextButton>> tabs;
    std::vector<std::unique_ptr<Control>> macros,controls;
    std::array<std::unique_ptr<ParameterAttachment>,4> routeModes,routeSends;
    std::unique_ptr<FileChooser> chooser;
    StringArray pages;
    Patch alternate;
    int selected=0, ticks=0, flash=0, page=0;
    unsigned revision=0;
    String status,hint;
    std::unique_ptr<Browser> browser;
    std::unique_ptr<RoomPanel> roomView;
    std::unique_ptr<CarbonPanel> carbonView;
    std::unique_ptr<KitPanel> kitView;
    std::unique_ptr<ShotPanel> shotView;
    std::unique_ptr<RhythmPanel> rhythmView;
    std::unique_ptr<DualPanel> dualView;
    std::array<TextButton,12> sections;
    TextButton loadGrain;
    TextButton activateLayers;
    int layerIndex=0,matrixIndex=0,engineIndex=0;
    TextButton chooseMap,clearMap;
    String mapName,mapWarning;
    bool mapMissing=false;
    static constexpr int mapPage=6,sendPage=7;
    static const StringArray& enginePages() {
        static const StringArray names={"FM 1","FM 2","FM 3","FM 4","Additive","Partials","Multisample","Routing"};
        return names;
    }
    TextButton cleanKit,editPad,printHit;
    int priorRole=-1;
    unsigned edits=0;
    std::thread worker;
    std::atomic<bool> cancelled{false},done{false};
    String renderResult;
    bool polish=false;
    Random random;
    static constexpr int W=1000,H=686;
    explicit Panel(Processor& proc):p(proc),skin(p.insert),monitor(p),keys(p) {
        setLookAndFeel(&skin);
        setSize(W,H);
        addAndMakeVisible(monitor); monitor.setBounds(31,76,308,130);
        addAndMakeVisible(keys); keys.setBounds(20,582,960,68);
        auto button=[this](TextButton& btn,String caption,int x,int y,int w,String help,auto action) {
            addAndMakeVisible(btn);btn.setButtonText(caption);btn.setBounds(x,y,w,34);
            btn.setTooltip(help); btn.onClick=action;
        };
        button(prev,"<",186,16,30,"Previous factory patch",[this]{choose(selected-1);});
        button(preset,"",220,16,260,"Browse the factory collection",[this]{browse();});
        preset.setColour(TextButton::textColourOffId,skin.accent);
        button(next,">",484,16,30,"Next factory patch",[this]{choose(selected+1);});
        button(capture,"Copy A",526,16,68,"Keep this version for comparison",[this]{remember();say("Stored this version. Make changes and use Swap to compare.");});
        button(compare,"Swap",598,16,60,"Exchange the current state with the last stored version",[this]{
            auto tmp=p.getPatch();p.apply(alternate);alternate=tmp;say("Swapped versions. Press again to return.");
        });
        button(vary,"Vary",662,16,58,"Make a subtle variation. Swap brings the previous sound back.",[this]{mutate();});
        button(open,"Open",732,16,58,"Open a Duet JSON file or drop one anywhere",[this]{fileDialog(-1);});
        button(save,"Save",794,16,56,"Save a named sound and its composition",[this]{fileDialog(0);});
        button(link,"Link",862,16,118,"Opt in to local patch exchange while this window stays open",[this]{toggleLink();});
        link.setColour(TextButton::textColourOffId,skin.accent);
        button(cleanKit,"Load dry kit",760,221,128,"Reset to the dry Carbon kit. Swap restores your last patch.",[this]{
            remember();p.apply(defaultKit(),true,true);p.change("role",4);refresh();
            say("Dry kit loaded. Use Swap to return to the previous patch.");
        });
        cleanKit.setBounds(760,221,128,29);
        button(editPad,"Edit as One Shot",604,221,148,
            "Play the selected pad across the whole keyboard while keeping the Kit intact.",[this]{editOnePad();});
        editPad.setBounds(604,221,148,29);
        button(printHit,"Print WAV",760,221,128,"Save one shaped hit at MIDI 60 with Space and master gain.",[this]{
            if(worker.joinable()) return;
            if(!p.param("osOn").getValue()) pickShot(int(p.values()["osSample"]));
            if(p.param("osOn").getValue()) writeHit();
        });
        printHit.setBounds(760,221,128,29);
        button(power,"Sleep",896,221,84,"Suspend processing and keep the patch. Insert passes dry audio. Click again to wake.",[this]{
            const bool sleep=p.power->getValue()<.5f;
            p.change("power",sleep?1.f:0.f);
            say(sleep?"Sleeping. The patch is saved in this instance. Click Wake to resume.":"Live processing resumed.");
        });
        power.setBounds(896,221,84,29);
        if (p.insert) {
            button(listen,"Listen",865,222,115,"Measure four seconds of input and suggest a starting chain",[this]{learnMenu();});
            listen.setBounds(788,221,101,29);
            pages={"Shape","Dynamics","Vocoder","Carrier","Sources","Voices","Contour","Motion","Space","Compose"};
        } else pages={"Sources","Layers","Voices","Contour","Motion","Matrix","Rhythm","Carbon","One Shot","Kit","Space","Compose"};
        for(int i=0;i<int(sections.size());i++) {
            addChildComponent(sections[i]);
            sections[i].onClick=[this,i] {
                if(pages[page]=="Layers") layerIndex=i;
                else if(pages[page]=="Engines") engineIndex=i;
                else matrixIndex=i;
                showPage(page);
            };
        }
        addChildComponent(loadGrain);
        loadGrain.setBounds(775,221,113,29);loadGrain.setButtonText("Load WAV");
        addChildComponent(activateLayers);
        activateLayers.setBounds(775,221,113,29);
        activateLayers.setButtonText("Use synth");
        activateLayers.setTooltip("Switch from drums or Carbon to the synth layers. Keep your drum settings.");
        activateLayers.onClick=[this] {
            remember();auto patch=alternate;
            auto& v=patch.values;v["kitMode"]=v["osOn"]=v["cbOn"]=v["power"]=0;
            if(v["role"]==4) v["role"]=0;
            p.apply(patch);refresh();say("Synth layers enabled. Swap restores the previous source.");
        };
        loadGrain.onClick=[this]{chooseWave(grainSlot);};
        loadGrain.setTooltip("Load a WAV layer without replacing the oscillators. Set Root MIDI to the recorded note.");
        if(!p.insert) {
            pages.add("Stack");
            pages.add("Engines");
            button(chooseMap,"Load map",685,471,142,"Choose a .duetmap sample library for synth A.",[this]{mapDialog();});
            button(clearMap,"Unload",835,471,119,"Release this sample library. Swap restores it.",[this] {
                remember();auto patch=alternate;
                patch.waves[mapSlot].clear();patch.values["msLevel"]=0;
                p.apply(patch);refresh();say("Map unloaded from A. Swap restores it.");
            });
        }
        pages.add("Room");
        // Leave a consistent margin around long titles without expanding Kit to the same width as Compose.
        int tabX=20,spare=964;
        const auto tabFont=face(15,true);
        for(const auto& label:pages) spare-=GlyphArrangement::getStringWidthInt(tabFont,label);
        for (int i=0;i<pages.size();++i) {
            auto tab=std::make_unique<TextButton>();
            const int margin=spare/(pages.size()-i);
            const int w=p.insert?964/pages.size():GlyphArrangement::getStringWidthInt(tabFont,pages[i])+margin;
            button(*tab,pages[i],tabX,258,w-4,"Open "+pages[i],[this,i]{showPage(i);});
            spare-=margin;tabX+=w;
            tab->setColour(TextButton::buttonColourId,card);
            tabs.push_back(std::move(tab));
        }
        clock.addItemList({"Keys","Loop","Host"},1); addAndMakeVisible(clock);
        clock.setBounds(20,533,91,34);
        clock.setTooltip("Keys follows incoming notes. Loop runs freely. Host plays the pattern with your DAW.");
        sync=std::make_unique<ComboBoxParameterAttachment>(p.param("clock"),clock);
        tempo.setSliderStyle(Slider::LinearHorizontal); tempo.setTextBoxStyle(Slider::TextBoxRight,false,43,26);
        tempo.setColour(Slider::thumbColourId,skin.accent); tempo.setColour(Slider::trackColourId,skin.accent.darker(.4f));
        tempo.setColour(Slider::backgroundColourId,outline);
        tempo.setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        tempo.setColour(Slider::textBoxTextColourId,skin.accent);
        speed=std::make_unique<SliderParameterAttachment>(p.param("tempo"),tempo);
        tempo.setTooltip("Free loop tempo in BPM. Host and Keys use the DAW tempo when available.");
        addAndMakeVisible(tempo);tempo.setBounds(117,533,109,34);
        button(roll,"New take",235,533,88,"Change the seed for all five musical parts",[this]{
            remember(); p.change("seed",float(1+random.nextInt(9999)));showPage(pages.indexOf("Compose"));
            say("New pattern. Choose Loop to hear it or Swap to restore the old one.");
        });
        button(midi,"Export",329,533,70,"Export this part, a band loop or a 32-bar arrangement",[this]{midiMenu();});
        button(stop,"Play",405,533,60,"Play a free loop. Stop releases the held chord and clears tails. Shift-click to silence stuck notes.",[this]{
            if (p.power->getValue()>.5f) p.change("power",0);
            auto v=p.values();
            if (v["clock"]==0 && v["chord"]==0 && !ModifierKeys::getCurrentModifiers().isShiftDown()) {
                p.change("clock",1);say("Playing the current part. Choose Host to follow your DAW or Stop to return to Keys.");return;
            }
            p.change("clock",0);if(p.insert)p.change("chord",0);p.audition=-1;p.panic=true;
            say("Stopped. Use Keys to play MIDI, or Loop to start the pattern.");
        });
        stop.setColour(TextButton::textColourOffId,skin.accent);
        prompt.setTextToShowWhenEmpty(p.insert?"Try  warm tight rap vocal":"Try  dark trap keys in F minor 144 bpm",secondary);
        prompt.setIndents(10,7); prompt.setFont(face(16)); prompt.setInputRestrictions(110);
        prompt.setTooltip("Offline keyword sketch. Try a sound, texture, style, key and tempo.");
        prompt.onReturnKey=[this]{makeIdea();};
        addAndMakeVisible(prompt);prompt.setBounds(480,533,416,34);
        button(make,"Sketch",902,533,78,"Create a patch from sound and style keywords",[this]{makeIdea();});
        make.setToggleState(true,dontSendNotification);
        showPage(soundPage()); refresh(); remember(); edits=p.edits.load();
        startTimerHz(24);
    }
    ~Panel() override {
        stopTimer();p.audition=-1;
        if (p.learn!=0) p.learn=4;
        p.localLink=false;p.hub=false;
        cancelled=true;
        if (worker.joinable()) worker.join();
        setLookAndFeel(nullptr);
    }
    void paint(Graphics& g) override {
        g.fillAll(base);
        g.setColour(skin.accent);
        for (int i=0;i<7;++i) {
            const int heights[]{9,19,30,16,24,15,7};int h=heights[i];
            g.fillRoundedRectangle(float(21+5*i),33-h*.5f,3.2f,float(h),1.6f);
        }
        text(g,"Duet",{63,10,61,42},29,light,true,Justification::centredLeft);
        text(g,p.insert?"INSERT":"SYNTH",{125,16,55,34},13,skin.accent,true,Justification::centredLeft);
        box(g,{20,65,960,152},card,12);
        auto caption=kitView?String("Select a pad to hear it. Single plays one pad. Kit uses the note map."):hint;
        if(carbonView) caption=p.param("kitMode").getValue()>0?"Kit is active. Load a dry 808 or enable Carbon to switch sound sources.":
            p.param("cbOn").getValue()>0?"MIDI 60 plays the root. For slides, set Voices to Legato with Glide above zero and connect the notes.":
            "Load dry 808 for a clean start, or enable Carbon to use this patch's Space settings.";
        if(shotView) caption=p.param("osOn").getValue()>0?
            "MIDI 60 plays the root. For slides, set Voices to Legato with Glide above zero and connect the notes.":
            "Click Load or choose a sample. Drop a WAV here to use your own sound.";
        else if(kitView && p.param("osOn").getValue()>0)
            caption="One Shot is active. Return to Kit to play the pad map.";
        else if(carbonView && p.param("osOn").getValue()>0)
            caption="One Shot is active. Load a dry 808 or enable Carbon to switch.";
        if(dualView) caption=dualView->available?
            "Synth pages edit A. Exchange brings B into A for editing. Both share Space and Output.":
            "Stack needs a melodic synth. Choose a synth preset or open Layers and click Use synth.";
        const bool engines=pages[page]=="Engines";
        const bool maps=engines && engineIndex==mapPage;
        const bool sends=engines && engineIndex==sendPage;
        if(engines) {
            caption=activateLayers.isVisible()?"Click Use synth to hear\nthese layers.":
                engineIndex<4?"Output mixes this operator into the sound.\nSelect a source and raise Index for FM.":
                engineIndex==4?"Raise Level for the additive layer.\nSet harmonics 5 to 16 in Partials.":
                engineIndex==5?"Set the level of each harmonic.\nThe main level is on Additive.":
                maps?"Drop a .duetmap here to layer samples.\nUse Stack to exchange A and B.":
                "Override a Matrix target here. Use Matrix\nto set its source, envelope and amount.";
            g.setColour(secondary);g.setFont(face(14));
            g.drawFittedText(caption,{605,217,activateLayers.isVisible()?164:282,36},Justification::centredLeft,2);
        } else if(pages[page]=="Matrix") {
            caption=matrixIndex<2?"Set each target and amount here.\nChoose Env to shape individual routes.":
                matrixIndex==2?"Use these shared modulators as\nsources in any matrix route.":
                "Use Routes for target and amount.\nEach envelope follows its own route.";
            g.setColour(secondary);g.setFont(face(14));
            g.drawFittedText(caption,{640,217,247,36},Justification::centredLeft,2);
        } else if(pages[page]!="Layers")
            text(g,caption,{24,217,kitView?570:shotView?724:p.insert?752:861,35},15,secondary,false,Justification::centredLeft);
        box(g,{20,299,960,222},card,10);
        if(!kitView && !carbonView && !shotView && !rhythmView && !dualView) {
            g.setColour(outline);g.drawHorizontalLine(410,39,961);
            const int columns=sends?4:6;
            for (int i=1;i<columns;++i) g.drawVerticalLine(20+i*(960/columns),316,maps && i==5?410:505);
        }
        if(maps) {
            text(g,mapMissing?"MISSING MAP":"SAMPLE MAP   /   A",{685,417,269,20},13,mapMissing?apricot:mint,true,Justification::centredLeft);
            text(g,mapName.isEmpty()?String("No library loaded"):mapName,{685,438,269,25},16,light,true,Justification::centredLeft);
        }
        String left=p.insert?"Audio in   /   Play keys to drive the vocoder":"Audition   /   C2    -    B5";
        String tip=p.insert?"Hold a chord in Carrier or send MIDI. Set Vocode above zero to hear the carrier.":"Drag a dial to adjust   /   Double-click to reset   /   Click a value to type";
        const bool notice=flash>0 || mapWarning.isNotEmpty();
        text(g,flash>0?status:notice?mapWarning:left,{22,652,notice?948:355,32},14,notice?skin.accent:secondary,true,Justification::centredLeft);
        if (!notice) text(g,tip,{370,652,609,32},14,secondary,false,Justification::centredRight);
    }
    void say(const String& s) {status=s;flash=125;repaint();}
    void remember(){alternate=p.getPatch();}
    void refresh() {
        revision=p.version.load();
        auto patch=p.getPatch();hint=String(patch.description);
        preset.setButtonText(String(patch.name)+String::fromUTF8("    ▾"));
        for (auto& c:macros) c->refresh();
        for (auto& c:controls) c->refresh();
        for (auto& mode:routeModes) if(mode) mode->sendInitialUpdate();
        for (auto& send:routeSends) if(send) send->sendInitialUpdate();
        if(carbonView) carbonView->refresh();
        if(kitView) kitView->refresh();
        if(shotView) shotView->refresh();
        if(rhythmView) rhythmView->refresh();
        if(dualView) dualView->refresh(patch);
        if(!p.insert) refreshMap(patch);
        if(pages[page]=="Layers") {refreshLayerLabels(patch);sectionBar();}
        if(pages[page]=="Engines") sectionBar();
        if(kitView) editPad.setButtonText(patch.values["osOn"]?"Return to Kit":"Edit as One Shot");
        speed->sendInitialUpdate(); sync->sendInitialUpdate();
        for (size_t i=0;i<p.bank.size();++i) if (p.bank[i].name==patch.name) selected=int(i);
        repaint();
    }
    int soundPage() const {
        if(p.insert) return 0;
        if(p.param("osOn").getValue()>0) return pages.indexOf("One Shot");
        if(p.param("kitMode").getValue()>0) return pages.indexOf("Kit");
        if(p.param("cbOn").getValue()>0) return pages.indexOf("Carbon");
        if(p.param("dualOn").getValue()>0 && dualEligible(p.getPatch())) return pages.indexOf("Stack");
        if(p.param("rhDepth").getValue()>0) return pages.indexOf("Rhythm");
        if(p.param("stLevel").getValue()>0 || p.param("rsLevel").getValue()>0 || p.param("grLevel").getValue()>0) return pages.indexOf("Layers");
        for(char letter='C';letter<='J';++letter)
            if(p.param(std::string("wt")+letter+"Level").getValue()>0) return pages.indexOf("Layers");
        return 0;
    }
    static StringArray mixerNames() {
        return {"levelA","levelB","wtCLevel","wtDLevel","wtELevel","wtFLevel","wtGLevel","wtHLevel",
            "wtILevel","wtJLevel","rsLevel","grLevel"};
    }
    void refreshLayerLabels(const Patch& patch) {
        if(layerIndex==0 && controls.size()==12) {
            for(int i=0;i<12;i++) {
                std::string wave=i==0?"waveA":i==1?"waveB":i==10?"rsModel":i==11?"grClip":
                    std::string("wt")+char('A'+i)+"Wave";
                auto name=display(*findSpec(wave),patch.values.at(wave));
                controls[i]->title=i<10?String::charToString(juce_wchar('A'+i))+"   /   "+name:
                    (i==10?"Body   /   ":"Grain   /   ")+name;
                controls[i]->repaint();
            }
        }
        if(layerIndex==10) {
            auto file=p.customName(grainSlot);
            loadGrain.setTooltip(file.isEmpty()?"Load a pitched recording. Set the original MIDI note in Root MIDI.":file);
            loadGrain.setButtonText(file.startsWith("Missing")?"Missing WAV":"Load WAV");
        }
    }
    void sectionBar() {
        const bool layers=pages[page]=="Layers",matrix=pages[page]=="Matrix",engines=pages[page]=="Engines";
        monitor.table=layers && layerIndex>=1 && layerIndex<=8?char('B'+layerIndex):0;
        monitor.repaint();
        static const StringArray names={"Mixer","C","D","E","F","G","H","I","J","Acoustic","Grain","Studio"};
        static const StringArray groups={"Routes 1-4","Routes 5-8","LFO 2 + Env 3","Env 1-2","Env 3-4","Env 5-6","Env 7-8"};
        int x=20;
        for(int i=0;i<int(sections.size());i++) {
            auto& button=sections[i];
            bool show=layers || (matrix && i<groups.size()) || (engines && i<enginePages().size());
            button.setVisible(show);
            if(!show) continue;
            int w=layers?(i==0?84:i==9?90:i>=10?73:54):
                engines?(i<4?57:i==4?81:i==mapPage?110:78):(i<2?96:i==2?112:78);
            button.setBounds(x,221,w-5,29);x+=w;
            button.setButtonText(layers?names[i]:engines?enginePages()[i]:groups[i]);
            button.setToggleState(i==(layers?layerIndex:engines?engineIndex:matrixIndex),dontSendNotification);
            if(engines) {
                button.setTooltip(i<4?"Shape operator "+String(i+1)+" with its own tuning, FM source and envelope.":
                    i==4?"Mix the additive layer and its first four harmonics.":
                    i==5?"Set the remaining twelve harmonics of the additive layer.":
                    i==mapPage?"Layer a mapped sample library on the current synth.":
                    "Send any of the eight Matrix routes to a synthesis engine.");
                continue;
            }
            button.setTooltip(layers?(i==0?"Mix oscillator levels. Open Sources for A and B.":
                i==9?"Model a struck or sustained instrument.":i==10?"Layer a recording or freeze grains from it.":
                i==11?"Layer CC0 instruments from Versilian Studios. Set Sample level here.":
                "Edit wavetable "+names[i]+". Raise Level to hear this layer."):
                i<3?"Edit "+groups[i]:"Shape the two matching matrix routes. Each has an independent envelope.");
        }
        const bool overrideSource=(layers || engines) && (p.param("kitMode").getValue()>0 || p.param("osOn").getValue()>0 ||
            p.param("cbOn").getValue()>0 || p.values()["role"]==4);
        activateLayers.setVisible(overrideSource);
        loadGrain.setVisible(layers && layerIndex==10 && !overrideSource);
        chooseMap.setVisible(engines && engineIndex==mapPage);
        clearMap.setVisible(engines && engineIndex==mapPage);
    }
    static void engineTip(Control& c,const String& id) {
        String tip;
        if(id.startsWith("op")) {
            if(id.endsWith("Ratio")) tip="Frequency multiplier. Try 2 for an octave or 2.01 for a slow beating effect.";
            else if(id.endsWith("Level")) tip="Direct output. An operator with Output at zero can still modulate another operator.";
            else if(id.endsWith("Source")) tip="Choose a modulator and raise Index. Selecting the same operator creates feedback.";
            else if(id.endsWith("Index")) tip="FM strength. Shape the modulating operator's envelope to change the brightness of the attack.";
            else if(id.endsWith("Wave")) tip="Select the starting tone of this operator before modulation.";
            else if(id.endsWith("Attack") || id.endsWith("Decay") || id.endsWith("Sustain") || id.endsWith("Release"))
                tip="Shape this operator's level and modulation. The main envelope still shapes the whole synth.";
        } else if(id.startsWith("addH")) tip="Set the strength of partial "+id.substring(4)+". Raise Level on Additive to hear it.";
        else if(id=="addLevel") tip="Mix the 16 partials into the sound. Set partials 5 to 16 on the Partials page.";
        else if(id=="addTilt") tip="Positive values brighten upper partials. Negative values emphasize the fundamental.";
        else if(id=="addStretch") tip="Spread or compress the partial tuning while leaving the fundamental unchanged.";
        else if(id=="addSpread") tip="Pan successive partials to alternating sides. Depth controls the stereo range.";
        else if(id=="addPhase") tip="Set the starting phase of the partials. Aligned reinforces the attack.";
        else if(id=="msLevel") tip="Mix the sample library with the oscillators. Load a .duetmap to assign samples across the keys.";
        else if(id=="msStart") tip="Skip the first part of each sample to soften its attack or enter a sustained tone.";
        else if(id=="msRise") tip="Fade in the sample layer independently of the main envelope.";
        else if(id=="msLoop") tip="Map follows each zone's loop points. One pass plays through without looping.";
        else if(id=="msRound") tip="Choose how to alternate multiple recordings assigned to the same key and velocity range.";
        if(tip.isEmpty()) return;
        if(c.choice) c.menu.setTooltip(tip);
        else c.dial.setTooltip(tip);
    }
    void showPage(int index) {
        page=index;
        for (int i=0;i<int(tabs.size());++i) tabs[i]->setToggleState(i==page,dontSendNotification);
        for(auto& mode:routeModes) mode.reset();
        for(auto& send:routeSends) send.reset();
        controls.clear();roomView.reset();kitView.reset();carbonView.reset();shotView.reset();rhythmView.reset();dualView.reset();
        sectionBar();
        capture.setButtonText(pages[index]=="Stack"?"Store":"Copy A");
        cleanKit.setVisible(pages[index]=="Kit");
        editPad.setVisible(pages[index]=="Kit");
        printHit.setVisible(pages[index]=="One Shot");
        macros.clear();
        StringArray ids=p.insert?StringArray{"input","hp","deess","warmth","wet","output"}:
            pages[index]=="Carbon"?StringArray{"cbTexture","cbBody","cbSoften","cbDuck","reverb","output"}:
            pages[index]=="One Shot"?StringArray{"osPunch","osBody","osTone","osTail","reverb","output"}:
            pages[index]=="Kit"?StringArray{"chorus","delay","feedback","echoTone","reverb","output"}:
            StringArray{"tone","motion","depth","edge","reverb","output"};
        for (auto& id:ids) {
            auto c=std::make_unique<Control>(p,id.toStdString(),macros.size()<4?skin.accent:ice,true);
            addAndMakeVisible(*c);c->setBounds(349+int(macros.size())*104,82,104,121);
            macros.push_back(std::move(c));
        }
        if(pages[index]=="Stack") {
            dualView=std::make_unique<DualPanel>(p);
            dualView->browse.onClick=[this] {
                if(stackReady()) browse(-1,true);
            };
            dualView->toggle.onClick=[this] {
                if(!stackReady()) return;
                const bool switchingOn=p.param("dualOn").getValue()<.5f;
                remember();
                p.change("dualOn",switchingOn?1.f:0.f);
                refresh();
                say(switchingOn?"Both synths active. Set their levels independently.":"Only A is playing. B and both level settings are saved.");
            };
            dualView->copy.onClick=[this] {
                if(!stackReady()) return;
                remember();
                auto patch=alternate;
                dualLoad(patch,alternate);
                p.apply(patch);refresh();say("A copied to B. Swap restores your previous stack.");
            };
            dualView->exchange.onClick=[this] {
                if(!stackReady()) return;
                remember();
                auto patch=alternate;
                dualSwap(patch);
                p.apply(patch);refresh();say("Layers exchanged. Edit A on the synth pages. Space and Output stay in place.");
            };
            addAndMakeVisible(*dualView);dualView->setBounds(20,299,960,222);
            repaint();return;
        }
        if(pages[index]=="Rhythm") {
            rhythmView=std::make_unique<RhythmPanel>(p);
            addAndMakeVisible(*rhythmView);rhythmView->setBounds(20,299,960,222);
            repaint();return;
        }
        if(pages[index]=="One Shot") {
            shotView=std::make_unique<ShotPanel>(p);
            shotView->onPick=[this](int i){pickShot(i);};
            shotView->onPlay=[this] {
                if(!p.param("osOn").getValue()) pickShot(int(p.values()["osSample"]));
                if(p.power->getValue()>.5f) p.change("power",0);
                p.shotPreview=true;
            };
            shotView->onToggle=[this] {
                if(p.param("osOn").getValue()>0) {
                    remember();p.change("osOn",0);refresh();
                    say("One Shot off. Your other source is active.");
                } else pickShot(int(p.values()["osSample"]));
            };
            shotView->onFile=[this]{chooseWave(shotSlot);};
            shotView->onReset=[this] {
                remember();
                auto patch=alternate;
                for(const auto& s:specs())
                    if(s.page=="One Shot" && s.id!="osSample" && s.id!="osOn") patch.values[s.id]=s.init;
                p.apply(patch);refresh();say("One Shot controls reset. Space and master settings kept.");
            };
            addAndMakeVisible(*shotView);shotView->setBounds(20,299,960,222);
            repaint();return;
        }
        if(pages[index]=="Carbon") {
            carbonView=std::make_unique<CarbonPanel>(p);
            carbonView->onLoad=[this]{
                remember();
                p.apply(carbonDry(int(p.values()["cbBass"])),true,true);
                p.change("role",1);
                refresh();say("Original 808 loaded. Play MIDI 60 or click C4 on the Duet keyboard.");
            };
            addAndMakeVisible(*carbonView);carbonView->setBounds(20,299,960,222);
            repaint();return;
        }
        if(pages[index]=="Kit") {
            editPad.setButtonText(p.param("osOn").getValue()>0?"Return to Kit":"Edit as One Shot");
            kitView=std::make_unique<KitPanel>(p);
            kitView->onFind=[this](int pad){browse(pad);};
            kitView->onFile=[this](int pad){chooseWave(pad);};
            kitView->onModeChange=[this](int mode){
                p.change("osOn",0);editPad.setButtonText("Edit as One Shot");
                if(mode>0 && priorRole<0) priorRole=int(p.values()["role"]);
                if(mode==2) p.change("role",4);
                if(mode==1) p.change("role",2);
                if(!mode) {
                    if(priorRole>=0) p.change("role",float(priorRole));
                    else if(p.values()["role"]==4) p.change("role",p.values()["cbOn"]?1.f:2.f);
                    priorRole=-1;
                }
                repaint();
            };
            addAndMakeVisible(*kitView);kitView->setBounds(20,299,960,222);
            repaint();return;
        }
        if (pages[index]=="Room") {
            roomView=std::make_unique<RoomPanel>(p,skin.accent);
            addAndMakeVisible(*roomView);
            roomView->setBounds(20,299,960,222);
            repaint();return;
        }
        StringArray names;
        String section=pages[index];
        if(section=="Engines") section=enginePages()[engineIndex];
        if(section=="Layers") {
            if(!layerIndex) names=mixerNames();
            else section=layerIndex==9?"Acoustic":layerIndex==10?"Grain":layerIndex==11?"Studio":"Table "+String::charToString(juce_wchar('B'+layerIndex));
        }
        const int envelopeStart=1+2*(matrixIndex-3);
        const bool routeEnvelopes=section=="Matrix" && matrixIndex>=3;
        if(routeEnvelopes) section="Envelope "+String(envelopeStart)+"-"+String(envelopeStart+1);
        else if(section=="Matrix" && matrixIndex==2) section="Modulators";
        if (pages[index]=="Carrier") names={"chord","root","tone","motion","depth","edge","waveA","morphA","waveB","morphB","cutoff","vocoder"};
        else if(section=="Matrix") {
            for(int i=matrixIndex*4;i<matrixIndex*4+4;i++) {
                names.add(pulse::from[i]);names.add(pulse::dest[i]);names.add(pulse::amount[i]);
            }
        } else if(names.isEmpty()) for (auto& s:specs()) if (s.page==section.toStdString()) names.add(String(s.id));
        int i=0;
        for (auto& id:names) {
            const int columns=section=="Routing"?4:6;
            const int cell=960/columns;
            auto ctrl=std::make_unique<Control>(p,id.toStdString(),(section=="Matrix"?i%6<3:i<columns)?skin.accent:ice);
            if(pages[index]=="Engines") engineTip(*ctrl,id);
            if(section=="Routing") {
                ctrl->title="Route "+String(i+1);
                ctrl->menu.setTooltip("Choose Matrix to use the original target. All other choices replace that target and keep the source, amount and envelope.");
            }
            if(routeEnvelopes) {
                const String route=String(envelopeStart+i/6);
                static const char* labels[]={"Mode","Attack","Decay","Sustain","Release","Curve"};
                if(i%6==0) {
                    ctrl->title="Env "+route+"   /   Mode";
                    ctrl->menu.setTooltip("Route "+route+". Off keeps its source. Envelope replaces it. Source x Env multiplies the source by this envelope.");
                } else {
                    ctrl->title=labels[i%6];
                    ctrl->dial.setTooltip("Route "+route+"   /   "+ctrl->title+". Choose the destination and amount in Routes.");
                }
            }
            addAndMakeVisible(*ctrl); ctrl->setBounds(20+(i%columns)*cell,304+(i/columns)*110,cell,103);
            controls.push_back(std::move(ctrl));++i;
        }
        if(section=="Matrix") {
            // Reflect mode automation on the source page without overwriting
            // the original source choice when the envelope replaces it.
            for(int n=0;n<4;++n) {
                const auto route=String(matrixIndex*4+n+1);
                auto& mode=p.param("route"+route.toStdString()+"Mode");
                routeModes[n]=std::make_unique<ParameterAttachment>(mode,[source=controls[3*n].get(),route](float state) {
                    const int setting=roundToInt(state);
                    source->title=setting==1?"Route "+route+"   /   Env only":
                                  setting==2?"Source "+route+" x Env "+route:String(source->spec.label);
                    source->menu.setEnabled(setting!=1);
                    source->menu.setAlpha(setting==1?.4f:1.f);
                    source->menu.setTooltip(setting==1?"This envelope replaces the source. Choose Off or Source x Env on its envelope page to use the saved source.":
                        setting==2?"The selected source is multiplied by this route's envelope.":guide(source->spec));
                    source->repaint();
                });
                routeModes[n]->sendInitialUpdate();
                auto& send=p.param("route"+route.toStdString()+"Send");
                routeSends[n]=std::make_unique<ParameterAttachment>(send,[target=controls[3*n+1].get(),route,&send](float state) {
                    const bool overrideTarget=roundToInt(state)>0;
                    target->title=overrideTarget?route+"   /   "+send.getText(send.convertTo0to1(state),48):String(target->spec.label);
                    target->menu.setEnabled(!overrideTarget);
                    target->menu.setAlpha(overrideTarget?.4f:1.f);
                    target->menu.setTooltip(overrideTarget?"Engines > Routing overrides this target. Select Matrix there to restore the saved choice.":guide(target->spec));
                    target->repaint();
                });
                routeSends[n]->sendInitialUpdate();
            }
        }
        if(pages[index]=="Layers") refreshLayerLabels(p.getPatch());
        if(pages[index]=="Engines") refreshMap(p.getPatch());
        repaint();
    }
    // A One Shot owns its own file and controls. Keep kit assignments and
    // oscillator settings so the user can toggle back without reloading them.
    void pickShot(int index,bool dry=false,int pad=-1,const File& wav={}) {
        auto patch=p.getPatch();
        if(index>externalShot) {
            const int i=index-externalShot-1;
            if(!isPositiveAndBelow(i,sessions::strikeCount)) return;
            patch.waves[shotSlot]=sessions::library[i].key;
            index=externalShot;
        }
        if(index==externalShot) {
            if(wav!=File()) patch.waves[shotSlot]=wav.getFullPathName().toStdString();
            else if(pad>=0) patch.waves[shotSlot]=patch.waves[pad];
            if(patch.waves[shotSlot].empty() || !openWave(patch.waves[shotSlot])) {
                say("Choose a readable mono or stereo WAV up to 12 seconds, 8 to 192 kHz.");return;
            }
        }
        remember();
        auto entry=oneShotPreset(index);
        if(dry) {
            for(auto& s:specs()) if(s.page=="One Shot") patch.values[s.id]=s.init;
        }
        if(!patch.values["osOn"] || dry) {
            for(auto id:{"chorus","delay","reverb"}) patch.values[id]=0;
            patch.values["output"]=-6;
        }
        patch.values["osOn"]=1;
        patch.values["osSample"]=float(index);
        patch.values["power"]=0;
        if(pad>=0) patch.values["osTune"]=patch.values[kitId(pad,"Tune")];
        const int sr=sessions::strikeIndex(patch.waves[shotSlot]);
        patch.name=entry.name;
        patch.description=entry.description;
        if(index==externalShot) {
            if(sr>=0) {
                for(const auto& x:p.bank) if(x.waves[shotSlot]==patch.waves[shotSlot]) {
                    patch.name=x.name;patch.description=x.description;break;
                }
            } else patch.name="One Shot / "+File(String(patch.waves[shotSlot])).getFileNameWithoutExtension().substring(0,60).toStdString();
        }
        p.apply(patch);
        if(!shotView) showPage(pages.indexOf("One Shot"));
        refresh();
    }
    void editOnePad() {
        if(!kitView) return;
        if(p.param("osOn").getValue()>0) {
            remember();p.change("osOn",0);p.change("kitMode",2);p.change("role",4);refresh();return;
        }
        const int pad=kitView->selectedPad();
        const int source=int(p.values()[kitId(pad,"Sound").c_str()]);
        if(source==emptySound) {say("Choose a sound for this pad first.");return;}
        pickShot(source==userSound?externalShot:source,true,pad);
    }
    void choose(int index) {
        remember();
        int total=int(p.bank.size());
        selected=(index+total)%total;
        const auto& sound=p.bank[size_t(selected)];
        // Session patches include actual envelopes / EQ / effects. Only the
        // original raw menu entries should be reset to a dry sample here.
        if(!p.insert && sound.collection.empty() && sound.values.count("osOn")) {
            pickShot(int(sound.values.at("osSample")),true);return;
        }
        p.apply(sound,true,true);
        String n(sound.name);
        if(!p.insert && !sound.collection.empty()) {
            p.change("role",sound.values.at("role"));
            priorRole=-1;
            layerIndex=p.param("stLevel").getValue()>0?11:0;
            showPage(soundPage());
        } else if (p.insert) {
            if (n.startsWith("Vox")) showPage(2);
            else if (n.startsWith("Clean")) showPage(0);
            else showPage(1);
        } else {
            int role=(n.startsWith("Carbon /") || nocturne::member(sound))?int(sound.values.at("role")):
                (n.startsWith("Bass") || n.contains("808"))?1:
                (n.startsWith("Lead") || n.contains("Neon"))?3:
                (n.startsWith("Pad") || n.startsWith("Keys") || n.contains("Felt"))?0:2;
            p.change("role",float(role));
            priorRole=-1;
            if(nocturne::member(sound)) {layerIndex=sound.values.count("stLevel")?11:0;showPage(soundPage());}
            else if(n.startsWith("Carbon /") || carbonView || kitView || shotView || rhythmView || pages[page]=="Layers") showPage(soundPage());
        }
        refresh();
    }
    template <typename Fn> void menu(PopupMenu& m,Component& target,Fn action) {
        m.setLookAndFeel(&skin);
        m.showMenuAsync(PopupMenu::Options().withTargetComponent(&target).withParentComponent(this),
            [safe=SafePointer<Panel>(this),fn=std::move(action)](int item){if (safe && item) fn(item);});
    }
    bool stackReady() {
        if(!p.insert && dualEligible(p.getPatch())) return true;
        refresh();say("Choose a melodic synth before adding a second layer.");return false;
    }
    void browse(int pad=-1,bool layerB=false) {
        browser=std::make_unique<Browser>(p,pad,layerB);
        addAndMakeVisible(*browser);
        Browser* view=browser.get();
        view->onFinish=[this,view,pad](bool keep) {
            if(keep) alternate=view->start;
            if(view->forLayerB) {
                refresh();
                if(keep) say("Synth B loaded. Swap restores the previous stack.");
                return;
            }
            if(!p.insert) {
                layerIndex=p.param("stLevel").getValue()>0?11:0;
                if(keep) {priorRole=-1;showPage(pad>=0?pages.indexOf("Kit"):soundPage());}
            }
            refresh();
            if(keep) say(pad>=0?"Pad updated. Swap restores the old map.":"Sound loaded. Swap restores your previous settings.");
        };
        browser->toFront(true);
        if(browser->isShowing()) browser->query.grabKeyboardFocus();
    }
    void mutate() {
        remember();
        auto patch=alternate;
        StringArray targets=p.insert?StringArray{"mid","high","low","width","warmth","deess"}:
            StringArray{"morphA","morphB","tone","edge","depth","motion","cutoff","envD","detune","damp"};
        if(!p.insert && patch.values["osOn"]>0) {
            targets={"osPunch","osBody","osTone","osTail","osFine"};
        } else if(!p.insert && patch.values["kitMode"]>0) {
            int i=int(patch.values["kitPad"])-1;
            targets={String(kitId(i,"Tune")),String(kitId(i,"Level")),String(kitId(i,"Pan"))};
        } else if(!p.insert && patch.values["cbOn"]>0) targets={"cbBody","cbSoften","cbTexture","cbDuck"};
        else if(!p.insert && soundPage()>0) targets={"wtCPos","wtDPos","wtEPos","rsBright","rsStrike","grStart","tone","edge","envD","reverb"};
        for (auto& id:targets) {
            auto& spec=*findSpec(id.toStdString());
            auto r=range(spec); auto& f=patch.values[spec.id];
            f=r.snapToLegalValue(r.convertFrom0to1(jlimit(0.f,1.f,r.convertTo0to1(f)+(random.nextFloat()-.5f)*.16f)));
        }
        patch.name=String(patch.name).upToFirstOccurrenceOf("  *",false,false).toStdString()+"  *";
        p.apply(patch);say("Made a variation. Swap restores the previous sound.");
    }
    void makeIdea() {
        Patch idea;String error;
        if (!sketch(prompt.getText(),p.insert,idea,error)) {say(error);return;}
        remember();
        auto v=p.values();
        for (auto& s:specs()) if ((s.page=="Compose" || s.page=="Transport") && !idea.values.count(s.id))
            idea.values[s.id]=v[s.id.c_str()];
        p.apply(idea);
        if(!p.insert && nocturne::member(idea)) layerIndex=idea.values["stLevel"]>0?11:0;
        if(!p.insert && (carbonView || kitView || shotView || soundPage()>0)) showPage(soundPage());
        prompt.clear();say(p.insert?"Sketch applied. Swap to compare.":"Sketch applied. Choose Loop to audition it or play the keys.");
    }
    void learnMenu() {
        if (p.learn!=0) {p.learn=4;say("Listening cancelled.");return;}
        PopupMenu m;
        m.addItem(1,"Prep   /   first insert");m.addItem(2,"Finish   /   last insert");
        menu(m,listen,[this](int choice){
            polish=choice==2;p.learn=1;
            say("Play a representative section. A suggested chain will load in four seconds. Swap restores your settings.");
        });
    }
    void midiMenu() {
        PopupMenu m;
        m.addItem(1,"Current part");m.addItem(2,"Five-track loop");m.addItem(3,"32-bar song");
        if (!p.insert && !worker.joinable()) {
            m.addSeparator();
            m.addItem(6,"Print current part   /   WAV, MIDI and preset");
            m.addItem(4,"Loop kit   /   WAV, stems, MIDI and presets");
            m.addItem(5,"Song kit   /   32 bars with all five parts");
        }
        menu(m,midi,[this](int choice){if (choice<4) fileDialog(choice);else kit(choice);});
    }
    void loadPatch(File file) {
        String err;bool kind=false;Patch patch;
        if (!readPatch(file,patch,kind,err)) {say(err);return;}
        if (kind!=p.insert) {
            if (p.insert) {
                if(patch.values["cbOn"]>0 || patch.values["kitMode"]>0 || patch.values["osOn"]>0) {
                    say("Open this sample preset in Duet Synth.");return;
                }
                auto dest=p.getPatch();auto src=expand(patch);
                for (auto& s:specs()) if (s.page=="Macro" || s.page=="Sources" || s.page=="Contour"
                    || s.page=="Motion" || s.page=="Voices") dest.values[s.id]=src[s.id.c_str()];
                dest.description="Carrier from "+patch.name+". Set Vocode above zero and play MIDI or hold a chord.";
                remember();p.apply(dest);showPage(3);say("Synth sound loaded into the vocoder. Insert settings kept.");return;
            }
            say("This preset belongs to Duet Insert.");return;
        }
        remember();p.apply(patch);
        if(!p.insert && nocturne::member(patch)) layerIndex=patch.values["stLevel"]>0?11:0;
        if(!p.insert && (kitView || carbonView || shotView || soundPage()>0)) showPage(soundPage());
        refresh();say("Loaded "+file.getFileName());
    }
    void refreshMap(const Patch& patch) {
        const auto& path=patch.waves[mapSlot];
        mapName=path.empty()?String():stock::label(path).upToLastOccurrenceOf(".",false,false);
        mapMissing=!path.empty() && !p.hasMap();
        const bool missingB=!patch.waves[mapBSlot].empty() && !p.hasMap(true);
        mapWarning.clear();
        if(mapMissing || missingB) {
            const String layer=mapMissing && missingB?"A and B":mapMissing?"A":"B";
            mapWarning="Map unavailable on "+layer+". Open Engines > Multisample to reload A. Exchange layers in Stack to edit B.";
        }
        chooseMap.setButtonText(mapMissing?"Replace map":"Load map");
        chooseMap.setTooltip(mapMissing?p.mapError():path.empty()?String("Choose a .duetmap sample library for synth A."):String(path));
        clearMap.setEnabled(!path.empty());
        clearMap.setAlpha(path.empty()?.4f:1.f);
    }
    void loadMap(const File& file) {
        if(p.insert || !file.hasFileExtension("duetmap") || !file.existsAsFile()) {
            say("Choose a local .duetmap library in Duet Synth.");return;
        }
        // Validate before publishing any change. The map or any of its WAVs
        // may have changed since this path was first loaded.
        const auto next=openMap(file.getFullPathName().toStdString());
        if(!next->library) {
            say(next->mapFailure.isEmpty()?String("Could not load that sample map."):next->mapFailure);
            return;
        }
        const auto before=p.getPatch();
        const bool reloaded=before.waves[mapSlot]==next->path;
        auto patch=before;
        patch.waves[mapSlot]=next->path;
        auto& v=patch.values;
        if(v["msLevel"]<=0) v["msLevel"]=.75f;
        v["kitMode"]=v["cbOn"]=v["osOn"]=v["power"]=0;
        if(v["role"]==4) v["role"]=0;
        p.apply(patch,true,false,next);
        alternate=before;
        engineIndex=mapPage;
        showPage(pages.indexOf("Engines"));
        refresh();say((reloaded?"Reloaded ":"Loaded ")+file.getFileName()+" on A.");
    }
    void mapDialog() {
        const auto current=p.getPatch().waves[mapSlot];
        const auto start=current.empty()?File():File(String(current));
        chooser=std::make_unique<FileChooser>("Layer a sample map on synth A",start,"*.duetmap");
        chooser->launchAsync(FileBrowserComponent::openMode|FileBrowserComponent::canSelectFiles,
            [safe=SafePointer<Panel>(this)](const FileChooser& fc) {
                if(safe && fc.getResult()!=File()) safe->loadMap(fc.getResult());
            });
    }
    void loadWave(int index,const File& file) {
        if(index==grainSlot) {
            auto path=file.getFullPathName().toStdString();
            if(!openWave(path)) {say("Choose a mono or stereo WAV up to 12 seconds, 8 to 192 kHz.");return;}
            remember();auto patch=alternate;
            patch.waves[grainSlot]=path;
            auto& v=patch.values;
            v["grClip"]=8;v["grRoot"]=60;
            if(!v["grLevel"]) v["grLevel"]=.55f;
            v["kitMode"]=v["cbOn"]=v["osOn"]=v["power"]=0;
            if(v["role"]==4) v["role"]=0;
            p.apply(patch);refresh();say("Grain layer loaded. Set Root MIDI for "+file.getFileName());return;
        }
        if(index==shotSlot) {pickShot(externalShot,true,-1,file);return;}
        auto before=p.getPatch();
        if(!p.loadFileOnPad(index,file)) {say("Choose a local mono or stereo WAV up to 12 seconds, 8 to 192 kHz.");return;}
        alternate=before;
        if(!kitView) showPage(pages.indexOf("Kit"));
        refresh();say("Loaded "+file.getFileName()+" on pad "+String(index+1)+". Save the patch to keep this map.");
    }
    void chooseWave(int index) {
        chooser=std::make_unique<FileChooser>(index==grainSlot?String("Layer a WAV into this synth"):
            index==shotSlot?String("Play a WAV across the piano roll"):"Load a WAV on pad "+String(index+1),File(),"*.wav");
        chooser->launchAsync(FileBrowserComponent::openMode|FileBrowserComponent::canSelectFiles,
            [safe=SafePointer<Panel>(this),index](const FileChooser& fc) {
                if(safe && fc.getResult()!=File()) safe->loadWave(index,fc.getResult());
            });
    }
    bool isInterestedInFileDrag(const StringArray& files) override {
        return files.size()==1 && (files[0].endsWithIgnoreCase(".json") ||
                (!p.insert && (files[0].endsWithIgnoreCase(".wav") || files[0].endsWithIgnoreCase(".duetmap"))));
    }
    void filesDropped(const StringArray& files,int x,int y) override {
        if(!isInterestedInFileDrag(files)) return;
        const File file(files[0]);
        if(file.hasFileExtension("duetmap")) {loadMap(file);return;}
        if(file.hasFileExtension("wav")) {
            int pad=pages[page]=="Layers" && layerIndex==10?grainSlot:kitView?kitView->padAt({x-kitView->getX(),y-kitView->getY()}):
                (shotView || p.param("osOn").getValue()>0 || p.param("kitMode").getValue()==0)?shotSlot:int(p.values()["kitPad"])-1;
            loadWave(pad,file);
        } else loadPatch(file);
    }
    void fileDialog(int mode) {
        const bool isMidi=mode>0;
        auto dir=home().getChildFile(isMidi?"MIDI":p.insert?"Insert":"Synth");
        if (dir.createDirectory().failed()) {say("Could not create "+dir.getFullPathName());return;}
        String title=mode<0?"Open a Duet preset":mode==0?"Save a Duet preset":"Export MIDI";
        String extension=isMidi?".mid":".json";
        auto fname=File::createLegalFileName(String(p.getPatch().name).replace(" / "," - ")) + extension;
        auto start=mode<0?dir:dir.getChildFile(fname);
        chooser=std::make_unique<FileChooser>(title,start,"*"+extension);
        int flags=FileBrowserComponent::canSelectFiles | (mode<0?FileBrowserComponent::openMode:
            FileBrowserComponent::saveMode|FileBrowserComponent::warnAboutOverwriting);
        chooser->launchAsync(flags,[safe=SafePointer<Panel>(this),mode,extension](const FileChooser& fc){
            if (!safe) return;
            auto file=fc.getResult();if (file==File()) return;
            if (mode<0) {safe->loadPatch(file);return;}
            if (!file.hasFileExtension(extension)) {
                file=file.withFileExtension(extension);
                if (file.existsAsFile()) {safe->say("File exists. Save with the extension to confirm replacement.");return;}
            }
            auto& proc=safe->p;
            bool ok=false;
            if (mode==0) {
                auto patch=proc.getPatch();patch.name=file.getFileNameWithoutExtension().toStdString();
                ok=file.replaceWithText(encode(patch,proc.insert));
                if (ok) {const ScopedLock guard(proc.meta);proc.name=patch.name;proc.version.fetch_add(2);}
            } else {
                auto vals=proc.values();auto bpm=vals["clock"]==1?vals["tempo"]:proc.bpmNow.load();
                ok=mode==3?exportSong(file,vals,bpm):exportMidi(file,vals,bpm,mode==2);
            }
            safe->say(ok?"Saved "+file.getFileName():"Could not save this file.");
        });
    }
    void toggleLink() {
        if (p.hub) {p.hub=false;p.localLink=false;say("Room link disabled.");return;}
        if (!p.localLink && p.linked) {say("The room is linked from another instance. Turn it off there or move to a separate room.");return;}
        p.localLink=!p.localLink;
        say(p.localLink?"Local link "+p.id+" enabled while this window stays open. Click the ID to disconnect.":"Instance link off.");
    }
    void writeHit() {
        auto patch=p.getPatch();
        auto folder=home().getChildFile("One Shots");
        if(folder.createDirectory().failed()){say("Could not create the One Shots directory.");return;}
        auto name=File::createLegalFileName(String(patch.name).replace(" / "," - "));
        auto file=folder.getNonexistentChildFile(name,".wav");
        chooser=std::make_unique<FileChooser>("Print a new 24-bit WAV at MIDI 60",file,"*.wav");
        chooser->launchAsync(FileBrowserComponent::saveMode|FileBrowserComponent::canSelectFiles,
            [safe=SafePointer<Panel>(this),patch](const FileChooser& fc) {
                if(!safe || fc.getResult()==File() || safe->worker.joinable()) return;
                File path=fc.getResult().withFileExtension("wav");
                if(path.exists()){safe->say("Choose a new WAV name to keep the existing file intact.");return;}
                double bpm=patch.values.at("clock")==1?patch.values.at("tempo"):safe->p.bpmNow.load();
                safe->printHit.setEnabled(false);safe->midi.setEnabled(false);
                safe->say("Printing one hit. Keep the editor open.");
                safe->worker=std::thread([panel=safe.getComponent(),path,patch,bpm]{
                    try {
                        auto err=printShot(patch,path,bpm,&panel->cancelled);
                        panel->renderResult=err.isEmpty()?"Printed   /   "+path.getFullPathName():err;
                    } catch(...) {panel->renderResult="Could not print the hit.";}
                    panel->done=true;
                });
            });
    }
    void kit(int kind) {
        if (worker.joinable()) return;
        auto parent=home().getChildFile("Exports");
        if (parent.createDirectory().failed()) {say("Cannot create the Exports folder.");return;}
        chooser=std::make_unique<FileChooser>("Choose a parent folder for your new kit",parent);
        chooser->launchAsync(FileBrowserComponent::openMode|FileBrowserComponent::canSelectDirectories,
            [safe=SafePointer<Panel>(this),kind](const FileChooser& fc){
                if (!safe || fc.getResult()==File() || safe->worker.joinable()) return;
                auto dir=fc.getResult().getNonexistentChildFile(kind==6?"Duet Part":kind==4?"Duet Loop":"Duet Song","");
                auto patch=safe->p.getPatch();
                double bpm=patch.values.at("clock")==1?patch.values.at("tempo"):safe->p.bpmNow.load();
                safe->say("Rendering. Keep the editor open until the export finishes.");
                safe->midi.setButtonText("Writing");
                safe->midi.setEnabled(false);
                safe->worker=std::thread([panel=safe.getComponent(),dir,patch,bpm,kind]{
                    try {
                        auto result=kind==6?printPart(dir,patch,bpm,&panel->cancelled)
                                           :songKit(dir,patch,bpm,kind==4,&panel->cancelled);
                        panel->renderResult=result.isEmpty()?"Ready   /   "+dir.getFullPathName():result;
                    } catch (...) {panel->renderResult="Render stopped. Check the export location and available space.";}
                    panel->done=true;
                });
            });
    }
    void timerCallback() override {
        if(browser && !browser->isVisible()) browser.reset();
        ++ticks;
        if (revision!=p.version.load()) refresh();
        if (flash>0 && --flash==0) repaint();
        monitor.repaint();
        if(kitView && ticks%5==0) keys.repaint();
        const bool asleep=p.power->getValue()>.5f;
        if (power.getToggleState()!=asleep) {
            power.setToggleState(asleep,dontSendNotification);
            power.setButtonText(asleep?"Wake":"Sleep");
            listen.setEnabled(!asleep);
        }
        const bool playing=p.param("clock").getValue()>0 || (p.insert && p.param("chord").getValue()>0);
        stop.setButtonText(playing?"Stop":"Play");
        if (done.exchange(false)) {
            worker.join();
            midi.setButtonText("Export");midi.setEnabled(true);printHit.setEnabled(true);say(renderResult);
        }
        if (edits!=p.edits.load()) {edits=p.edits.load();alternate=p.previous;}
        if (p.activity.isNotEmpty()) {say(p.activity);p.activity.clear();}
        if (link.getToggleState()!=p.linked) {
            link.setToggleState(p.linked,dontSendNotification);
            link.setButtonText(p.linked?"On   "+p.id:"Link");
        }
        if (!p.insert) return;
        int state=p.learn.load();
        if (state==3) {
            auto proposal=p.reading.suggest(polish);
            p.learn=0;
            if (proposal.values.empty()) say(String(proposal.description));
            else {
                remember();p.apply(proposal,true,true);showPage(polish?1:0);
                say("Input measured. Compare this starting point with Swap and fine-tune by ear.");
            }
        }
        listen.setButtonText(state==1 || state==2?"Cancel  "+String(int(100*p.progress.load()))+"%":"Listen");
    }
};
struct Editor final : AudioProcessorEditor {
    Panel panel;
    explicit Editor(Processor& proc):AudioProcessorEditor(proc),panel(proc) {
        addAndMakeVisible(panel);setResizable(true,true);
        setResizeLimits(750,515,1600,1098);
        if (auto limits=getConstrainer()) limits->setFixedAspectRatio(double(Panel::W)/Panel::H);
        setSize(Panel::W,Panel::H);
    }
    void resized() override {
        panel.setTransform(AffineTransform::scale(float(getWidth())/Panel::W,float(getHeight())/Panel::H));
    }
};
inline AudioProcessorEditor* Processor::createEditor() {return new Editor(*this);}
}
