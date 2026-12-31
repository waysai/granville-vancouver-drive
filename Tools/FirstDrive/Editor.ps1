param([string]$Script='generate.py',[string]$EngineRoot="$env:USERPROFILE\Epic Games\UE_5.9")
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$log="$root/Saved/FirstDriveEditor.log"
$job=if([IO.Path]::IsPathRooted($Script)){$Script}else{"$PSScriptRoot/$Script"}
$argsUE=@("`"$root/Granville.uproject`"",'-run=pythonscript',"-script=`"$job`"","-abslog=`"$log`"",'-unattended','-nop4','-nosplash','-nosound','-nullrhi','-DisablePlugins=ModelContextProtocol')
$run=Start-Process -FilePath "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" -ArgumentList $argsUE -WindowStyle Hidden -Wait -PassThru
if($run.ExitCode -or !(Select-String -Path $log -SimpleMatch -Pattern 'LogPython: FIRSTDRIVE_OK' -Quiet)){throw "Editor job failed. See $log"}


