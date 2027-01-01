cmake_minimum_required(VERSION 3.22)
project(RackCheck VERSION 1.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
add_compile_options(/utf-8 /bigobj)
add_subdirectory(../../JUCE juce_build EXCLUDE_FROM_ALL)
add_executable(RackCheck RackCheck.cpp)
target_compile_definitions(RackCheck PRIVATE JUCE_PLUGINHOST_VST3=1 JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0 JUCE_MODAL_LOOPS_PERMITTED=1)
target_link_libraries(RackCheck PRIVATE juce::juce_audio_processors_headless)
add_executable(DuetPrint ../../Tools/host.cpp)
target_compile_definitions(DuetPrint PRIVATE JUCE_PLUGINHOST_VST3=1 JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0 JUCE_MODAL_LOOPS_PERMITTED=1)
target_link_libraries(DuetPrint PRIVATE juce::juce_audio_processors_headless)
if(WIN32)
    add_executable(DuetBench ../../Tools/bench.cpp)
    target_compile_definitions(DuetBench PRIVATE JUCE_PLUGINHOST_VST3=1 JUCE_WEB_BROWSER=0
        JUCE_USE_CURL=0 JUCE_MODAL_LOOPS_PERMITTED=1)
    target_link_libraries(DuetBench PRIVATE juce::juce_audio_processors_headless)
endif()

# Optional in-process rendering of the rack's own JUCE editor. Use the release
# libraries produced by the plug-in build so no extra copy of JUCE is built.
function(snapshot target product synth)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../build/${target}_artefacts/Release/${product}_SharedCode.lib")
        add_executable(${target}Image Snapshot.cpp)
        set_target_properties(${target}Image PROPERTIES MSVC_RUNTIME_LIBRARY "MultiThreaded")
        target_compile_definitions(${target}Image PRIVATE
            JUCE_GLOBAL_MODULE_SETTINGS_INCLUDED=1 JUCE_PLUGINHOST_VST3=1 JUCE_USE_CURL=0
            JUCE_WEB_BROWSER=0 JUCE_USE_FLAC=0 JUCE_USE_OGGVORBIS=0
            JUCE_MODULE_AVAILABLE_juce_audio_processors=1 JUCE_MODULE_AVAILABLE_juce_gui_basics=1
            JUCE_MODULE_AVAILABLE_juce_graphics=1 JUCE_MODULE_AVAILABLE_juce_gui_extra=1
            JucePlugin_IsSynth=${synth} JucePlugin_Name="${product}")
        target_include_directories(${target}Image PRIVATE ../../JUCE/modules)
        target_link_libraries(${target}Image PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../build/${target}_artefacts/Release/${product}_SharedCode.lib")
    endif()
endfunction()
snapshot(RackFx "Duet Rack FX" 0)
snapshot(RackKeys "Duet Rack Instrument" 1)
