# Builds one kit round: the map (Generated53, 54, 55) and a packaged build. The project's default map is put back afterwards.  round.ps1 -Round 1 -Name Drive56
param([int]$Round,[string]$Name)
$root=(Resolve-Path "$PSScriptRoot/../../..").Path; Set-Location $root; $t=Get-Date
if(Test-Path "Builds\$Name"){throw "$Name exists"}
$env:KIT_ROUND="$Round"; $env:GFX_REBUILD='1'; .\Tools\FirstDrive\Editor.ps1 -Script "$root\Tools\Gfx\kit\layer_city.py" *> "Saved\k${Round}layer.txt"; $env:GFX_REBUILD=''; $env:KIT_ROUND=''
Copy-Item Saved\FirstDriveEditor.log "Saved\k${Round}layer.log"
if(!(Select-String "Saved\k${Round}layer.log" -Pattern "LogPython: FIRSTDRIVE_OK layer_city K$Round" -Quiet) -or !(Select-String "Saved\k${Round}layer.log" -Pattern 'LogPython: CITY read back' -Quiet) -or (Select-String "Saved\k${Round}layer.log" -Pattern '\]LogPython: Error' -Quiet)){throw 'layer failed'}
(Select-String "Saved\k${Round}layer.log" -Pattern '\]LogPython: (FIRSTDRIVE_OK|CITY read)').Line; "map min $(((Get-Date)-$t).TotalMinutes)"
$ini="$root\Config\DefaultEngine.ini"; $old=[IO.File]::ReadAllBytes($ini)
try{ [IO.File]::WriteAllText($ini,([Text.Encoding]::UTF8.GetString($old) -replace '/Generated\d+/',"/Generated$(52+$Round)/"),(New-Object Text.UTF8Encoding $false)); & .\Tools\FirstDrive\Package.ps1 -Name $Name *> "Saved\${Name}Build.txt" }finally{ [IO.File]::WriteAllBytes($ini,$old) }
(Select-String "Saved\${Name}Build.txt" -Pattern 'BUILD SUCCESSFUL|BUILD FAILED').Line; if(!(Test-Path "Builds\$Name\Windows\Granville.exe")){throw 'no build'}
"total min $(((Get-Date)-$t).TotalMinutes)"
