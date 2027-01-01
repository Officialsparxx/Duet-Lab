// Draw the processor's JUCE editor off screen. No native window is opened.
#include "../Rack.h"
#include "../Editor.h"
#include <iostream>

using namespace juce;

int main(int argc, char** argv)
{
    try
    {
        ScopedJuceInitialiser_GUI init;
        std::unique_ptr<AudioProcessor> owner(createPluginFilter());
        auto& processor = dynamic_cast<rack::Rack&>(*owner);
        processor.prepareToPlay(48000.0,512);
        std::unique_ptr<AudioProcessorEditor> editor(processor.createEditorAndMakeActive());
        auto& desk = dynamic_cast<rack::Desk&>(*editor);
        auto snap = [&](String mode)
        {
            desk.sync();
            auto image = desk.createComponentSnapshot(desk.getLocalBounds());
            MemoryOutputStream bytes;
            PNGImageFormat png;
            auto path = File::getSpecialLocation(File::currentExecutableFile)
                            .getSiblingFile(processor.getName()+" "+mode+".png");
            rack::require(png.writeImageToStream(image,bytes)
                       && path.replaceWithData(bytes.getData(),bytes.getDataSize()),"PNG failed");
            std::cout << path.getFullPathName() << std::endl;
        };
        snap("empty");
        auto load = [&](int index, String name)
        {
            for (const auto& d:desk.catalog)
                if(d.name==name)
                {
                    processor.loadSlot(index,d.createIdentifierString());
                    return;
                }
            rack::require(false,"Missing "+name);
        };
        load(0,argc>1 ? String(argv[1]) : rack::keys ? "Baervaag":"Focusrite Red 2 EQ");
        load(1,"FreeAMP");
        processor.setLabel(rack::keys ? "Midnight pluck" : "Drum parallel");
        desk.sync();
        desk.choose(0);
        desk.switchMode(true);
        desk.results.selectRow(1);
        desk.refreshValue();
        processor.setMap(0,desk.selectedId);
        *processor.link=true;
        processor.status="Listening for local commands";
        snap("controls");
        desk.switchMode(false);
        desk.vendor=1;
        desk.search.setText(rack::keys ? "Bass":"SSL",false);
        desk.rebuild();
        snap("search");
        auto* plugin = processor.slots[0]->child.get();
        {
            // Construct and dispose of the wrapped native editor without
            // attaching any peer to the desktop or manipulating a window.
            std::unique_ptr<AudioProcessorEditor> native(plugin->createEditorAndMakeActive());
            rack::require(native!=nullptr,"No child editor");
            std::cout << plugin->getName() << " editor " << native->getWidth() << " x "
                      << native->getHeight() << std::endl;
        }
        rack::require(plugin->getActiveEditor()==nullptr,"Stale child editor after close");
        editor.reset();
        processor.releaseResources();
        return 0;
    }
    catch(const std::exception& e)
    {
        std::cerr<<e.what()<<std::endl;
        return 1;
    }
}
