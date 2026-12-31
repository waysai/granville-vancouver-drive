param([string]$EngineRoot="$env:USERPROFILE\Epic Games\UE_5.9",[string]$Name='FirstDrive')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$map=((Select-String -Path "$root/Config/DefaultEngine.ini" -Pattern '^GameDefaultMap=').Line.Split('=')[1]).Split('.')[0]
& "$EngineRoot/Engine/Build/BatchFiles/RunUAT.bat" BuildCookRun "-project=$root/Granville.uproject" -noP4 -platform=Win64 -clientconfig=Development -build -ubtargs=-NoHotReloadFromIDE -cook "-map=$map" -stage -pak -archive "-archivedirectory=$root/Builds/$Name" -unattended -utf8output
exit $LASTEXITCODE


