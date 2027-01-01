#pragma once
#include "Controls.h"

namespace duet {

// Viewing the page only attaches to the current patch. Loading a clean
// starting sound is a separate, explicit action owned by the editor.
struct CarbonPanel final : Component, private Timer {
    std::function<void()> onLoad;

    explicit CarbonPanel(Processor& processor) : p(processor) {
        toggle(source,"cbOn","Carbon off",{119,15,145,32},
               "Use the 808 and kick with your current Duet settings. Switch off to return to the synth.");
        source.onClick=[this]{
            if(p.param("kitMode").getValue()>0 || p.param("osOn").getValue()>0) {
                p.change("osOn",0);
                p.change("kitMode",0);
                p.change("cbOn",1);
            }
            if(source.getToggleState()) p.change("role",1);
            if(auto* parent=getParentComponent()) parent->repaint();
        };
        load.setButtonText("Load dry 808");
        load.setColour(TextButton::buttonColourId,Colour(0xff24423e));
        load.setColour(TextButton::textColourOffId,mint);
        load.setTooltip("Start from a clean 808 patch with no added texture, kick or Space effects.");
        load.setBounds(20,59,244,32);
        load.onClick=[this] {
            // The editor may rebuild this page when it changes the patch.
            auto action=onLoad;
            if (action) action();
        };
        addAndMakeVisible(load);
        fader(synth,"cbSynth","Synth layer",{107,103,157,32},ice,
              "Blend your original Duet oscillators with the 808. At zero the oscillators are silent while Carbon is on.");
        toggle(mono,"cbMono","Mono check",{20,147,244,32},
               "Fold the 808 and kick to mono before Duet effects. Switch off to hear the stereo layers again.");

        menu(bass,"cbBass","808",{394,15,206,32},
             "Select the original Carbon 808. Texture above the tab adds stereo harmonics.");
        menu(tune,"cbTune","Tuning",{394,59,206,32},
             "On MIDI note 60, Original plays the recording as made. Nearest C and Low C retune the 808.");
        fader(level,"cbLevel","Bass level",{390,103,210,32},mint,
              "Set the 808 level independently of the kick and synth.");
        toggle(gate,"cbGate","Gate",{304,147,66,32},
               "Off plays the full hit. On starts the release when you lift the key.");
        fader(release,"cbRelease","Release",{436,147,164,32},mint,
              "Set how long the hit fades after key release with Gate on.");

        menu(kick,"cbKick","Kick",{730,15,210,32},
             "Choose a kick to stack with the 808. Raise Kick level to hear it.");
        fader(kickLevel,"cbKickLevel","Kick level",{726,59,214,32},apricot,
              "Blend in the selected kick. Zero leaves the kick out.");
        fader(width,"cbKickWidth","Kick width",{726,103,214,32},apricot,
              "Spread the upper part of the kick across the stereo field while keeping its lows centered.");
        toggle(flip,"cbFlip","Flip polarity",{640,147,144,32},
               "Invert only the kick. Compare both positions if the kick and 808 lose weight together.");
        toggle(follow,"cbFollow","Follow pitch",{792,147,148,32},
               "Transpose the kick with the 808. Leave off to keep the kick at its recorded pitch.");

        refresh();
        startTimerHz(10);
    }

    ~CarbonPanel() override { stopTimer(); }

    void refresh() {
        // A host restore can set the parameters without notifying listeners.
        // Avoid recording a revision from the middle of a patch change.
        auto next=p.version.load();
        if (next & 1u) return;
        for (auto& a:buttons) a->sendInitialUpdate();
        for (auto& a:menus) a->sendInitialUpdate();
        for (auto& a:faders) a->sendInitialUpdate();
        revision=next;
        updateHints();
    }

