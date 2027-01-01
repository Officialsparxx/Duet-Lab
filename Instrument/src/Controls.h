#pragma once
#include "Processor.h"
#include "Guide.h"

namespace duet {
const Colour base(0xff11151c), card(0xff1c222c), light(0xffeff2f5), secondary(0xffacb8c8),
    outline(0xff303946), apricot(0xffffa773), mint(0xff6ee0c2), ice(0xffa9b8ff);

inline Font face(float size,bool bold=false) {
    return Font(FontOptions("Segoe UI",size,bold?Font::bold:Font::plain));
}
inline void text(Graphics& g,String str,Rectangle<int> box,float size,Colour c=light,
                 bool bold=false,Justification align=Justification::centred) {
    g.setFont(face(size,bold));g.setColour(c);
    g.drawFittedText(str,box,align,1,.82f);
}
inline void box(Graphics& g,Rectangle<int> b,Colour c,float radius=8.f) {
    g.setColour(c);g.fillRoundedRectangle(b.toFloat(),radius);
}

struct Skin final : LookAndFeel_V4 {
    Colour accent;
    explicit Skin(bool fx):accent(fx?mint:apricot) {
        setColour(PopupMenu::backgroundColourId,card);
        setColour(PopupMenu::textColourId,light);
        setColour(PopupMenu::highlightedBackgroundColourId,accent);
        setColour(PopupMenu::highlightedTextColourId,base);
        setColour(TextButton::buttonColourId,outline);
        setColour(TextButton::textColourOffId,light);
        setColour(ComboBox::textColourId,light);
        setColour(Slider::textBoxTextColourId,secondary);
        setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        setColour(Slider::textBoxBackgroundColourId,Colours::transparentBlack);
        setColour(TextEditor::backgroundColourId,base);
        setColour(TextEditor::textColourId,light);
        setColour(TextEditor::focusedOutlineColourId,accent);
        setColour(TextEditor::outlineColourId,outline);
        setColour(CaretComponent::caretColourId,accent);
    }
    void drawButtonBackground(Graphics& g,Button& b,const Colour& c,bool hover,bool down) override {
        auto col=b.getToggleState()?accent:c;
        box(g,b.getLocalBounds(),down?col.darker(.2f):hover?col.brighter(.13f):col,6);
    }
    void drawButtonText(Graphics& g,TextButton& b,bool hover,bool) override {
        text(g,b.getButtonText(),b.getLocalBounds().reduced(4,0),15.f,
            b.getToggleState()?base:hover?Colours::white:b.findColour(TextButton::textColourOffId),true);
    }
    void drawComboBox(Graphics& g,int w,int h,bool,int,int,int,int,ComboBox& cb) override {
        box(g,cb.getLocalBounds(),base,6);
        g.setColour(cb.isMouseOverOrDragging()?accent:secondary);
        g.drawLine(float(w-19),h*.5f-2,float(w-15),h*.5f+2,1.5f);
        g.drawLine(float(w-15),h*.5f+2,float(w-11),h*.5f-2,1.5f);
    }
    Font getComboBoxFont(ComboBox&) override {return face(15,true);}
    void positionComboBoxText(ComboBox& b,Label& l) override {
        l.setBounds(6,0,b.getWidth()-29,b.getHeight()); l.setFont(face(15,true));
        l.setJustificationType(Justification::centred);
    }
    void drawRotarySlider(Graphics& g,int x,int y,int w,int h,float p,float a,float z,Slider& s) override {
        const bool big=s.getHeight()>92;
        float radius=float(std::min(w,h))*.5f-4;
        float cx=x+w*.5f,cy=y+h*.5f+1;
        auto col=s.findColour(Slider::rotarySliderFillColourId);
        const float angle=a+(z-a)*p;
        auto arc=[&](Colour color,float from,float to,float thickness){
            if (std::abs(from-to)<.001f) return;
            Path path; path.addCentredArc(cx,cy,radius,radius,0,from,to,true);
            g.setColour(color);g.strokePath(path,PathStrokeType(thickness,PathStrokeType::curved,PathStrokeType::rounded));
        };
        arc(outline,a,z,big?4:3);
        arc(col,s.getMinimum()<0 && s.getMaximum()>0?float(a+(z-a)*s.valueToProportionOfLength(0)):a,angle,big?4:3);
        const auto r=radius-5;
        g.setColour(base); g.fillEllipse(cx-r-1,cy-r+1,2*r+2,2*r+2);
        g.setGradientFill(ColourGradient(s.isMouseOverOrDragging()?outline.brighter(.18f):Colour(0xff394351),
            cx,cy-r,Colour(0xff222a35),cx,cy+r,false));
        g.fillEllipse(cx-r,cy-r,r*2,r*2);
        g.setColour(light);
        g.drawLine(cx+std::sin(angle)*r*.44f,cy-std::cos(angle)*r*.44f,
                   cx+std::sin(angle)*(r-2),cy-std::cos(angle)*(r-2),2.3f);
    }
};

struct Control final : Component {
    const Spec& spec;
    String title;
    bool big;
    Slider dial;
    ComboBox menu;
    std::unique_ptr<SliderParameterAttachment> slider;
    std::unique_ptr<ComboBoxParameterAttachment> choice;
    Control(Processor& proc,const std::string& id,Colour colour,bool large=false) : spec(*findSpec(id)), big(large) {
        auto& p=proc.param(id);
        if (spec.choices.empty()) {
            dial.setSliderStyle(Slider::RotaryHorizontalVerticalDrag);
            dial.setRotaryParameters(3.85f,8.71637f,true);
            dial.setTextBoxStyle(Slider::TextBoxBelow,false,92,20);
            dial.setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
            dial.setColour(Slider::textBoxTextColourId,colour.brighter(.2f));
            dial.setColour(Slider::rotarySliderFillColourId,colour);
            slider=std::make_unique<SliderParameterAttachment>(p,dial,nullptr);
            dial.setDoubleClickReturnValue(true,spec.init);
            dial.textFromValueFunction=[this](double v){return display(spec,float(v));};
            dial.valueFromTextFunction=[this](String t) {
                if (t.equalsIgnoreCase("off")) return spec.id=="ceiling"?0.:double(spec.lo);
                if (spec.id=="root" && !CharacterFunctions::isDigit(t[0]))
                    for (int i=24;i<=84;++i) if (display(spec,float(i)).equalsIgnoreCase(t)) return double(i);
                auto n=t.getDoubleValue();
                if (t.contains("%") && spec.hi==1) return n/100.;
                if (t.containsIgnoreCase("k") || (spec.unit=="ms" && t.endsWithIgnoreCase(" s"))) return n*1000;
                return n;
            };
            dial.updateText();
            dial.setTooltip(guide(spec));
            addAndMakeVisible(dial);
        } else {
            int i=1;for (auto& item:spec.choices) menu.addItem(String(item),i++);
            choice=std::make_unique<ComboBoxParameterAttachment>(p,menu,nullptr);
            menu.setTooltip(guide(spec));
            addAndMakeVisible(menu);
        }
    }
    void refresh(){
        if (slider) slider->sendInitialUpdate();
        if (choice) choice->sendInitialUpdate();
    }
    void resized() override {
        auto b=getLocalBounds().withTrimmedTop(21);
        if (slider) dial.setBounds(b);
        else menu.setBounds(b.reduced(10,0).withSizeKeepingCentre(std::min(138,getWidth()-18),35).translated(0,-7));
    }
    void paint(Graphics& g) override {
        text(g,title.isEmpty()?String(spec.label):title,getLocalBounds().removeFromTop(21),big?16.f:15.f,light,true);
    }
};

struct Keys final : Component {
    Processor& proc;
    int hit=-1;
    explicit Keys(Processor& p):proc(p){setMouseCursor(MouseCursor::PointingHandCursor);}
    static constexpr int white[7]={0,2,4,5,7,9,11};
    static int pitch(int i){return 36+i/7*12+white[i%7];}
    Rectangle<float> key(int i,bool black) const {
        const float w=getWidth()/28.f,h=float(getHeight());
        if (black) return {w*(i+.69f),-2,w*.62f,h*.64f};
        return {w*i+1,0,w-2,h};
    }
    void paint(Graphics& g) override {
        std::array<int,128> mapped{};
        const bool shot=!proc.insert && proc.param("osOn").getValue()>.5f;
        bool kit=!proc.insert && !shot && proc.param("kitMode").getValue()>.75f;
        if(shot) mapped[60]=2;
        if(kit) {
            auto v=proc.values();
            for(int j=0;j<padCount;j++) {
                int n=int(v[kitId(j,"Note").c_str()]);
                if(v[kitId(j,"Sound").c_str()]!=emptySound)
                    mapped[n]=std::max(mapped[n],int(v["kitPad"])==j+1?2:1);
            }
        }
        for (bool black:{false,true}) for (int i=0;i<28;++i) {
            if (black && pitch(i+1)==pitch(i)+1) continue;
            int n=pitch(i)+int(black);
            g.setColour(n==hit?(proc.insert?mint:apricot):(black?base:Colour(0xffd2dae2)));
            auto b=key(i,black);
            g.fillRoundedRectangle(b,3);
            if(mapped[n]) {
                auto tag=b.toNearestInt().removeFromBottom(black?18:21).reduced(1,1);
                box(g,tag,mapped[n]==2?apricot:mint,3);
                text(g,String(n),tag,13,base,true);
            } else if (n%12==0) text(g,"C"+String(n/12-1),b.toNearestInt().removeFromBottom(20),13,base,true);
        }
    }
    void mouseDrag(const MouseEvent& e) override {
        for (bool black:{true,false}) for (int i=0;i<28;++i) {
            if (black && pitch(i+1)==pitch(i)+1) continue;
            if (key(i,black).contains(e.position)) {hit=pitch(i)+int(black);proc.audition=hit;repaint();return;}
        }
    }
    void mouseDown(const MouseEvent& e) override {mouseDrag(e);}
    void mouseUp(const MouseEvent&) override {proc.audition=-1;hit=-1;repaint();}
};

struct Monitor final : Component {
    Processor& p;
    Colour accent;
    Phrase phrase{};
    char table=0;
    explicit Monitor(Processor& processor):p(processor),accent(p.insert?mint:apricot) {}
    void paint(Graphics& g) override {
        box(g,getLocalBounds(),Colour(0xff10151d));
        auto v=p.values();
        if(table) {
            using Bank=wt::detail::Tables;
            const auto& waves=Bank::shared();
            const auto prefix=std::string("wt")+table;
            const auto name=prefix+"Wave";
            const int index=int(v[name.c_str()]);
            const float position=v[(prefix+"Pos").c_str()]*(Bank::frames-1);
            text(g,String::charToString(juce_wchar(table))+"    /    "+display(*findSpec(name),float(index)),
                 {14,5,167,22},15,accent,true,Justification::centredLeft);
            text(g,"Position   "+String(roundToInt(position*100/(Bank::frames-1)))+"%",{165,5,129,22},
                 14,secondary,true,Justification::centredRight);
            auto draw=[&](float pos,bool main) {
                Path path;
                const float y=86.f-pos*4.35f;
                for(int i=0;i<=246;i++) {
                    const float z=waves.read(index,pos,6.f,i/246.f);
                    const float x=15.f+i+3.7f*pos,h=y-21.f*z;
                    if(i==0) path.startNewSubPath(x,h);else path.lineTo(x,h);
                }
                g.setColour(main?accent:ice.withAlpha(.26f));
                g.strokePath(path,PathStrokeType(main?2.15f:1.f));
            };
            for(int i=Bank::frames-1;i>=0;--i) draw(float(i),false);
            draw(position,true);
            text(g,"Base wavetable    /    before modulation",{14,105,280,22},13,secondary,false,Justification::centredLeft);
            return;
        }
        compose(phrase,v);
        auto label=display(*findSpec("key"),v["key"])+" "+display(*findSpec("scale"),v["scale"])
            +"    /    "+display(*findSpec("role"),v["role"]);
        auto b=getLocalBounds().reduced(13,6);
        auto head=b.removeFromTop(21);
        text(g,label,head,15,accent,true,Justification::centredLeft);
        text(g,String(p.bpmNow.load(),1)+" BPM",head,14,secondary,true,Justification::centredRight);
        auto footer=b.removeFromBottom(22);
        auto graph=b.reduced(0,5).toFloat();
        int bars=int(phrase.beats/4);
        for (int i=0;i<=bars;++i) {
            g.setColour(outline);
            g.drawVerticalLine(int(graph.getX()+graph.getWidth()*i/bars),graph.getY(),graph.getBottom());
        }
        int lo=128,hi=0;
        for (int i=0;i<phrase.count;++i) {lo=std::min(lo,phrase.notes[i].pitch);hi=std::max(hi,phrase.notes[i].pitch);}
        const float pos=p.playPos.load();
        for (int i=0;i<phrase.count;++i) {
            auto& n=phrase.notes[i];const float x=float(n.beat/phrase.beats);
            float width=float(n.length/phrase.beats);
            g.setColour(x<=pos && x+width>pos?light:accent.withAlpha(.5f+.48f*n.velocity));
            float y=(graph.getHeight()-4)*(hi-n.pitch+1)/float(hi-lo+2);
            g.fillRoundedRectangle(graph.getX()+graph.getWidth()*x,graph.getY()+y,std::max(2.f,graph.getWidth()*width),4.f,1.5f);
        }
        if (pos>=0) {g.setColour(light);g.drawVerticalLine(int(graph.getX()+graph.getWidth()*pos),graph.getY(),graph.getBottom());}
        auto level=Decibels::gainToDecibels(p.outPeak.load(),-72.f);
        text(g,(p.insert?"GR  "+String(p.gr.load(),1)+" dB":String(bars)+" BARS"),footer,13,secondary,true,Justification::centredLeft);
        text(g,level<=-72?"OUT   --":"OUT  "+String(level,1),footer,13,level>0?apricot:secondary,true,Justification::centredRight);
        auto area=footer.reduced(77,1);
        auto end=p.write.load(); Path wave;
        for (int i=0;i<area.getWidth();++i) {
            float y=area.getCentreY()-jlimit(-9.f,9.f,22.f*p.trace[(end-512+i*512/area.getWidth())&511].load());
            if (i==0) wave.startNewSubPath(float(area.getX()),y); else wave.lineTo(float(area.getX()+i),y);
        }
        g.setColour(ice);g.strokePath(wave,PathStrokeType(1.3f));
    }
};
}
