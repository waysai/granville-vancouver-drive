# Development build only. Simulate keys through the local player controller.
param([string]$Name='Drive07',[switch]$Capture)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville/Binaries/Win64/Granville.exe"
$log="$root/Saved/$Name-DashTest.log"
$options=@('-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed','-ResX=1280','-ResY=720','-benchmark','-fps=30','-benchmarkseconds=7.6','-TestDash',"-abslog=`"$log`"")
if($Capture){$options+='-dumpmovie'}
$run=Start-Process -FilePath $game -ArgumentList $options -WindowStyle Hidden -PassThru -Wait
if($run.ExitCode -ne 0){throw "Runtime failed, see $log"}
$results=(Select-String -Path $log -Pattern 'LogTemp: Display: Drive07').Line -join "`n"
Write-Output $results
if(Select-String -Path $log -Pattern 'Set new viewmode: (Wireframe|Lit)' -Quiet){throw 'Debug view mode intercepted HUD controls'}
foreach($marker in @('frame=156 overlay=1 help=1','frame=186 overlay=0 help=0')){
    if(!$results.Contains($marker)){throw "Missing marker $marker"}
}
if($Name -match '^Drive(Kit|0[89]|[1-9]\d)'){
    if($results -notmatch 'HUD ready \| (\d+) lanes' -or [int]$Matches[1] -lt 882){throw "Missing or low lane count marker for $Name"}
}else{
    if(!$results.Contains('HUD ready | 44 lanes')){throw 'Missing marker HUD ready | 44 lanes'}
}
foreach($expected in @('pause=1','sky=Drizzle','rain=0.38','mix=0.90','fov=+5','quality=1','pause=0','test end | paused=0 overlay=1 auto=1 help=0','sky=Dusk','sky=Rainy night')){
    if(!$results.Contains($expected)){throw "Missing marker $expected"}
}
Write-Output "$Name dashboard input checks passed"





