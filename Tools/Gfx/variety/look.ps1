# Quick loop: refresh materials in a map, then take pictures straight from the project.  look.ps1 Generated47 vcore-morning,vgas-morning
param([string]$Map,[string[]]$Views,[string]$Tag='dev')
$root=(Resolve-Path "$PSScriptRoot/../../..").Path; $env:GFX_MATS=$Map
& "$root/Tools/FirstDrive/Editor.ps1" -Script "$root/Tools/Gfx/variety/mats.py"; $env:GFX_MATS=''
& "$root/Tools/PhotoAsset/.venv/Scripts/python.exe" "$root/Tools/Gfx/gfx.py" views --build $Tag --dev --map $Map --jobs 2 --only ($Views -join ",")
Select-String -Path (Get-ChildItem "$root/Saved/Gfx/$Tag/*.log") -Pattern 'Material.ush:.*error|Failed to compile Material' | Select-Object -First 8 | % { $_.Line.Substring(0,[Math]::Min(260,$_.Line.Length)) }

