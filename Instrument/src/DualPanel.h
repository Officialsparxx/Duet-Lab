#pragma once
#include "Controls.h"

namespace duet {
// Both rows stay attached to the same host parameter IDs while the user
// browses, exchanges layers or automates their envelopes.
struct DualPanel final : Component {
    TextButton copy,exchange,browse,toggle;
    std::array<std::unique_ptr<Control>,10> knobs;
    std::array<String,2> names;
    std::unique_ptr<ParameterAttachment> enabled;
    bool available=false;

    explicit DualPanel(Processor& p) {
        auto button=[this](TextButton& b,const String& title,int x,int y,int w,const String& tip) {
            addAndMakeVisible(b);
            b.setBounds(x,y,w,31);
            b.setButtonText(title);
            b.setTooltip(tip);
        };
        button(copy,"Copy A to B",16,62,112,"Replace B with the primary synth. The top Swap button restores both layers.");
        button(exchange,"Exchange",134,62,106,"Exchange A and B to edit the other voice on the main synth pages.");
        button(browse,"Browse B",16,170,112,"Audition a second synth with the current one. Both share Space and Output.");
        button(toggle,"Stack off",134,170,106,"When off, A plays at its original level and B is bypassed.");
        browse.setColour(TextButton::textColourOffId,ice);
        const char* ids[]={"dualA","attack","decay","sustain","release",
                           "dualB","b_attack","b_decay","b_sustain","b_release"};
        const char* titles[]={"Level","Attack","Decay","Sustain","Release"};
        for(int i=0;i<10;++i) {
            auto& c=knobs[i];
            c=std::make_unique<Control>(p,ids[i],i<5?apricot:ice);
            addAndMakeVisible(*c);
            c->title=titles[i%5];
            c->setBounds(254+101*(i%5),6+(i/5)*109,101,100);
            c->dial.setName(String(i<5?"Synth A ":"Synth B ")+c->title);
            if(i%5==0) c->dial.setTooltip("Layer level before shared effects. Used only while Stack is on.");
            else {
                c->dial.setTooltip(guide(knobs[i%5]->spec));
                c->dial.onValueChange=[this]{repaint(770,0,190,222);};
            }
        }
        enabled=std::make_unique<ParameterAttachment>(p.param("dualOn"),[this](float v) {
            const bool on=v>.5f;
            toggle.setToggleState(on,dontSendNotification);
            toggle.setButtonText(on?"Stack on":"Stack off");
            updateControls();
        });
        refresh(p.getPatch());
    }

    void refresh(const Patch& patch) {
        available=dualEligible(patch);
        names[0]=String(patch.name);
        names[1]=patch.layerName.empty()?String("Default synth"):String(patch.layerName);
        for(auto& k:knobs) k->refresh();
        enabled->sendInitialUpdate();
        updateControls();
    }
    void updateControls() {
        const bool on=toggle.getToggleState();
        for(int i=0;i<10;++i) {
            const bool active=available && (on || (i>0 && i<5));
            knobs[i]->setEnabled(active);
            knobs[i]->setAlpha(active?1.f:.4f);
        }
        for(auto* b:{&copy,&exchange,&browse,&toggle}) {
            const bool active=available && (b!=&exchange || on);
            b->setEnabled(active);
            b->setAlpha(active?1.f:.4f);
        }
        repaint();
    }
    void paint(Graphics& g) override {
        box(g,getLocalBounds(),card,10);
        g.setColour(outline);
        g.drawHorizontalLine(111,16,944);
        g.drawVerticalLine(250,14,208);
        g.drawVerticalLine(763,14,208);
        for(int row=0;row<2;++row) {
            const int top=row*109;
            auto colour=row?ice:apricot;
            box(g,{16,top+19,32,30},colour,6);
            text(g,row?"B":"A",{16,top+19,32,30},18,base,true);
            text(g,names[row],{57,top+13,182,41},15,light,true,Justification::centredLeft);
            envelope(g,row,colour.withAlpha(available && (!row || toggle.getToggleState())?1.f:.4f));
        }
    }
    void envelope(Graphics& g,int row,Colour colour) const {
        const int y=17+row*109;
        box(g,{777,y,168,79},base,6);
        const float top=float(y+10), bottom=top+57;
        g.setColour(outline);
        for(int i=0;i<3;++i) g.drawHorizontalLine(y+10+28*i,787,935);
        // Compress the time scale to keep short attacks visible on a small graph.
        auto value=[&](int i){return float(knobs[row*5+i]->dial.getValue());};
        const float a=3+std::sqrt(value(1)),d=3+std::sqrt(value(2)),r=3+std::sqrt(value(4));
        const float scale=117/(a+d+r), sustain=bottom-57*value(3);
        const float peak=787+a*scale,hold=peak+d*scale,release=hold+31;
        Path path;
        path.startNewSubPath(787,bottom);
        path.lineTo(peak,top);
        path.quadraticTo(peak+d*scale*.2f,sustain,hold,sustain);
        path.lineTo(release,sustain);
        path.quadraticTo(release+r*scale*.15f,bottom,935,bottom);
        g.setColour(colour);
        g.strokePath(path,PathStrokeType(2,PathStrokeType::curved,PathStrokeType::rounded));
        path.closeSubPath();
        g.setColour(colour.withMultipliedAlpha(.14f));g.fillPath(path);
    }
};
}
