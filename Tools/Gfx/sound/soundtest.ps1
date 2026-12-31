param([string]$Build,[string[]]$Only)
# Silent sound tests, all at once. Each writes Saved/Gfx/sound/test_<name>.wav and logs what plays.  soundtest.ps1 Drive62
$root=(Get-Item $PSScriptRoot).Parent.Parent.Parent.FullName; $exe="$root\Builds\$Build\Windows\Granville\Binaries\Win64\Granville.exe"; $ps=@()
$T=[ordered]@{ sedan='-Weather=1 -Vehicle=0 -TestTraffic -TestCruise'; coupe='-Weather=4 -Vehicle=1 -TestTraffic -TestCruise'; inside='-Weather=0 -Vehicle=0 -CamMode=2 -TestTraffic -TestCruise'
 slide='-Weather=4 -Vehicle=1 -SlideTest -SlideAt=-12078,-104735,2510,-135 -SlideStage=6'; crash='-Weather=4 -Vehicle=0 -CrashTest=60'
 water='-Weather=4 -Vehicle=0 -TestTraffic -ExecCmds="BugItGo 10434 -158903 560 0 -155 0"'; street='-Weather=2 -Vehicle=2 -TestTraffic -ExecCmds="BugItGo 51467 -110823 1510 0 134 0"' }
foreach($k in $T.Keys){ if($Only -and $k -notin $Only){continue}; $w="$root\Saved\Gfx\sound\test_$k.wav"
 $ps+=Start-Process $exe -PassThru -ArgumentList "-unattended -NoSplash -DeterministicAudio -RenderOffscreen -windowed -ResX=320 -ResY=180 -UseFixedTimeStep -fps=60 $($T[$k]) -AudioTest=`"$w`" -AudioTestEnd=30 -abslog=`"$root\Saved\sound_$k.log`"" }
$ps | Wait-Process -Timeout 200 -ErrorAction SilentlyContinue; $ps | Where-Object {!$_.HasExited} | ForEach-Object { "$($_.Id) stopped by the test"; Stop-Process -Id $_.Id -Force }
foreach($k in $T.Keys){ if($Only -and $k -notin $Only){continue}; $w=Get-Item "$root\Saved\Gfx\sound\test_$k.wav" -ErrorAction SilentlyContinue; "== $k $($w.Length) $($w.LastWriteTime)"
 $l=(Select-String "$root\Saved\sound_$k.log" -Pattern 'SOUND |Fatal|Assert').Line -replace '^.*Display: ',''; $l | Where-Object {$_ -match 'ready|shot|recorded|Fatal|Assert'} | Select-Object -First 6; $l | Where-Object {$_ -match 't='} | Select-Object -Index 8,16,24 }
