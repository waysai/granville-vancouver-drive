"""Graphics measuring tool. Run with: Tools/PhotoAsset/.venv/Scripts/python.exe Tools/Gfx/gfx.py <command>

  views  --build Drive47 [--set quick|cars|city|all] [--only id,id] [--dev] [--tag x]
         Fixed-camera pictures into Saved/Gfx/<build><tag>/. No frame-rate meaning.
  sheet  Drive47 Drive48 [--set ...]     Before/after contact sheet of matching views.
  bench  Drive47 [Drive48] [--weather 0] [--route loop] [--repeats 2] [--seconds 60] [--exec "r.X 1"] [--execb "..."] [--passes]
         Alternating A/B runs, medians, optional GPU time per pass.
  pixels <png> [...]                      Share of crushed and clipped pixels and mean brightness.
"""
import argparse, csv, glob, json, math, os, re, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = Path(os.environ['USERPROFILE']) / 'Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
SHOT = 'Input.+key Space, ShowHUD 0, DisableAllScreenMessages'
GO = {
    'mainland': '', 'burrard': 'BugItGo -122040 -3170 2640 0 -115 0', 'steamclock': 'BugItGo 95500 -109900 710 0 42 0',
    'prospect': 'BugItGo -152670 -421090 5900 0 28 0', 'bcplace': 'BugItGo 70500 -10800 320 0 -108 0',
    'robson': 'BugItGo -12078 -104735 2510 0 -135 0', 'howe': 'BugItGo 24000 -62500 1200 0 45 0',
}
# id: (place, weather, car, camera relative to car "x,y,z,tx,ty,tz,fov" or '' for the chase view, extra arguments)
REAR, SIDE, FRONT = '-620,-330,190,0,0,65,45', '0,-700,120,0,0,65,45', '600,-380,160,0,0,60,45'
VIEWS = {
    'mainland-night': ('mainland', 0, 0, '', ''), 'mainland-dusk': ('mainland', 2, 0, '', ''), 'mainland-morning': ('mainland', 4, 0, '', ''),
    'robson-morning': ('robson', 4, 0, '', ''), 'robson-night': ('robson', 0, 0, '', ''), 'robson-dusk': ('robson', 2, 0, '', ''),
    'burrard-morning': ('burrard', 4, 1, '', ''), 'burrard-dusk': ('burrard', 2, 1, '', ''), 'burrard-night': ('burrard', 0, 1, '', ''),
    'steamclock-morning': ('steamclock', 4, 2, '', ''), 'steamclock-night': ('steamclock', 0, 2, '', ''),
    'bcplace-morning': ('bcplace', 4, 0, '', ''), 'prospect-morning': ('prospect', 4, 0, '', ''), 'mainland-blue': ('mainland', 3, 0, '', ''),
}
for car, nm in enumerate(('sedan', 'coupe', 'suv')):
    VIEWS[f'{nm}-rear'] = ('burrard', 4, car, REAR, '')
    VIEWS[f'{nm}-side'] = ('burrard', 4, car, SIDE, '')
    VIEWS[f'{nm}-front'] = ('burrard', 4, car, FRONT, '')
    VIEWS[f'{nm}-rearnight'] = ('mainland', 0, car, REAR, '')
for st in ('brake', 'left', 'reverse'):
    for car, nm in enumerate(('sedan', 'coupe', 'suv')): VIEWS[f'{nm}-lamp{st}'] = ('mainland', 0, car, '-520,-90,150,0,0,65,40', f'-GfxLamps={st}')
GO.update({'park': 'BugItGo -42126 -309883 -340 0 -169 0', 'park2': 'BugItGo -132442 -407449 1720 0 99 0', 'lions': 'BugItGo -117278 -450000 6620 0 100 0', 'westend': 'BugItGo -67167 -128356 2720 0 -135 0',
           'howe2': 'BugItGo 16083 -89321 2240 0 134 0', 'water': 'BugItGo 105861 -106464 -240 0 -165 0', 'lot': 'BugItGo -60579 -208894 -400 0 0 0', 'land': 'BugItGo -110000 -320000 450 0 60 0'})
