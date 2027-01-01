cmake_minimum_required(VERSION 3.22)
project(DuetRack VERSION 0.1.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
add_compile_options(/bigobj /utf-8)
add_subdirectory(../JUCE juce_build EXCLUDE_FROM_ALL)

function(rack target product code synth)
    juce_add_plugin(${target} COMPANY_NAME "Duet Lab" BUNDLE_ID "audio.duetlab.${target}"
        PLUGIN_MANUFACTURER_CODE DueT PLUGIN_CODE ${code} FORMATS VST3
        IS_SYNTH ${synth} PRODUCT_NAME "${product}" NEEDS_MIDI_INPUT TRUE
        NEEDS_MIDI_OUTPUT FALSE IS_MIDI_EFFECT FALSE EDITOR_WANTS_KEYBOARD_FOCUS TRUE
        COPY_PLUGIN_AFTER_BUILD FALSE)
    target_link_options(${target}_VST3 PRIVATE "/MAP:${CMAKE_CURRENT_BINARY_DIR}/${target}.map")
    target_sources(${target} PRIVATE Rack.cpp)
    target_compile_definitions(${target} PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0
        JUCE_VST3_CAN_REPLACE_VST2=0 JUCE_PLUGINHOST_VST3=1
        JUCE_USE_FLAC=0 JUCE_USE_OGGVORBIS=0 JUCE_DISPLAY_SPLASH_SCREEN=0)
    target_link_libraries(${target} PRIVATE juce::juce_audio_processors juce::juce_recommended_config_flags)
endfunction()
rack(RackFx "Duet Rack FX" DrfX FALSE)
rack(RackKeys "Duet Rack Instrument" DriK TRUE)

include(catalog/WaveFix.cmake)
duet_wave_fix(RackFx)
