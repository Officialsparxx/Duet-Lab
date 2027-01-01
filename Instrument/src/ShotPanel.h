#pragma once
#include "Controls.h"

namespace duet {

// The browser only chooses sources. The parent owns source switching so that
// viewing this page, restoring a session and automating controls stay passive.
struct ShotPanel final : Component, private Timer {
    std::function<void(int)> onPick;
    std::function<void()> onFile,onPlay,onReset,onToggle;

    explicit ShotPanel(Processor& processor)
        : p(processor), selected(p.param("osSample")), enabled(p.param("osOn")),
          sounds(selected.getAllValueStrings()), waveform(p.param("osStart")) {
        for(int i=0;i<sessions::strikeCount;i++) sounds.add(sessions::library[i].name);
        // Group the expansion by contiguous families. Host automation still uses
        // the existing custom slot, with the library ID stored in the state.
        for(int i:{2,3,1,4,5,6,0,7}) {
            auto begin=shotFamilies[i].first;
            auto end=i+1<int(std::size(shotFamilies))?shotFamilies[i+1].first:externalShot;
            groups.push_back({shotFamilies[i].label,begin,end-begin});
        }
        for(int i=0;i<sessions::strikeCount;) {
            const auto name=String(sessions::library[i].group);
            int end=i+1;
            while(end<sessions::strikeCount && name==sessions::library[end].group) ++end;
            groups.push_back({name,externalShot+1+i,end-i});
            i=end;
        }
        groups.push_back({"Custom WAV",externalShot,1});
        familyCount=int(groups.size());recent.resize(groups.size());
        for (int i=0;i<familyCount;++i) {
            family.addItem(groups[i].name,i+1);
            recent[i]=groups[i].first();
        }
        menu(family,"Family",{94,14,153,32},"Switch families. Each family remembers your last pick while this page is open.");
        menu(sample,"Sample",{55,55,262,32},"Choose a sound to play across the keys.");
        family.onChange=[this] {
            const auto index=family.getSelectedItemIndex();
            if (index<0 || index==group) return;
            if (index==familyCount-1) {
                const auto filename=p.customName(shotSlot);
                if (p.strikeIndex(shotSlot)>=0 || filename.isEmpty() || filename.startsWith("Missing - ")) {
                    family.setSelectedItemIndex(group,dontSendNotification);
                    invoke(onFile);
                    return;
                }
            }
            pick(recent[index]);
        };
        sample.onChange=[this] {
            const int id=sample.getSelectedId()-1;
            if (id>=0 && id!=current) pick(id);
        };
        button(state,"Load",{16,14,70,32},"Enable One Shot or switch back to the previous source.",
               [this]{invoke(onToggle);});
        button(load,"Load WAV",{255,14,101,32},"Open a mono or stereo WAV to play chromatically.",
               [this]{invoke(onFile);});
        button(previous,"<",{16,55,32,32},"Previous sound in this family.",[this]{step(-1);});
        button(next,">",{324,55,32,32},"Next sound in this family.",[this]{step(1);});
        waveform.setBounds(16,96,340,69);
        addAndMakeVisible(waveform);
        button(play,"Play hit",{16,174,108,33},"Audition one hit at MIDI 60.",[this]{invoke(onPlay);});
        play.setColour(TextButton::buttonColourId,Colour(0xff24423e));
        play.setColour(TextButton::textColourOffId,mint);
        button(reverse,"Reverse",{132,174,108,33},"Play the sample backwards. Start trims from the new beginning.",{});
        reverse.setClickingTogglesState(true);
        reverseLink=std::make_unique<ButtonParameterAttachment>(p.param("osReverse"),reverse,nullptr);
        button(reset,"Reset",{248,174,108,33},"Reset the shaping controls and keep the selected sample.",
               [this]{invoke(onReset);});

        auto& mode=p.param("osPlay");
        playback.addItemList(mode.getAllValueStrings(),1);
        menu(playback,"Playback",{469,14,179,32},
             "Poly lets hits overlap. Cut self stops the previous hit. Gate follows key length. Mono gate does both.");
        playLink=std::make_unique<ComboBoxParameterAttachment>(mode,playback,nullptr);
        fader(tune,"osTune","Tune",{461,57,187,32},ice,
              "Shift the whole keyboard by up to two octaves. MIDI 60 plays the recording at Tune and Fine zero.");
        fader(fine,"osFine","Fine",{461,100,187,32},ice,
              "Adjust the pitch in cents. One hundred cents equals one semitone.");
        fader(release,"osRelease","Release",{461,143,187,32},ice,
              "In Gate and Mono gate, set the fade time after releasing a key.");
        fader(start,"osStart","Start",{737,14,207,32},apricot,
              "Skip the beginning of the sound. Drag the line in the waveform to set the same point.");
        fader(drive,"osDrive","Drive",{737,57,207,32},apricot,
              "Increase saturation. Return to zero for the original texture.");
        fader(width,"osWidth","Width",{737,100,207,32},mint,
              "100% preserves the original width. Above 100%, mono sounds gain upper reflections and stereo sounds spread.");
        fader(focus,"osFocus","Focus",{737,143,207,32},mint,
              "Choose the center frequency of the Body EQ. Double-click for this sample's default frequency.");

        refresh();
        startTimerHz(15);
    }

