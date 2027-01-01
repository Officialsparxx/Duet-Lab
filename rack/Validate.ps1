$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$exe=(Resolve-Path work/pluginval/pluginval.exe).Path
$root=Join-Path (Resolve-Path work/rack) ('val/'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -Path $root -ItemType Directory -Force|Out-Null
Write-Output $root
foreach ($target in 'RackFx','RackKeys'){
 $file=(Get-ChildItem -LiteralPath "work/rack/build/$($target)_artefacts/Release/VST3" -Filter *.vst3)[0]
 $copy=Join-Path $root $file.Name
 Copy-Item -LiteralPath $file.FullName -Destination $copy -Recurse
 $options='--strictness-level 5 --random-seed 771923 --validate "'+$copy+'"'
 $proc=Start-Process -FilePath $exe -ArgumentList $options -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$root\$target.log" -RedirectStandardError "$root\$target.err" -PassThru -Wait
 Write-Output "$target exit $($proc.ExitCode)"
 Get-Content "$root\$target.log" -Tail 8
 Get-Content "$root\$target.err" -Tail 5
}