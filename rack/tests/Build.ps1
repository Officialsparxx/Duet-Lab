param([switch]$Snapshots)
$ErrorActionPreference = 'Stop'
$vswhere = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.VC.CMake.Project -property installationPath -latest
if (!$vs) { throw 'Visual Studio and CMake are required' }
Import-Module "$vs\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64"
$env:CMAKE_BUILD_PARALLEL_LEVEL = 2
cmake -S $PSScriptRoot -B "$PSScriptRoot\build" -G Ninja -DCMAKE_BUILD_TYPE=Release
if ($LASTEXITCODE) { throw 'RackCheck configuration failed' }
$targets = @('RackCheck','DuetPrint','DuetBench')
if ($Snapshots) { $targets += 'RackFxImage','RackKeysImage' }
cmake --build "$PSScriptRoot\build" --parallel 2 --target @targets
if ($LASTEXITCODE) { throw 'RackCheck build failed' }
