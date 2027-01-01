$ErrorActionPreference='Stop'
$vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath -latest
if (!$vs) { throw 'MSVC x64 tools not installed' }
Import-Module "$vs\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64"
Push-Location -LiteralPath $PSScriptRoot
try {
    cl.exe /LD /O2 /fp:precise /std:c++17 /EHsc /W4 /WX /nologo instrument.cpp /Fe:instrument.dll
    if ($LASTEXITCODE) { throw 'Compiler failed' }
} finally {Pop-Location}