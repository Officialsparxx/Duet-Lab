$ErrorActionPreference='Stop'
$vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.VC.CMake.Project -property installationPath -latest
Import-Module "$vs\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64"
$env:CMAKE_BUILD_PARALLEL_LEVEL=4
Set-Location -LiteralPath $PSScriptRoot
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release *> config.log
if($LASTEXITCODE){Get-Content config.log -Tail 16;throw 'Configure failed'}
cmake --build build --target RackFx_VST3 RackKeys_VST3 --parallel 6 *> build.log
if($LASTEXITCODE){Get-Content build.log -Tail 14;throw 'Build failed'}
Get-Content build.log -Tail 5