    void paint(Graphics& g) override {
        box(g,getLocalBounds(),card,10);
        g.setColour(outline);
        for (int x:{284,620}) g.drawVerticalLine(x,16,206);

        auto label=[&](const String& name,int x,int y,int w,Colour colour=light) {
            text(g,name,{x,y,w,32},15,colour,true,Justification::centredLeft);
        };
        label("Source",20,15,95,ice);
        label("Synth layer",20,103,87);
        label("808",304,15,85,mint);
        label("Tuning",304,59,85);
        label("Bass level",304,103,85);
        label("Release",380,147,56,gate.getToggleState()?light:secondary);
        label("Kick",640,15,85,apricot);
        label("Kick level",640,59,85);
        label("Kick width",640,103,85);

        auto hint=[&](int x,int w,const String& value) {
            text(g,value,{x,185,w,25},14,secondary,false,Justification::centredLeft);
        };
        hint(20,244,source.getToggleState() ? "Space affects both layers." : "Enable Carbon to keep your effects.");
        hint(304,296,gate.getToggleState() ? "Release starts when you lift the key." : "One-shot. Turn on Gate for shorter notes.");
        hint(640,300,kickLevel.getValue()<=0 ? "Raise Kick level to hear the stack."
            : follow.getToggleState() ? "Kick pitch follows the 808." : "Kick pitch stays fixed across the keys.");
    }

private:
    Processor& p;
    TextButton load,source,mono,gate,flip,follow;
    ComboBox bass,tune,kick;
    Slider synth,level,release,kickLevel,width;
    // Attachments must be destroyed before the controls they observe.
    std::vector<std::unique_ptr<ButtonParameterAttachment>> buttons;
    std::vector<std::unique_ptr<ComboBoxParameterAttachment>> menus;
    std::vector<std::unique_ptr<SliderParameterAttachment>> faders;
    unsigned revision=0;
    int lastHints=-1;

    void toggle(TextButton& b,const char* id,const char* name,Rectangle<int> area,const char* help) {
        b.setButtonText(name);
        b.setClickingTogglesState(true);
        b.setBounds(area);
        b.setTooltip(help);
        addAndMakeVisible(b);
        buttons.push_back(std::make_unique<ButtonParameterAttachment>(p.param(id),b,nullptr));
    }

    void menu(ComboBox& boxToFill,const char* id,const char* name,Rectangle<int> area,const char* help) {
        auto& param=p.param(id);
        boxToFill.setName(name);
        boxToFill.addItemList(param.getAllValueStrings(),1);
        boxToFill.setBounds(area);
        boxToFill.setTooltip(help);
        addAndMakeVisible(boxToFill);
        menus.push_back(std::make_unique<ComboBoxParameterAttachment>(param,boxToFill,nullptr));
    }

    void fader(Slider& s,const char* id,const char* name,Rectangle<int> area,Colour colour,const char* help) {
        s.setName(name);
        s.setSliderStyle(Slider::LinearHorizontal);
        s.setTextBoxStyle(Slider::TextBoxRight,false,&s==&release?62:53,26);
        s.setColour(Slider::thumbColourId,colour);
        s.setColour(Slider::trackColourId,colour.darker(.4f));
        s.setColour(Slider::backgroundColourId,outline);
        s.setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        s.setColour(Slider::textBoxTextColourId,colour);
        s.setBounds(area);
        s.setTooltip(help);
        addAndMakeVisible(s);
        faders.push_back(std::make_unique<SliderParameterAttachment>(p.param(id),s,nullptr));
        const auto* spec=findSpec(id);
        s.textFromValueFunction=[spec](double v) { return display(*spec,float(v)); };
        s.valueFromTextFunction=[spec](String value) {
            const auto n=value.getDoubleValue();
            if (spec->hi==1 && value.contains("%")) return n/100.;
            if (spec->unit=="ms" && value.endsWithIgnoreCase(" s")) return n*1000.;
            return n;
        };
        s.updateText();
    }

    void updateHints() {
        const int hints=(source.getToggleState()?1:0) | (gate.getToggleState()?2:0)
            | (follow.getToggleState()?4:0) | (kickLevel.getValue()>0?8:0);
        if (lastHints==hints) return;
        lastHints=hints;
        source.setButtonText(source.getToggleState()?"Carbon on":"Carbon off");
        release.setAlpha(gate.getToggleState()?1.f:.62f);
        repaint();
    }

    void timerCallback() override {
        if (!isShowing()) return;
        if (p.version.load()!=revision) refresh();
        else updateHints();
    }
};
}