    ~ShotPanel() override { stopTimer(); }

    void refresh() {
        const auto nextVersion=p.version.load();
        if (nextVersion&1u) return;
        for (auto& link:faders) link->sendInitialUpdate();
        playLink->sendInitialUpdate();
        reverseLink->sendInitialUpdate();
        waveform.position.sendInitialUpdate();
        sync(true);
        revision=nextVersion;
    }

    void paint(Graphics& g) override {
        box(g,getLocalBounds(),card,10);
        g.setColour(outline);
        for (const int x:{372,666}) g.drawVerticalLine(x,15,207);
        auto label=[&](const char* name,int x,int y,Colour ink=light) {
            text(g,name,{x,y,76,32},15,ink,true,Justification::centredLeft);
        };
        label("Playback",390,14,ice);
        label("Tune",390,57);
        label("Fine",390,100);
        label("Release",390,143,modeIndex>=2 ? light:secondary);
        label("Start",684,14);
        label("Drive",684,57);
        label("Width",684,100);
        label("Focus",684,143);
        static constexpr const char* modes[]={
            "Poly lets hits overlap and ring out.",
            "Each hit cuts off the previous one.",
            "Release starts when you lift each key.",
            "One voice follows the length of each note."
        };
        text(g,modes[jlimit(0,3,modeIndex)],{390,181,258,28},14,secondary,false,Justification::centredLeft);
        String hint="Focus sets the center of the Body EQ.";
        if (automatic && current>=0) {
            auto profile=current<=externalShot?hitProfiles[current]:strikeProfile(current-externalShot-1);
            hint="Auto centers Body at "+String(roundToInt(profile.center))+" Hz.";
        }
        text(g,hint,{684,181,260,28},14,secondary,false,Justification::centredLeft);
    }

private:
    // Browser order differs from the automation order in the sound bank.
    // Source ranges come from the same table that builds the parameter names.
    struct Family {
        String name;
        int begin,count;
        int first() const {return begin;}
        int size() const {return count;}
    };
    std::vector<Family> groups;
    int familyCount=0;
    int groupOf(int id) const {
        for (int i=0;i<familyCount;++i)
            if (id>=groups[i].first() && id<groups[i].first()+groups[i].size()) return i;
        return 0;
    }

    // This is a second view of Start, with a complete automation gesture
    // for every drag. Peaks are always from the unprocessed source file.
    struct Wave final : Component, SettableTooltipClient {
        std::array<float,160> peaks{};
        bool reversed=false,dragging=false,missing=false;
        float trim=0;
        ParameterAttachment position;

