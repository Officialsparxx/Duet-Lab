#include "Rack.h"
#include "Editor.h"

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new rack::Rack; }