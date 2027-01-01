cmake_minimum_required(VERSION 3.22)
project(Duet VERSION 0.7.1 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
if(MSVC)
    add_compile_options(/utf-8 /bigobj)
endif()
if(DEFINED DUET_JUCE_DIR)
    add_subdirectory("${DUET_JUCE_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/JUCE")
elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../JUCE/CMakeLists.txt")
    add_subdirectory(../JUCE juce_build EXCLUDE_FROM_ALL)
elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/JUCE/CMakeLists.txt")
    add_subdirectory(JUCE)
else()
    include(FetchContent)
    FetchContent_Declare(JUCE GIT_REPOSITORY https://github.com/juce-framework/JUCE.git
        GIT_TAG 8.0.18-security GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(JUCE)
endif()
function(duet_common target)
    target_compile_definitions(${target} PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0
        JUCE_VST3_CAN_REPLACE_VST2=0 JUCE_USE_FLAC=0 JUCE_USE_OGGVORBIS=0
        JUCE_USE_MP3AUDIOFORMAT=0 JUCE_DISPLAY_SPLASH_SCREEN=0)
    target_link_libraries(${target} PRIVATE juce::juce_audio_utils juce::juce_recommended_config_flags)
endfunction()
function(duet_plugin target code name synth formats)
    if(synth)
        set(release_version 0.7.1)
    else()
        set(release_version 0.2.1)
    endif()
    juce_add_plugin(${target} COMPANY_NAME "Duet Lab" BUNDLE_ID "audio.duetlab.${target}"
        VERSION ${release_version}
        PLUGIN_MANUFACTURER_CODE DueT PLUGIN_CODE ${code} FORMATS ${formats}
        PRODUCT_NAME "${name}" IS_SYNTH ${synth} NEEDS_MIDI_INPUT TRUE
        NEEDS_MIDI_OUTPUT FALSE IS_MIDI_EFFECT FALSE EDITOR_WANTS_KEYBOARD_FOCUS FALSE
        COPY_PLUGIN_AFTER_BUILD FALSE)
    target_sources(${target} PRIVATE src/Plugin.cpp src/CarbonData.cpp)
    duet_common(${target})
endfunction()
duet_plugin(DuetSynth DsyA "Duet Synth" TRUE "VST3;Standalone")
duet_plugin(DuetInsert DfxA "Duet Insert" FALSE VST3)
juce_add_console_app(Duet PRODUCT_NAME "Duet" VERSION 0.7.1)
target_sources(Duet PRIVATE src/Tool.cpp src/CarbonData.cpp)
duet_common(Duet)
find_package(Python3 3.12 REQUIRED COMPONENTS Interpreter)
set(factory_root "${CMAKE_CURRENT_SOURCE_DIR}/../Factory")
set(factory_builder "${CMAKE_CURRENT_SOURCE_DIR}/../Tools/Pack.py")
file(GLOB_RECURSE inputs CONFIGURE_DEPENDS LIST_DIRECTORIES false
    "${factory_root}/Programs/*.json" "${factory_root}/Audio/*")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${factory_builder}" "${factory_root}/Wildcards.json" ${inputs})
execute_process(COMMAND "${Python3_EXECUTABLE}" -B "${factory_builder}" COMMAND_ERROR_IS_FATAL ANY)
file(GLOB embedded "${CMAKE_CURRENT_SOURCE_DIR}/generated/Library*.bin")
list(APPEND embedded "${CMAKE_CURRENT_SOURCE_DIR}/generated/Library.rcinc")
configure_file(src/Carbon.rc.in Carbon.rc @ONLY)
set_source_files_properties("${CMAKE_CURRENT_BINARY_DIR}/Carbon.rc" PROPERTIES
    OBJECT_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/layer/bank/Bank.bin;${CMAKE_CURRENT_SOURCE_DIR}/layer/kitbank/Kit.bin;${CMAKE_CURRENT_SOURCE_DIR}/studio/Studio.bin;${CMAKE_CURRENT_SOURCE_DIR}/banks05/Sessions.bin;${embedded}")
foreach(target IN ITEMS DuetSynth_VST3 DuetSynth_Standalone Duet)
    target_include_directories(${target} PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/generated")
    target_sources(${target} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/Carbon.rc")
endforeach()
# JUCE's Windows resource rule needs this dependency to track version bumps
# in an existing Ninja tree (otherwise the PE can retain the previous version).
foreach(target IN ITEMS DuetSynth DuetInsert Duet)
    set(rcdir "${CMAKE_CURRENT_BINARY_DIR}/${target}_artefacts/JuceLibraryCode")
    add_custom_command(OUTPUT "${rcdir}/${target}_resources.rc"
        APPEND DEPENDS "${rcdir}/Info.txt")
endforeach()
