#pragma once
#include "Controls.h"
#include "Pulse.h"

namespace duet {

struct RhythmPanel final : Component, private Timer {
    explicit RhythmPanel(Processor& processor) : p(processor) {
        static_assert(std::size(pulse::patterns)==std::size(pulse::names));
        for(int i=0;i<16;++i) {
            levels[i]=std::make_unique<ParameterAttachment>(p.param(pulse::steps[i]),[this,i](float n) {
                values[i]=roundToInt(n);
                detectPattern();
                repaint();
            });
        }
        menu(pattern,"Pattern",{16,13,148,32},"Load a shape. The other rhythm settings stay the same.");
        pattern.setTextWhenNothingSelected("Custom");
        for(int i=0;i<int(std::size(pulse::names));++i) pattern.addItem(pulse::names[i],i+1);
        pattern.onChange=[this] {
            const int index=pattern.getSelectedItemIndex();
            if(index>=0) write(pulse::patterns[index],16);
        };
        button(earlier,"<",{171,13,34,32},"Rotate the active steps one place left.",[this]{transform(1);});
        button(later,">",{209,13,34,32},"Rotate the active steps one place right.",[this]{transform(-1);});
        button(flip,"Flip",{250,13,62,32},"Reverse the order of the active steps.",[this]{transform(0);});
        button(amplitude,"Amp off",{319,13,83,32},
               "Toggle amplitude pulsing. Rhythm still works as a Matrix source when Depth is zero.",[this] {
            if(depth.getValue()>0) {
                remembered=float(depth.getValue());
                p.change("rhDepth",0);
            } else p.change("rhDepth",remembered);
        });

        menu(rate,"Division",{636,32,130,30},"Musical duration per step. T is triplet and D is dotted.");
        menu(restart,"Restart",{778,32,166,30},"Follow the timeline or restart the pattern on each note.");
        link(rate,"rhRate");
        link(restart,"rhSync");
        fader(depth,"rhDepth",72,apricot,"Amount of the shape applied to volume. Set to zero for Matrix use alone.");
        fader(length,"rhLength",101,ice,"Loop the first 1 to 16 steps. Hidden levels are kept.");
        fader(swing,"rhSwing",130,ice,"Delay alternating steps without changing the tempo.");
        fader(gate,"rhGate",159,mint,"How long each step stays open, as a percentage of its duration.");
        fader(smooth,"rhSmooth",188,mint,"Round each transition. Raise this for pads and gentle swells.");
        depth.onValueChange=[this]{syncDepth();};
        length.onValueChange=[this]{repaint();};
        refresh();
        startTimerHz(30);
    }
    ~RhythmPanel() override {
        stopTimer();
        finish();
    }

    void refresh() {
        const auto version=p.version.load();
        if(version&1u) return;
        for(auto& s:sliders) s->sendInitialUpdate();
        for(auto& s:menus) s->sendInitialUpdate();
        for(auto& step:levels) step->sendInitialUpdate();
        syncDepth();
        detectPattern();
        revision=version;
        repaint();
    }

    void paint(Graphics& g) override {
        box(g,getLocalBounds(),card,10);
        g.setColour(outline);
        g.drawVerticalLine(621,14,208);
        text(g,"Division",{636,8,130,21},15,ice,true,Justification::centredLeft);
        text(g,"Restart",{778,8,166,21},15,ice,true,Justification::centredLeft);
        for(int i=0;i<5;++i)
            text(g,slidersInOrder[i]->getName(),{636,72+29*i,79,26},15,light,true,Justification::centredLeft);

        const auto hint=hover<0 ? String("Drag to draw. Right-drag to clear.")
            : "Step "+String(hover+1)+"    /    "+String(values[hover])+"%";
        text(g,hint,{407,13,199,32},14,hover<0?secondary:light,hover>=0,Justification::centredRight);
        box(g,graph,base,7);
        const int count=stepCount();
        for(int i=0;i<16;++i) {
            const int x=graph.getX()+i*column;
            const bool enabled=i<count;
            const bool playing=i==current && enabled;
            const bool accent=(i&3)==0;
            const auto colour=playing?apricot:enabled?(accent?mint:ice):outline;
            if(accent && i) {
                g.setColour(outline);
                g.drawVerticalLine(x,61,181);
            }
            if(playing || i==hover)
                box(g,{x+2,59,column-4,124},colour.withAlpha(.14f),4);
            g.setColour(outline);
            for(int j=0;j<4;++j)
                g.drawHorizontalLine(bottom-barHeight*j/4,float(x+5),float(x+column-5));
            const int h=roundToInt(barHeight*.01f*values[i]);
            if(h>0) box(g,{x+5,bottom-h,column-10,h},colour,jmin(3.f,.45f*h));
            else if(enabled) box(g,{x+5,bottom-2,column-10,2},colour.withAlpha(.5f),1);
            text(g,String(i+1),{x,183,column,25},14,playing?apricot:enabled?(accent?mint:secondary):secondary.darker(.68f),true);
        }
    }

