#requires -Version 7.0
# Packages and verifies a self-contained updater. This script never runs it.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$TestedSHA256,
    [string]$VST3 = (Join-Path $PSScriptRoot '..\Instrument\build\DuetSynth_artefacts\Release\VST3\Duet Synth.vst3\Contents\x86_64-win'),
    [string]$PreviousSynth = '',
    [string]$Destination = (Join-Path $PSScriptRoot '..\dist\Duet Synth 0.7.1')
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Get-DuetModule {
    param([string]$Directory, [string]$Name, [string]$Version)
    $item = Get-Item -LiteralPath (Join-Path $Directory "$Name.vst3")
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Expected a flat regular $Name.vst3 file from Contents\x86_64-win."
    }
    $info = $item.VersionInfo
    if ($info.CompanyName -cne 'Duet Lab' -or $info.ProductName -cne $Name -or
        $info.FileVersion -notin @($Version, "$Version.0")) {
        throw "Expected Duet Lab $Name $Version."
    }
    $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($item.FullName))
    try {
        if ($reader.ReadUInt16() -ne 0x5A4D) { throw "DOS signature missing in $Name." }
        $reader.BaseStream.Position = 60
        $reader.BaseStream.Position = $reader.ReadUInt32()
        if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0x8664) {
            throw "Expected an x64 Windows module for $Name."
        }
        $reader.BaseStream.Position += 16
        if (!($reader.ReadUInt16() -band 0x2000)) { throw "Expected a DLL for $Name." }
        if ($reader.ReadUInt16() -ne 0x20B) { throw "Expected a PE32+ image for $Name." }
        $reader.BaseStream.Position = 0
        $digest = (Get-FileHash -InputStream $reader.BaseStream -Algorithm SHA256).Hash
    } finally { $reader.Dispose() }
    return [pscustomobject]@{ Name = $item.Name; File = $item.FullName; Digest = $digest }
}

$source = Get-Item -LiteralPath $VST3
if (!$source.PSIsContainer) { throw 'Provide a folder containing the flat Duet Synth.vst3 file.' }
$modules = @(
    Get-DuetModule $source.FullName 'Duet Synth' '0.7.1'
)
if ($modules[0].Digest -ne $TestedSHA256) { throw 'Source differs from the tested 0.7.1 release.' }
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$manifest = Join-Path $PSScriptRoot 'Update.manifest'
$code = Join-Path $PSScriptRoot 'Update.cs'
$directory = [IO.Directory]::CreateDirectory($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination))
$portableDir = [IO.Directory]::CreateDirectory((Join-Path $directory.FullName 'VST3'))
if (($portableDir.Attributes -band [IO.FileAttributes]::ReparsePoint) -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Use regular output directories.' }
$copy = Join-Path $portableDir.FullName 'Duet Synth.vst3'
$out = Join-Path $directory.FullName 'Install Duet Synth.exe'
foreach ($file in $copy, $out, (Join-Path $directory.FullName 'SHA256.txt'), (Join-Path $directory.FullName 'Read me.txt')) {
    if (Test-Path -LiteralPath $file) { throw "Refusing to overwrite $file." }
}
if (Test-Path -LiteralPath (Join-Path $directory.FullName 'Notices')) {throw 'Destination already has Notices.'}
$stage = Join-Path $directory.FullName ('.duet-' + [guid]::NewGuid().ToString('N'))
$stagedCopy = Join-Path $stage 'Duet Synth.vst3'
$exe = Join-Path $stage 'Install Duet Synth.exe'
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    $resources = @()
    foreach ($module in $modules) {
        $name = $module.Name
        $checksum = Join-Path $stage "$name.sha256"
        [IO.File]::WriteAllText($checksum, $module.Digest, [Text.Encoding]::ASCII)
        $resources += "/resource:$($module.File),$name"
        $resources += "/resource:$checksum,$name.sha256"
    }
    & $csc /nologo /target:winexe /optimize+ /platform:x64 /reference:System.Windows.Forms.dll `
        "/win32manifest:$manifest" "/out:$exe" @resources $code
    if ($LASTEXITCODE) { throw 'Updater build failed.' }

    # Inspect managed resources without starting the elevated GUI entry point.
    $app = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($exe))
    if ($app.GetName().Version -ne [version]'0.7.1.0') { throw 'Unexpected updater version.' }
    foreach ($module in $modules) {
        $name = $module.Name
        $embedded = $app.GetManifestResourceStream($name)
        if (!$embedded) { throw "Missing embedded $name." }
        try {
            if ((Get-FileHash -InputStream $embedded -Algorithm SHA256).Hash -cne $module.Digest) {
                throw "The embedded $name differs from the input."
            }
        } finally { $embedded.Dispose() }
        $reader = [IO.StreamReader]::new($app.GetManifestResourceStream("$name.sha256"))
        try {
            if ($reader.ReadToEnd() -cne $module.Digest) { throw "Embedded checksum mismatch for $name." }
        } finally { $reader.Dispose() }
        Write-Output "Verified $name SHA-256 $($module.Digest)"
    }
    Copy-Item -LiteralPath $modules[0].File -Destination $stagedCopy
    if ((Get-FileHash -LiteralPath $stagedCopy).Hash -cne $modules[0].Digest) { throw 'Staged plug-in mismatch.' }
    # Exercise the assembly's non-UI methods on isolated copies before publishing.
    & (Join-Path $PSScriptRoot 'Test.ps1') -Package $exe -PreviousSynth $PreviousSynth -VerifiedAssembly $app
    [IO.File]::Move($stagedCopy, $copy)
    $hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
    [IO.File]::Move($exe, $out)
    if ((Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash -cne $hash) {
        throw 'Packaged updater checksum mismatch.'
    }
    if ((Get-FileHash -LiteralPath $copy).Hash -cne $modules[0].Digest) { throw 'Portable plug-in mismatch.' }
    $checks = @("$hash  Install Duet Synth.exe", "$($modules[0].Digest)  VST3\Duet Synth.vst3")
    $checks | Out-File -LiteralPath (Join-Path $directory.FullName 'SHA256.txt') -NoClobber -Encoding ascii
    [IO.File]::Copy((Join-Path $PSScriptRoot 'Read me.txt'), (Join-Path $directory.FullName 'Read me.txt'))
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\Notices') -Destination $directory.FullName -Recurse
    Write-Output "Verified Install Duet Synth.exe SHA-256 $hash"
} finally {
    foreach ($module in $modules) {
        [IO.File]::Delete((Join-Path $stage "$($module.Name).sha256"))
    }
    [IO.File]::Delete($stagedCopy)
    [IO.File]::Delete($exe)
    [IO.Directory]::Delete($stage)
}
