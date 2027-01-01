#pragma once
#include "Processor.h"

namespace carbon {
const Colour bg{0xff101213}, panel{0xff191c1e}, line{0xff303437}, dim{0xffa3abae},
             ink{0xffeff1ef}, mint{0xff95e4c4}, peach{0xffffb681};
inline Font font(float size,bool bold=false) {
    return Font(FontOptions("Segoe UI",size*1.08f,bold?Font::bold:Font::plain));
}

struct Skin final : LookAndFeel_V4 {
    Skin() {
        setColour(TextButton::buttonColourId,line);
        setColour(TextButton::buttonOnColourId,mint);
        setColour(TextButton::textColourOffId,ink);
        setColour(TextButton::textColourOnId,bg);
        setColour(ComboBox::backgroundColourId,bg);
        setColour(ComboBox::outlineColourId,line);
        setColour(ComboBox::textColourId,ink);
        setColour(ComboBox::arrowColourId,dim);
        setColour(PopupMenu::backgroundColourId,panel);
        setColour(PopupMenu::textColourId,ink);
        setColour(PopupMenu::highlightedBackgroundColourId,mint);
        setColour(PopupMenu::highlightedTextColourId,bg);
        setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        setColour(Slider::textBoxTextColourId,ink);
    }
    Font getComboBoxFont(ComboBox& c) override {return font(c.getHeight()>35?19.f:15.f,true);}
    Font getTextButtonFont(TextButton&,int) override {return font(15,true);}
    Font getPopupMenuFont() override {return font(16);}
    void drawButtonBackground(Graphics& g,Button& b,const Colour& c,bool over,bool down) override {
        g.setColour(down?c.darker(.16f):over?c.brighter(.13f):c);
        g.fillRoundedRectangle(b.getLocalBounds().toFloat(),6);
    }
    void drawLinearSlider(Graphics& g,int x,int y,int w,int h,float pos,float,float,
                          Slider::SliderStyle,Slider& s) override {
        const auto tone=s.findColour(Slider::trackColourId);
        const float cy=y+h*.5f;
        const float origin=s.getMinimum()==-6 ? x+w*.5f:float(x);
        g.setColour(Colour(0xff3c4144));g.fillRoundedRectangle(float(x),cy-2,float(w),4,2);
        g.setColour(tone);g.fillRoundedRectangle(std::min(pos,origin),cy-2,std::abs(pos-origin),4,2);
        g.fillRoundedRectangle(pos-4,cy-8,8,16,3);
    }
};

inline const char* featured[]={
    R"({"format":"DuetCarbon1"})",
    R"({"format":"DuetCarbon1","texture":23})",
    R"({"format":"DuetCarbon1","kick":3,"kickLevel":34,"kickWidth":40})",
    R"({"format":"DuetCarbon1","bass":10,"kick":6,"kickLevel":49})",
    R"({"format":"DuetCarbon1","bass":9,"kick":0,"kickLevel":54,"flip":1})"
};

class Editor final : public AudioProcessorEditor, private Timer {
    using Binding=AudioProcessorValueTreeState;
    Processor& p;
    Skin skin;
    std::array<ComboBox,3> menus;
    ComboBox starters;
    std::array<Slider,Release-Level+1> sliders;
    std::array<TextButton,Mono-Gate+1> switches;
    TextButton save{"Save"},open{"Load"},link{"Link"},play{"Play C"},stop{"Stop"},swap{"A / B"};
    std::vector<std::unique_ptr<Binding::SliderAttachment>> sa;
    std::vector<std::unique_ptr<Binding::ButtonAttachment>> ba;
    std::vector<std::unique_ptr<Binding::ComboBoxAttachment>> ca;
    std::unique_ptr<FileChooser> dialog;
    TooltipWindow tips{this,480};
    String other;
    float meter=0;
    int over=0, previousBass=-1, previousKick=-1, previousTune=-1;
    bool wasLayered=false, wasFollowing=false, wasLinked=false;
    String oldNotice;
    void choose(bool writing) {
        auto home=p.folder().getChildFile("Presets");
        home.createDirectory();
        auto file=writing?home.getNonexistentChildFile(menus[Bass].getText(),".json"):home;
        dialog=std::make_unique<FileChooser>(writing?"Save Carbon preset":"Open Carbon preset",file,"*.json");
        auto flags=FileBrowserComponent::canSelectFiles |
            (writing?(FileBrowserComponent::saveMode|FileBrowserComponent::warnAboutOverwriting)
                     :FileBrowserComponent::openMode);
        dialog->launchAsync(flags,[safe=Component::SafePointer<Editor>(this),writing](const FileChooser& chooser) {
            if (safe==nullptr) return;
            auto f=chooser.getResult();
            if(f==File()) return;
            auto& proc=safe->p;
            if(writing) {
                if (!f.hasFileExtension("json")) {
                    proc.notice="Use a .json filename"; return;
                }
                proc.notice=f.replaceWithText(proc.snapshot())?"Preset saved":"Save failed";
            } else {
                auto prev=proc.snapshot();
                if (f.getSize()>16384 || !proc.load(f.loadFileAsString())) proc.notice="Invalid Carbon preset";
                else {safe->other=prev;proc.notice="Preset loaded";}
            }
        });
    }
    void timerCallback() override {
        const bool wasMoving=meter>0 || over>0;
        float now=p.peak.exchange(0);
        meter=std::max(now,meter*.84f);
        if(meter<.0005f) meter=0;
        if (now>1) over=30;
        else if (over>0) --over;
        link.setToggleState(p.linked,dontSendNotification);
        sliders[Release-Level].setEnabled(p.value(Gate)>.5f);
        const auto c=p.controls();
        if(previousBass!=c.bass || previousKick!=c.kick || previousTune!=c.tune
                || wasLayered!=(c.kickLevel>0) || wasFollowing!=c.follow) {
            previousBass=c.bass; previousKick=c.kick; previousTune=c.tune;
            wasLayered=c.kickLevel>0; wasFollowing=c.follow;
            repaint(20,70,810,332);
        }
        if(wasMoving || meter>0 || wasLinked!=p.linked || oldNotice!=p.notice) {
            wasLinked=p.linked; oldNotice=p.notice;
            repaint(300,477,531,42);
        }
    }
    void wave(Graphics& g,int id,Rectangle<int> box,Colour color) {
        const auto* data=resources().frames;
        if(!data || !g.clipRegionIntersects(box)) return;
        const auto& clip=bank[id];
        g.setColour(color.withAlpha(.83f));
        int n=box.getWidth()/2;
        for(int i=0;i<n;i++) {
            float peakValue=0;
            for(int j=clip.length*i/n;j<clip.length*(i+1)/n;j+=3)
                peakValue=std::max(peakValue,std::abs(data[2*(clip.start+j)]));
            float h=std::max(1.f,peakValue*box.getHeight());
            g.fillRect(float(box.getX()+2*i),box.getCentreY()-h*.5f,1.35f,h);
        }
    }
public:
    explicit Editor(Processor& proc) : AudioProcessorEditor(proc),p(proc) {
        setLookAndFeel(&skin);
        for(int i=Bass;i<=Tune;++i) {
            auto& m=menus[i];
            m.addItemList(choices(i),1);addAndMakeVisible(m);
            ca.push_back(std::make_unique<Binding::ComboBoxAttachment>(p.state,specs[i].id,m));
        }
        menus[Tune].setTooltip("Original plays the recording at MIDI 60. Nearest C shifts to the closest C. Low C targets 32.7 Hz.");
        const char* descriptions[]={
            "Set the level of the 808. Set it to zero to isolate the kick.",
            "Mix in the stereo harmonics from Carbon C. Zero leaves them completely out.",
            "Low shelf at 92 Hz on the 808 only.",
            "High shelf at 460 Hz on the 808 only. Full travel removes 12 dB up top.",
            "Make room for a kick by dipping the start of the 808. It recovers by 90 ms.",
            "Layer a kick with every note. At zero only the 808 plays.",
            "Short reflections of the upper kick attack. No added saturation.",
            "Output gain. Watch the peak meter when boosting the low end.",
            "Release after a note ends in Gate mode."};
        for(int i=Level;i<=Release;++i) {
            auto& s=sliders[i-Level]; const auto& spec=specs[i];
            s.setSliderStyle(Slider::LinearHorizontal);s.setTextBoxStyle(Slider::TextBoxRight,false,68,24);
            s.setColour(Slider::trackColourId,(i==KickLevel || i==KickWidth)?peach:mint);
            s.setColour(Slider::textBoxOutlineColourId,line);
            addAndMakeVisible(s);
            sa.push_back(std::make_unique<Binding::SliderAttachment>(p.state,spec.id,s));
            s.setNumDecimalPlacesToDisplay(spec.step<1?1:0);
            s.setDoubleClickReturnValue(true,spec.init);s.setTextValueSuffix(" "+String(spec.unit));
            s.setTooltip(descriptions[i-Level]);
        }
        const char* labels[]={"Gate","Flip polarity","Follow pitch","Mono"};
        const char* hints[]={"Off plays one-shots. On responds to MIDI note length.",
            "Invert the kick to test which polarity holds the bottom together.",
            "Keep the kick in step with every bass pitch change. Off keeps the kick fixed.",
            "Sum left and right to check what survives in mono."};
        for(int i=Gate;i<=Mono;++i) {
            auto& b=switches[i-Gate];
            b.setButtonText(labels[i-Gate]); b.setClickingTogglesState(true);
            b.setTooltip(hints[i-Gate]);
            if(i==Flip || i==Follow) b.setColour(TextButton::buttonOnColourId,peach);
            addAndMakeVisible(b);
            ba.push_back(std::make_unique<Binding::ButtonAttachment>(p.state,specs[i].id,b));
        }
        other=p.snapshot();
        for(auto* b:{&save,&open,&link,&play,&stop,&swap}) addAndMakeVisible(*b);
        save.onClick=[this]{choose(true);}; open.onClick=[this]{choose(false);};
        swap.onClick=[this]{auto s=p.snapshot();p.load(other);other=s;p.notice="Swapped settings";};
        swap.setTooltip("Swap all current settings with the last loaded or stored version.");
        play.onClick=[this]{p.trigger=1;}; stop.onClick=[this]{p.trigger=2;};
        play.setColour(TextButton::buttonColourId,mint);play.setColour(TextButton::textColourOffId,bg);
        play.setTooltip("Play the selected pair at MIDI note 60, full velocity.");
        link.onClick=[this]{
            if(p.linked) {p.link(false);p.notice="Local control off";}
            else {p.link(true);if(p.linked) p.notice="Local control active";}
        };
        link.setTooltip("Enable local control through Carbon.ps1 for this instance until unlinked or removed.");
        starters.setTextWhenNothingSelected("Starting points");
        starters.addItemList({"Quick Cut dry","Quick Cut + texture","Quick Cut + Tack",
                              "Crosswalk + Underpass","Skip Trace + Knuckle"},1);
        starters.onChange=[this]{
            int i=starters.getSelectedItemIndex();
            if(i<0) return;
            other=p.snapshot();p.load(featured[i]); p.notice=starters.getText();
            starters.setSelectedId(0,dontSendNotification);
        };
        addAndMakeVisible(starters);
        setSize(850,538);
        startTimerHz(20);
    }
    ~Editor() override {stopTimer();dialog.reset();setLookAndFeel(nullptr);}
    void resized() override {
        starters.setBounds(326,19,196,32);
        swap.setBounds(534,19,65,32);open.setBounds(606,19,65,32);save.setBounds(678,19,65,32);
        link.setBounds(761,19,67,32);
        menus[Bass].setBounds(38,115,390,40);menus[Kick].setBounds(479,115,332,40);
        for(int i=Level;i<=Space;++i) sliders[i-Level].setBounds(128,213+(i-Level)*36,307,32);
        for(int i=KickLevel;i<=KickWidth;++i) sliders[i-Level].setBounds(568,213+(i-KickLevel)*36,246,32);
        switches[Flip-Gate].setBounds(479,300,158,32);
        switches[Follow-Gate].setBounds(651,300,159,32);
        menus[Tune].setBounds(100,418,144,32); switches[0].setBounds(261,418,68,32);
        sliders[Release-Level].setBounds(411,418,165,32);
        sliders[Gain-Level].setBounds(653,418,174,32);
        play.setBounds(22,479,97,36);stop.setBounds(127,479,65,36);
        switches[Mono-Gate].setBounds(207,479,77,36);
    }
    void paint(Graphics& g) override {
        g.fillAll(bg);
        auto text=[&](String s,int x,int y,int w,int h,Colour c,float size=15,bool bold=false,
                      Justification align=Justification::centredLeft) {
            g.setFont(font(size,bold));g.setColour(c);g.drawText(s,x,y,w,h,align,true);
        };
        auto card=[&](int x,int w) {
            g.setColour(panel);g.fillRoundedRectangle(float(x),70.f,float(w),330.f,11);
            g.setColour(line);g.drawRoundedRectangle(float(x)+.5f,70.5f,float(w)-1,329.f,11,1);
        };
        g.setColour(mint);
        for(int i=0;i<5;i++) {
            float h=std::array<float,5>{10,22,33,18,9}[i];
            g.fillRoundedRectangle(23.f+6*i,35-h*.5f,3.5f,h,1.7f);
        }
        text("Duet",62,12,66,45,ink,27,true);text("/",129,12,20,45,line.brighter(.3f),25);
        text("CARBON",150,12,152,45,ink,24,true);
        card(21,424);card(461,368);
        int bass=int(p.value(Bass)), kick=int(p.value(Kick));
        int midi=rootAtC(bass,int(p.value(Tune)));
        text("808   /   CB"+String(bass+1).paddedLeft('0',2),39,79,180,30,mint,15,true);
        auto note=MidiMessage::getMidiNoteName(midi,true,true,4);
        text(note+"    "+String(MidiMessage::getMidiNoteInHertz(midi),1)+" Hz",235,79,191,30,dim,14,false,Justification::centredRight);
        text("KICK   /   CK"+String(kick+1).paddedLeft('0',2),480,79,180,30,peach,15,true);
        text(p.value(KickLevel)>0?"LAYERED":"OFF",710,79,99,30,p.value(KickLevel)>0?peach:dim,13,true,Justification::centredRight);
        wave(g,bass,{39,164,387,39},mint);wave(g,kick+numBass,{480,164,329,39},peach);
        for(int i=Level;i<=KickWidth;++i) {
            const bool k=i>=KickLevel;
            text(specs[i].title,k?479:39,213+(i-(k?KickLevel:Level))*36,92,32,ink,15);
        }
        text(p.value(Follow)>.5f?"Kick moves with the 808.":"Kick stays at its recorded pitch.",480,341,330,20,dim,14);
        text(p.value(KickLevel)>0?"Check polarity when the low end thins out.":"Raise Kick level to bring in the hit.",480,363,330,20,dim,14);
        text("Tuning",23,418,74,32,ink);text("Release",348,418,68,32,ink);text("Output",591,418,63,32,ink);
        g.setColour(line);g.fillRect(22,466,806,1);
        auto info=p.linked?"Linked   "+p.token:p.notice.isEmpty()?"One voice    /    MIDI 60 plays the root":p.notice;
        if(!resources().frames) info="Missing sample data";
        text(info,305,480,289,34,p.linked?mint:dim,14);
        float db=Decibels::gainToDecibels(meter,-60.f);
        for(int i=0;i<34;i++) {
            bool on=db>-51+i*1.5f;
            g.setColour(on?(i>30?peach:mint):line);
            g.fillRoundedRectangle(591.f+5*i,490.f,3.f,14.f,1.f);
        }
        text(over?"OVER":db<-51?"-- dB":String(db,1)+" dB",762,480,65,34,over?peach:dim,14,true,Justification::centredRight);
    }
};
} // namespace carbon
