#requires -Version 7.0
# Compile the swap logic as a library with inert bytes in place of the
# release payload. The test assembly has no executable entry point.
[CmdletBinding()]
param(
    [string]$PreviousSynth=(Join-Path $PSScriptRoot '..\Duet Synth 0.6.0\VST3\Duet Synth.vst3')
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$lab=(New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot ('DryRun-'+[Guid]::NewGuid().ToString('N')))).FullName
$payload=Join-Path $lab 'inert.bin'
$checksum=Join-Path $lab 'checksum.txt'
$library=Join-Path $lab 'SwapTest.dll'
$code=Join-Path $PSScriptRoot 'Update.cs'
try {
    [IO.File]::WriteAllText($payload,'Duet Synth 0.7.0 dry-run fixture')
    [IO.File]::WriteAllText($checksum,(Get-FileHash -LiteralPath $payload).Hash,[Text.Encoding]::ASCII)
    $argsForCompiler=@(
        '/nologo', '/target:library', '/platform:x64', '/reference:System.Windows.Forms.dll',
        "/out:$library", "/resource:$payload,Duet Synth.vst3", "/resource:$checksum,Duet Synth.vst3.sha256", $code
    )
    & $csc @argsForCompiler
    if ($LASTEXITCODE) { throw 'Could not compile sandbox library.' }
    $assembly=[Reflection.Assembly]::Load([IO.File]::ReadAllBytes($library))
    if ($assembly.EntryPoint) {throw 'Sandbox assembly must have no entry point.'}
    & (Join-Path $PSScriptRoot 'Test.ps1') -Package $library -PreviousSynth $PreviousSynth
} finally {
    foreach ($file in $library,$payload,$checksum) { [IO.File]::Delete($file) }
    [IO.Directory]::Delete($lab)
}
