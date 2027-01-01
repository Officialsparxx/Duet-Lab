#pragma once
#include "Controls.h"

namespace duet {

// The grid follows the host's pad selection. Only the four faders and two
// menus on the right are rebound when another pad becomes active.
struct KitPanel final : Component, private Timer {
    std::function<void(int)> onFile,onFind;
    std::function<void(int)> onModeChange;

    explicit KitPanel(Processor& proc) : p(proc),selection(p.param("kitPad")) {
        for (int i=0;i<count;++i) {
            auto& pad=pads[i];
            pad.index=i;
            pad.soundParam=&p.param(kitId(i,"Sound"));
            pad.noteParam=&p.param(kitId(i,"Note"));
            pad.setBounds(14+(i%4)*108,14+(i/4)*50,102,44);
            pad.onClick=[this,i] {
                cancelLearn();
                p.change("kitPad",float(i+1));
                select(i);
                pads[i].flash();
                p.padPreview.store(i);
            };
            addAndMakeVisible(pad);
        }

        auto& source=p.param("kitMode");
        menu(mode,source,"Mode",{526,12,107,31},
             "Off returns to your previous instrument. Single plays one pad across the keyboard. Kit uses the pad mappings.");
        // Only a direct user choice can request a change to Compose. A host
        // update or preset recall updates the menu silently.
        modeLink=std::make_unique<ParameterAttachment>(source,[this](float value) {
            mode.setSelectedItemIndex(roundToInt(value),dontSendNotification);
        });
        mode.onChange=[this] {
            const int m=mode.getSelectedItemIndex();
            if (m<0 || m==read(p.param("kitMode"))) return;
            modeLink->setValueAsCompleteGesture(float(m));
            auto action=onModeChange;
            if (action) action(m);
        };
        menu(sound,*pads[0].soundParam,"Sound",{526,51,214,31},
             "Choose a sound for this pad. Empty silences the pad. Custom WAV uses the file loaded on this pad.");
        sound.onChange=[this] {
            const int item=sound.getSelectedItemIndex();
            if(active<0 || item<0) return;
            cancelLearn();
            if(item==userSound && p.strikeIndex(active)>=0) {
                auto action=onFile;
                updateGrid(true);
                if(action) action(active);
                return;
            }
            p.change(kitId(active,"Sound"),float(item));
            updateGrid(true);
        };
        findSound.setButtonText("Find");
        findSound.setTooltip("Search all drums and local samples for the selected pad.");
        findSound.setBounds(747,51,78,31);
        findSound.setColour(TextButton::textColourOffId,apricot);
        findSound.onClick=[this] {cancelLearn();if(onFind) onFind(selectedPad());};
        addAndMakeVisible(findSound);
        menu(choke,p.param(kitId(0,"Choke")),"Choke",{859,90,85,31},
             "Pads in a shared choke group cut each other off. Try it on open and closed hats.");

        load.setButtonText("Load WAV");
        load.setBounds(834,51,110,31);
        load.setColour(TextButton::textColourOffId,mint);
        load.setTooltip("Choose a mono or stereo WAV up to 12 seconds long, or drop a file onto a pad.");
        load.onClick=[this] {
            cancelLearn();
            auto action=onFile;
            if (action) action(selectedPad());
        };
        addAndMakeVisible(load);
        learn.setButtonText("MIDI Learn");
        learn.setBounds(672,90,112,31);
        learn.setTooltip("Play a MIDI note to map this pad. Assign the same note to several pads to layer them.");
        learn.onClick=[this] {
            if (learning) { cancelLearn(); return; }
            // The processor captures only the first key after arming.
            p.learnMidi.store(-1);
            learning=true;
            learn.setToggleState(true,dontSendNotification);
            learn.setButtonText("Cancel");
            updateHint();
        };
        addAndMakeVisible(learn);

        fader(note,"MIDI note",{526,90,137,31},apricot,40,
              "MIDI note number in Kit mode. Type a value from 0 to 127 or use MIDI Learn.");
        fader(tune,"Tune",{466,150,155,30},ice,53,
              "Transpose this pad by up to two octaves in semitone steps.");
        fader(level,"Level",{627,150,155,30},mint,53,
              "Set the pad volume. Leave headroom when several pads share a key.");
        fader(pan,"Pan",{788,150,156,30},apricot,53,
              "Negative values move left. Zero centers the pad. Positive values move right.");

        lastMidi=p.lastMidi.load();
        refresh();
        startTimerHz(30);
    }

    ~KitPanel() override {
        stopTimer();
        if (learning) p.learnMidi.store(-2);
    }

    int selectedPad() const { return jlimit(0,count-1,read(selection)-1); }
    int padAt(Point<int> local) const {
        for (const auto& pad:pads) if (pad.getBounds().contains(local)) return pad.index;
        return selectedPad();
    }

    void refresh() {
        auto next=p.version.load();
        if (next&1u) return;
        if (next!=revision) cancelLearn();
        modeLink->sendInitialUpdate();
        select(selectedPad(),true);
        revision=next;
    }

