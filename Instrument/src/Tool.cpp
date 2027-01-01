#define DUET_CONSOLE
#include "Commands.h"
#include "Editor.h"
#include <set>
#if JUCE_WINDOWS
#include <psapi.h>
#pragma comment(lib,"Psapi.lib")
#endif

namespace duet {
void require(bool ok,const String& reason) {
    if (!ok) throw std::runtime_error(reason.toStdString());
}
void imageOf(Component& editor,const File& path) {
    auto image=editor.createComponentSnapshot(editor.getLocalBounds(),true);
    MemoryOutputStream output;
    require(PNGImageFormat().writeImageToStream(image,output),"PNG failed");
    require(path.replaceWithData(output.getData(),output.getDataSize()),"Cannot save screenshot");
}
int tests(const File& root) {
    ScopedJuceInitialiser_GUI gui;
    ScopedNoDenormals nn;
    testRoot=root.getChildFile("test sessions");
    require(root.createDirectory().wasOk(),"Cannot create test folder.");
    std::set<std::string> ids;
    for (auto& s:specs()) {
        require(ids.insert(s.id).second,"Duplicate parameter "+String(s.id));
        require(s.init>=s.lo && s.init<=s.hi,"Bad default "+String(s.id));
    }
    auto a=std::make_unique<Processor>(false), b=std::make_unique<Processor>(true);
    auto c=std::make_unique<Processor>(false);
    for (auto* proc:{a.get(),b.get()}) {
        auto& p=*proc;
        p.prepareToPlay(48000,128);
        auto original=p.getPatch();
        size_t expected=p.insert?17:132;
        if(!p.insert) expected+=std::size(stock::programs);
        for(auto& row:sessions::catalog) if(row.effect==p.insert) ++expected;
        require(expected==p.bank.size(),"A factory preset failed to load");
        std::set<std::string> names;
        for (auto& sound:p.bank) {
            require(names.insert(sound.name).second,"Duplicate program name "+String(sound.name));
            Patch fromFile; String error;bool kind=false;
            if (!sound.values.empty()) {
                bool ok=decode(encode(sound,p.insert),fromFile,kind,error);
                require(ok,String(sound.name)+"  "+error);
            }
            p.apply(sound,false);
            auto before=p.getPatch();
            MemoryBlock block;p.getStateInformation(block);
            p.apply(original,false);p.setStateInformation(block.getData(),int(block.getSize()));
            auto after=p.getPatch();
            require(before.waves==after.waves,"Lost audio references "+String(before.name));
            for(int n=0;n<=grainBSlot;n++) if(!before.waves[n].empty())
                require(p.loaded[n]!=nullptr,"Missing bank audio "+String(before.name));
            for(int n=mapSlot;n<=mapBSlot;n++) if(!before.waves[n].empty()) {
                require(p.loaded[n] && p.loaded[n]->library,"Missing map "+String(before.name)+" "+p.mapError(n==mapBSlot));
                if(stock::key(before.waves[n]))
                    require(openMap(before.waves[n])==p.loaded[n],"Factory map was decoded twice");
            }
            require(before.name==after.name,"Name recall failed "+String(before.name));
            for (auto& [key,value]:before.values)
                require(std::abs(after.values.at(key)-value)<.0011f,"Value recall failed "+String(key));
        }
        p.apply(original,false);
        std::cout<<p.getName()<<": "<<p.params.size()<<" parameters, "<<p.bank.size()<<" patches OK\n";
    }
    require(!mapPath("factory:../foreign.duetmap") && !wavePath("factory:wrong.wav"),"Unknown key accepted");
    a->configure("Control","Keys",1);b->configure("Control","Vocal",2);
    c->configure("Other","Separate",1);
    a->change("key",8);a->change("tempo",144);a->change("style",2);
    b->change("role",1); b->change("low",3);
    a->timerCallback(); c->timerCallback(); b->timerCallback();a->timerCallback();
    require(a->peers.size()==1 && c->peers.empty(),"Room isolation failed");
    auto v=b->values();
    require(v["key"]==8 && v["tempo"]==144 && v["role"]==1 && std::abs(v["low"]-3)<.01f,"Follow failed");
    c->configure("Control","Bass",1);c->timerCallback();
    a->change("key",6);a->timerCallback();b->timerCallback();
    require(b->values()["key"]==8,"Ambiguous leader changed follower");
    c->configure("Control","Bass",2);c->change("role",1);c->apply(c->bank[2],true,true);
    c->timerCallback();b->timerCallback();a->timerCallback();
    require(b->values()["key"]==6,"Leader recovery failed");
    a->hub=true;
    a->timerCallback();b->timerCallback();
    require(a->linked && b->linked,"Room link failed");
    require(commands({"set",b->id,"hp=77","deess=0.35"})==0,"Local set failed");
    b->exchange();
    require(b->values()["hp"]==77 && std::abs(b->values()["low"]-3)<.01f,"Partial patch failed");
    auto tmp=root.getChildFile("test.json");
    require(tmp.replaceWithText(cli::fullPreset(a->bank[3],false)),"File write failed");
    require(commands({"send",a->id,tmp.getFullPathName()})==0,"Send failed");
    a->exchange();require(a->getPatch().name==a->bank[3].name,"Full patch failed");
    a->hub=false;a->timerCallback();b->timerCallback();
    require(!a->linked && !b->linked,"Room did not disconnect");
    std::cout<<"Room sync, isolation, ambiguous leaders, link, set and send OK\n";
    AudioBuffer<float> audio(2,128);
    MidiBuffer midi;
    struct Clock : AudioPlayHead {
        PositionInfo position;
        Optional<PositionInfo> getPosition() const override {return position;}
    } host;
    c->prepareToPlay(48000,128);
    c->setPlayHead(&host);
    a->setPlayHead(&host);
    for (auto* proc:{a.get(),c.get()}) proc->change("clock",2);
    host.position.setBpm(120);host.position.setIsPlaying(true);
    for (double ppq:{0.,1.25,8.,1.75,15.998,0.00333333333333}) {
        host.position.setPpqPosition(ppq);
        for (auto* proc:{a.get(),c.get()}) proc->processBlock(audio,midi);
        require(std::abs(a->seq.cursor-c->seq.cursor)<.00001 && a->seq.running
            && a->bpmNow.load()==120,"Host transport misalignment");
    }
    host.position.setIsPlaying(false);
    for (auto* proc:{a.get(),c.get()}) {
        proc->processBlock(audio,midi);require(!proc->seq.running,"Host failed to stop");
        proc->setPlayHead(nullptr);proc->change("clock",0);
    }
    std::cout<<"Two instances follow a shared host through seeks, loop and stop OK\n";
    {
        auto old=c->getPatch();
        auto part=std::find_if(c->bank.begin(),c->bank.end(),[](const Patch& x){return x.name=="Pulse / Low Beam";});
        require(part!=c->bank.end(),"Missing pulse test patch");
        c->apply(*part,false);c->change("rhSwing",0);c->setPlayHead(&host);
        host.position.setIsPlaying(true);host.position.setBpm(144.);
        for(double beat:{1.11,8.125,-.125,2.29,0.}) {
            host.position.setPpqPosition(beat);
            if(beat==1.11) midi.addEvent(MidiMessage::noteOn(1,50,1.f),0);
            c->processBlock(audio,midi);
            require(c->rhStep==((int(std::floor(beat*4))+16)%16),"Transport step did not follow PPQ");
        }
        c->change("rhSync",1);
        host.position.setPpqPosition(2.3);
        midi.addEvent(MidiMessage::noteOn(1,62,.8f),0);
        c->reset();c->processBlock(audio,midi);
        require(c->rhStep==0,"Per-note rhythm restart failed");
        c->setPlayHead(nullptr);c->reset();c->apply(old,false);
        std::cout<<"Rhythm follows host seeks in Keys mode, including preroll. Per-note restart OK\n";
    }
    a->change("power",1);b->change("power",1);
    audio.clear(); audio.setSample(0,0,.5f);audio.setSample(1,64,-.25f);
    b->processBlock(audio,midi);
    require(audio.getSample(0,0)==.5f && audio.getSample(1,64)==-.25f,"Sleeping insert altered audio");
    midi.addEvent(MidiMessage::noteOn(1,64,.9f),0);a->processBlock(audio,midi);
    require(audio.getMagnitude(0,128)==0 && midi.isEmpty(),"Sleeping synth produced audio");
    a->change("power",0);b->change("power",0);
    midi.addEvent(MidiMessage::noteOn(1,64,.9f),0);a->processBlock(audio,midi);
    require(audio.getMagnitude(0,128)>0,"Wake failed");
    a->reset();
    auto printDir=root.getNonexistentChildFile("print","");
    auto rendered=printPart(printDir,a->getPatch(),144.);
    require(rendered.isEmpty() && printDir.getChildFile("Part.wav").getSize()>100000,"Print failed "+rendered);
    std::cout<<"Sleep, wake, and WAV print OK\n";
    b->learn=1;
    for (int k=0;k<1500;++k) {
        for (int i=0;i<128;++i) audio.setSample(0,i,.12f*std::sin((128*k+i)*.03f));
        audio.copyFrom(1,0,audio,0,0,128);
        b->processBlock(audio,midi);
    }
    require(b->learn==3 && std::abs(b->reading.peak+18.42f)<.1f,"Learn failed");
    b->learn=0;
    a->change("tempo",144);a->change("key",6);a->change("style",2);a->change("role",0);
    a->apply(a->bank[1],false,true);a->timerCallback();b->timerCallback();c->timerCallback();
    b->timerCallback();a->timerCallback();
    for (auto* proc:{a.get(),b.get()}) {
        bool fx=proc->insert;
        proc->apply(proc->bank[fx?2:1],false,true);
        proc->change("role",0);proc->change("tempo",144);
        proc->change("style",2);proc->change("key",6);
        proc->processBlock(audio,midi);
        Editor editor(*proc);
        auto& panel=editor.panel;
        const String prefix=fx?"Insert":"Synth";
        {
            auto before=proc->getPatch();
            auto custom=before;
            custom.name="New folder sound";custom.values["tone"]=.238f;
            auto dir=home().getChildFile(prefix).getChildFile("Private test/Fresh");
            auto file=dir.getChildFile("Added.json");
            require(dir.createDirectory().wasOk() && file.replaceWithText(encode(custom,fx)),"Test preset write");
            require(dir.getChildFile("Corrupt.json").replaceWithText("{broken"),"Bad fixture write");
            require(dir.getChildFile("Other.json").replaceWithText(encode((fx?a:b)->getPatch(),!fx)),"Type fixture write");
            panel.browse();
            auto& window=*panel.browser;
            window.source.setSelectedId(6,dontSendNotification);window.types();
            window.query.setText("fresh added",false);
            window.waitForPacks();
            require(window.getNumRows()==1 && window.family.getNumItems()==2,"Folder scan or filter failed");
            window.audition(0);
            require(std::abs(proc->values()["tone"]-.238f)<.001f && proc->getPatch().name==custom.name,"Pack selection failed");
            window.finish(false);
            require(proc->getPatch().values==before.values && proc->getPatch().waves==before.waves,"Pack restore failed");
            custom.name="Changed on disk";
            require(file.replaceWithText(encode(custom,fx)),"Test preset rewrite");
            panel.browse();
            auto& changed=*panel.browser;
            changed.waitForPacks();
            changed.source.setSelectedId(6,dontSendNotification);changed.types();
            require(changed.getNumRows()==1 && changed.rows[changed.visible[0]].title=="Changed on disk","Rescan or rejection failed");
            if(!fx) for(int id=7;id<=10;++id) {
                changed.source.setSelectedId(id,dontSendNotification);changed.types();
                require(changed.getNumRows()>5,"Empty sound filter");
            }
            if(!fx) {
                changed.source.setSelectedId(11,dontSendNotification);changed.types();
                const auto picks=std::count_if(std::begin(stock::auditions),std::end(stock::auditions),
                                               [](const auto& entry){return entry.picked;});
                require(picks>0 && changed.getNumRows()==picks,"Wildcards picks filter lost entries");
                changed.query.setText("Abandoned Pool",false);changed.filter();
                require(changed.getNumRows()==1,"Missing preview note test");
                changed.audition(0);
                require(proc->audition==50 && changed.getTimerInterval()==3190,"Wrong preview pitch or duration");
                const auto& item=changed.rows[changed.visible[0]];
                const auto& bundled=proc->bank[item.program];
                auto mirror=bundled;
                for(auto& ref:mirror.waves)
                    if(stock::key(ref)) ref="D:/Sounds/Duet Originals/"+ref.substr(8);
                const String testPath="Wildcards/Dark beds/Abandoned Pool.json";
                require(Browser::mirrors(mirror,bundled,testPath),"Matching compatibility preset shown twice");
                require(!Browser::mirrors(mirror,bundled,"Other/Abandoned Pool.json"),"Hidden user preset");
                mirror.values["cutoff"]+=1;
                require(!Browser::mirrors(mirror,bundled,testPath),"Hidden local edit");
                changed.query.setText("",false);changed.filter();
                imageOf(editor,root.getChildFile("Wildcards.png"));
                std::cout<<"Wildcards previews, tags and local mirror handling OK\n";
            }
            changed.finish(false);
            std::cout<<prefix<<" preset discovery, invalid files, rescanning and restore OK\n";
        }
        for (int i=0;i<panel.pages.size();++i) {
            if(panel.pages[i]=="Layers" || panel.pages[i]=="Matrix" || panel.pages[i]=="Rhythm") {
                auto name=panel.pages[i]=="Rhythm"?"Pulse / Low Beam":"Pad / Ten Below";
                auto entry=std::find_if(proc->bank.begin(),proc->bank.end(),[&](const auto& x){return x.name==name;});
                require(entry!=proc->bank.end(),"Missing Nocturne patch");proc->apply(*entry);panel.refresh();
            } else if(panel.pages[i]=="Carbon") {
                auto entry=std::find_if(proc->bank.begin(),proc->bank.end(),[](const auto& x){return x.name=="Carbon / Quick Cut + Tack";});
                require(entry!=proc->bank.end(),"Missing Carbon patch");proc->apply(*entry);panel.refresh();
            } else if(panel.pages[i]=="One Shot") {
                proc->apply(oneShotPreset(21));panel.refresh();
            } else if(panel.pages[i]=="Kit") {
                proc->apply(defaultKit());panel.refresh();
            } else if(panel.pages[i]=="Stack") {
                auto pair=proc->bank[0];
                dualLoad(pair,proc->bank[1]);
                pair.values["attack"]=12;
                pair.values["b_attack"]=326;
                proc->apply(pair);panel.refresh();
            }
            panel.showPage(i);
            imageOf(editor,root.getChildFile(prefix+"-"+panel.pages[i]+".png"));
            if(panel.pages[i]=="One Shot") require(panel.shotView!=nullptr,"Missing One Shot panel");
            else if(panel.pages[i]=="Rhythm") require(panel.rhythmView!=nullptr,"Missing rhythm editor");
            else if(panel.pages[i]=="Layers" || panel.pages[i]=="Matrix") {
                const bool layers=panel.pages[i]=="Layers";
                for(int j=0;j<(layers?12:7);++j) {
                    if(layers && j==11) {
                        auto entry=std::find_if(proc->bank.begin(),proc->bank.end(),[](const auto& x){return x.name=="Hybrid / Back Row";});
                        require(entry!=proc->bank.end(),"Missing Hybrid patch");proc->apply(*entry);
                    }
                    panel.sections[j].onClick();panel.refresh();
                    require(panel.controls.size()==12,"Incomplete section");
                    if(!layers || j==1 || j>=9)
                        imageOf(editor,root.getChildFile(prefix+"-"+panel.pages[i]+String(j)+".png"));
                }
                panel.sections[0].onClick();
            }
            else if(panel.pages[i]=="Carbon") require(panel.carbonView!=nullptr,"Missing Carbon panel");
            else if(panel.pages[i]=="Kit") require(panel.kitView!=nullptr,"Missing Kit panel");
            else if(panel.pages[i]=="Engines") {
                for(int j=0;j<8;++j) {
                    panel.sections[j].onClick();panel.refresh();
                    require(panel.engineIndex==j && int(panel.controls.size())==(j<6?12:j==6?10:8),"Incomplete engine controls");
                    imageOf(editor,root.getChildFile("Engines"+String(j)+".png"));
                }
                const auto original=proc->getPatch();
                const auto mapFile=printDir.getChildFile("reload.duetmap");
                const String head=R"({"duetmap":1,"zones":[{"file":"Part.wav","root":)";
                require(mapFile.replaceWithText(head+"57}]}"),"Failed to create test map");
                panel.loadMap(mapFile);
                require(proc->hasMap() && proc->loaded[mapSlot]->library->regions[0].root==57,"Initial map failed");
                require(mapFile.replaceWithText(head+"60}]}"),"Failed to update test map");
                panel.loadMap(mapFile);
                require(proc->hasMap() && proc->loaded[mapSlot]->library->regions[0].root==60,"Stale map contents");
                const auto good=proc->loaded[mapSlot];
                require(mapFile.replaceWithText(head+"999}]}"),"Failed to write malformed test map");
                panel.loadMap(mapFile);
                require(proc->loaded[mapSlot]==good,"Invalid map replaced a working bank");
                proc->apply(original);
                panel.refresh();
                std::cout<<"PASS explicit map reload and malformed file rollback\n";
                panel.sections[0].onClick();
            }
            else if(panel.pages[i]=="Stack") {
                require(panel.dualView && panel.dualView->available,"No stack controls");
                auto start=proc->getPatch();
                panel.dualView->exchange.onClick();
                auto swapped=proc->getPatch();
                require(swapped.layerName==start.name && swapped.name==start.layerName &&
                        std::abs(swapped.values["attack"]-326)<.01,"Exchange did not recall B");
                panel.dualView->exchange.onClick();
                require(proc->getPatch().values==start.values,"Exchange twice changed values");
                panel.dualView->copy.onClick();
                require(proc->getPatch().values["b_attack"]==start.values["attack"],"Copy failed");
                panel.dualView->toggle.onClick();
                require(!proc->getPatch().values["dualOn"],"Bypass failed");
                panel.dualView->browse.onClick();
                auto saved=proc->getPatch();
                auto& w=*panel.browser;
                w.waitForPacks();
                require(w.getNumRows()>5,"No layers available");
                w.audition(3);
                require(proc->getPatch().values["dualOn"] && proc->getPatch().name==saved.name,"B preview failed");
                w.finish(false);
                require(proc->getPatch().values==saved.values && proc->getPatch().layerName==saved.layerName,"B cancel failed");
                std::cout<<"PASS layer controls, exchange, browser preview and restore\n";
            }
            else if(panel.pages[i]!="Room") require(panel.controls.size()==12,"Incomplete page "+panel.pages[i]);
            if(panel.pages[i]=="Kit") {
                proc->change("kitPad",3);proc->change("pad03Note",65);proc->change("pad03Tune",3);
                panel.editOnePad();
                require(panel.shotView && proc->values()["osOn"]==1 && proc->values()["osSample"]==21
                    && proc->values()["osTune"]==3,"Pad to One Shot failed");
                panel.shotView->onPick(29);
                require(proc->values()["osSample"]==29 && proc->values()["pad03Sound"]==21,"Source isolation failed");
                proc->change("osPunch",4);panel.shotView->onReset();
                require(proc->values()["osPunch"]==0 && proc->values()["osSample"]==29,"One Shot reset failed");
                panel.showPage(panel.pages.indexOf("Kit"));panel.editOnePad();
                require(proc->values()["osOn"]==0 && proc->values()["kitMode"]==2 && proc->values()["pad03Note"]==65,
                    "Return to kit changed the custom map");
                proc->apply(proc->bank[1]);panel.refresh();
            }
        }
        if(!fx) {
            panel.browse();
            auto& view=*panel.browser;
            view.query.setText("sr07",false);
            view.filter();
            require(view.getNumRows()>0,"Search returned no hits");
            view.audition(0);
            require(proc->strikeIndex(shotSlot)==6 && proc->values()["osPlay"]==1,"Wrong strike sample");
            view.query.setText("snare",false);view.filter();
            imageOf(editor,root.getChildFile("Library.png"));
            view.finish(true);
            imageOf(editor,root.getChildFile("Strike.png"));
            proc->apply(defaultKit());panel.showPage(panel.pages.indexOf("Kit"));
            panel.browse(3);
            auto& pads=*panel.browser;
            pads.query.setText("sr13",false);pads.filter();pads.audition(0);
            require(proc->strikeIndex(3)==12,"Map to pad failed");
            pads.finish(true);
            proc->change("kitPad",4);panel.kitView->refresh();
            imageOf(editor,root.getChildFile("StrikeKit.png"));
            panel.editOnePad();
            require(proc->strikeIndex(shotSlot)==12 && proc->values()["osOn"]==1,"Edit as one shot failed");
            proc->apply(proc->bank[1]);panel.showPage(0);
        }
        panel.mutate();
        panel.prompt.setText(fx?"warm wide vocoder":"dark trap keys in F minor 144 bpm");
        panel.makeIdea();
        auto sketchValues=proc->values();
        if (!fx) require(sketchValues["key"]==5 && sketchValues["style"]==2,"Sketch parse failed");
        else require(sketchValues["vocoder"]>.5f,"Vocoder sketch failed");
    }
    std::cout<<"Learn, sketches, presets and editor snapshots OK\n";
    {
        Processor test(false);
        test.prepareToPlay(48000,128);
        test.apply(defaultKit());
        test.learnMidi=-1;
        midi.clear();
        midi.addEvent(MidiMessage::noteOn(1,38,1.f),0);
        midi.addEvent(MidiMessage::noteOn(1,42,1.f),15);
        test.processBlock(audio,midi);
        require(test.learnMidi.load()==38 && (test.lastMidi.load()&127)==42,"MIDI learn capture");
        require(audio.getMagnitude(0,128)>0,"Kit audio missing");
        test.learnMidi=-1;
        test.audition=50;
        test.processBlock(audio,midi);
        require(test.learnMidi.load()==50,"On-screen learn capture");
        Patch patch;
        String err;
        bool fx=false;
        require(decode(R"({"format":"DuetCarbon1","bass":0,"texture":23,"kick":3,"kickLevel":34,"kickWidth":40,"gain":-6})",
            patch,fx,err),"Listen preset failed");
        auto state=expand(patch);
        require(!fx && state["cbOn"]==1 && state["cbKick"]==3 && state["cbTexture"]==23
            && state["cbKickWidth"]==40 && state["output"]==-6,"Listen preset translation");
        for(int i=0;i<carbon::numBass;i++) {
            auto vals=expand(carbonDry(i));
            Phrase bass{},reference{};
            compose(bass,vals);
            vals.set("cbOn",0);
            compose(reference,vals);
            require(bass.count>0 && bass.count==reference.count,"Bass pattern");
            for(int j=0;j<bass.count;j++)
                require(bass.notes[j].pitch-60+carbon::bank[i].root==reference.notes[j].pitch,"Bass transposition");
        }
        std::cout<<"Mapped drums, MIDI learn, listening presets and bass key alignment OK\n";
    }
    return 0;
}
double privateMiB() {
#if JUCE_WINDOWS
    PROCESS_MEMORY_COUNTERS_EX info{};
    if (GetProcessMemoryInfo(GetCurrentProcess(),reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&info),sizeof(info)))
        return double(info.PrivateUsage)/1048576.;
#endif
    return 0;
}
int bench() {
    ScopedJuceInitialiser_GUI gui;
    ScopedNoDenormals noDenormals;
    const int count=16, rate=48000, block=256, blocks=375;
    AudioBuffer<float> audio(2,block);
    MidiBuffer midi;
    double baseline=privateMiB();
    std::vector<std::unique_ptr<Processor>> synths,inserts;
    for (int i=0;i<count;++i) {
        for (bool fx:{false,true}) {
            auto proc=std::make_unique<Processor>(fx);
            proc->setRateAndBufferSizeDetails(rate,block);proc->prepareToPlay(rate,block);
            if (!fx) {proc->apply(proc->bank[1+i%4],false,true);proc->change("role",float(i%4));}
            (fx?inserts:synths).push_back(std::move(proc));
        }
    }
    std::cout<<"16 synths plus 16 inserts, private commit delta "<<privateMiB()-baseline<<" MiB\n";
    auto measure=[&](const String& name){
        double start=Time::getMillisecondCounterHiRes();
        float peak=0;
        for (int k=0;k<blocks;++k) for (int i=0;i<count;++i) {
            synths[i]->processBlock(audio,midi);inserts[i]->processBlock(audio,midi);
            peak=std::max(peak,audio.getMagnitude(0,block));
        }
        auto ms=Time::getMillisecondCounterHiRes()-start;
        std::cout<<name<<"  "<<ms<<" ms per "<<double(block*blocks)/rate
                 <<" seconds serial DSP, peak "<<peak<<"\n";
    };
    measure("Idle");
    for (int i=0;i<count;++i) {
        synths[i]->change("clock",1);
        inserts[i]->apply(inserts[i]->bank[2],false);
    }
    measure("Playing four Afterglow parts x 4 with Clean / Close vocal inserts");
    for (auto& list:{&synths,&inserts}) for (auto& p:*list) p->change("power",1);
    measure("Sleep");
    return 0;
}
int auditLibrary(File dir) {
    ScopedJuceInitialiser_GUI gui;
    auto proc=std::make_unique<Processor>(false);
    proc->prepareToPlay(48000,128);
    auto before=proc->getPatch();
    Editor editor(*proc);auto& panel=editor.panel;
    auto now=Time::getMillisecondCounterHiRes();
    panel.browse();
    auto& window=*panel.browser;
    std::cout<<"Initial browser in "<<Time::getMillisecondCounterHiRes()-now<<" ms\n";
    window.waitForPacks();
    std::cout<<"Browser rows "<<window.rows.size()<<" in "<<Time::getMillisecondCounterHiRes()-now<<" ms\n";
    for(int id=6;id<=10;++id) {
        window.source.setSelectedId(id,dontSendNotification);window.types();
        std::cout<<window.source.getText()<<": "<<window.getNumRows()<<"\n";
        if(id==6) {
            for(int n=0;n<window.getNumRows();++n) {
                window.audition(n);
                require(window.current==window.visible[n],"Saved preset load failed");
            }
            window.query.setText("Skyline",false);window.filter();
            if(window.getNumRows()) {
                window.audition(0);
                imageOf(editor,dir.getChildFile("Packs.png"));
            }
            window.query.setText("",false);
        }
    }
    int good=0,missing=0;
    for(const auto& row:window.rows) if(row.program==Browser::localAudio) {
        if(openWave(row.path.toStdString())) ++good;
        else {std::cout<<"Unreadable "<<row.path<<"\n";++missing;}
    }
    std::cout<<"Read "<<good<<" local files. Unreadable "<<missing<<"\n";
    if(good) {
        window.source.setSelectedId(3,dontSendNotification);window.types();
        window.query.setText("snare",false);window.filter();
        if(window.getNumRows()) {
            window.audition(0);
            require(proc->loaded[shotSlot]!=nullptr,"Local browser audition failed");
            require(dir.createDirectory().wasOk(),"No screenshot folder");
            imageOf(editor,dir.getChildFile("Local.png"));
            window.finish(false);
            require(proc->getPatch().values==before.values && proc->getPatch().waves==before.waves,"Browser restore failed");
        }
    }
    return missing?1:0;
}
int runTool(StringArray args) {
    try {
        if (args.size()==3 && args[0]=="inspect-stack") {
            ScopedJuceInitialiser_GUI gui;
            Patch p; bool fx=false; String error;
            if(!readPatch(cli::path(args[1]),p,fx,error) || fx) return cli::fail(error);
            auto dir=cli::path(args[2]);
            require(dir.createDirectory().wasOk(),"Cannot create inspection folder");
            auto processor=std::make_unique<Processor>(false);
            processor->prepareToPlay(48000,256);
            processor->apply(p);
            processor->bpmNow=processor->values()["tempo"];
            Editor editor(*processor);
            auto& panel=editor.panel;
            panel.showPage(panel.pages.indexOf("Stack"));
            imageOf(editor,dir.getChildFile("Stack.png"));
            panel.showPage(panel.pages.indexOf("Engines"));
            for(int i=0;i<8;i++) {
                panel.sections[i].onClick();panel.refresh();
                imageOf(editor,dir.getChildFile("Engines"+String(i)+".png"));
            }
            panel.showPage(panel.pages.indexOf("Matrix"));
            for(int i=0;i<7;i++) {
                panel.sections[i].onClick();panel.refresh();
                imageOf(editor,dir.getChildFile("Matrix"+String(i)+".png"));
            }
            return 0;
        }
        if (args.size()==2 && args[0]=="audit-library") return auditLibrary(cli::path(args[1]));
        if (args.size()==2 && args[0]=="selftest") return tests(cli::path(args[1]));
        if (args.size()==1 && args[0]=="bench") return bench();
        if (args.size()==4 && args[0]=="kit") {
            Patch p;bool fx=false;String error;
            if (!readPatch(cli::path(args[1]),p,fx,error)) return cli::fail(error);
            if (fx || (args[3]!="song" && args[3]!="loop")) return cli::fail("Use kit synth.json new-folder song|loop");
            error=songKit(cli::path(args[2]),p,expand(p)["tempo"],args[3]=="loop");
            if (error.isNotEmpty()) return cli::fail(error);
            std::cout<<"Kit ready in "<<args[2]<<"\n";return 0;
        }
        return commands(args);
    } catch (const std::exception& e) {return cli::fail(String(e.what()));}
}
}
#if JUCE_WINDOWS
int wmain(int argc,wchar_t* argv[]) {
#else
int main(int argc,char* argv[]) {
#endif
    juce::StringArray args;
    for (int i=1;i<argc;++i) args.add(juce::String(argv[i]));
    return duet::runTool(args);
}
