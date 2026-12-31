param([string]$Name='Drive08',[switch]$Capture)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$exe="$root/Builds/$Name/Windows/Granville/Binaries/Win64/Granville.exe"
$log="$root/Saved/$Name-CityTest.log"
$opts=@('-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed','-ResX=1280','-ResY=720','-benchmark','-fps=30','-benchmarkseconds=6.2','-CityTest','-ExecCmds="Input.+key W"',"-abslog=`"$log`"")
if($Capture){$opts+='-dumpmovie'}
$proc=Start-Process -FilePath $exe -ArgumentList $opts -WindowStyle Hidden -PassThru -Wait
if($proc.ExitCode -ne 0){throw "Runtime failed. See $log"}
$rows=(Select-String -Path $log -SimpleMatch 'CITY_TEST ').Line
$rows
if($rows.Count -lt 6 -or $rows[-1] -notmatch 'CITY_TEST 180 Robson St X=([-0-9.]+) Y=([-0-9.]+) Z=([-0-9.]+)'){throw 'Robson test incomplete'}
$x=[double]$Matches[1]
$y=[double]$Matches[2]
$z=[double]$Matches[3]
$travel=[Math]::Sqrt(($x+12038)*($x+12038)+($y+104695)*($y+104695))/100
if($travel -lt 25 -or $z -lt 1800 -or $z -gt 3300){throw 'Vehicle stalled or left the expected ground'}
"Robson passed, $([math]::Round($travel,1)) m from travel point"