    void paint(Graphics& g) override {
        box(g,getLocalBounds(),card,10);
        g.setColour(outline);
        g.drawVerticalLine(454,14,208);
        g.drawHorizontalLine(186,470,944);
        auto label=[&](String value,int x,int y,int w,Colour colour=light) {
            text(g,value,{x,y,w,31},15,colour,true,Justification::centredLeft);
        };
        label("Mode",470,12,55,ice);
        const auto m=mode.getSelectedItemIndex();
        const char* help=m==1 ? "Chromatic. At Tune 0, MIDI 60 plays the original pitch."
            : m==2 ? "Each MIDI note plays its mapped pads."
                   : "Preview pads here. Choose Single or Kit for MIDI.";
        text(g,help,{644,12,300,31},14,secondary,false,Justification::centredLeft);
        label("Pad "+number(active),470,51,55,mint);
        label("MIDI",470,90,55);
        label("Choke",797,90,60);
        label("Tune",470,124,150);
        label("Level",631,124,150);
        label("Pan",792,124,150);
        text(g,hint,{470,189,474,26},14,hintColour,false,Justification::centredLeft);
    }

private:
    static constexpr int count=padCount;
    static String number(int i) { return String(i+1).paddedLeft('0',2); }
    static int read(const RangedAudioParameter& param) {
        return roundToInt(param.convertFrom0to1(param.getValue()));
    }

    struct Pad final : TextButton {
        RangedAudioParameter *soundParam=nullptr,*noteParam=nullptr;
        int index=0, note=-1, sound=-1, lit=0;
        String name,custom;
        bool selected=false;
        void flash() { lit=4; repaint(); }
        void paintButton(Graphics& g,bool hover,bool pressed) override {
            const bool bright=lit>0 || pressed || selected;
            const auto fill=(lit || pressed)?mint:selected?apricot:hover?outline.brighter(.15f):base;
            const auto colour=bright?base:light;
            box(g,getLocalBounds(),fill,6);
            const auto small=bright?base.withAlpha(.82f):secondary;
            duet::text(g,number(index),{8,2,25,17},12,small,true,Justification::centredLeft);
            duet::text(g,"MIDI "+String(note),{33,2,61,17},12,small,true,Justification::centredRight);
            duet::text(g,name,{8,17,86,24},15,colour,true,Justification::centredLeft);
        }
    };

    Processor& p;
    RangedAudioParameter& selection;
    std::array<Pad,count> pads;
    ComboBox mode,sound,choke;
    TextButton load,learn,findSound;
    Slider note,tune,level,pan;
    std::unique_ptr<ParameterAttachment> modeLink;
    std::unique_ptr<ComboBoxParameterAttachment> chokeLink;
    std::unique_ptr<SliderParameterAttachment> noteLink,tuneLink,levelLink,panLink;
    String hint;
    Colour hintColour=secondary;
    int active=-1, lastMidi=-1, lastMode=-1, lastChoke=-1, ticks=0;
    bool learning=false;
    unsigned revision=0;

