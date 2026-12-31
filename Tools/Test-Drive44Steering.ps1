param([ValidateRange(0,5)][int]$Car=0,[ValidateRange(30,120)][int]$Fps=60)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$exe="$root/Builds/Drive44/Windows/Granville/Binaries/Win64/Granville.exe"
$log="$root/Saved/Drive44-Steering-$Car-$Fps.log"
if(Get-Process Granville*,UnrealEditor*,AutomationTool* -ErrorAction SilentlyContinue){throw 'A game, editor or cook is running'}
$proc=Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList "-unattended -NoSplash -NoSound -RenderOffscreen -windowed -ResX=960 -ResY=540 -benchmark -fps=$Fps -benchmarkseconds=14 -Vehicle=$Car -SteeringTest -abslog=`"$log`"" -Wait -PassThru
if($proc.ExitCode -ne 0){throw "Exit $($proc.ExitCode) see $log"}
$rows=foreach($line in (Select-String -Path $log -SimpleMatch "STEER t=")){
 $row=@{}
 foreach($pair in (($line.Line -split 'STEER ')[-1] -split ' ')){
  $k,$v=$pair -split '='
  if($k -and $null -ne $v){$row[$k]=[double]$v}
 }
 [pscustomobject]$row
}
if(!$rows){throw "Missing steering trace in $log"}
foreach($mode in 0..2){
 foreach($tuned in 0..1){
  $run=@($rows | Where-Object {$_.mode -eq $mode -and $_.tuned -eq $tuned})
  $negative=@($run | Where-Object {$_.input -lt -0.9})
  $cross=$negative | Where-Object {$_.left -lt -0.1 -and $_.right -lt -0.1} | Select-Object -First 1
  if(!$cross -or $negative[0].left -le 0 -or $negative[0].right -le 0){throw "Incomplete wheel reversal, mode $mode, tuned $tuned. See $log"}
  $ms=[math]::Round(1000*($cross.t-$negative[0].t))
  $lock=[math]::Round(($negative[0].left+$negative[0].right)/2,2)
  "Car $Car mode $mode tuned $tuned at $Fps Hz, mean wheel angle $lock deg, reversal through center $ms ms"
  if(!$tuned){$stockMs=$ms;$stockLock=$lock}
  elseif($ms -ge $stockMs -or $lock -le $stockLock){throw 'Steering regression'}
 }
}
