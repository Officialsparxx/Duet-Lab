#pragma once
#include "Controls.h"

namespace duet {

// The processor owns discovery and musical sync. The panel reads published
// values on the message thread and never changes a peer's settings directly.
class RoomPanel final : public Component, public TooltipClient, private Timer {
    Processor& p;
    const Colour accent;
    TextEditor room, track;
    ComboBox mode;
    TextButton apply, link, previous, next;
    Peer me{};
    int page = 0, noticeTicks = 0;
    String notice;
    static constexpr int top = 86, rowHeight = 31, perPage = 3;

    static String str(const char* s) { return String::fromUTF8(s); }
    static int modeOf(const Peer& who) { return who.leader ? 1 : who.follow ? 2 : 0; }
    static String choice(const char* name, float value) {
        return display(*findSpec(name), std::isfinite(value) ? value : 0.f);
    }
    static String db(float value, int decimals = 1) {
        if (!std::isfinite(value) || value <= -100.f) return "--";
        return decimals == 0 ? String(roundToInt(value)) : String(value,decimals);
    }
    int pageCount() const { return std::max(1, (int(p.peers.size()) + perPage - 1) / perPage); }
    const Peer* rowAt(int i) const {
        if (i == 0) return &me;
        const int index = page * perPage + i - 1;
        if (i < 1 || i > perPage || index >= int(p.peers.size())) return nullptr;
        const auto& peer = p.peers[size_t(index)];
        // There may be one refresh interval between changing rooms and discovery.
        return std::strcmp(peer.room,me.room) == 0 ? &peer : nullptr;
    }
    const Peer* at(Point<int> point) const {
        return point.y < top ? nullptr : rowAt((point.y-top)/rowHeight);
    }
    void say(String message) { notice = message; noticeTicks = 20; repaint(); }
    void loadFields() {
        room.setText(str(me.room), false);
        track.setText(str(me.label), false);
        mode.setSelectedId(modeOf(me)+1, dontSendNotification);
    }
    void commit() {
        const String name = room.getText().trim(), label = track.getText().trim();
        if (name.isEmpty() || name.getNumBytesAsUTF8() >= sizeof(me.room)) {
            say("Enter a room name of 1 to 23 UTF-8 bytes."); return;
        }
        if (label.getNumBytesAsUTF8() >= sizeof(me.label)) {
            say("Shorten the track name to 47 UTF-8 bytes."); return;
        }
        const bool moved = name != str(me.room);
        // Don't carry permission to control the room across a room change.
        if (moved) { p.hub = false; page = 0; }
        p.configure(name,label,mode.getSelectedId()-1);
        me = p.self();
        loadFields();
        refreshPage();
        say("Room settings applied. " + str(me.room) + "   /   " + mode.getText());
    }
    void toggleLink() {
        if (!p.hub && room.getText().trim() != str(me.room)) {
            say("Apply the room name before linking."); return;
        }
        p.hub = !p.hub;
        refreshPage();
        say(p.hub ? "Local control is enabled for this room while this editor stays open."
                  : "This editor stopped sharing the room. Other active links stay on.");
    }
    void refreshPage() {
        const int pages = pageCount();
        page = jlimit(0,pages-1,page);
        previous.setVisible(pages > 1); next.setVisible(pages > 1);
        link.setButtonText(p.hub ? "Unlink room" : "Link room");
        link.setToggleState(p.hub,dontSendNotification);
        repaint();
    }
    void step(int amount) {
        const int pages = pageCount();
        page = (page + amount + pages) % pages;
        repaint();
    }
    void timerCallback() override {
        if (!isShowing()) return;
        auto now = p.self();
        const bool changed = std::strcmp(me.room,now.room) != 0 ||
            std::strcmp(me.label,now.label) != 0 || modeOf(me) != modeOf(now);
        me = now;
        if (changed) { loadFields(); page = 0; }
        if (noticeTicks > 0) --noticeTicks;
        refreshPage();
    }
    void drawRow(Graphics& g, const Peer& who, int i, int leads) {
        const int y = top + rowHeight*i;
        const auto colour = who.insert ? mint : apricot;
        if (!i) box(g,{10,y,940,30},accent.withAlpha(.085f),5);
        else if (i%2 == 0) box(g,{10,y,940,30},base.withAlpha(.32f),5);
        box(g,{14,y+7,3,16},colour,1.5f);
        auto cell = [&](String value,int x,int w,Colour ink,bool bold = false) {
            text(g,value,{x,y,w,30},14,ink,bold,Justification::centredLeft);
        };
        auto label = str(who.label);
        if (label.isEmpty()) label = who.insert ? "Insert" : "Synth";
        cell((i ? "" : "You / ") + label,24,118,i ? light : accent,true);
        cell(str(who.id),148,71,who.linked ? mint : secondary,who.linked != 0);
        const bool conflict = leads > 1 && (who.follow || who.leader);
        const bool waiting = who.follow && leads == 0;
        const String sync = conflict ? "Conflict" : waiting ? "Waiting" :
                            who.leader ? "Lead" : who.follow ? "Follow" : "Observe";
        cell(sync,223,72,conflict || waiting ? apricot : who.leader ? ice : secondary,true);
        cell(who.insert ? String("Insert") : choice("role",who.role),301,59,colour,true);
        cell(str(who.patch).replace(" / ","  /  "),365,172,light);
        cell(choice("key",who.key)+" "+choice("scale",who.scale)+" / "+choice("style",who.style),
             544,145,secondary);
        // Follow synchronizes the free tempo. The host can supply a different
        // playback tempo and may suspend processing while the transport is idle.
        cell(String(roundToInt(who.tempo)),695,41,light,true);
        cell(db(who.lowDb,0)+" / "+db(who.highDb,0),740,76,secondary);
        const float level = std::isfinite(who.outputDb) ? who.outputDb : -120.f;
        const auto meter = level >= 0 ? Colour(0xffff8579) : level > -6 ? apricot : mint;
        box(g,{820,y+12,72,6},base,3);
        const int width = roundToInt(72.f*jlimit(0.f,1.f,(level+60.f)/60.f));
        if (width > 0) box(g,{820,y+12,width,6},meter,2);
        text(g,db(level),{895,y,46,30},14,level >= 0 ? meter : light,true,Justification::centredRight);
    }
public:
    RoomPanel(Processor& proc,Colour highlight) : p(proc),accent(highlight),me(p.self()) {
        setSize(960,222);
        auto field = [this](TextEditor& editor,int x,int width,int length,String tooltip) {
            addAndMakeVisible(editor);
            editor.setBounds(x,10,width,31);
            editor.setFont(face(15));
            editor.setIndents(7,6);
            editor.setInputRestrictions(length);
            editor.setTooltip(tooltip);
            editor.onReturnKey = [this]{ commit(); };
            editor.onEscapeKey = [this]{ loadFields(); };
        };
        field(room,59,144,23,"Match the room name exactly across instances in the same DAW process.");
        field(track,259,148,38,"Name this instance, such as Verse lead, Vocal prep or Vocal finish.");
        track.setTextToShowWhenEmpty(p.insert ? "Insert" : "Synth",secondary);
        addAndMakeVisible(mode);
        mode.setBounds(415,10,112,31);
        mode.addItemList({"Observe","Lead","Follow"},1);
        mode.setTooltip("Observe keeps local controls. Lead publishes the arrangement. Follow copies one leader while leaving the part and sound independent.");
        auto button = [this](TextButton& b,int x,int width,String caption,String tooltip,auto action) {
            addAndMakeVisible(b);
            b.setBounds(x,10,width,31);
            b.setButtonText(caption);
            b.setTooltip(tooltip);
            b.onClick = action;
        };
        button(apply,534,66,"Apply","Save the room, track name and sync mode in the project.",[this]{ commit(); });
        apply.setColour(TextButton::textColourOffId,accent);
        button(link,607,111,"Link room","Allow external local control of every Duet instance in this room and DAW process while this editor stays open.",[this]{ toggleLink(); });
        button(previous,819,31,"<","Previous tracks",[this]{ step(-1); });
        button(next,915,31,">","Next tracks",[this]{ step(1); });
        loadFields();
        refreshPage();
        startTimerHz(6);
    }
    ~RoomPanel() override { stopTimer(); }