    void menu(ComboBox& c,RangedAudioParameter& param,const char* name,Rectangle<int> area,const char* help) {
        c.setName(name);
        c.addItemList(param.getAllValueStrings(),1);
        c.setBounds(area);
        c.setTooltip(help);
        addAndMakeVisible(c);
    }
    void fader(Slider& s,const char* name,Rectangle<int> area,Colour colour,int textWidth,const char* help) {
        s.setName(name);
        s.setSliderStyle(Slider::LinearHorizontal);
        s.setTextBoxStyle(Slider::TextBoxRight,false,textWidth,26);
        s.setColour(Slider::thumbColourId,colour);
        s.setColour(Slider::trackColourId,colour.darker(.4f));
        s.setColour(Slider::backgroundColourId,outline);
        s.setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        s.setColour(Slider::textBoxTextColourId,colour);
        s.setBounds(area);
        s.setTooltip(help);
        addAndMakeVisible(s);
    }
    void bind(std::unique_ptr<SliderParameterAttachment>& link,Slider& s,const char* key,const char* unit) {
        s.hideTextBox(true);
        link.reset();
        link=std::make_unique<SliderParameterAttachment>(p.param(kitId(active,key)),s,nullptr);
        s.textFromValueFunction=[unit](double v) { return String(roundToInt(v))+unit; };
        s.valueFromTextFunction=[](String t) { return t.getDoubleValue(); };
        s.updateText();
    }
    void select(int index,bool force=false) {
        if (active!=index) {
            cancelLearn();
            active=index;
            // Detach the previous pad before the new attachments send their
            // initial updates, otherwise selection could edit the old pad.
            sound.hidePopup();
            choke.hidePopup();
            chokeLink.reset();
            chokeLink=std::make_unique<ComboBoxParameterAttachment>(p.param(kitId(index,"Choke")),choke,nullptr);
            bind(noteLink,note,"Note","");
            bind(tuneLink,tune,"Tune"," st");
            bind(levelLink,level,"Level","%");
            bind(panLink,pan,"Pan","%");
            repaint();
        } else if (force) {
            chokeLink->sendInitialUpdate();
            for (auto* a:{noteLink.get(),tuneLink.get(),levelLink.get(),panLink.get()}) a->sendInitialUpdate();
        }
        updateGrid(force);
    }
    void updateGrid(bool force) {
        bool changed=force;
        const int customIndex=userSound;
        for (auto& pad:pads) {
            const int key=read(*pad.noteParam);
            int item=read(*pad.soundParam);
            if(item==userSound) item+=1+p.strikeIndex(pad.index);
            const bool chosen=pad.index==active;
            if(chosen) {
                if(item>userSound) {
                    auto name=String(sessions::library[item-userSound-1].name);
                    if(sound.getText()!=name) sound.setText(name,dontSendNotification);
                } else if(force || item!=sound.getSelectedItemIndex())
                    sound.setSelectedItemIndex(item,dontSendNotification);
            }
            bool dirty=pad.note!=key || pad.sound!=item || pad.selected!=chosen;
            if (item==customIndex && (dirty || force || ticks%12==0)) {
                auto filename=p.customName(pad.index);
                dirty=dirty || pad.custom!=filename;
                pad.custom=filename;
            }
            if (!dirty) continue;
            pad.note=key;
            pad.sound=item;
            pad.selected=chosen;
            auto full=item>userSound?String(sessions::library[item-userSound-1].name):sound.getItemText(item);
            if (item==customIndex) {
                if (pad.custom.isNotEmpty()) full=pad.custom;
                pad.name=full.upToLastOccurrenceOf(".",false,false);
            } else {
                // The factory entries begin with a four-character code and space.
                pad.name=item!=emptySound ? full.substring(5) : full;
            }
            if (pad.name.length()>13) pad.name=pad.name.substring(0,12)+String::fromUTF8("…");
            const auto info="Pad "+number(pad.index)+"   /   "+full+"   /   MIDI "+String(key);
            pad.setName(info);
            pad.setTooltip(info);
            pad.repaint();
            changed=true;
        }
        if (lastMode!=mode.getSelectedItemIndex() || lastChoke!=choke.getSelectedItemIndex()) {
            lastMode=mode.getSelectedItemIndex();
            lastChoke=choke.getSelectedItemIndex();
            changed=true;
        }
        if (changed) updateHint();
    }
    void updateHint() {
        if (active<0) return;
        const auto& pad=pads[active];
        hintColour=secondary;
        if (learning) {
            hintColour=mint;
            hint="Play a MIDI key to map pad "+number(active)+". Click Cancel to stop learning.";
        } else if (pad.sound==emptySound) {
            hint="This pad is empty. Choose a sound or load a WAV.";
        } else if (pad.sound==userSound && pad.custom.isEmpty()) {
            hint="Load a WAV or drop a file onto this pad.";
        } else {
            StringArray shared;
            for (const auto& other:pads)
                if (other.index!=active && other.note==pad.note && other.sound!=emptySound
                    && (other.sound!=userSound || other.custom.isNotEmpty())) shared.add(number(other.index));
            if (!shared.isEmpty()) {
                hintColour=apricot;
                const auto with=shared.size()>3 ? String(shared.size())+" other pads"
                    : (shared.size()==1 ? "pad " : "pads ")+shared.joinIntoString(", ");
                hint="MIDI "+String(pad.note)+" also maps to "+with+". Use Choke Off to stack.";
            } else if (pad.sound==userSound) {
                hint="WAV   /   "+pad.custom;
            } else if (choke.getSelectedItemIndex()>0) {
                hint="Pads in choke group "+choke.getText()+" cut each other off.";
            } else {
                hint="Use MIDI Learn to remap a pad. Share a note to stack sounds in Kit mode.";
            }
        }
        repaint();
    }
    void cancelLearn() {
        if (!learning) return;
        p.learnMidi.store(-2);
        learning=false;
        learn.setToggleState(false,dontSendNotification);
        learn.setButtonText("MIDI Learn");
        updateHint();
    }
    void timerCallback() override {
        if (!isShowing()) return;
        ++ticks;
        if (p.version.load()!=revision || active<0) refresh();
        else select(selectedPad());
        if (active<0 || revision!=p.version.load()) return;
        for (auto& pad:pads) if (pad.lit>0 && --pad.lit==0) pad.repaint();
        if (learning) {
            const int captured=p.learnMidi.load();
            if (captured>=0 && captured<=127) {
                cancelLearn();
                p.change(kitId(active,"Note"),float(captured));
                updateGrid(false);
                pads[active].flash();
            }
        }
        const int incoming=p.lastMidi.load();
        if (incoming==-1 || incoming==lastMidi) return;
        lastMidi=incoming;
        const int key=incoming&127;
        if (lastMode==1) pads[active].flash();
        if (lastMode==2)
            for (auto& pad:pads) if (pad.note==key) pad.flash();
    }
};
}
