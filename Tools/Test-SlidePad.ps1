# Skid-pad handling check. Scripted inputs run through the player's own physics on a flat pad above the city.
#   ./Tools/Test-SlidePad.ps1 -Build Drive45 -Car 1          packaged build
#   ./Tools/Test-SlidePad.ps1 -Car 1 -Extra '-MuscleRearGrip=1.9'   uncooked project, for tuning
# Fixed simulation steps. This measures handling, never frame rate.
param([string]$Build='',[ValidateRange(0,5)][int]$Car=1,[ValidateRange(0,3)][int]$Mode=3,[ValidateRange(0,4)][int]$Weather=4,
      [ValidateRange(30,120)][int]$Fps=60,[string]$Extra='',[string]$Tag='',[switch]$Check,[switch]$ParseOnly,[switch]$AllowGame,
      [string]$EngineRoot="$env:USERPROFILE\Epic Games\UE_5.9")
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$label=if($Build){$Build}else{'Dev'}
$log="$root/Saved/$label-Slide-c$Car-m$Mode-w$Weather-$Fps$Tag.log"
if(!$ParseOnly){
 # Fixed steps, no rendering: an open copy of the game cannot change the result. -AllowGame leaves it running.
 if(Get-Process $(if($AllowGame){'UnrealEditor','AutomationTool*'}else{'Granville*','UnrealEditor*','AutomationTool*'}) -ErrorAction SilentlyContinue){throw 'A game, editor or cook is running'}
 $common="-unattended -NoSplash -NoSound -nullrhi -benchmark -fps=$Fps -benchmarkseconds=134 -SlideTest -Handling=$Mode -Vehicle=$Car -Weather=$Weather $Extra -abslog=`"$log`""
 if($Build){$exe="$root/Builds/$Build/Windows/Granville/Binaries/Win64/Granville.exe";$a=$common}
 else{$exe="$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe";$a="`"$root/Granville.uproject`" -game $common"}
 $p=Start-Process -FilePath $exe -ArgumentList $a -WindowStyle Hidden -PassThru -Wait
 if($p.ExitCode -ne 0){Write-Warning "Exit $($p.ExitCode), see $log"}
}
$inv=[Globalization.CultureInfo]::InvariantCulture
$rows=foreach($line in [IO.File]::ReadLines($log)){
 $i=$line.IndexOf('SLIDE stage=');if($i -lt 0){continue}
 $r=@{};foreach($pair in $line.Substring($i+6).Split(' ')){$k,$v=$pair.Split('=');if($k -eq 'stage'){$r[$k]=$v}else{$r[$k]=[double]::Parse($v,$inv)}}
 [pscustomobject]$r
}
if(!$rows){throw "No skid-pad data in $log"}
$s=$rows|Group-Object stage -AsHashTable -AsString
$abs={param($set,$f)($set|ForEach-Object{[math]::Abs($_.$f)}|Measure-Object -Maximum).Maximum}
$at={param($set,$k)($set|Where-Object{$_.kmh -ge $k}|Select-Object -First 1).t-0.7}
$settle={param($set,$from)$n=@($set|Where-Object{$_.t -ge $from});$last=$n|Where-Object{[math]::Abs($_.slip) -gt 6 -and $_.kmh -gt 8}|Select-Object -Last 1;if($last){$last.t-$from}else{0}}
$out=[ordered]@{}
$l=$s['launch'];$out['0-60 km/h s']=&$at $l 60;$out['0-100 km/h s']=&$at $l 100;$out['speed after 9.3 s']=($l|Select-Object -Last 1).kmh;$out['launch max slip']=&$abs @($l|Where-Object{$_.kmh -gt 8 -and $_.t -gt 0.7}) 'slip';$out['launch squat deg']=($l|ForEach-Object{$_.pitch+$_.squat}|Measure-Object -Maximum).Maximum
$c=$s['corner'];$out['calm corner max slip']=&$abs $c 'slip';$out['corner max lean']=($s['kick']+$c|ForEach-Object{[math]::Abs($_.roll+$_.lean)}|Measure-Object -Maximum).Maximum
$k=@($s['kick']|Where-Object{$_.t -ge 1});$k15=$k|Where-Object{[math]::Abs($_.slip) -ge 15 -and $_.kmh -gt 8}|Select-Object -First 1
$out['kick: s to 15 deg']=if($k15){$k15.t-1}else{'never'};$out['kick max slip']=&$abs @($k|Where-Object{$_.kmh -gt 8}) 'slip'
$h=@($s['hold']|Where-Object{$_.t -ge 3});$m=$h|ForEach-Object{[math]::Abs($_.slip)}|Measure-Object -Average -Minimum -Maximum
$out['held slide avg/min/max']='{0:N0} / {1:N0} / {2:N0}' -f $m.Average,$m.Minimum,$m.Maximum;$out['held slide end km/h']=($h|Select-Object -Last 1).kmh
foreach($n in 'lift','counter'){$q=$s[$n];$lim=if($n -eq 'lift'){22}else{25};$cue=$q|Where-Object{[math]::Abs($_.slip) -gt $lim -and $_.kmh -gt 8}|Select-Object -First 1
 if($cue){$after=@($q|Where-Object{$_.t -ge $cue.t});$sg=[math]::Sign($cue.slip);$out["$n peak slip"]=&$abs $after 'slip';$out["$n recover s"]=&$settle $q $cue.t
  $out["$n opposite swing"]=[math]::Max(0,($after|ForEach-Object{-$sg*$_.slip}|Measure-Object -Maximum).Maximum)}else{$out["$n recover s"]='no slide'}}