VIEWS |= {f'{k}-morning': (k, 4, 0, '', '') for k in ('park', 'park2', 'lions', 'westend', 'howe2', 'water', 'lot', 'land')} | {'howe2-night': ('howe2', 0, 0, '', ''), 'park-dusk': ('park', 2, 0, '', ''), 'water-dusk': ('water', 2, 0, '', '')}
SLIDE = '-SlideTest -SlideAt=-60579,-208894,-505,0 '
VIEWS['slide-dry'] = ('mainland', 4, 1, '', SLIDE + '-SlideStage=4 -GfxAt=2.9'); VIEWS['slide-side'] = ('mainland', 4, 1, '-300,-900,330,0,0,40,60', SLIDE + '-SlideStage=4 -GfxAt=2.9')
VIEWS['spray-wet'] = ('mainland', 0, 0, '', '-SlideTest -SlideAt=-12078,-104735,2510,-135 -SlideStage=1 -GfxAt=6.5'); VIEWS['spray-side'] = ('mainland', 1, 0, '-560,-620,190,-120,0,60,55', '-SlideTest -SlideAt=-12078,-104735,2510,-135 -SlideStage=1 -GfxAt=6.5')
# Drive51 close-ups, all measured from the car on Robson; 'strings' looks along Water Street
for w, nm in ((4, 'morning'), (0, 'night')):
    VIEWS |= {f'truck-{nm}': ('robson', w, 0, '4950,-1035,185,4480,-465,170,62', ''), f'kiosk-{nm}': ('robson', w, 0, '-984,354,190,-525,856,160,62', ''), f'shops-{nm}': ('robson', w, 0, '300,-150,170,900,-1150,190,75', ''), f'arches-{nm}': ('robson', w, 0, '3000,0,260,6000,0,330,70', ''), f'strings-{nm}': ('steamclock', w, 2, '500,450,330,3000,-300,520,80', '')}
# Building variety: driver's street view, camera tilted up a little so whole fronts are in the picture
GO.update({'vgas': 'BugItGo 94254 -109689 90 0 -164 0', 'vgas2': 'BugItGo 129546 -73885 -100 0 91 0', 'vchina': 'BugItGo 102940 -73660 180 0 16 0', 'vwest': 'BugItGo -42952 -73437 3230 0 -135 0', 'vwest2': 'BugItGo -102418 -182584 900 0 133 0',
           'vdavie': 'BugItGo -58424 -57798 3050 0 -135 0', 'vcore': 'BugItGo 16883 -100897 2250 0 -135 0', 'vcore2': 'BugItGo 56576 -123546 1280 0 -135 0', 'vgran': 'BugItGo 51467 -110823 1510 0 134 0', 'vcoal': 'BugItGo 10434 -158903 560 0 -155 0', 'vrob': 'BugItGo -38453 -130906 3130 0 -135 0', 'vyale': 'BugItGo -35360 -23040 1660 0 -46 0'})
for k_ in ('vgas', 'vgas2', 'vchina', 'vwest', 'vwest2', 'vdavie', 'vcore', 'vcore2', 'vgran', 'vcoal', 'vrob', 'vyale'):
    for w_, nm_ in ((4, 'morning'), (2, 'dusk'), (0, 'night')): VIEWS[f'{k_}-{nm_}'] = (k_, w_, 0, '-350,0,330,3000,0,900,82', '')
for w_, nm_ in ((4, 'morning'), (2, 'dusk'), (0, 'night')): VIEWS[f'vline-{nm_}'] = ('burrard', w_, 0, '0,0,1500,9000,39000,4500,60', '')
# Round 3 places: name -> [x y z yaw, pitch, what it shows]
for k_, (at_, up_, _) in json.loads((Path(__file__).parent / 'variety/views49.json').read_text()).items():
    x_, y_, z_, yaw_ = at_.split(); GO[k_] = f'BugItGo {x_} {y_} {z_} 0 {yaw_} 0'
    for w_, nm_ in ((4, 'morning'), (2, 'dusk'), (0, 'night')): VIEWS[f'{k_}-{nm_}'] = (k_, w_, 0, f'-350,0,250,3000,0,{250 + 3350 * math.tan(math.radians(up_)):.0f},82', '')
