#pragma once
#include "Controls.h"
#include "../generated/Explore.h"
#include <thread>

namespace duet {
// Only the editor reads the local index. Each row points to a file or to
// a factory program. The processor receives a normal, self-contained state.
struct Browser final : Component, ListBoxModel, private Timer, private AsyncUpdater {
    static constexpr int localAudio=-1, savedPreset=-2;
    struct Item {
        int program=localAudio;
        String title,source,family,note,path,original;
        bool sample=false;
        String search,key;
        bool padSound=false, studio=false, rhythmic=false, spatial=false;
        const stock::Audition* cue=nullptr;
        bool localCopy=false;
    };
    Processor& p;
    const int pad;
    const bool forLayerB;
    const Patch start;
    std::function<void(bool)> onFinish;
    std::vector<Item> rows;
    // This thread owns incoming until it exits. It never touches a component,
    // active processor state, or a sample. New rows are appended on the UI thread.
    std::vector<Item> incoming;
    std::atomic<bool> stopScan{false};
    std::thread scanner;
    std::vector<int> visible;
    StringArray favorites;
    File stars=home().getChildFile("Favorites.txt");
    TextEditor query;
    ComboBox source,family;
    TextButton liked{"Favorites"},play{"Preview"},keep{"Use sound"},undo{"Restore"},folder{"Folder"};
    ListBox list{"Sounds",this};
    String message;
    int current=-1;
    bool padMode() const {return pad>=0;}
    explicit Browser(Processor& processor,int padIndex,bool layerB=false)
        :p(processor),pad(padIndex),forLayerB(layerB && !p.insert && padIndex<0),start(p.getPatch()) {
        setSize(1000,578);
        setAlwaysOnTop(true);
        favorites=StringArray::fromLines(stars.loadFileAsString());
        query.setTextToShowWhenEmpty("Search names, packs or sound descriptions",secondary);
        query.setFont(face(16));query.setIndents(10,7);
        query.onTextChange=[this]{filter();};
        query.onReturnKey=[this]{if(!visible.empty()) audition(0);};
        query.onEscapeKey=[this]{finish(false);};
        query.setBounds(22,61,347,35);addAndMakeVisible(query);
        source.setBounds(378,61,187,35);family.setBounds(574,61,187,35);
        addAndMakeVisible(source);addAndMakeVisible(family);
        source.onChange=[this]{types();};
        family.onChange=[this]{filter();};
        list.setColour(ListBox::backgroundColourId,base);
        list.setRowHeight(33);list.setBounds(22,141,956,331);addAndMakeVisible(list);
        auto button=[&](TextButton& b,int x,int y,int w) {
            b.setBounds(x,y,w,35);addAndMakeVisible(b);
        };
        button(undo,744,13,100);button(keep,853,13,125);
        button(liked,770,61,106);button(play,885,61,93);
        button(folder,887,495,91);
        keep.setButtonText(forLayerB?"Use for B":padMode()?"Keep pad":"Use sound");
        keep.setColour(TextButton::textColourOffId,mint);
        undo.setTooltip("Restore the sound and settings from when you opened this library.");
        keep.setTooltip("Keep your current selection and return to the editor.");
        undo.onClick=[this]{finish(false);};keep.onClick=[this]{finish(true);};
        liked.setClickingTogglesState(true);liked.onClick=[this]{filter();};
        play.setClickingTogglesState(true);play.setToggleState(!p.insert,dontSendNotification);
        play.setVisible(!p.insert);
        play.setTooltip("Play a short note or hit on selection. Turn off to use your MIDI.");
        folder.setEnabled(false);
        folder.onClick=[this] {
            if(current>=0 && rows[current].original.isNotEmpty())
                File(rows[current].original).revealToUser();
        };
        message=forLayerB?"Audition both layers together. A stacked preset contributes its primary synth. Restore cancels the change.":
            padMode()? "Select a sample to map it to pad "+String(pad+1)+". Restore undoes the browsing session.":
            "Choose a sound to load it. Click its star to save a favorite. Double-click to keep it.";
        populate();
        if(!padMode()) {
            const bool fx=p.insert;
            const auto root=home().getChildFile(fx?"Insert":"Synth");
            scanner=std::thread([this,root,fx]{scan(root,fx);});
        }
    }
    ~Browser() override {
        stopScan=true;
        if(scanner.joinable()) scanner.join();
        cancelPendingUpdate();
        releasePreview();
        list.setModel(nullptr);
    }
    static void describe(Item& row,const Patch& patch) {
        const auto on=[&](const char* id) {
            auto it=patch.values.find(id);
            return it!=patch.values.end() && it->second>.009f;
        };
        row.studio=on("stLevel");
        row.rhythmic=on("rhDepth");
        row.spatial=on("chorus") && on("reverb") && on("delay");
        row.padSound=row.family.containsIgnoreCase("pad") || row.family=="Atmosphere"
            || row.family=="Skyline" || row.family=="Veil" || row.family=="Choir"
            || row.family=="Abbey Choir" || row.note.containsWholeWordIgnoreCase("pad");
        if(row.studio) row.search+=" recorded studio";
        if(row.rhythmic) row.search+=" rhythm";
        if(row.padSound) row.search+=" pad";
        if(on("chorus")) row.search+=" chorus";
        if(on("delay")) row.search+=" delay echo";
        if(on("reverb")) row.search+=" reverb";
        if(on("grLevel")) row.search+=" granular";
        if(on("rsLevel")) row.search+=" modeled";
    }
    // A 0.7.0 compatibility file may coexist with the new built-in program.
    // Keep the file under My presets. De-duplicate only matching rows from
    // that specific export path in mixed lists. Never remove or rewrite a file.
    static bool mirrors(const Patch& local,const Patch& original,const String& relative) {
        if(local.name!=original.name || local.values!=original.values ||
           local.description!=original.description || local.layerName!=original.layerName) return false;
        const auto shortName=String(original.name).fromFirstOccurrenceOf(" / ",false,false);
        if(relative.replaceCharacter('\\','/')!="Wildcards/"+String(original.section)+"/"+shortName+".json") return false;
        for(size_t i=0;i<original.waves.size();++i) {
            const auto& ref=original.waves[i];
            if(ref==local.waves[i]) continue;
            if(!stock::key(ref) || !String(local.waves[i]).replaceCharacter('\\','/')
                    .endsWithIgnoreCase("/Duet Originals/"+String(ref.substr(8)))) return false;
        }
        return true;
    }
    void scan(const File& root,bool fx) {
        std::map<std::string,const Patch*> bundled;
        if(!fx) for(const auto& entry:factory(false))
            if(entry.collection=="Wildcards") bundled.emplace(entry.name,&entry);
        for(const auto& entry:RangedDirectoryIterator(root,true,"*.json",File::findFiles,File::FollowSymlinks::no)) {
            if(stopScan) return;
            const auto file=entry.getFile();
            Patch patch;bool kind=false;String error;
            if(file.isSymbolicLink() || !readPatch(file,patch,kind,error) || kind!=fx) continue;
            if(forLayerB && !dualEligible(patch)) continue;
            const auto parent=file.getParentDirectory();
            const auto group=parent==root?String("Unfiled"):parent.getFileName();
            const auto path=file.getFullPathName();
            String name(patch.name);
            if(name.startsWith(group+" / ")) name=name.fromFirstOccurrenceOf(" / ",false,false);
            Item row{savedPreset,name,"My presets",group,String(patch.description),path,path};
            row.search=file.getRelativePathFrom(root).toLowerCase();
            if(auto it=bundled.find(patch.name);it!=bundled.end() &&
               mirrors(patch,*it->second,file.getRelativePathFrom(root))) {
                row.localCopy=true;
                row.cue=stock::auditionFor(patch.name);
            }
            row.sample=patch.values.count("osOn") && patch.values.at("osOn")>0;
            if(!fx && !row.sample) describe(row,patch);
            incoming.push_back(std::move(row));
        }
        std::sort(incoming.begin(),incoming.end(),[](const Item& a,const Item& b){
            return a.path.compareNatural(b.path)<0;
        });
        if(!stopScan) triggerAsyncUpdate();
    }
    void handleAsyncUpdate() override {
        if(scanner.joinable()) scanner.join();
        for(auto& row:incoming) add(std::move(row));
        incoming.clear();
        const auto id=source.getSelectedId();
        if(id==1 || (id>=6 && id<=10)) types(true);
        repaint();
    }
#ifdef DUET_CONSOLE
    using Timer::getTimerInterval;
    void waitForPacks() {
        if(scanner.joinable()) scanner.join();
        handleUpdateNowIfNeeded();
    }
#endif
    void add(Item entry) {
        if(padMode() && !entry.sample) return;
        if(padMode() && entry.program>=0 && entry.source=="Collections") return;
        entry.search+=" "+(entry.title+" "+entry.family+" "+entry.source+" "+entry.note).toLowerCase();
        if(entry.cue) entry.search+=" "+String(entry.cue->tags)+(entry.cue->picked?" featured picks":"");
        if(entry.source=="District" && entry.family=="Roll") entry.search+=" snare";
        entry.key=entry.program<0?entry.original:(p.insert?"FX ":"Synth ")+String(p.bank[entry.program].name);
        rows.push_back(std::move(entry));
    }
    void populate() {
        for(int i=0;i<int(p.bank.size());i++) {
            const auto& sound=p.bank[i];
            if(forLayerB && !dualEligible(sound)) continue;
            String name(sound.name);
            auto kind=name.upToFirstOccurrenceOf(" / ",false,false);
            const bool hasBank=!sound.collection.empty();
            const bool shot=sound.values.count("osOn") && sound.values.at("osOn")>0;
            String group=hasBank?String(sound.collection):p.insert?"Insert":shot?"One Shot":
                kind=="Carbon"?"Carbon":nocturne::member(sound)?"Nocturne":"Original synths";
            String section=hasBank?String(sound.section):kind;
            if((section==kind || group==kind) && name.contains(" / ")) name=name.fromFirstOccurrenceOf(" / ",false,false);
            Item row{i,name,group,section,String(sound.description),{}, {},shot};
            if(group=="Wildcards") row.cue=stock::auditionFor(sound.name);
            if(!p.insert && !shot) describe(row,sound);
            add(std::move(row));
        }
        if(!p.insert && !forLayerB) {
            auto lines=StringArray::fromLines(home().getChildFile("Sound Library.tsv").loadFileAsString());
            for(const auto& line:lines) {
                StringArray f; f.addTokens(line,"\t","");
                if(f.size()!=6 || !wavePath(f[4]) || !File::isAbsolutePath(f[5])) continue;
                const auto label=f[0]=="Sessions"?"Session audio":f[0];
                add({localAudio,f[2],label,f[1],f[3],f[4],f[5],true});
            }
        }
        StringArray groups;
        for(const auto& row:rows) groups.addIfNotAlreadyThere(row.source);
        source.addItem("All sources",1);
        if(!padMode()) source.addItem("My presets",6);
        if(!p.insert) {
            source.addItem("Built-in",2);
            if(!forLayerB) {
                source.addItem("Built-in hits",4);
                if(!padMode()) source.addItem("Built-in synths",5);
                source.addItem("D  /  All local",3);
            }
            if(!padMode()) {
                source.addSeparator();
                source.addItem("Pads + atmospheres",7);
                source.addItem("Studio layers",8);
                source.addItem("Rhythmic synths",9);
                source.addItem("Chorus + delay + verb",10);
                source.addItem("Wildcards picks",11);
            }
            source.addSeparator();
        }
        groups.sortNatural();source.addItemList(groups,20);
        std::stable_sort(rows.begin(),rows.end(),[](const Item& a,const Item& b) {
            auto priority=[](const String& x) {
                if(x=="Strike") return 0;
                if(x=="Spectra") return 1;
                if(x=="Sessions") return 3;
                if(x=="Vault picks") return 2;
                return 4;
            };
            return priority(a.source)<priority(b.source);
        });
        source.setSelectedId(1,dontSendNotification);
        types();
    }
    bool sourceMatches(const Item& r) const {
        if(r.localCopy && source.getSelectedId()!=6 && !liked.getToggleState()) return false;
        switch(source.getSelectedId()) {
            case 1:return true;
            case 2:return r.program>=0;
            case 3:return r.program==localAudio;
            case 4:return r.program>=0 && r.sample;
            case 5:return r.program>=0 && !r.sample;
            case 6:return r.program==savedPreset;
            case 7:return r.padSound;
            case 8:return r.studio;
            case 9:return r.rhythmic;
            case 10:return r.spatial;
            case 11:return r.program>=0 && r.cue && r.cue->picked;
            default:return r.source==source.getText();
        }
    }
    void types(bool preserve=false) {
        const auto previous=family.getText();
        StringArray options;
        for(const auto& r:rows) if(sourceMatches(r)) options.addIfNotAlreadyThere(r.family);
        options.sortNatural();
        family.clear(dontSendNotification);family.addItem("All types",1);
        family.addItemList(options,2);
        family.setSelectedId(preserve?options.indexOf(previous)+2:1,dontSendNotification);
        filter();
    }
    void filter() {
        StringArray tokens;tokens.addTokens(query.getText().trim().toLowerCase()," \t","");tokens.removeEmptyStrings();
        visible.clear();
        const auto wanted=family.getText();
        for(int i=0;i<int(rows.size());i++) {
            const auto& r=rows[i];
            if(!sourceMatches(r) || (family.getSelectedId()!=1 && r.family!=wanted)) continue;
            if(liked.getToggleState() && !favorites.contains(r.key)) continue;
            if(std::all_of(tokens.begin(),tokens.end(),[&](const String& s){return r.search.contains(s);}))
                visible.push_back(i);
        }
        list.deselectAllRows();list.updateContent();list.setVerticalPosition(0);
        repaint();list.repaint();
    }
    int getNumRows() override {return int(visible.size());}
    void paintListBoxItem(int row,Graphics& g,int width,int height,bool) override {
        if(!isPositiveAndBelow(row,getNumRows())) return;
        const auto& r=rows[visible[row]];
        const bool active=current==visible[row];
        const bool star=favorites.contains(r.key);
        if(active) box(g,{0,0,width-2,height-1},Colour(0xff323d50),4);
        else if(row%2==0) box(g,{0,0,width-2,height-1},card,4);
        g.setColour(star?apricot:Colour(0xff657388));
        Path mark;mark.addStar({21.f,height*.5f},5,4.1f,8.6f);g.fillPath(mark);
        const auto left=Justification::centredLeft;
        text(g,r.title,{44,0,381,height},16,active?apricot:light,true,left);
        text(g,r.family,{438,0,182,height},15,ice,false,left);
        text(g,r.source,{630,0,170,height},15,r.source=="Reference"?apricot:mint,false,left);
        text(g,r.program==localAudio?"Local file":r.sample?"One shot":p.insert?"Effect":"Preset",
            {810,0,118,height},14,secondary,false,Justification::centredRight);
    }
    void listBoxItemClicked(int n,const MouseEvent& e) override {
        if(!isPositiveAndBelow(n,getNumRows()))return;
        if(e.x<40) {
            const auto& row=rows[visible[n]];
            favorites=StringArray::fromLines(stars.loadFileAsString());
            favorites.removeEmptyStrings();
            if(favorites.contains(row.key)) favorites.removeString(row.key);
            else favorites.add(row.key);
            if(home().createDirectory().failed() || !stars.replaceWithText(favorites.joinIntoString("\n")))
                message="Could not save favorites.";
            if(liked.getToggleState()) filter();
            list.repaint();repaint();return;
        }
        audition(n);
    }
    void listBoxItemDoubleClicked(int n,const MouseEvent& e) override {
        if(isPositiveAndBelow(n,getNumRows()) && visible[n]==current && e.x>=40) finish(true);
    }
    void returnKeyPressed(int n) override {audition(n);}
    void selectedRowsChanged(int n) override {
        if(list.hasKeyboardFocus(true) && !ModifierKeys::getCurrentModifiers().isAnyMouseButtonDown()
             && isPositiveAndBelow(n,getNumRows()) && visible[n]!=current) audition(n);
    }
    bool keyPressed(const KeyPress& k) override {
        if(k==KeyPress::escapeKey) {finish(false);return true;}
        return false;
    }
    void releasePreview() {
        if(isTimerRunning()) {stopTimer();p.audition=-1;}
    }
    void timerCallback() override {releasePreview();}
    void finish(bool accept) {
        stopScan=true;
        releasePreview();
        if(!accept && current>=0) {p.panic=true;p.apply(start);p.shotPreview=false;p.padPreview=-1;}
        setVisible(false);
        if(onFinish) onFinish(accept && current>=0);
    }
    void audition(int n) {
        if(!isPositiveAndBelow(n,getNumRows())) return;
        const auto& item=rows[visible[n]];
        Patch patch;
        if(item.program>=0) patch=p.bank[item.program];
        else if(item.program==savedPreset) {
            String error;bool kind=false;
            if(!readPatch(File(item.path),patch,kind,error) || kind!=p.insert) {
                message=error.isEmpty()?"Wrong preset type. Reopen the library.":error;
                repaint();return;
            }
        } else {
            patch=oneShotPreset(externalShot);
            patch.waves[shotSlot]=item.path.toStdString();
            patch.name=("Local / "+item.title.substring(0,75)).toStdString();
            patch.description=(item.source+"   /   "+item.note).substring(0,290).toStdString();
            if(!File(item.path).existsAsFile() || !openWave(patch.waves[shotSlot])) {
                message="Missing or unreadable audio. Check the library drive.";repaint();return;
            }
        }
        // A saved file may have changed since the asynchronous scan.
        if(forLayerB && (!dualEligible(start) || !dualEligible(patch))) {
            message="Choose a melodic synth preset for each layer.";
            repaint();return;
        }
        releasePreview();
        p.panic=true;p.shotPreview=false;p.padPreview=-1;
        if(forLayerB) {
            // Every preview starts from the same A and shared post effects.
            auto target=start;
            dualLoad(target,patch);
            p.apply(target);
        } else if(padMode()) {
            auto kit=p.getPatch();
            kit.values["osOn"]=0;kit.values["power"]=0;
            if(!kit.values["kitMode"]) {kit.values["kitMode"]=2;kit.values["role"]=4;}
            kit.values[kitId(pad,"Sound")]=patch.values.at("osSample")==externalShot?userSound:patch.values.at("osSample");
            if(!patch.waves[shotSlot].empty())kit.waves[pad]=patch.waves[shotSlot];
            p.apply(kit);
        } else {
            // Loading a single hit should not erase a custom pad map.
            if(item.sample && item.program!=savedPreset) {
                for(const auto& s:specs()) if(s.page=="Kit" || s.page.rfind("Pad ",0)==0)
                    patch.values[s.id]=start.values.at(s.id);
                std::copy_n(start.waves.begin(),padCount,patch.waves.begin());
            }
            p.apply(patch,true,true);
            if(!p.insert) {
                const String name(patch.name);
                const float role=patch.values.count("role")?patch.values.at("role"):
                    (name.startsWith("Bass") || name.contains("808"))?1:
                    (name.startsWith("Lead") || name.contains("Neon"))?3:
                    (name.startsWith("Pad") || name.startsWith("Keys") || name.contains("Felt"))?0:2;
                p.change("role",role);
            }
        }
        current=visible[n];
        folder.setEnabled(item.program<0);
        message=(item.source=="Reference"?"STUDY ONLY     ":"")+item.note;
        if(play.getToggleState() && !p.insert) {
            if(padMode()) p.padPreview=pad;
            else if(item.sample) p.shotPreview=true;
            else if(item.cue && !forLayerB) {
                p.audition=item.cue->pitch;
                startTimer(item.cue->length);
            }
            else {
                auto v=p.values();
                p.audition=v["kitMode"]>0?int(v["pad01Note"]):v["role"]==4?36:
                    (v["role"]==1 && !v["cbOn"])?40:item.family=="Chord"?48:60;
                startTimer(v["rhDepth"]>0?1250:720);
            }
        }
        list.repaint();repaint();
    }
    void paint(Graphics& g) override {
        g.fillAll(base);
        auto left=Justification::centredLeft;
        text(g,forLayerB?"Choose synth B":padMode()?"Choose for pad "+String(pad+1):"Sound library",{24,9,253,40},26,light,true,left);
        text(g,String(getNumRows())+(getNumRows()==1?" sound":" sounds"),{278,10,174,39},16,mint,true,left);
        text(g,"NAME",{66,104,200,34},13,secondary,true,left);
        text(g,"TYPE",{460,104,150,34},13,secondary,true,left);
        text(g,"COLLECTION",{652,104,185,34},13,secondary,true,left);
        
        const auto name=visible.empty() && scanner.joinable()?String("Reading your saved presets..."):
            visible.empty()?String("No matches. Try All sources or a shorter search."):
            current>=0?rows[current].title:String(p.insert?"Hear changes on the input signal":"Audition with your keyboard");
        text(g,name,{25,478,850,27},17,apricot,true,left);
        g.setColour(secondary);g.setFont(face(15));
        g.drawFittedText(message,{25,504,848,54},Justification::centredLeft,3);
    }
};
}

