#pragma once
namespace rack {
namespace style {
const Colour bg(0xff101318), card(0xff1a1f26), tile(0xff222932), rim(0xff333d47), ink(0xffedf1f5),
             dim(0xffa4b0bc), orange(0xffffae77), sea(0xff77debd), charcoal(0xff171c21);
inline Font font(float size,bool bold=false) {return Font(FontOptions("Segoe UI",size,bold?Font::bold:Font::plain));}
inline void text(Graphics& g, String t, int x,int y,int w,int h,float size,Colour colour,bool bold=false,Justification just=Justification::centredLeft)
{
    g.setColour(colour); g.setFont(font(size,bold)); g.drawText(t,x,y,w,h,just,true);
}
struct Theme final : LookAndFeel_V4 {
    Theme()
    {
        setColour(TextButton::buttonColourId,tile); setColour(TextButton::buttonOnColourId,orange);
        setColour(TextButton::textColourOffId,ink);setColour(TextButton::textColourOnId,bg);
        setColour(TextEditor::backgroundColourId,charcoal);setColour(TextEditor::textColourId,ink);
        setColour(TextEditor::outlineColourId,rim);setColour(TextEditor::focusedOutlineColourId,orange);
        setColour(TextEditor::highlightColourId,Colour(0xff49515f));
        setColour(ScrollBar::thumbColourId,rim.brighter(0.26f));
        setColour(Slider::trackColourId,orange);setColour(Slider::thumbColourId,ink);
        setColour(Slider::backgroundColourId,rim);
        setColour(PopupMenu::backgroundColourId,card); setColour(PopupMenu::textColourId,ink);
        setColour(PopupMenu::highlightedBackgroundColourId,rim);
    }
    Font getTextButtonFont(TextButton&,int) override {return font(14.2f,true);}
    void drawButtonBackground(Graphics& g,Button& b,const Colour& c,bool hover,bool down) override
    {
        auto r=b.getLocalBounds().toFloat().reduced(0.5f);
        g.setColour((down?c.darker(0.15f):hover?c.brighter(0.11f):c).withMultipliedAlpha(b.isEnabled()?1.f:0.45f));
        g.fillRoundedRectangle(r,5);
        if (b.hasKeyboardFocus(true)) { g.setColour(sea);g.drawRoundedRectangle(r,5,1.2f); }
    }
};
}
struct Desk final : AudioProcessorEditor, private Timer, private ListBoxModel {
    Rack& rack;
    style::Theme theme;
    TextEditor label, preset, search;
    TextButton save, recall, link, browse, controls, filter, action, up,down,remove,import,clearMap;
    std::array<TextButton,count> select, edit, on;
    Slider value, macro;
    ListBox results;
    std::unique_ptr<FileChooser> chooser;
    std::vector<PluginDescription> catalog;
    std::vector<int> visible;
    std::vector<String> paramIds;
    int active=0, vendor=0;
    uint64 lastGeneration=0;
    bool tuning=false, dragging=false;
    String selectedId;
    Rectangle<int> rowBounds(int i) const { return {20,133+i*58,426,52}; }
    Slot* slot() const { return rack.slots[active].get(); }
    void button(TextButton& b,String caption,int x,int y,int w,int h,std::function<void()> fn)
    {
        addAndMakeVisible(b);
        b.setButtonText(caption); b.setBounds(x,y,w,h);
        b.onClick=[this,fn=std::move(fn)] { transact(fn); };
    }
    void field(TextEditor& ed,String placeholder,int x,int y,int w,int limit)
    {
        addAndMakeVisible(ed); ed.setBounds(x,y,w,33); ed.setFont(style::font(15));
        ed.setIndents(9,7); ed.setTextToShowWhenEmpty(placeholder,style::dim); ed.setInputRestrictions(limit);
    }
    void transact(const std::function<void()>& fn)
    {
        if(rack.busy) return;
        const ScopedValueSetter<bool> lock(rack.busy,true);
        try {fn();} catch(const std::exception& e){rack.status=e.what();}
        sync();
    }
    void confirm(String message,std::function<void()> fn)
    {
        auto safe=Component::SafePointer<Desk>(this);
        auto generation=rack.layoutGeneration;
        auto question=MessageBoxOptions().withIconType(MessageBoxIconType::QuestionIcon)
             .withTitle("Duet Rack").withMessage(message).withButton("Continue").withButton("Cancel")
             .withAssociatedComponent(this);
        AlertWindow::showAsync(question,[safe,fn=std::move(fn),generation](int answer){
            if(safe && answer==1 && safe->rack.layoutGeneration==generation) safe->transact(fn);
        });
    }
    explicit Desk(Rack& p):AudioProcessorEditor(p), rack(p), catalog(inventory())
    {
        using namespace style;
        setLookAndFeel(&theme); setOpaque(true); setSize(942,620);
        field(label,"Name this rack",302,18,201,48);
        label.setText(rack.label,false);
        label.onTextChange=[this] {if(label.hasKeyboardFocus(true)) rack.setLabel(label.getText());};
        label.onReturnKey=[this] {grabKeyboardFocus();};
        button(link,"Link",821,18,99,33,[this]{
            *rack.link=!rack.link->get();
            rack.status=rack.link->get()?"Starting local Link":"Link off";
        });
        link.setColour(TextButton::buttonOnColourId,sea);
        field(preset,"Chain name",20,73,250,64);
        preset.setInputRestrictions(64,letters+" -_");
        button(save,"Save",278,73,73,33,[this]{rack.saveChain(preset.getText().trim());});
        button(recall,"Recall",359,73,87,33,[this]{menu();});
        for(int i=0;i<count;++i)
        {
            auto r=rowBounds(i);
            button(select[i],"",r.getX(),r.getY(),288,52,[this,i]{choose(i);});
            select[i].setAlpha(0.f);select[i].setTitle("Select slot "+String(i+1));
            button(edit[i],"Edit",313,r.getY()+10,58,32,[this,i]{choose(i);rack.showWindow(i);});
            button(on[i],"On",378,r.getY()+10,58,32,[this,i]{
                if(rack.slots[i])rack.setBypass(i,!rack.slots[i]->bypass);
            });
            on[i].setColour(TextButton::buttonOnColourId,sea);
        }
        button(up,"Up",20,488,50,30,[this]{rack.swapRows(active,active-1);choose(active-1);});
        button(down,"Down",76,488,62,30,[this]{rack.swapRows(active,active+1);choose(active+1);});
        button(import,"Load .vstpreset",144,488,126,30,[this]{pickFile();});
        button(remove,"Remove",278,488,78,30,[this]{
            int i=active;
            confirm("Remove "+slot()->name+" from slot "+String(i+1)+"?",[this,i]{rack.replaceSlot(i,nullptr);});
        });
        button(clearMap,"Unmap",362,488,84,30,[this]{rack.setMap(active,"");});
        for(auto* s:{&value,&macro})
        {
            addAndMakeVisible(s);s->setRange(0,1);s->setSliderStyle(Slider::LinearHorizontal);
            s->setTextBoxStyle(Slider::NoTextBox,false,0,0);
            s->setScrollWheelEnabled(false);
            s->onDragStart=[this]{dragging=true;};s->onDragEnd=[this]{dragging=false;};
        }
        macro.setBounds(20,541,426,28);
        macro.onDragStart=[this]{dragging=true;rack.macros[active]->beginChangeGesture();};
        macro.onDragEnd=[this]{rack.macros[active]->endChangeGesture();dragging=false;};
        macro.onValueChange=[this]{rack.macros[active]->setValueNotifyingHost((float)macro.getValue());};
        button(browse,"Plug-ins",482,85,108,34,[this]{catalog=inventory();switchMode(false);});
        button(controls,"Controls",596,85,107,34,[this]{switchMode(true);});
        button(filter,"All makers",756,85,148,34,[this]{vendor=(vendor+1)%3;rebuild();});
        field(search,"Search by name or maker",482,131,422,96);
        search.onTextChange=[this]{rebuild();};
        search.onEscapeKey=[this]{search.clear();};
        search.onReturnKey=[this]{if(!tuning)transact([this]{applyRow();});};
        addAndMakeVisible(results);results.setBounds(482,197,422,304);results.setRowHeight(34);
        results.setColour(ListBox::backgroundColourId,card);results.setModel(this);
        results.setMultipleSelectionEnabled(false);
        value.setBounds(479,536,275,32);
        value.onValueChange=[this]{
            if(selectedId.isEmpty()) return;
            try {rack.adjust(active,{{selectedId,(float)value.getValue()}});}
            catch(const std::exception& e){rack.status=e.what();}
        };
        button(action,"Load",759,528,145,37,[this]{applyRow();});
        action.setColour(TextButton::buttonColourId,orange);
        action.setColour(TextButton::textColourOffId,bg);
        sync(); startTimerHz(10);
    }
    ~Desk() override
    {
        stopTimer();
        chooser.reset(); results.setModel(nullptr); rack.closeWindow();
        setLookAndFeel(nullptr);
    }
    void choose(int i)
    {
        active=i;
        if(!slot() || !slot()->child) tuning=false;
        search.setText("",false);rebuild();
    }
    void switchMode(bool b)
    {
        tuning=b;search.setText("",false);rebuild();
    }
    void menu()
    {
        auto list=presets().findChildFiles(File::findFiles,false,"*.duetrack");
        if(list.isEmpty()){rack.status="No saved chains yet. Enter a chain name and click Save.";return;}
        list.sort();
        PopupMenu popup;
        for(int i=0;i<list.size();++i)popup.addItem(i+1,list[i].getFileNameWithoutExtension());
        popup.showMenuAsync(PopupMenu::Options().withTargetComponent(&recall),
            [safe=Component::SafePointer<Desk>(this),list](int chosen){
                if(!safe || chosen<1 || chosen>list.size())return;
                auto name=list[chosen-1].getFileNameWithoutExtension();
                auto load=[safe,name]{if(safe){safe->rack.recallChain(name);safe->preset.setText(name,false);}};
                for(auto& s:safe->rack.slots) if(s) {safe->confirm("Replace this chain with "+name+"?",load);return;}
                safe->transact(load);
            });
    }
    void pickFile()
    {
        auto start=root().getChildFile("imports");
        chooser=std::make_unique<FileChooser>("Load a matching VST3 preset",start,"*.vstpreset");
        chooser->launchAsync(FileBrowserComponent::openMode|FileBrowserComponent::canSelectFiles,
          [safe=Component::SafePointer<Desk>(this),i=active,g=rack.layoutGeneration](const FileChooser& f){
            auto file=f.getResult();
            if(safe && file.existsAsFile() && safe->rack.layoutGeneration==g)
                safe->confirm("Replace the settings and macro assignment in slot "+String(i+1)+"?",
                    [safe,i,file]{if(safe)safe->rack.importPreset(i,file);});
        });
    }
    int getNumRows() override {return tuning?(int)paramIds.size():(int)visible.size();}
    Param* paramAt(int row)
    {
        if(!slot() || !isPositiveAndBelow(row,(int)paramIds.size())) return nullptr;
        return slot()->find(paramIds[(size_t)row]);
    }
    void rebuild()
    {
        if(!slot() || !slot()->child)tuning=false;
        selectedId={}; results.deselectAllRows(); visible.clear();paramIds.clear();
        auto q=search.getText().trim();
        if(tuning)
        {
            for(auto* p:slot()->params())
                if(q.isEmpty()||p->getName(128).containsIgnoreCase(q)||p->getParameterID()==q)
                    paramIds.push_back(p->getParameterID());
        }
        else
            for(int k=0;k<(int)catalog.size();++k)
            {
                auto& d=catalog[(size_t)k];
                if(d.isInstrument!=wantsKeys(active))continue;
                if(vendor && d.manufacturerName.containsIgnoreCase("waves")!=(vendor==1))continue;
                if(q.isEmpty() || (d.name+" "+d.manufacturerName).containsIgnoreCase(q))visible.push_back(k);
            }
        filter.setButtonText(vendor==0?"All makers":vendor==1?"Waves only":"Other makers");
        filter.setVisible(!tuning);
        value.setVisible(tuning);
        search.setTextToShowWhenEmpty(tuning?"Find an exposed control":"Find a plug-in or maker",style::dim);
        browse.setToggleState(!tuning,dontSendNotification);controls.setToggleState(tuning,dontSendNotification);
        results.updateContent();
        if(getNumRows()) results.selectRow(0);
        results.setVerticalPosition(0);
        refreshValue();
        repaint();
    }
    void refreshValue()
    {
        const int r=results.getSelectedRow();
        if(tuning)
        {
            auto* par=paramAt(r);
            selectedId=par?par->getParameterID():String();
            value.setEnabled(par!=nullptr);
            if(par && !dragging)value.setValue(par->getValue(),dontSendNotification);
            bool mapped=par && selectedId==slot()->macroId;
            action.setButtonText(mapped?"Mapped":"Map to slot "+String(active+1));
            action.setEnabled(par!=nullptr && !mapped);
        }
        else
        {
            action.setButtonText(slot()?"Replace slot "+String(active+1):"Load slot "+String(active+1));
            action.setEnabled(isPositiveAndBelow(r,getNumRows()));
        }
    }
    void selectedRowsChanged(int) override {refreshValue();repaint();}
    void listBoxItemDoubleClicked(int r,const MouseEvent&) override
    {
        if(!tuning && r==results.getSelectedRow())transact([this]{applyRow();});
    }
    void returnKeyPressed(int) override {transact([this]{applyRow();});}
    void applyRow()
    {
        int row=results.getSelectedRow();
        if(!isPositiveAndBelow(row,getNumRows()))return;
        const int i=active;
        if(tuning)
        {
            if(slot() && selectedId.isNotEmpty() && slot()->macroId!=selectedId)rack.setMap(i,selectedId);
            return;
        }
        auto desc=catalog[(size_t)visible[(size_t)row]];
        auto load=[this,i,desc]{
            rack.loadSlot(i,uid(desc));
            rack.status=desc.name+" loaded. Edit opens its original window.";
            if(active==i)switchMode(true);
        };
        if(slot())confirm("Replace "+slot()->name+" with "+desc.name+" in slot "+String(i+1)+"?",load);
        else load();
    }
    void paintListBoxItem(int i,Graphics& g,int w,int h,bool selected) override
    {
        using namespace style;
        if(!isPositiveAndBelow(i,getNumRows()))return;
        if(selected) {g.setColour(Colour(0xff3d332e));g.fillRoundedRectangle(0,1,(float)w,(float)h-2,4);}
        else if(i%2==0)g.fillAll(Colour(0xff1e242c));
        String title,side;
        if(tuning)
        {
            if(auto* p=paramAt(i))
            {
                auto v=p->getValue();
                title=(slot()->macroId==p->getParameterID()?String::fromUTF8("\xe2\x80\xa2  "):String())+p->getName(128);
                side=p->getText(v,36);
                if(side.isEmpty())side=String(v,3);
            }
        }
        else
        {
            auto& d=catalog[(size_t)visible[(size_t)i]];
            title=d.name;
            side=d.manufacturerName;
            if(side.containsIgnoreCase("waves"))side="Waves  "+d.version.upToFirstOccurrenceOf(".",false,false);
        }
        text(g,title,10,0,w-147,h,14.5f,selected?orange:ink,selected);
        text(g,side,w-135,0,124,h,13.5f,selected?orange:dim,false,Justification::centredRight);
    }
    void sync()
    {
        using namespace style;
        if(rack.layoutGeneration!=lastGeneration){lastGeneration=rack.layoutGeneration;rebuild();}
        if(!label.hasKeyboardFocus(true) && rack.label!=label.getText()) label.setText(rack.label,false);
        link.setToggleState(rack.link->get(),dontSendNotification);
        link.setButtonText(rack.link->get()?"Linked":"Link");
        auto* s=slot();
        const bool has=s && s->child;
        const bool mapped=has && !s->macroId.isEmpty();
        controls.setEnabled(has);import.setEnabled(has);
        up.setEnabled(s && active>(keys?1:0));down.setEnabled(s && active<count-1 && !wantsKeys(active));
        clearMap.setEnabled(mapped);remove.setEnabled(s!=nullptr);
        macro.setEnabled(mapped);
        if(!dragging)macro.setValue(rack.macros[active]->get(),dontSendNotification);
        for(int i=0;i<count;++i)
        {
            auto& item=rack.slots[i];
            edit[i].setVisible(item && item->child); on[i].setVisible(item && item->child);
            on[i].setToggleState(item && !item->bypass,dontSendNotification);
            on[i].setButtonText(item && item->bypass?"Off":"On");
        }
        refreshValue();
        repaint();
    }
    void timerCallback() override {if(!rack.busy)sync();}
    void paint(Graphics& g) override
    {
        using namespace style;
        g.fillAll(bg);
        for(int i=0;i<5;++i)
        {
            float h=(float)std::array<int,5>{9,21,30,19,10}[(size_t)i];
            g.setColour(orange);g.fillRoundedRectangle(21.f+i*5,34-h/2,3,h,1.5f);
        }
        text(g,"Duet Rack",55,11,160,42,25,ink,true);
        text(g,keys?"INSTRUMENT":"FX",184,14,106,40,13.3f,orange,true);
        text(g,"OUT",525,20,36,27,12,dim,true);
        auto level=Decibels::gainToDecibels(rack.peak.load(),-60.f);
        for(int i=0;i<28;++i)
        {
            g.setColour(level>=-56.f+2.1f*i?(i<24?sea:i>26?Colour(0xfff37468):orange):rim);
            g.fillRoundedRectangle(559.f+5*i,27,3,13,1);
        }
        text(g,rack.id.substring(0,8),712,18,97,32,14,dim,true,Justification::centredRight);
        g.setColour(rim);g.fillRect(0,63,getWidth(),1);
        text(g,"SIGNAL CHAIN",20,107,220,25,12.4f,dim,true);
        text(g,"SLOT  0"+String(active+1),280,107,166,25,12.4f,orange,true,Justification::centredRight);
        for(int i=0;i<count;++i)
        {
            auto& s=rack.slots[i];
            auto r=rowBounds(i); int y=r.getY();
            g.setColour(i==active?Colour(0xff2b2726):card); g.fillRoundedRectangle(r.toFloat(),6);
            if(i==active){g.setColour(orange);g.drawRoundedRectangle(r.toFloat().reduced(.65f),6,1.2f);}
            text(g,"0"+String(i+1),34,y,30,52,15,i==active?orange:dim,true);
            String name=s?s->name:wantsKeys(i)?"Add instrument":"Add effect";
            String detail=wantsKeys(i)?"Instrument":"Effect";
            if(s && !s->child)detail="Unavailable  /  Settings retained";
            else if(s && s->mapped)detail+=String::fromUTF8("   \xc2\xb7   ")+s->mapped->getName(60);
            text(g,name,71,y+(s?4:0),230,s?24:52,16.5f,s?ink:dim,true);
            if(s)text(g,detail,71,y+26,226,19,12.6f,s->child?dim:orange,false);
            else text(g,"+",395,y,30,52,22,i==active?orange:dim,false,Justification::centred);
        }
        auto* s=slot();
        String caption="Slot "+String(active+1)+" Macro   /   ";
        caption+=s && s->mapped ? s->mapped->getName(80):"Map a control to enable FL automation";
        text(g,caption,23,522,420,21,13,dim,true);
        g.setColour(card);g.fillRoundedRectangle(464,73,458,507,8);
        const auto heading=tuning?"CONTROLS":wantsKeys(active)?"INSTRUMENTS":"EFFECTS";
        text(g,String(heading)+"    /    "+String(getNumRows()),485,167,260,28,12,dim,true);
        text(g,tuning?"VALUE":"MAKER",720,167,171,28,12,dim,true,Justification::centredRight);
        if(!getNumRows())text(g,catalog.empty()?"Refresh the local plug-in catalog":"No matching results",486,312,402,40,15,dim,false,Justification::centred);
        if(tuning)
        {
            if(auto* chosen=paramAt(results.getSelectedRow()))
                text(g,chosen->getName(76),486,510,265,25,14,ink,true);
        }
        else {
            auto row=results.getSelectedRow();
            bool waves=isPositiveAndBelow(row,getNumRows()) && catalog[(size_t)visible[(size_t)row]].manufacturerName.containsIgnoreCase("waves");
            text(g,waves?"First Waves load can pause FL.":"Double-click a name to load.",485,516,265,26,14,ink,true);
            text(g,waves?"Allow time for the WaveShell to open.":"Choose a slot on the left to change it.",485,540,268,24,13.2f,dim);
        }
        text(g,rack.status.isNotEmpty()?rack.status:(rack.link->get()?"Linked   /   Listening for local commands":"Ready   /   Enable Link to allow local control of this rack."),22,582,825,33,13.8f,dim);
        text(g,"0.1.0",849,582,71,33,13.4f,dim,false,Justification::centredRight);
    }
};
inline AudioProcessorEditor* Rack::createEditor() { return new Desk(*this); }
}
