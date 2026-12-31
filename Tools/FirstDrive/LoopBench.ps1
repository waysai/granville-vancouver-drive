param(
    [string]$Name='FirstDrive',
    [int]$Seconds=68,
    [int]$ResX=2560,
    [int]$ResY=1440,
    [ValidateSet('loop','hills','tour','stanley')]
    [string]$Route='loop',
    [switch]$Shots
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$routeKey=$Route.ToLowerInvariant()
$autoFlag=if($routeKey -eq 'hills'){'-AutoHills'} elseif($routeKey -eq 'tour'){'-AutoTour'} elseif($routeKey -eq 'stanley'){'-AutoStanley'} else {'-AutoLoop'}
$routeLabel=if($routeKey -eq 'hills'){'Davie 11.0% & Helmcken 11.3%'} elseif($routeKey -eq 'tour'){'7.8km Grand Downtown Tour'} elseif($routeKey -eq 'stanley'){'9.1km Stanley Park Coastal Loop'} else {'773m Yaletown Core'}

$exe="$root/Builds/$Name/Windows/Granville/Binaries/Win64/Granville.exe"
if(!(Test-Path $exe)){Write-Output "Packaged exe not found: $exe"; exit 1}

$log="$root/Saved/$Name-LoopBench-$routeKey.log"
$csvDir="$root/Builds/$Name/Windows/Granville/Saved/Profiling/CSV"
$shotDir="$root/Builds/$Name/Windows/Granville/Saved/Screenshots/Windows"
$started=Get-Date

$opts=@(
    '-unattended',
    '-NoSplash',
    '-NoSound',
    '-RenderOffscreen',
    '-windowed',
    "-ResX=$ResX",
    "-ResY=$ResY",
    $autoFlag,
    "-abslog=`"$log`"",
    "-ExecCmds=`"t.MaxFPS 0, csvprofile start`""
)
if($Shots){$opts+='-LoopShots'}

$proc=Start-Process -FilePath $exe -ArgumentList $opts -WindowStyle Hidden -PassThru
Start-Sleep -Seconds $Seconds
if(!$proc.HasExited){$proc.CloseMainWindow() | Out-Null; Start-Sleep -Seconds 2}
if(!$proc.HasExited){Stop-Process -Id $proc.Id -Force}
Start-Sleep -Seconds 1

$csv=Get-ChildItem "$csvDir/*.csv" -ErrorAction SilentlyContinue | Where-Object LastWriteTime -ge $started | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if(!$csv){Write-Output "No CSV found. See $log"; exit 1}

$pyReport=@'
import csv
import re
import statistics
import sys
from collections import defaultdict

csv_path, log_path, route_key, route_label, res_x, res_y = sys.argv[1:7]

with open(csv_path, encoding='utf8', errors='ignore') as f:
    rows = list(csv.DictReader(f))

data = rows[60:] if len(rows) > 120 else rows
ft = [float(r['FrameTime']) for r in data if r.get('FrameTime')]
gt = [float(r['GPUTime']) for r in data if r.get('GPUTime')]

if not ft:
    print(f'ERROR: No FrameTime samples in {csv_path}')
    sys.exit(1)

ft_s = sorted(ft)
p99 = ft_s[int(0.99 * (len(ft_s) - 1))]
avg_ft = statistics.mean(ft)
over_budget = sum(1 for v in ft if v > 16.7)
hitches = sum(1 for v in ft if v > 25.0)

log_txt = ''
try:
    with open(log_path, encoding='utf8', errors='ignore') as f:
        log_txt = f.read()
except OSError:
    pass

lap_matches = re.findall(
    r'LOOP_LAP_COMPLETE\s+(?:route=(\S+)\s+)?lap=(\d+)\s+dist_m=([\d.]+)(?:\s+route=(\S+))?',
    log_txt,
)
stat_matches = re.findall(
    r'LOOP_STAT\s+street=(.+?)\s+wp=(\d+/\d+)\s+lap=(\d+)\s+dist_m=([\d.]+)\s+kmh=([\d.]+)\s+x=([-\d.]+)\s+y=([-\d.]+)\s+ms=([\d.]+)(?:\s+route=(\S+))?',
    log_txt,
)

detected_route = route_key
for m in stat_matches:
    if m[8]:
        detected_route = m[8]
        break

by_st = defaultdict(list)
for st, wp, lap, dist, kmh, x, y, ms, _rt in stat_matches:
    by_st[st.strip()].append((float(ms), float(kmh), float(x), float(y)))

lap_summary = [(int(m[1]), float(m[2])) for m in lap_matches]
all_dists = [float(m[3]) for m in stat_matches] + [d for _l, d in lap_summary]
max_dist = max(all_dists) if all_dists else 0.0

print(f'=== YALETOWN BENCHMARK | Route: {detected_route.upper()} ({route_label}) | {res_x}x{res_y} ===')
print(f'  Frames:    {len(rows)} total, {len(ft)} steady (trimmed warm-up)')
print(f'  Route:     {detected_route}  |  Laps completed: {len(lap_summary)} ({lap_summary})  |  Distance: {max_dist:.1f} m')
print(f'  Avg FPS:   {1000.0 / avg_ft:.1f}  |  1% Low FPS: {1000.0 / p99:.1f}')
print(
    f'  FrameTime: avg={avg_ft:.2f} ms, med={statistics.median(ft):.2f} ms, '
    f'p99={p99:.2f} ms, max={max(ft):.2f} ms'
)
if gt:
    gt_s = sorted(gt)
    gt_p99 = gt_s[int(0.99 * (len(gt_s) - 1))]
    print(
        f'  GPUTime:   avg={statistics.mean(gt):.2f} ms, med={statistics.median(gt):.2f} ms, '
        f'p99={gt_p99:.2f} ms, max={max(gt):.2f} ms'
    )
else:
    print('  GPUTime:   N/A')
print(
    f'  Budget:    Over 16.7ms={over_budget}/{len(ft)} ({100.0 * over_budget / len(ft):.1f}%)  |  '
    f'Hitches (>25ms)={hitches} ({100.0 * hitches / len(ft):.2f}%)'
)

if by_st:
    print('  Per-street averages (1Hz smoothed telemetry):')
    for st, vals in by_st.items():
        mss = [v[0] for v in vals]
        kmhs = [v[1] for v in vals]
        st_avg_ms = statistics.mean(mss)
        st_fps = 1000.0 / st_avg_ms if st_avg_ms > 0.0 else 0.0
        print(
            f'    {st:16s}: n={len(vals):2d}, avg={st_avg_ms:5.2f} ms ({st_fps:5.1f} FPS), '
            f'max={max(mss):5.2f} ms, avg_kmh={statistics.mean(kmhs):4.1f}, max_kmh={max(kmhs):4.1f}'
        )
else:
    print('  Per-street averages: NONE (no LOOP_STAT entries in log)')

hotspots = sorted(
    [(float(ms), st.strip(), float(x), float(y)) for st, wp, lap, dist, kmh, x, y, ms, _rt in stat_matches if float(ms) > 16.7],
    reverse=True,
)
if hotspots:
    print('  Hotspots (>16.7ms):', hotspots[:5])
else:
    print('  Hotspots (>16.7ms): NONE!')
'@

$pyReport | uv run --no-project python - $csv.FullName $log $routeKey $routeLabel $ResX $ResY
if($Shots){Get-ChildItem "$shotDir/*.png" -ErrorAction SilentlyContinue | Where-Object LastWriteTime -ge $started | Select-Object Name, Length}
