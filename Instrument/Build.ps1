param([int]$Jobs=5,[switch]$Configure,[switch]$SynthOnly)
$ErrorActionPreference="Stop"
$vswhere="${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.VC.CMake.Project -property installationPath -version '[17.0,18.0)' -latest
if (!$vs) { $vs = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.VC.CMake.Project -property installationPath -latest }
if (!$vs) { throw "Install Visual Studio Build Tools with C++ desktop tools and CMake." }
Import-Module "$vs\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64"
$env:CMAKE_BUILD_PARALLEL_LEVEL=$Jobs
Set-Location -LiteralPath $PSScriptRoot
if ($Configure -or !(Test-Path build/build.ninja)) {
    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
    if ($LASTEXITCODE) { throw 'Configure failed' }
}
$targets = @('DuetSynth_VST3','DuetSynth_Standalone','Duet')
if (!$SynthOnly) { $targets+='DuetInsert_VST3' }
cmake --build build --parallel $Jobs --target @targets
if ($LASTEXITCODE) { throw 'Build failed' }
