#requires -Version 7.0
# Load verified packaged bytes in the current process. Never execute Main or use the system directory.
[CmdletBinding()]
param(
    [string]$Package=(Join-Path $PSScriptRoot '..\dist\Duet Synth 0.7.1\Install Duet Synth.exe'),
    [string]$PreviousSynth=(Join-Path $env:CommonProgramFiles 'VST3\Duet Synth.vst3'),
    [Reflection.Assembly]$VerifiedAssembly
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$oldHash='F591D7A4B75A2CDBE8BF86F64818EC65A84169C2B779BCF122AC9B08B9EA52A1'
$previous = $null
if ($PreviousSynth) {
    $previous=(Get-Item -LiteralPath $PreviousSynth).FullName
    if ((Get-FileHash -LiteralPath $previous).Hash -cne $oldHash) { throw 'Wrong old Synth fixture.' }
}
$assembly=$VerifiedAssembly
if (!$assembly) { $assembly=[Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Get-Item -LiteralPath $Package).FullName)) }
if ($assembly.GetName().Version -ne [version]'0.7.1.0') {throw 'Unexpected updater version.'}
$resources=$assembly.GetManifestResourceNames()
if ($resources.Count -ne 2 -or $resources -cnotcontains 'Duet Synth.vst3' -or $resources -cnotcontains 'Duet Synth.vst3.sha256') {throw 'Expected only the synth and checksum.'}
$resource=$assembly.GetManifestResourceStream('Duet Synth.vst3')
try {$newHash=(Get-FileHash -InputStream $resource).Hash} finally {$resource.Dispose()}
$updater=$assembly.GetType('DuetUpdate',$true)
$swap=$updater.GetMethod('Swap',[Reflection.BindingFlags]'NonPublic,Static')
$moduleType=$updater.GetNestedType('Module',[Reflection.BindingFlags]::NonPublic)
$flags=[Reflection.BindingFlags]'NonPublic,Instance'
$lab=(New-Item -ItemType Directory -Path (Join-Path (Split-Path -Parent (Resolve-Path -LiteralPath $Package).Path) ('Test-'+[Guid]::NewGuid().ToString('N')))).FullName
$target=Join-Path $lab 'Duet Synth.vst3'
$backup=Join-Path $lab 'Duet Synth.v0.7.0.bak'
$legacyBackup=Join-Path $lab 'Duet Synth.v0.5.3.bak'
$sentinel=Join-Path $lab 'Duet Insert.vst3'
$rack=Join-Path $lab 'Duet Rack Instrument.vst3'
$lockFile=Join-Path $lab '.duet-synth-update.lock'

[IO.File]::WriteAllText($legacyBackup,'legacy backup')
[IO.File]::WriteAllText($rack,'rack')
[IO.File]::WriteAllText($sentinel,'untouched')
function Assert-DuetFixture([bool]$Updated) {
    $expected=if ($Updated) {$newHash} else {$oldHash}
    if ((Get-FileHash -LiteralPath $target).Hash -cne $expected) {throw 'Incorrect module content.'}
    if ($Updated) {
        if ((Get-FileHash -LiteralPath $backup).Hash -cne $oldHash) {throw 'Wrong backup.'}
    } elseif (Test-Path -LiteralPath $backup) {throw 'Unexpected backup.'}
    if ([IO.File]::ReadAllText($sentinel) -cne 'untouched') {throw 'Changed unrelated module.'}
    if ([IO.File]::ReadAllText($rack) -cne 'rack') { throw 'Changed Rack.' }
    if ([IO.File]::ReadAllText($legacyBackup) -cne 'legacy backup') { throw 'Changed 0.5.3 backup.' }
    if (@(Get-ChildItem -LiteralPath $lab -Force).Count -ne (4 + [int]$Updated)) {throw "Unexpected file in $lab."}
}
function Invoke-DuetSandboxSwap([bool]$Restore) {
    $notes=$swap.Invoke($null,[object[]]@($lab,$Restore))
    if ($notes) {throw $notes}
}
function Assert-DuetRefusal([scriptblock]$Step,[string]$Reason) {
    try {& $Step}
    catch {if ($_.Exception.ToString() -notmatch $Reason){throw};return}
    throw "Expected a refusal matching $Reason."
}
function Test-DuetRollback([bool]$Restore) {
    # Emulate a late failure AFTER the replacement occurred, including the
    # rollback when restoring the 0.7.0 backup interrupted the transaction.
    $change=[Activator]::CreateInstance($moduleType,$flags,$null,[object[]]@($lab,$Restore),$null)
    foreach ($method in 'Inspect','Stage','Precommit','Replace','RollBack') {
        $moduleType.GetMethod($method,$flags).Invoke($change,$null)
    }
    $moduleType.GetMethod('Clean',$flags).Invoke($change,[object[]]@($false))
    Assert-DuetFixture $Restore
}
function Test-DuetStageCheck {
    # Simulate corruption between staging and the last pre-replacement check.
    $change=[Activator]::CreateInstance($moduleType,$flags,$null,[object[]]@($lab,$false),$null)
    $moduleType.GetMethod('Inspect',$flags).Invoke($change,$null)
    $moduleType.GetMethod('Stage',$flags).Invoke($change,$null)
    try {
        $temp=$moduleType.GetField('Temporary',$flags).GetValue($change)
        if ([IO.Path]::GetDirectoryName($temp) -cne $lab) {throw 'Unexpected temporary path.'}
        [IO.File]::AppendAllText($temp,'tampered')
        Assert-DuetRefusal { $moduleType.GetMethod('Precommit',$flags).Invoke($change,$null) } 'Unexpected SHA-256'
    } finally {
        $moduleType.GetMethod('Clean',$flags).Invoke($change,[object[]]@($false))
    }
    Assert-DuetFixture $false
}
function Remove-DuetFixtureFile([string]$Path) {
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($Path)) -cne $lab) {throw 'Path outside fixture.'}
    [IO.File]::Delete($Path)
}