    void mouseMove(const MouseEvent& e) override {
        setHover(graph.contains(e.getPosition())?indexAt(e.x):-1);
    }
    void mouseExit(const MouseEvent&) override { if(previous<0) setHover(-1); }
    void mouseDown(const MouseEvent& e) override {
        if(!graph.contains(e.getPosition())) return;
        erase=e.mods.isRightButtonDown();
        draw(e);
    }
    void mouseDrag(const MouseEvent& e) override { if(previous>=0) draw(e); }
    void mouseUp(const MouseEvent& e) override { finish(); mouseMove(e); }

private:
    static constexpr int column=37,bottom=179,barHeight=116;
    const Rectangle<int> graph{14,54,16*column,155};
    Processor& p;
    ComboBox pattern,rate,restart;
    TextButton earlier,later,flip,amplitude;
    Slider depth,length,swing,gate,smooth;
    Slider* const slidersInOrder[5]={&depth,&length,&swing,&gate,&smooth};
    std::vector<std::unique_ptr<SliderParameterAttachment>> sliders;
    std::vector<std::unique_ptr<ComboBoxParameterAttachment>> menus;
    std::array<std::unique_ptr<ParameterAttachment>,16> levels;
    std::array<int,16> values{};
    std::array<bool,16> touched{};
    int hover=-1,previous=-1,current=-1;
    bool erase=false;
    unsigned revision=0;
    float remembered=.8f;

    int stepCount() const { return jlimit(1,16,roundToInt(length.getValue())); }
    int indexAt(int x) const { return jlimit(0,15,(x-graph.getX())/column); }
    void setHover(int step) {
        if(hover==step) return;
        hover=step;
        setMouseCursor(step<0?MouseCursor::NormalCursor:MouseCursor::CrosshairCursor);
        repaint();
    }
    void draw(const MouseEvent& e) {
        const int next=indexAt(e.x);
        setHover(next);
        int target=erase?0:jlimit(0,100,roundToInt((bottom-e.y)*100.f/barHeight));
        if(e.mods.isShiftDown()) target=25*roundToInt(target/25.f);
        const int origin=previous<0?next:previous;
        const int n=std::max(1,std::abs(next-origin));
        const int start=values[origin];
        // Fill any skipped columns on fast drags. Keep a single host gesture
        // per touched parameter even when a drag doubles back.
        for(int k=1;k<=n;++k) {
            const int i=origin+(next-origin)*k/n;
            int value=roundToInt(start+(target-start)*float(k)/n);
            if(e.mods.isShiftDown()) value=25*roundToInt(value/25.f);
            if(values[i]==value) continue;
            if(!touched[i]) { levels[i]->beginGesture(); touched[i]=true; }
            levels[i]->setValueAsPartOfGesture(float(value));
        }
        previous=next;
    }
    void finish() {
        for(int i=0;i<16;++i) if(touched[i]) {
            levels[i]->endGesture();
            touched[i]=false;
        }
        previous=-1;
    }
    void detectPattern() {
        int id=0;
        for(int i=0;i<int(std::size(pulse::patterns));++i)
            if(std::equal(values.begin(),values.end(),pulse::patterns[i])) { id=i+1;break; }
        pattern.setSelectedId(id,dontSendNotification);
    }
    void write(const int* steps,int n) {
        finish();
        for(int i=0;i<n;++i)
            if(values[i]!=steps[i]) levels[i]->setValueAsCompleteGesture(float(steps[i]));
        detectPattern();
    }
    void transform(int shift) {
        const int n=stepCount();
        int result[16]{};
        for(int i=0;i<n;++i) result[i]=values[shift==0?n-1-i:(i+shift+n)%n];
        write(result,n);
    }
    void syncDepth() {
        const bool on=depth.getValue()>0;
        amplitude.setButtonText(on?"Amp on":"Amp off");
        amplitude.setToggleState(on,dontSendNotification);
    }
    void menu(ComboBox& box,const char* title,Rectangle<int> bounds,const char* tip) {
        box.setBounds(bounds);
        box.setName(title);
        box.setTooltip(tip);
        addAndMakeVisible(box);
    }
    void link(ComboBox& box,const char* key) {
        auto& parameter=p.param(key);
        box.addItemList(parameter.getAllValueStrings(),1);
        menus.push_back(std::make_unique<ComboBoxParameterAttachment>(parameter,box,nullptr));
    }
    void button(TextButton& button,const char* title,Rectangle<int> bounds,const char* tip,std::function<void()> fn) {
        button.setBounds(bounds);
        button.setButtonText(title);
        button.setTooltip(tip);
        button.onClick=std::move(fn);
        addAndMakeVisible(button);
    }
    void fader(Slider& slider,const char* key,int y,Colour colour,const char* tip) {
        const auto* spec=findSpec(key);
        slider.setBounds(705,y,239,26);
        slider.setName(spec->label);
        slider.setTooltip(tip);
        slider.setSliderStyle(Slider::LinearHorizontal);
        slider.setTextBoxStyle(Slider::TextBoxRight,false,60,25);
        slider.setColour(Slider::trackColourId,colour.darker(.4f));
        slider.setColour(Slider::thumbColourId,colour);
        slider.setColour(Slider::backgroundColourId,outline);
        slider.setColour(Slider::textBoxTextColourId,colour);
        slider.setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        sliders.push_back(std::make_unique<SliderParameterAttachment>(p.param(key),slider,nullptr));
        slider.textFromValueFunction=[spec](double value){return display(*spec,float(value));};
        slider.valueFromTextFunction=[spec](String value){
            double n=value.getDoubleValue();
            return spec->hi==1 && (value.contains("%") || n>1)?n*.01:n;
        };
        slider.updateText();
        addAndMakeVisible(slider);
    }
    void timerCallback() override {
        if(!isShowing()) return;
        if(p.version.load()!=revision) refresh();
        const int position=p.rhStep.load();
        if(position!=current) {current=position; repaint(graph);}
    }
};
}
