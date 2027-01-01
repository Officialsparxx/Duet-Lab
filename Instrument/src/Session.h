#pragma once
#include "Room.h"
#include "Library.h"

namespace duet {
inline String safeTag(String s, int len) {
    return s.trim().removeCharacters("\n\r\t").substring(0,len);
}
inline String groupName(String roomName) {
    char tag[24]{};
    safeTag(roomName,23).copyToUTF8(tag,sizeof(tag));
    return tag[0] ? String::fromUTF8(tag) : String("Studio");
}
inline var describePeer(const Peer& peer) {
    auto obj=new DynamicObject(); var data(obj);
    obj->setProperty("id",String::fromUTF8(peer.id));
    obj->setProperty("label",String::fromUTF8(peer.label));
    obj->setProperty("kind",peer.insert?"insert":"synth");
    obj->setProperty("patch",String::fromUTF8(peer.patch));
    obj->setProperty("mode",peer.leader?"lead":peer.follow?"follow":"observe");
    obj->setProperty("linked",bool(peer.linked));
    auto choice=[&](const char* id,float n){return display(*findSpec(id),n);};
    obj->setProperty("key",choice("key",peer.key));
    obj->setProperty("scale",choice("scale",peer.scale));
    obj->setProperty("clock",choice("clock",float(peer.clock)));
    obj->setProperty("part",choice("role",peer.role));obj->setProperty("style",choice("style",peer.style));
    obj->setProperty("progression",choice("progression",peer.progression));
    obj->setProperty("bars",choice("bars",peer.bars));
    obj->setProperty("bpm",peer.hostBpm);obj->setProperty("freeTempo",peer.tempo);
    obj->setProperty("swing",peer.swing);obj->setProperty("seed",peer.seed);
    obj->setProperty("density",peer.density);obj->setProperty("variation",peer.variation);
    obj->setProperty("gate",peer.noteGate);
    obj->setProperty("inputPeakDbfs",peer.inputDb);obj->setProperty("outputPeakDbfs",peer.outputDb);
    obj->setProperty("gainReductionDb",peer.gr);obj->setProperty("bassRelativeDb",peer.lowDb);
    obj->setProperty("highRelativeDb",peer.highDb);obj->setProperty("correlation",peer.correlation);
    return data;
}
inline String context(const Peer& self,const std::vector<Peer>& peers) {
    auto obj=new DynamicObject(); var result(obj);
    obj->setProperty("room",String::fromUTF8(self.room));
    obj->setProperty("self",describePeer(self));
    Array<var> list;
    for (auto& peer:peers) list.add(describePeer(peer));
    obj->setProperty("peers",list);
    return JSON::toString(result,false,4);
}
}