        explicit Wave(RangedAudioParameter& param) : position(param,[this](float v) {
            trim=v*.01f;
            repaint();
        }) {
            setName("Sample start");
            setTooltip("Source waveform. Click or drag to set Start. Double-click to restore the full attack.");
            setMouseCursor(MouseCursor::LeftRightResizeCursor);
        }
        ~Wave() override { if (dragging) position.endGesture(); }

        void mouseDown(const MouseEvent& e) override {
            if (missing) return;
            if (e.getNumberOfClicks()>1) {
                position.setValueAsCompleteGesture(0);
                return;
            }
            dragging=true;
            position.beginGesture();
            mouseDrag(e);
        }
        void mouseDrag(const MouseEvent& e) override {
            if (dragging)
                position.setValueAsPartOfGesture(jlimit(0.f,95.f,(e.position.x-10.f)*100.f/(getWidth()-20.f)));
        }
        void mouseUp(const MouseEvent&) override {
            if (dragging) position.endGesture();
            dragging=false;
        }
        void paint(Graphics& g) override {
            box(g,getLocalBounds(),base,7);
            if (missing) {
                text(g,"Choose Load WAV to add a recording.",getLocalBounds(),15,secondary);
                return;
            }
            const auto b=getLocalBounds().reduced(10,8).toFloat();
            const auto cursor=b.getX()+trim*b.getWidth();
            const auto dx=b.getWidth()/float(peaks.size());
            const auto mid=b.getCentreY();
            g.setColour(outline);
            g.drawHorizontalLine(roundToInt(mid),b.getX(),b.getRight());
            for (size_t i=0;i<peaks.size();++i) {
                const float x=b.getX()+(float(i)+.5f)*dx;
                const float value=peaks[reversed ? peaks.size()-1-i : i];
                const float h=jlimit(.55f,b.getHeight()*.49f,std::abs(value)*b.getHeight()*.49f);
                g.setColour(x<cursor ? outline : mint.withAlpha(.87f));
                g.fillRect(x-.7f,mid-h,1.4f,h*2);
            }
            g.setColour(apricot);
            g.fillRect(cursor-.8f,b.getY(),1.6f,b.getHeight());
            g.fillRoundedRectangle(cursor-3.5f,b.getY()-1.f,7.f,6.f,1.5f);
        }
    };

    struct FocusSlider final : Slider {
        double snapValue(double value,DragMode) override {
            return value<30 ? 0. : std::max(60.,value);
        }
    };
    Processor& p;
    RangedAudioParameter& selected;
    RangedAudioParameter& enabled;
    StringArray sounds;
    Wave waveform;
    ComboBox family,sample,playback;
    TextButton state,load,previous,next,play,reverse,reset;
    Slider tune,fine,release,start,drive,width;
    FocusSlider focus;
    std::vector<std::unique_ptr<SliderParameterAttachment>> faders;
    std::unique_ptr<ButtonParameterAttachment> reverseLink;
    std::unique_ptr<ComboBoxParameterAttachment> playLink;
    std::vector<int> recent;
    String fileName;
    unsigned revision=0;
    int current=-1,group=-1,modeIndex=-1;
    bool automatic=true;