# A first install, including rollback with no predecessor and no backup.
Assert-DuetRefusal {Invoke-DuetSandboxSwap $true} 'No installation'
$fresh=[Activator]::CreateInstance($moduleType,$flags,$null,[object[]]@($lab,$false),$null)
foreach ($method in 'Inspect','Stage','Precommit','Replace','RollBack') {
    $moduleType.GetMethod($method,$flags).Invoke($fresh,$null)
}
$moduleType.GetMethod('Clean',$flags).Invoke($fresh,[object[]]@($false))
if (Test-Path -LiteralPath $target) {throw 'First install rollback failed.'}
Invoke-DuetSandboxSwap $false
Invoke-DuetSandboxSwap $false
Assert-DuetRefusal {Invoke-DuetSandboxSwap $true} 'FileNotFoundException'
if ((Get-FileHash -LiteralPath $target).Hash -cne $newHash -or (Test-Path -LiteralPath $backup)) {throw 'Fresh install mismatch.'}
if (@(Get-ChildItem -LiteralPath $lab -Force).Count -ne 4) { throw 'Unexpected file from first install.' }
Write-Output 'Verified first install, repeat first install and first install rollback.'
Remove-DuetFixtureFile $target
if (!$previous) {
    foreach ($file in $sentinel,$rack,$legacyBackup) {Remove-DuetFixtureFile $file}
    [IO.Directory]::Delete($lab)
    Write-Output 'No previous release supplied. Upgrade tests skipped.'
    return
}
Copy-Item -LiteralPath $previous -Destination $target
Assert-DuetFixture $false
$pause=Join-Path $lab 'previous.bin'
[IO.File]::Move($target,$pause)
try {
    [IO.File]::WriteAllText($backup,'orphaned backup')
    Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'existing file'
    Remove-DuetFixtureFile $backup
    [IO.Directory]::CreateDirectory($target) | Out-Null
    try { Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'regular file' }
    finally { [IO.Directory]::Delete($target) }
} finally { [IO.File]::Move($pause,$target) }
Assert-DuetFixture $false
Write-Output 'Refused orphaned backup and directory-format installations.'
[IO.File]::WriteAllText($backup,'keep')
Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'existing file'
if ([IO.File]::ReadAllText($backup) -cne 'keep') {throw 'Existing backup overwritten.'}
Remove-DuetFixtureFile $backup
[IO.File]::WriteAllText($lockFile,'busy')
Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'IOException'
Remove-DuetFixtureFile $lockFile
$handle=[IO.File]::Open($target,'Open','Read','None')
try {Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'IOException'} finally {$handle.Dispose()}
[IO.File]::AppendAllText($target,'unknown')
Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'Unexpected SHA-256'
[IO.File]::Copy($previous,$target,$true)
$link=Join-Path $lab 'alias.bin'
New-Item -ItemType HardLink -Path $link -Target $target | Out-Null
try {Assert-DuetRefusal {Invoke-DuetSandboxSwap $false} 'Linked files'} finally {Remove-DuetFixtureFile $link}
Assert-DuetFixture $false
Write-Output 'Preserved existing backup and refused concurrent, locked, unknown or hard-linked targets.'
Test-DuetStageCheck
Write-Output 'Refused a modified staging file before replacement.'
Test-DuetRollback $false
Invoke-DuetSandboxSwap $false
Assert-DuetFixture $true
Invoke-DuetSandboxSwap $false
Assert-DuetFixture $true
Test-DuetRollback $true
Write-Output 'Verified install, repeat install, backup digest and rollback in both directions.'
[IO.File]::Move($backup,$pause)
try { Assert-DuetRefusal {Invoke-DuetSandboxSwap $true} 'FileNotFoundException' }
finally { [IO.File]::Move($pause,$backup) }
Assert-DuetFixture $true
[IO.File]::AppendAllText($backup,'corrupt')
Assert-DuetRefusal {Invoke-DuetSandboxSwap $true} 'Unexpected SHA-256'
[IO.File]::Copy($previous,$backup,$true)
Invoke-DuetSandboxSwap $true
Assert-DuetFixture $false
Invoke-DuetSandboxSwap $true
Assert-DuetFixture $false
Write-Output 'Refused missing and invalid backups. Verified both restores and preserved Insert, Rack and the 0.5.3 backup.'
Remove-DuetFixtureFile $target
Remove-DuetFixtureFile $sentinel
Remove-DuetFixtureFile $rack
Remove-DuetFixtureFile $legacyBackup
[IO.Directory]::Delete($lab)
Write-Output 'Sandbox passed. No installer launch or elevation.'