    void paint(Graphics& g) override {
        box(g,getLocalBounds(),card,10);
        text(g,"ROOM",{13,10,43,31},13,secondary,true);
        text(g,"TRACK",{207,10,48,31},13,secondary,true);
        int leads = me.leader != 0, connected = me.linked != 0;
        for (const auto& peer : p.peers) {
            leads += peer.leader != 0;
            connected += peer.linked != 0;
        }
        const int total = int(p.peers.size()) + 1;
        text(g,String(total)+(total == 1 ? " instance" : " instances"),
             {727,10,pageCount() > 1 ? 86 : 213,31},14,light,true,Justification::centredRight);
        if (pageCount() > 1) text(g,String(page+1)+" / "+String(pageCount()),{851,10,63,31},14,secondary,true);
        const String help = "Follow locks key, scale, style, progression, bars, tempo, swing, variation and seed to one leader.";
        const String hint = "Link room lets a local collaborator edit all instances in this room until you close this editor.";
        text(g,noticeTicks > 0 ? notice : link.isMouseOver() ? hint : help,
             {15,43,679,22},14,noticeTicks > 0 ? accent : secondary,false,Justification::centredLeft);
        const String state = (leads > 1 ? "Multiple leads" : leads == 1 ? "One lead" : "No lead")
            + String("    /    ") + String(connected) + " linked";
        text(g,state,{692,43,249,22},14,leads > 1 ? apricot : connected ? mint : ice,true,Justification::centredRight);
        auto header = [&](String title,int x,int width) {
            text(g,title,{x,64,width,21},12,secondary,true,Justification::centredLeft);
        };
        header("TRACK",24,118); header("ID",148,71); header("SYNC",223,72); header("PART",301,59);
        header("PATCH",365,172); header("KEY / STYLE",544,145); header("TEMPO",695,41);
        header("LO / HI",740,76); header("OUTPUT   dBFS",820,124);
        for (int i = 0; i <= perPage; ++i)
            if (auto* peer = rowAt(i)) drawRow(g,*peer,i,leads);
        if (p.peers.empty()) {
            text(g,"Add Duet Synth or Insert on another track in this DAW process.",{18,136,924,25},16,light,true);
            text(g,"Match the room name exactly. Choose one Lead, then Follow on the parts you want to sync.",
                 {18,162,924,25},14,secondary);
        }
    }
    void mouseWheelMove(const MouseEvent& event, const MouseWheelDetails& wheel) override {
        if (pageCount() > 1 && event.y >= top && wheel.deltaY != 0) step(wheel.deltaY < 0 ? 1 : -1);
        else Component::mouseWheelMove(event,wheel);
    }
    void mouseDown(const MouseEvent& event) override {
        if (event.x < 148 || event.x >= 219 || !event.mods.isLeftButtonDown()) return;
        if (auto* who = at(event.getPosition())) {
            SystemClipboard::copyTextToClipboard(str(who->id));
            say("Copied instance ID   /   " + str(who->id));
        }
    }
    String getTooltip() override {
        const auto point = getMouseXYRelative();
        if (point.x >= 695 && point.x < 740 && point.y >= 64 && point.y < top)
            return "Free loop tempo in BPM. Your DAW supplies playback tempo in Host mode.";
        if (point.x >= 740 && point.x < 816 && point.y >= 64 && point.y < top)
            return "Approximate low and high energy in dB relative to the full signal.";
        if (auto* who = at(point)) {
            const auto modeName = who->leader ? "Lead" : who->follow ? "Follow" : "Observe";
            return str(who->patch) + "   /   " + modeName + (who->linked ? "   /   Linked" : "")
                + "\nFree tempo " + String(roundToInt(who->tempo)) + " BPM    Last playback " + String(who->hostBpm,1) + " BPM"
                + "\nInput " + db(who->inputDb) + " dBFS    Output " + db(who->outputDb)
                + " dBFS    GR " + db(who->gr) + " dB\nLow " + db(who->lowDb)
                + " dB rel.    High " + db(who->highDb) + " dB rel.    L/R " + String(who->correlation,2)
                + "\nClick the ID to copy it.";
        }
        return {};
    }
};
} // namespace duet
