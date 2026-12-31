# Builds the Duet city map (Generated56...) and a packaged build. The project's default map is put back afterwards.  round.ps1 -Map Generated56 -Name Drive59 [-NoMap]
param([string]$Map,[string]$Name,[switch]$NoMap)
$root=(Resolve-Path "$PSScriptRoot/../../..").Path; Set-Location $root; $t=Get-Date
if(Test-Path "Builds\$Name"){throw "$Name exists"}
if(!$NoMap){
$env:DUET_OUT=$Map; if(!$env:DUET_USE){$env:DUET_USE='people,plants,water'}; $env:GFX_REBUILD='1'; try{ .\Tools\FirstDrive\Editor.ps1 -Script "$root\Tools\Gfx\duet\layer_duet.py" *> "Saved\duet_layer.txt" }finally{ $env:GFX_REBUILD=''; $env:DUET_OUT=''; $env:DUET_USE='' }
Copy-Item Saved\FirstDriveEditor.log "Saved\duet_layer.log"
if(!(Select-String "Saved\duet_layer.log" -Pattern 'LogPython: LAYER read back' -Quiet) -or (Select-String "Saved\duet_layer.log" -Pattern '\]LogPython: Error' -Quiet)){throw 'layer failed'}
(Select-String "Saved\duet_layer.log" -Pattern '\]LogPython: (FIRSTDRIVE_OK|LAYER (read|\d+s (people|plants|water)))').Line; "map min $(((Get-Date)-$t).TotalMinutes)" }
$ini="$root\Config\DefaultEngine.ini"; $old=[IO.File]::ReadAllBytes($ini)
try{ [IO.File]::WriteAllText($ini,([Text.Encoding]::UTF8.GetString($old) -replace '/Generated\d+\w*/',"/$Map/"),(New-Object Text.UTF8Encoding $false)); & .\Tools\FirstDrive\Package.ps1 -Name $Name *> "Saved\${Name}Build.txt" }finally{ [IO.File]::WriteAllBytes($ini,$old) }
(Select-String "Saved\${Name}Build.txt" -Pattern 'BUILD SUCCESSFUL|BUILD FAILED').Line; if(!(Test-Path "Builds\$Name\Windows\Granville.exe")){throw 'no build'}
"total min $(((Get-Date)-$t).TotalMinutes)"