# Kit test streets (k*: map Generated50Kit, b*: map Generated51Kit): fixed cameras measured from the car, which stands on the road by the vyale lot
for k_, cam_ in [i_ for f_ in ('views_kit', 'views_kit2') for i_ in json.loads((Path(__file__).parent / f'kit/{f_}.json').read_text()).items()]:
    for w_, nm_ in ((4, 'morning'), (2, 'dusk'), (0, 'night')): VIEWS[f'{k_}-{nm_}'] = ('vyale', w_, 0, cam_, '')
# Kit pieces on the real city buildings (city_views.py): c<area><n>
for k_, (at_, cam_, _) in json.loads((Path(__file__).parent / 'kit/views_city.json').read_text()).items():
    x_, y_, z_, yaw_ = at_.split(); GO[k_] = f'BugItGo {x_} {y_} {z_} 0 {yaw_} 0'
    for w_, nm_ in ((4, 'morning'), (2, 'dusk'), (0, 'night')): VIEWS[f'{k_}-{nm_}'] = (k_, w_, 0, cam_, '')
for c_ in (3, 4, 5): VIEWS[f'eh{c_}-front'] = ('burrard', 4, c_, FRONT, ''); VIEWS[f'eh{c_}-night'] = ('mainland', 0, c_, REAR, ''); VIEWS[f'eh{c_}-seat'] = ('burrard', 4, c_, '', '-CamMode=2')
# Duet assets in the city (views.json) and their test line-up (views_lineup.json)
for f_ in (Path(__file__).parent / 'duet/views.json', Path(__file__).parents[2] / 'Saved/Gfx/duet/views_lineup.json'):
    for k_, (at_, cam_, _) in (json.loads(f_.read_text()) if f_.exists() else {}).items():
        x_, y_, z_, yaw_ = at_.split(); GO[k_] = f'BugItGo {x_} {y_} {z_} 0 {yaw_} 0'
        for w_, nm_ in ((4, 'morning'), (2, 'dusk'), (0, 'night')): VIEWS[f'{k_}-{nm_}'] = (k_, w_, 0, cam_, '')
SETS = {'quick': ['mainland-night', 'mainland-morning', 'robson-morning', 'burrard-dusk'],
        'cars': [v for v in VIEWS if v.split('-')[0] in ('sedan', 'coupe', 'suv')]}
SETS['city'] = [v for v in VIEWS if v not in SETS['cars']]
SETS['all'] = list(VIEWS)


def exe(build):
    return ROOT / f'Builds/{build}/Windows/Granville/Binaries/Win64/Granville.exe'


def busy():
    out = subprocess.run(['tasklist'], capture_output=True, text=True).stdout
    return re.findall(r'^(Granville\S*|UnrealEditor\S*|AutomationTool\S*)', out, re.M)


def out_dir(build, tag=''):
    d = ROOT / f'Saved/Gfx/{build}{tag}'; d.mkdir(parents=True, exist_ok=True); return d