$b=$s['handbrake'];$out['handbrake max slip']=&$abs $b 'slip';$out['handbrake recover s']=&$settle $b 1.4
$r=@($s['brake']|Where-Object{$_.t -ge 0.7});$z=$r|Where-Object{$_.kmh -lt 5}|Select-Object -First 1
$out['100-0 m']=if($z){$z.x-$r[0].x}else{'not stopped'};$out['brake max slip']=&$abs @($r|Where-Object{$_.kmh -gt 8}) 'slip'
$n=$s['lane'];$out['lane change max slip']=&$abs $n 'slip';$out['lane change final slip']=[math]::Abs(($n|Select-Object -Last 1).slip)
$d=$s['donut'];$d=@($d|Where-Object{$_.t -gt 0.7});$out['donut max yaw deg/s']=&$abs $d 'yaw';$out['donut max km/h']=($d|Measure-Object kmh -Maximum).Maximum
$out['eased throttle max slip']=&$abs $s['ease'] 'slip'
$f=@($s['fast']|Where-Object{$_.t -ge 1});$out['90 km/h kick max slip']=&$abs @($f|Where-Object{$_.kmh -gt 8}) 'slip';$out['90 km/h kick final slip']=[math]::Abs($f[-1].slip);$out['max wheel angle']=&$abs $rows 'wheel'
$whip={param($set,$lim)$cue=$set|Where-Object{[math]::Abs($_.slip) -gt $lim -and $_.kmh -gt 8}|Select-Object -First 1;if($cue){$sg=[math]::Sign($cue.slip);($set|Where-Object{$_.t -ge $cue.t}|ForEach-Object{$sg*$_.yaw}|Measure-Object -Maximum).Maximum}else{0}}
$out['counter whip deg/s']=&$whip $s['counter'] 25;$out['90 km/h whip deg/s']=&$whip $s['fast'] 18
if($s['floored']){
 $out['floored turn-in max slip']=&$abs @($s['floored']|Where-Object{$_.kmh -gt 8}) 'slip'
 foreach($v in 100,130,160){$q=$s["s$v"];$out["$v full lock max slip"]=&$abs $q 'slip';$out["$v full lock final slip"]=[math]::Abs($q[-1].slip)
  $out["$v full lock turn g"]=($q|Where-Object{$_.t -ge 1.8 -and $_.t -lt 3.1}|ForEach-Object{$_.kmh/3.6*[math]::Abs($_.yaw)*[math]::PI/180/9.81}|Measure-Object -Average).Average}
 $out['130 lift-off max slip']=&$abs $s['liftoff'] 'slip'
 $out['130 key tap heading deg']=[math]::Abs(($s['tap']|Measure-Object yaw -Sum).Sum/$Fps)
 $out['100 handbrake max slip']=&$abs $s['hand100'] 'slip';$out['100 handbrake final slip']=[math]::Abs($s['hand100'][-1].slip)
}
if($s['trail']){
 $t0=@($l|Where-Object{$_.kmh -ge 100})[0];$t1=@($l|Where-Object{$_.kmh -ge 160})[0];$out['100-160 km/h s']=if($t1){$t1.t-$t0.t}else{'not reached'}
 $q=@($s['brake160']|Where-Object{$_.t -ge 0.7});$z=$q|Where-Object{$_.kmh -lt 5}|Select-Object -First 1;$out['160-0 m']=if($z){$z.x-$q[0].x}else{'not stopped'};$out['160-0 max slip']=&$abs @($q|Where-Object{$_.kmh -gt 8}) 'slip'
 $q=@($s['trail']|Where-Object{$_.t -ge 1.1 -and $_.kmh -gt 15});$out['brake in corner max slip']=&$abs $q 'slip';$out['brake in corner turned deg']=[math]::Abs(($q|Measure-Object yaw -Sum).Sum/$Fps)
 $q=$s['coast'];$a0=@($q|Where-Object{$_.t -ge 1})[0];$a1=@($q|Where-Object{$_.t -ge 3})[0];$out['lift-off slowing g']=($a0.kmh-$a1.kmh)/3.6/($a1.t-$a0.t)/9.81
 $out['dive deg']=-($r|ForEach-Object{$_.pitch+$_.squat}|Measure-Object -Minimum).Minimum
 $g=@($s['s100']|Where-Object{$_.t -ge 0.7 -and [math]::Abs($_.yaw) -ge 15})[0];$out['turn-in s to 15 deg/s']=if($g){$g.t-0.7}else{'never'}
}
"== $label car $Car mode $Mode weather $Weather $Fps Hz $Extra"
$out.GetEnumerator()|ForEach-Object{'{0,-24} {1}' -f $_.Key,$(if($_.Value -is [double]){[math]::Round($_.Value,2)}else{$_.Value})}
if(!(Select-String -Path $log -SimpleMatch 'SLIDE_DONE' -Quiet)){throw "Test did not finish, see $log"}
if($Check){
 $bad=@()
 if($out['calm corner max slip'] -gt 9){$bad+='slides without throttle'}
 if($out['kick: s to 15 deg'] -is [string] -or $out['kick: s to 15 deg'] -gt 1.6){$bad+='power kick too weak'}
 if($m.Minimum -lt 8 -or $m.Maximum -gt 60){$bad+='slide cannot be held'}
 foreach($n in 'lift','counter'){if($out["$n recover s"] -is [string] -or $out["$n recover s"] -gt 2.5 -or $out["$n opposite swing"] -gt 18){$bad+="$n recovery"}}
 if($out['lane change max slip'] -gt 20 -or $out['lane change final slip'] -gt 4){$bad+='high-speed stability'}
 if($out['100-0 m'] -is [string] -or $out['brake max slip'] -gt 10){$bad+='braking'}
 if($out['eased throttle max slip'] -gt 12){$bad+='slides on gentle throttle'}
 if($out['90 km/h kick max slip'] -gt 50 -or $out['90 km/h kick final slip'] -gt 5){$bad+='fast slide recovery'}
 if($out['max wheel angle'] -gt 46){$bad+='wheel angle'}
 if($out['kick max slip'] -gt 70){$bad+='pinned throttle spins the car'}
 if($out['counter whip deg/s'] -gt 85 -or $out['90 km/h whip deg/s'] -gt 60){$bad+='whips back after a slide'}
 if(!$s['floored']){$bad+='build has no high-speed stages'}else{
  if($out['floored turn-in max slip'] -gt 25){$bad+='spins when turning in at full throttle'}
  foreach($v in 100,130,160){if($out["$v full lock max slip"] -gt 15 -or $out["$v full lock final slip"] -gt 4){$bad+="unstable at $v km/h"};if($out["$v full lock turn g"] -lt 0.8){$bad+="will not turn at $v km/h"}}
  if($out['130 lift-off max slip'] -gt 10){$bad+='lift-off at speed'}
  if($out['100 handbrake max slip'] -gt 35 -or $out['100 handbrake final slip'] -gt 4){$bad+='handbrake at speed'}
 }
 if($s['trail']){
  if($out['160-0 m'] -is [string] -or $out['160-0 max slip'] -gt 5){$bad+='braking from 160'}
  if($out['brake in corner max slip'] -gt 15){$bad+='braking in a corner spins the car'}
  if($out['brake in corner turned deg'] -lt 30){$bad+='will not turn while braking'}
 }
 if($bad){throw ('FAILED: '+($bad -join ', '))}
 'PASS'
}
