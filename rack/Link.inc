    // Timer lives on the processor, so closing the GUI never stops Link.
    static void prop(var& v,Identifier k,var data) {v.getDynamicObject()->setProperty(k,data);}
    String makeReport()
    {
        var obj(new DynamicObject);
        prop(obj,"pid",_getpid()); prop(obj,"id",id); prop(obj,"label",label);
        prop(obj,"role",role); prop(obj,"linked",linked); prop(obj,"revision",String(rev));
        Array<var> rows;
        for(int i=0;i<count;++i)
        {
            var row(new DynamicObject);
            auto* s=linked ? slots[i].get() : nullptr;
            prop(row,"index",i+1); prop(row,"name",s?s->name:String());
            prop(row,"uid",s?s->identifier:String()); prop(row,"macro",s?s->macroId:String());
            prop(row,"bypass",s && s->bypass); prop(row,"missing",s && !s->child);
            Array<var> parameters;
            if(s)
                for(auto* p:s->params())
                {
                    var entry(new DynamicObject);
                    auto v=p->getValue();
                    prop(entry,"id",p->getParameterID()); prop(entry,"name",p->getName(128));
                    prop(entry,"value",std::isfinite(v)?(double)v:0.0);
                    prop(entry,"unit",p->getLabel()); prop(entry,"display",p->getText(v,72));
                    parameters.add(entry);
                }
            prop(row,"parameters",parameters); rows.add(row);
        }
        prop(obj,"slots",rows);
        return JSON::toString(obj,true,9);
    }
    void publish()
    {
        auto report=makeReport();
        auto f=packet(".json");
        if(report!=lastPublished || !f.existsAsFile())
        {
            require(f.replaceWithText(report,false,false,"\n"),"Could not publish rack state");
            lastPublished=report;
        }
        else f.setLastModificationTime(Time::getCurrentTime());
    }
    void dispatch(const var& cmd)
    {
        require(linked && link->get(),"Link is off");
        require(cmd["id"].toString()==id && cmd["revision"].toString()==String(rev),"Rack ID or revision changed");
        const auto op=cmd["op"].toString();
        const auto& value=cmd["value"];
        if(op=="save" || op=="recall" || op=="label")
        {
            require(value.isString(),"Missing name");
            if(op=="save") saveChain(value.toString());
            if(op=="recall") recallChain(value.toString());
            if(op=="label") setLabel(value.toString());
            return;
        }
        require(cmd["slot"].isInt() && (int)cmd["slot"]>=1 && (int)cmd["slot"]<=count,"Invalid slot");
        const int i=int(cmd["slot"])-1;
        if(op=="load") loadSlot(i,value.toString());
        else if(op=="import" && value.isString())
        {
            const auto name=namedFile(value.toString()).getFileNameWithoutExtension();
            importPreset(i,root().getChildFile("imports").getChildFile(name+".vstpreset"));
        }
        else if(op=="remove")
        {
            require(slots[i]!=nullptr,"Slot is empty"); replaceSlot(i,nullptr);
        }
        else if(op=="bypass" && value.isBool()) setBypass(i,bool(value));
        else if(op=="map" && value.isString()) setMap(i,value.toString());
        else if(op=="set")
        {
            auto* edits=cmd["values"].getDynamicObject();
            require(edits!=nullptr,"Missing parameter values");
            std::map<String,float> values;
            const auto& fields=edits->getProperties();
            for(int k=0;k<fields.size();++k)
            {
                const auto& v=fields.getValueAt(k);
                require((v.isInt() || v.isDouble()) && (double)v>=0 && (double)v<=1,"Use numeric values between 0 and 1");
                values[fields.getName(k).toString()]=(float)v;
            }
            adjust(i,values);
        }
        else require(false,"Unknown command or invalid value");
    }
    void receive()
    {
        auto f=packet(".cmd");
        const int64 age=Time::currentTimeMillis()-f.getLastModificationTime().toMilliseconds();
        var cmd=f.getSize()<=128*1024 ? JSON::parse(f) : var();
        const String token=cmd["token"].toString();
        bool ok=false;
        if(!f.deleteFile()) return;
        try
        {
            require(token.isNotEmpty() && token.length()<=128 && token.containsOnly(letters+"-_" ),"Missing or invalid token");
            require(age>=-1000 && age<=15000,"Expired request");
            dispatch(cmd);
            status="Link  /  "+cmd["op"].toString()+" complete";
            ok=true;
        }
        catch (const std::exception& e) { status=e.what(); }
        try {publish();}
        catch (const std::exception&) {status="Read-back failed. Check settings before retrying."; ok=false;}
        var ack(new DynamicObject);
        prop(ack,"token",token); prop(ack,"ok",ok); prop(ack,"message",status);
        packet(".ack").replaceWithText(JSON::toString(ack,true),false,false,"\n");
    }
    void timerCallback() override
    {
        if(busy) return;
        const ScopedValueSetter<bool> lock(busy,true);
        if(window && !window->isVisible()) closeWindow();
        if(modified)
        {
            modified=false;
            updateHostDisplay(ChangeDetails().withNonParameterStateChanged(true));
        }
        const bool change=linked!=link->get();
        if(change)
        {
            linked=link->get();
            ++rev;
            status=linked?"Listening for local commands":"Link off";
        }
        const bool pulse=(ticks++ % 6)==0;
        if(pulse) refreshLatency();
        try
        {
            if((linked || change || pulse) && packet(".cmd").existsAsFile()) receive();
            else if(change || pulse) publish();
        }
        catch (const std::exception& e) {status=e.what();}
    }
