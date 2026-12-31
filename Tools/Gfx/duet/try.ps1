# Compiles the game code and puts it into an unreleased test build. try.ps1 Drive59
param([string]$Build)
$root=(Resolve-Path "$PSScriptRoot/../../..").Path; Set-Location $root
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Build\BatchFiles\Build.bat" Granville Win64 Development "-Project=$root\Granville.uproject" -NoHotReloadFromIDE -WaitMutex *> Saved\duet_compile.txt
"compile exit $LASTEXITCODE"; Select-String Saved\duet_compile.txt -Pattern 'error|Result:' | Select-Object -First 12 | ForEach-Object { $_.Line }
if($LASTEXITCODE -eq 0){ Copy-Item Binaries\Win64\Granville.exe "Builds\$Build\Windows\Granville\Binaries\Win64\Granville.exe" }
