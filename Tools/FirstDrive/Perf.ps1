param([string]$Name='FirstDrive',[int]$Seconds=9,[int]$ResX=2560,[int]$ResY=1440,[switch]$Offscreen)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$exe="$root/Builds/$Name/Windows/Granville/Binaries/Win64/Granville.exe"
$log="$root/Saved/$Name-Perf.log"
$csvDir="$root/Builds/$Name/Windows/Granville/Saved/Profiling/CSV"
if(Test-Path $csvDir){Remove-Item "$csvDir/*" -Force -ErrorAction SilentlyContinue}
$opts=@('-unattended','-NoSplash','-NoSound','-windowed',"-ResX=$ResX","-ResY=$ResY","-abslog=`"$log`"","-ExecCmds=`"t.MaxFPS 0, csvprofile start, Input.+key W`"")
if($Offscreen){$opts+='-RenderOffscreen'}
$proc=Start-Process -FilePath $exe -ArgumentList $opts -WindowStyle Hidden -PassThru
Start-Sleep -Seconds $Seconds
if(!$proc.HasExited){$proc.CloseMainWindow() | Out-Null; Start-Sleep -Seconds 1}
if(!$proc.HasExited){Stop-Process -Id $proc.Id -Force}
Start-Sleep -Seconds 1
$csv=Get-ChildItem "$csvDir/*.csv" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if(!$csv){Write-Output "No CSV found. See $log"; exit 1}
uv run --no-project python -c "import csv,statistics; rows=list(csv.DictReader(open(r'$($csv.FullName)',encoding='utf8'))); data=rows[30:] if len(rows)>60 else rows; ft=[float(r['FrameTime']) for r in data if r.get('FrameTime')]; gt=[float(r['GPUTime']) for r in data if r.get('GPUTime')]; ft_s=sorted(ft); p99=ft_s[int(0.99*(len(ft_s)-1))]; print(f'Perf {$ResX}x{$ResY} ({len(rows)} total, {len(ft)} steady): FrameTime avg={statistics.mean(ft):.2f}ms med={statistics.median(ft):.2f}ms p99={p99:.2f}ms | avg_fps={1000/statistics.mean(ft):.1f}, 1%_low={1000/p99:.1f} | GPUTime={statistics.mean(gt):.2f}ms')"