    // A callback can replace the visible page, so keep a local copy.
    static void invoke(std::function<void()> action) { if (action) action(); }
    void pick(int id) {
        auto action=onPick;
        if (action && isPositiveAndBelow(id,sounds.size())) action(id);
    }
    void step(int delta) {
        if (group<0) return;
        const auto& f=groups[group];
        pick(f.first()+(current-f.first()+delta+f.size())%f.size());
    }
    void menu(ComboBox& c,const char* name,Rectangle<int> area,const char* help) {
        c.setName(name);
        c.setBounds(area);
        c.setTooltip(help);
        addAndMakeVisible(c);
    }
    void button(TextButton& b,const char* name,Rectangle<int> area,const char* help,std::function<void()> action) {
        b.setButtonText(name);
        b.setBounds(area);
        b.setTooltip(help);
        b.onClick=std::move(action);
        addAndMakeVisible(b);
    }
    void fader(Slider& s,const char* id,const char* name,Rectangle<int> area,Colour colour,const char* help) {
        s.setName(name);
        s.setBounds(area);
        s.setTooltip(help);
        s.setSliderStyle(Slider::LinearHorizontal);
        const bool hz=&s==&focus;
        s.setTextBoxStyle(Slider::TextBoxRight,false,hz?73:59,26);
        s.setColour(Slider::thumbColourId,colour);
        s.setColour(Slider::trackColourId,colour.darker(.4f));
        s.setColour(Slider::backgroundColourId,outline);
        s.setColour(Slider::textBoxOutlineColourId,Colours::transparentBlack);
        s.setColour(Slider::textBoxTextColourId,colour);
        addAndMakeVisible(s);
        faders.push_back(std::make_unique<SliderParameterAttachment>(p.param(id),s,nullptr));
        const auto* spec=findSpec(id);
        s.textFromValueFunction=[spec,hz](double value) {
            if (hz) return value==0 ? String("Auto") : String(std::max(60,roundToInt(value)))+" Hz";
            return display(*spec,float(value));
        };
        s.valueFromTextFunction=[hz](String input) {
            double n=input.getDoubleValue();
            if (hz && input.containsIgnoreCase("k")) n*=1000.;
            return hz && n>0 ? std::max(60.,n) : n;
        };
        s.updateText();
    }

    void updateBrowser(int id,bool force) {
        const auto category=groupOf(id);
        const bool custom=category==familyCount-1;
        const auto file=custom ? p.customName(shotSlot) : String();
        if (!force && id==current && file==fileName) return;
        if (category!=group || file!=fileName) {
            group=category;
            family.setSelectedItemIndex(group,dontSendNotification);
            const auto& f=groups[group];
            sample.clear(dontSendNotification);
            for (int i=f.first();i<f.first()+f.size();++i) {
                auto name=custom && file.isNotEmpty() ? file : sounds[i];
                if (name.length()>34) name=name.substring(0,32)+String::fromUTF8("…");
                sample.addItem(name,i+1);
            }
            sample.setTooltip(custom && file.isNotEmpty() ? file : "Choose a sound to play across the keys.");
            previous.setEnabled(f.size()>1);
            next.setEnabled(f.size()>1);
        }
        fileName=file;
        current=id;
        recent[group]=current;
        sample.setSelectedId(id+1,dontSendNotification);
        waveform.missing=custom && (file.isEmpty() || file.startsWith("Missing - "));
        play.setEnabled(!waveform.missing);
        waveform.peaks=p.shotPeaks();
        waveform.repaint();
        repaint(684,181,260,28);
    }
    void sync(bool force) {
        const bool on=enabled.getValue()>.5f;
        if (force || on!=state.getToggleState()) {
            state.setToggleState(on,dontSendNotification);
            state.setButtonText(on ? "On" : "Load");
        }
        int id=roundToInt(selected.convertFrom0to1(selected.getValue()));
        if(id==externalShot) id+=1+p.strikeIndex(shotSlot);
        updateBrowser(id,force);
        if (waveform.reversed!=reverse.getToggleState()) {
            waveform.reversed=reverse.getToggleState();
            waveform.repaint();
        }
        const int index=playback.getSelectedItemIndex();
        const bool autoFocus=focus.getValue()==0;
        if (force || index!=modeIndex || automatic!=autoFocus) {
            modeIndex=index;
            automatic=autoFocus;
            release.setAlpha(index>=2?1.f:.62f);
            repaint();
        }
    }
    void timerCallback() override {
        if (!isShowing()) return;
        if (p.version.load()!=revision) refresh();
        else sync(false);
    }
};
}
