param([string]$Name='FirstDrive',[int]$Frames=110,[switch]$Drive,[switch]$Capture)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$exe="$root/Builds/$Name/Windows/Granville/Binaries/Win64/Granville.exe"
$log="$root/Saved/$Name-Smoke.log"
$opts=@('-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed','-ResX=960','-ResY=540','-benchmark','-fps=30',"-benchmarkseconds=$($Frames/30)","-abslog=`"$log`"")
if($Drive){$opts+='-ExecCmds="Input.+key W"'}
if($Capture){$opts+='-dumpmovie'}
$proc=Start-Process -FilePath $exe -ArgumentList $opts -WindowStyle Hidden -PassThru -Wait
if($proc.ExitCode -ne 0){throw "Game failed. See $log"}
