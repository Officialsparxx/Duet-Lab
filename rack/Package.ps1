$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$dest=Join-Path (Resolve-Path ..\..\outputs) 'Duet Rack'
$portable=Join-Path $dest 'VST3'
New-Item -ItemType Directory -Force -Path $portable|Out-Null
$exe=Join-Path $dest 'Install Duet Rack.exe'
$resources=@()
$modules=@()
foreach($project in 'RackFx','RackKeys'){
    $bundle = (Get-ChildItem -LiteralPath "build/$($project)_artefacts/Release/VST3" -Filter '*.vst3')[0]
    $binary = Get-Item -LiteralPath (Join-Path $bundle.FullName "Contents/x86_64-win/$($bundle.Name)")
    $v=$binary.VersionInfo
    if ($v.CompanyName -ne 'Duet Lab' -or $v.FileVersion -ne '0.1.0' -or "$($v.ProductName).vst3" -ne $bundle.Name) {throw 'Incorrect build.'}
    $copy=Join-Path $portable $bundle.Name
    Copy-Item -LiteralPath $binary.FullName -Destination $copy
    $resources+="/resource:$copy,$($bundle.Name)"
    $modules+=Get-Item -LiteralPath $copy
}
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /codepage:65001 /target:winexe /optimize+ /platform:x64 /reference:System.Windows.Forms.dll /win32manifest:Install.manifest "/out:$exe" @resources Install.cs
if($LASTEXITCODE){throw 'Setup build failed.'}
$app=[Reflection.Assembly]::Load([IO.File]::ReadAllBytes($exe))
foreach ($file in $modules){
    $embedded=$app.GetManifestResourceStream($file.Name)
    try{
        if((Get-FileHash -InputStream $embedded).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash){throw 'Module mismatch'}
    }finally{$embedded.Dispose()}
}
$modules+=Get-Item -LiteralPath $exe
$modules | ForEach-Object { "$((Get-FileHash -LiteralPath $_.FullName).Hash)  $($_.Name)" } | Tee-Object -FilePath (Join-Path $dest 'Build hashes.txt')
