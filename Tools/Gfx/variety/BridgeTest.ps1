# Drives the Burrard Bridge at full throttle both ways, past where the two solid blocks stood. BridgeTest.ps1 -Name Drive55 [-Throw]
# Passes when the car covers the first 300 m each way (both blocks stood within 250 m) without a sudden stop. The car is not steered, so what happens beyond that is not judged.
param([string]$Name='Drive55',[switch]$Throw)
$root=(Resolve-Path "$PSScriptRoot/../../..").Path; $exe="$root/Builds/$Name/Windows/Granville/Binaries/Win64/Granville.exe"; $runs=@()
foreach($r in @(@('south','-89930 -19462 2140 0 153.65 0'),@('north','-121885 -2852 2640 0 -26.35 0'))){
  $log="$root/Saved/$Name-Bridge-$($r[0]).log"; $png="$root/Saved/Gfx/$Name-bridge-$($r[0]).png"
  $opts=@('-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed','-ResX=1280','-ResY=720','-benchmark','-fps=60','-benchmarkseconds=20','-Weather=4','-SteeringTrace',"-GfxShot=`"$png`"",'-GfxAt=17',"-ExecCmds=`"BugItGo $($r[1]), Input.+key W`"","-abslog=`"$log`"")
  $runs+=[pscustomobject]@{way=$r[0];log=$log;p=(Start-Process -FilePath $exe -ArgumentList $opts -WindowStyle Hidden -PassThru)} }
$bad=0
foreach($r in $runs){ $r.p.WaitForExit(); $d=0.;$last=$null;$top=0.;$drop=0.;$at=0.; $hist=New-Object Collections.Generic.Queue[double]
  foreach($m in (Select-String -Path $r.log -Pattern 'STEER t=([\d.]+) .*?kmh=(-?[\d.]+)')){ $t=[double]$m.Matches[0].Groups[1].Value; $v=[double]$m.Matches[0].Groups[2].Value
    if($null -ne $last -and $t -gt $last){$d+=[math]::Abs($v)/3.6*($t-$last)}; $last=$t; if($v -gt $top){$top=$v}; $hist.Enqueue($v); if($hist.Count -gt 12){$o=$hist.Dequeue(); if($d -le 300 -and $o-$v -gt $drop){$drop=$o-$v;$at=$d}} }
  $ok=$d -ge 300 -and $drop -lt 15; if(!$ok){$bad++}
  "$Name $($r.way): $([math]::Round($d)) m, top $([math]::Round($top)) km/h, end $([math]::Round($v)) km/h, biggest sudden loss $([math]::Round($drop)) km/h at $([math]::Round($at)) m -> $(if($ok){'clear'}else{'BLOCKED'})" }
if($bad -and $Throw){throw 'bridge test failed'}
