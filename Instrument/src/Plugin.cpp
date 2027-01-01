#include "Editor.h"
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() {return new duet::Processor(!JucePlugin_IsSynth);}
