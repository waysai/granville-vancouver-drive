"""Four 150 s traffic runs at once (three places and the F8 cruise): ten minutes of streets. traffic_run.py <build>. Prints the street rules lines."""
import sys, subprocess, re, time; from pathlib import Path
B, ARGS = sys.argv[1], sys.argv[2:]; G = Path(__file__).parents[1] / 'gfx.py'; import types; gfx = types.ModuleType('gfx'); gfx.__file__ = str(G); exec(G.read_text(encoding='utf8').split('a = p.parse_args()')[0], gfx.__dict__)      # gfx.py runs its command line when imported
R = {}
CRUISES = 'cruises' in ARGS      # traffic_run.py <build> cruises: four F8 runs instead
for n in ('cruise', 'cruise2', 'cruise3', 'cruise4') if CRUISES else ('erobson-dusk', 'egranville-dusk', 'evehstreet-dusk', 'cruise'):
    log = gfx.ROOT / f'Saved/traffic_{n}.log'; go = '' if n.startswith('cruise') else f'-ExecCmds="{gfx.GO[gfx.VIEWS[n][0]]}"'
    R[n] = log, subprocess.Popen(f'"{gfx.exe(B)}" -unattended -NoSplash -NoSound -RenderOffscreen -windowed -ResX=640 -ResY=360 -TestTraffic {"-TestCruise" if n.startswith("cruise") else ""} {go} -abslog="{log}"')
time.sleep(165)
for n, (log, p) in R.items():
    dead = p.poll(); subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True); t = log.read_text(errors='ignore'); print('==', n, 'STOPPED BY ITSELF' if dead is not None else '')
    for w in ('Duet traffic: ', 'Street rules: ', 'CRUISE '): m = re.findall(f'{w}(.*)', t); print('  ', w, m[-1] if m else '-')