def view(build, vid, dev, tag):
    place, weather, car, cam, extra = VIEWS[vid]; extra += ' ' + MORE
    dst = out_dir(build, tag) / f'{vid}.png'; dst.unlink(missing_ok=True)
    log = dst.with_suffix('.log')
    go = GO[place] + (', ' if GO[place] else '')
    # The game writes the picture itself at a fixed simulated time, so matching views always line up.
    at = re.search(r'GfxAt=([\d.]+)', extra); secs = float(at[1]) + 2 if at else 7
    args = f'-unattended -NoSplash -NoSound -RenderOffscreen -windowed -ResX=2560 -ResY=1440 -benchmark -fps=30 -benchmarkseconds={secs} ' \
           f'-Weather={weather} -Vehicle={car} {extra} -GfxShot="{dst.as_posix()}" -ExecCmds="{go}{SHOT}" -abslog="{log}"'
    if cam: args += f' -GfxCam={cam}'
    if dev and not at: args = args.replace('-benchmarkseconds=7', '-benchmarkseconds=16') + ' -GfxAt=14'      # unpackaged runs need time to compile shaders
    cmd = f'"{ENGINE}" "{ROOT}/Granville.uproject" {MAP}-game {args}' if dev else f'"{exe(build)}" {MAP}{args}'
    t = time.time()
    try: subprocess.run(cmd, timeout=600 if dev else 150, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired: pass
    print(f'{vid}: {"ok" if dst.exists() else "NO PICTURE, see " + str(log)} {time.time() - t:.0f}s', flush=True)
    return dst.exists()


MAP = MORE = ''


def cmd_views(a):
    global MAP, MORE; MORE = a.more
    if a.map: MAP = f'/Game/Yaletown/{a.map}/FirstDrive '
    ids = a.only.split(',') if a.only else SETS[a.set]
    # Pictures use fixed simulation steps, so running a few at once cannot change them.
    with ThreadPoolExecutor(a.jobs) as pool: ok = list(pool.map(lambda v: view(a.build, v, a.dev, a.tag), ids))
    if not all(ok): sys.exit(1)


def cmd_sheet(a):
    from PIL import Image, ImageDraw
    ids = a.only.split(',') if a.only else SETS[a.set]
    ids = [v for v in ids if all((ROOT / f'Saved/Gfx/{b}/{v}.png').exists() for b in a.builds)]
    w = a.width; h = w * 9 // 16
    sheet = Image.new('RGB', (w * len(a.builds), (h + 18) * len(ids)))
    d = ImageDraw.Draw(sheet)
    for r, v in enumerate(ids):
        for c, b in enumerate(a.builds):
            sheet.paste(Image.open(ROOT / f'Saved/Gfx/{b}/{v}.png').convert('RGB').resize((w, h)), (c * w, r * (h + 18) + 18))
            d.text((c * w + 4, r * (h + 18) + 3), f'{v}  {b}', fill='white')
    dst = ROOT / a.out; sheet.save(dst, quality=88); print(dst, sheet.size, len(ids), 'views')


def cmd_pixels(a):
    from PIL import Image
    import numpy as np
    for f in a.files:
        x = np.asarray(Image.open(f).convert('L').resize((640, 360)), float)
        print(f'{Path(f).stem:22s} mean {x.mean():5.1f}  crushed<8 {100 * (x < 8).mean():4.1f}%  clipped>247 {100 * (x > 247).mean():4.1f}%')


def one_bench(build, a, extra):
    csv_dir = ROOT / f'Builds/{build}/Windows/Granville/Saved/Profiling/CSV'
    auto = {'loop': '-AutoLoop', 'hills': '-AutoHills', 'tour': '-AutoTour', 'stanley': '-AutoStanley', 'slide': SLIDE + '-SlideStage=4 -Vehicle=1', 'robson': '', 'steamclock': '', 'vyale': ''}.get(a.route, '')
    log = ROOT / f'Saved/{build}-gfxbench.log'
    t0 = time.time()
    cmds = (GO[a.route] + ', ' if GO.get(a.route) else '') + 't.MaxFPS 0, ' + (extra + ', ' if extra else '') + 'csvprofile start'
    p = subprocess.Popen(f'"{exe(build)}" -unattended -NoSplash -NoSound -RenderOffscreen -windowed -ResX=2560 -ResY=1440 {auto} '
                         f'-Weather={a.weather} {"-csvGpuStats" if a.passes else ""} {a.args} -abslog="{log}" -ExecCmds="{cmds}"')
    time.sleep(a.seconds)
    p.kill(); p.wait(); time.sleep(1)
    files = [f for f in glob.glob(str(csv_dir / '*.csv')) if os.path.getmtime(f) >= t0]
    if not files: sys.exit(f'No CSV written, see {log}')
    with open(max(files, key=os.path.getmtime), encoding='utf8', errors='ignore') as f: rows = list(csv.DictReader(f))
    rows = [r for r in rows[300:] if r.get('FrameTime') and r.get('GPUTime')]
    def col(k):
        v = []
        for r in rows:
            try: v.append(float(r[k]))
            except (ValueError, TypeError, KeyError): pass
        return v
    ft = sorted(col('FrameTime')); res = {'fps': 1000 / statistics.mean(ft), 'low1': 1000 / ft[int(.99 * (len(ft) - 1))], 'gpu': statistics.mean(col('GPUTime')), 'n': len(ft)}
    res['pass'] = {k: statistics.mean(v) for k in (rows[0] if rows else {}) if k and k.startswith('GPU/') and (v := col(k))}
    return res


def cmd_bench(a):
    if busy() and not a.force: sys.exit(f'Refusing to measure while these are open: {busy()}')
    arms = [(b, x) for b, x in ([(a.builds[0], a.exec)] + ([(a.builds[-1], a.execb)] if len(a.builds) > 1 or a.execb else []))]
    got = [[] for _ in arms]
    for i in range(a.repeats):
        order = range(len(arms)) if i % 2 == 0 else reversed(range(len(arms)))
        for k in order:
            r = one_bench(arms[k][0], a, arms[k][1]); got[k].append(r)
            print(f'  run {i + 1} {"AB"[k]} {arms[k][0]:10s} {r["fps"]:5.1f} FPS  1% low {r["low1"]:4.1f}  GPU {r["gpu"]:5.2f} ms  ({r["n"]} frames)', flush=True)
    for k, (b, x) in enumerate(arms):
        m = {q: statistics.median(r[q] for r in got[k]) for q in ('fps', 'low1', 'gpu')}
        print(f'{"AB"[k]} {b} [{x}] {a.route} weather={a.weather}: {m["fps"]:.1f} FPS, 1% low {m["low1"]:.1f}, GPU {m["gpu"]:.2f} ms, GPU spread {max(r["gpu"] for r in got[k]) - min(r["gpu"] for r in got[k]):.2f}')
    if a.passes:
        keys = set().union(*(r['pass'] for g in got for r in g))
        mean = lambda g, q: statistics.mean(r['pass'].get(q, 0) for r in g)
        for q in sorted(keys, key=lambda q: -mean(got[0], q))[:a.top]: print(f'  {q:44s}' + ''.join(f'{mean(g, q):8.3f}' for g in got))


p = argparse.ArgumentParser(); s = p.add_subparsers(dest='c', required=True)
q = s.add_parser('views'); q.add_argument('--more', default='', help='extra game options, e.g. --more=-TestTraffic for cars and people'); q.add_argument('--build', default='Dev'); q.add_argument('--set', default='quick'); q.add_argument('--only', default=''); q.add_argument('--dev', action='store_true'); q.add_argument('--tag', default=''); q.add_argument('--map', default=''); q.add_argument('--jobs', type=int, default=3)
q = s.add_parser('sheet'); q.add_argument('builds', nargs='+'); q.add_argument('--set', default='all'); q.add_argument('--only', default=''); q.add_argument('--out', default='Saved/Gfx/sheet.jpg'); q.add_argument('--width', type=int, default=960)
q = s.add_parser('bench'); q.add_argument('builds', nargs='+'); q.add_argument('--weather', type=int, default=0); q.add_argument('--route', default='loop'); q.add_argument('--repeats', type=int, default=2); q.add_argument('--seconds', type=int, default=50); q.add_argument('--exec', default=''); q.add_argument('--execb', default=''); q.add_argument('--args', default=''); q.add_argument('--passes', action='store_true'); q.add_argument('--top', type=int, default=30); q.add_argument('--force', action='store_true')
q = s.add_parser('pixels'); q.add_argument('files', nargs='+')
a = p.parse_args(); globals()['cmd_' + a.c](a)
