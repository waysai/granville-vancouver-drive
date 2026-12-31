# Every standard check for one packaged build.  checks.ps1 Drive52
param([string]$Build)
$root=(Resolve-Path "$PSScriptRoot/../../..").Path; Set-Location $root
$steer="$root/Tools/_steer.ps1"; (Get-Content "$root/Tools/Test-Drive44Steering.ps1" -Raw).Replace('Drive44',$Build) | Set-Content $steer -Encoding utf8
$jobs=@(); foreach($w in 4,0){ foreach($c in 0,1,2){ $jobs+=Start-Job -ArgumentList $root,$Build,$c,$w { param($r,$b,$c,$w) Set-Location $r; "== slide car $c weather $w"; & "$r/Tools/Test-SlidePad.ps1" -Build $b -Car $c -Weather $w -AllowGame *>&1 | Select-Object -Last 4 | Out-String } }; $jobs | Wait-Job | Receive-Job; $jobs=@() }
$a=Start-Job -ArgumentList $root,$Build { param($r,$b) Set-Location $r; "== dash"; & "$r/Tools/FirstDrive/DashTest.ps1" -Name $b *>&1 | Select-Object -Last 5 | Out-String }
$b=Start-Job -ArgumentList $root,$Build { param($r,$b) Set-Location $r; "== city"; & "$r/Tools/FirstDrive/CityTest.ps1" -Name $b *>&1 | Select-Object -Last 5 | Out-String }
$a,$b | Wait-Job | Receive-Job
"== steering"; & $steer *>&1 | Select-Object -Last 6 | Out-String; Remove-Item $steer
