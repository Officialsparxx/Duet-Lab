    // Only a description from the local scan may choose a binary. Neither
    // incoming link commands nor saved project chunks can supply a DLL path.
    std::unique_ptr<Slot> createSlot(int index, const String& identifier, const std::vector<PluginDescription>& list,
                                     const MemoryBlock* state=nullptr, const MemoryBlock* native=nullptr)
    {
        auto it=std::find_if(list.begin(),list.end(),[&](auto& d){return uid(d)==identifier;});
        require(it!=list.end(),"Plug-in not found in the local catalog");
        require(it->isInstrument==wantsKeys(index),wantsKeys(index)?"An instrument is required":"An effect is required");
        auto result=std::make_unique<Slot>();
        String reason;
        result->name=it->name;
        if(it->manufacturerName.containsIgnoreCase("Waves")) result->waveVersion=it->version;
        result->identifier=identifier;
        auto& p=result->child;
        p=format.createInstanceFromDescription(*it,sr.load(),bs.load(),reason);
        require(p!=nullptr,"Could not open "+it->name+" "+reason);
        require(p->getTotalNumOutputChannels()>=1 && (wantsKeys(index)||p->getTotalNumInputChannels()>=1),
                "This plug-in does not have the required audio buses");
        if(state && !state->isEmpty())
            p->setStateInformation(state->getData(),(int)state->getSize());
        if(native)
        {
            auto* vst=p->getVST3Client();
            require(vst && vst->setPreset(*native),"Incompatible VST3 preset");
            MemoryBlock copy;
            p->getStateInformation(copy);
            if(!copy.isEmpty()) p->setStateInformation(copy.getData(),(int)copy.getSize());
        }
        result->prepare(sr.load(),bs.load(),isNonRealtime());
        return result;
    }
    void replaceSlot(int i,std::unique_ptr<Slot> fresh)
    {
        if(openSlot==i) closeWindow();
        {
            const ScopedLock guard(getCallbackLock());
            slots[i].swap(fresh);
        }
        macros[i]->setValueNotifyingHost(0);
        refreshLatency();
        changed(true);
    }
    void loadSlot(int i,const String& identifier)
    {
        replaceSlot(i,createSlot(i,identifier,inventory()));
    }
    void importPreset(int i,File file)
    {
        require(slots[i] && slots[i]->child,"Load the plug-in first");
        MemoryBlock data;
        require(file.hasFileExtension("vstpreset") && file.getSize()<maxStateBytes && file.loadFileAsData(data)
                && data.getSize()>48 && std::memcmp(data.getData(),"VST3",4)==0,"Invalid VST3 preset");
        auto fresh=createSlot(i,slots[i]->identifier,inventory(),nullptr,&data);
        replaceSlot(i,std::move(fresh));
    }
    void swapRows(int i,int j)
    {
        require(isPositiveAndBelow(j,count) && wantsKeys(i)==wantsKeys(j),"The instrument stays first");
        closeWindow();
        const float first=macros[i]->get(), second=macros[j]->get();
        {
            const ScopedLock guard(getCallbackLock());
            slots[i].swap(slots[j]);
            static_cast<AudioProcessorParameter*>(macros[i])->setValue(second); static_cast<AudioProcessorParameter*>(macros[j])->setValue(first);
        }
        macros[i]->setValueNotifyingHost(second); macros[j]->setValueNotifyingHost(first);
        changed(true);
    }
    MemoryBlock snapshot()
    {
        XmlElement rootXml("DUET_RACK");
        rootXml.setAttribute("version",1);
        rootXml.setAttribute("role",role);
        rootXml.setAttribute("label",label);
        for(int i=0;i<count;++i)
        {
            rootXml.setAttribute("m"+String(i),macros[i]->get());
            auto* s=slots[i].get();
            if(!s) continue;
            auto* row=rootXml.createNewChildElement("SLOT");
            row->setAttribute("n",i);
            row->setAttribute("id",s->identifier);
            row->setAttribute("name",s->name);
            row->setAttribute("bypass",s->bypass);
            row->setAttribute("macro",s->macroId);
            MemoryBlock data;
            if(s->child) s->child->getStateInformation(data);
            else data=s->missingState;
            require(data.getSize()<maxStateBytes,"Slot state too large");
            // Keep binary text in a dedicated node. JUCE's single-line writer
            // does not support text mixed with element siblings here.
            row->createNewChildElement("STATE")->addTextElement(data.toBase64Encoding());
            // WaveShell 10 can restore the sound but leave stale control values.
            // Keep the exposed controls alongside it, using the exact version,
            // class, parameter ID and display name as compatibility checks.
            if(s->child && s->waveVersion.isNotEmpty())
            {
                auto* knobs=row->createNewChildElement("WAVES");
                knobs->setAttribute("version",s->waveVersion);
                for(auto* p:s->params())
                {
                    float v=p->getValue();
                    if(!(v>=0.f && v<=1.f)) continue;
                    auto* k=knobs->createNewChildElement("P");
                    k->setAttribute("id",p->getParameterID());
                    k->setAttribute("name",p->getName(128));
                    k->setAttribute("v",(double)v);
                }
            }
            else if(s->missingControls) row->addChildElement(new XmlElement(*s->missingControls));
        }
        MemoryBlock data;
        copyXmlToBinary(rootXml,data);
        require(data.getSize()<maxStateBytes,"Rack exceeds the 128 MB state limit");
        return data;
    }
    void restore(const void* src,int size,bool project)
    {
        require(size>0 && size<maxStateBytes,"Invalid rack size");
        auto xml=getXmlFromBinary(src,size);
        require(xml && xml->hasTagName("DUET_RACK") && xml->getIntAttribute("version")==1 &&
                xml->getStringAttribute("role")==role,"Wrong rack type or version");
        Chain next;
        StringArray unavailable;
        std::array<float,count> normalized{};
        for(int i=0;i<count;++i)
        {
            normalized[i]=(float)xml->getDoubleAttribute("m"+String(i),0);
            require(normalized[i]>=0 && normalized[i]<=1,"Invalid macro value");
        }
        auto list=xml->getNumChildElements()>0 ? inventory() : std::vector<PluginDescription>{};
        for(auto* row:xml->getChildWithTagNameIterator("SLOT"))
        {
            const int i=row->getIntAttribute("n",-1);
            require(isPositiveAndBelow(i,count) && !next[i],"Invalid slot position");
            MemoryBlock data;
            auto* chunk=row->getChildByName("STATE");
            const auto encoded=(chunk ? chunk : row)->getAllSubText();
            const auto sizeText=encoded.upToFirstOccurrenceOf(".",false,false);
            require(sizeText.isNotEmpty() && sizeText.length()<=9 && sizeText.containsOnly("0123456789") &&
                    sizeText.getIntValue()<maxStateBytes && data.fromBase64Encoding(encoded),"Slot state is damaged");
            const String identifier=row->getStringAttribute("id");
            try { next[i]=createSlot(i,identifier,list,&data); }
            catch(const std::exception&)
            {
                if(!project) throw;
                next[i]=std::make_unique<Slot>();
                next[i]->identifier=identifier;
                next[i]->name=row->getStringAttribute("name");
                next[i]->missingState=std::move(data);
                unavailable.add(next[i]->name);
            }
            auto& s=*next[i];
            if(auto* knobs=row->getChildByName("WAVES"))
            {
                if(!s.child) s.missingControls=std::make_unique<XmlElement>(*knobs);
                else if(s.waveVersion.isNotEmpty() && knobs->getStringAttribute("version")==s.waveVersion)
                {
                    std::map<String,Param*> byID;
                    for(auto* p:s.params()) byID[p->getParameterID()]=p;
                    for(auto* k:knobs->getChildWithTagNameIterator("P"))
                    {
                        auto found=byID.find(k->getStringAttribute("id"));
                        if(found==byID.end()) continue;
                        auto* p=found->second;
                        const float v=(float)k->getDoubleAttribute("v",-1.);
                        if(v>=0 && v<=1 && p->getValue()!=v && p->getName(128)==k->getStringAttribute("name"))
                            p->setValueNotifyingHost(v);
                    }
                }
            }
            s.bypass=row->getBoolAttribute("bypass");
            s.macroId=row->getStringAttribute("macro");
            if(s.macroId.isNotEmpty()) s.mapped=s.find(s.macroId);
            s.previous=normalized[i];
        }
        closeWindow();
        {
            const ScopedLock guard(getCallbackLock());
            slots.swap(next);
            for(int i=0;i<count;++i) static_cast<AudioProcessorParameter*>(macros[i])->setValue(normalized[i]);
        }
        if(project)
        {
            label=xml->getStringAttribute("label").substring(0,48);
            static_cast<AudioProcessorParameter*>(link)->setValue(0);
            linked=false;
        }
        else for(int i=0;i<count;++i) macros[i]->setValueNotifyingHost(normalized[i]);
        refreshLatency();
        changed(true);
        if(project) modified=false;
        status=unavailable.isEmpty()?"Chain restored":"Unavailable / "+unavailable.joinIntoString(", ");
    }
    void getStateInformation(MemoryBlock& dest) override
    {
        MessageManagerLock lock;
        try {dest=snapshot();}
        catch(const std::exception& e) {status=e.what(); dest.reset();}
    }
    void setStateInformation(const void* data,int size) override
    {
        if(!size) return;
        const auto task=[&] {
            try {restore(data,size,true);}
            catch (const std::exception& e) {status=e.what();}
        };
        if (MessageManager::getInstance()->isThisTheMessageThread()) task();
        else MessageManager::callSync([&]{task(); return true;});
    }
    void saveChain(String name)
    {
        auto dest=namedFile(name);
        require(presets().createDirectory().wasOk() && !dest.exists(),"Choose a new preset name");
        auto state=snapshot();
        TemporaryFile staged(dest);
        require(staged.getFile().replaceWithData(state.getData(),state.getSize()) && !dest.exists()
               && staged.getFile().moveFileTo(dest),"Could not save preset");
        status="Saved "+name;
    }
    void recallChain(String name)
    {
        auto source=namedFile(name);
        MemoryBlock state;
        require(source.getSize()>0 && source.getSize()<maxStateBytes && source.loadFileAsData(state),"Cannot read this chain");
        restore(state.getData(),(int)state.getSize(),false);
    }
