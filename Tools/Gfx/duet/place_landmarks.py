"""Landmarks (Duet jobs 7 and 11) and anchored freighters (job 10): writes Saved/Gfx/duet/landmarks.json and views_landmarks.json.
uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/place_landmarks.py
Metres here, centimetres in the files. A model's front is local +Y (yaw = heading - 90). Uses the map helpers at the top of place_water.py without running its placement."""
import sys; from pathlib import Path
F = Path(__file__).resolve().parent / 'place_water.py'; sys.path.insert(0, str(F.parent)); src = F.read_text(encoding='utf8').split('# ---------------------------------------------------------------- docks and boats'); assert len(src) == 2; exec(compile(src[0], str(F), 'exec'))
from scipy.cluster.hierarchy import fcluster, linkage
SIZE = dict(ScienceDome=(82, 113), LookoutTop=(47.6, 47.6), SteamClock=(1.55, 1.55), ArtGallery=(54, 34), ChinatownGate=(26, 4), PublicMarket=(60, 25), BulkFreighter=(32.6, 192.54)); pcs, feet, views = defaultdict(list), [], {}
def box(n, x, y, yaw, s=1): w, l = SIZE[n]; return sh.Polygon(np.array([(-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2), (-w / 2, l / 2)]) * s @ rot(yaw) + [x, y])
def add(n, x, y, z, yaw, tint, s=1): pcs[('SM_Boat_' if n == 'BulkFreighter' else 'SM_Landmark_') + n + '_01'].append([round(v * 100, 1) for v in (x, y, z)] + [round((yaw + 180) % 360 - 180, 2), s, *tint, 1., 1., 1., 0, 1]); feet.append((n, box(n, x, y, yaw, s), z))
mesh = lambda f, k: tris(load(DT / f'{f}.json')['meshes'][k])
# Science centre: entrance to the west as before, 10 m east of the old one so its deck clears the ferry landing in water.json
add('ScienceDome', 1340.5, 126.6, WATER, 90, (1, 1, 1))
# Lookout: stands in the solid block (roof 142.5 m), two office floors and the saucer rise out of it, top 177.5 m as before
add('LookoutTop', 748.5, -1128.5, 132.5, 45, (.86, .83, .78))
# Gallery: inside the main wing of its solid building, whose roof (40.5 m) hides all but the pediment tip and the dome
add('ArtGallery', 128, -932, 22.27, 45, (.9, .88, .83), .98)
b = mesh('districts13', next(k for k in load(DT / 'districts13.json')['meshes'] if 'SteamClockBrass' in k)).reshape(-1, 3); cx, cy = (b.min(0) + b.max(0))[:2] / 2; add('SteamClock', cx, cy, b[:, 2].min() - .3, -74.5, (.16, .115, .075))
# Market: four halls on the ground of the three old ones, two facing the road and two facing the water
for (lx, ly, turn), t in zip(((-30, -5.5, 0), (30, -5.5, 0), (-30, -30.5, 180), (30, -30.5, 180)), ((.82, .83, .84), (.8, .7, .5), (.7, .78, .8), (.82, .83, .84))): p = np.array([lx, ly]) @ rot(-18) + [-941.6, 218]; add('PublicMarket', *p, -2.8, -18 + turn, t)
# Chinatown gate: over West Pender Street west of Taylor Street, where nothing stands in the way of the posts
best = []
for l in game['lanes']:
    p = np.array(l['pts']) / 100
    if l['street'] != 'W Pender St' or not 1080 < p[:, 0].mean() < 1200: continue
    ls = sh.LineString(p[:, :2]); a = ang(p[-1, :2] - p[0, :2])
    for d in np.arange(10, ls.length - 10, .5):
        c = np.array(ls.interpolate(d).coords[0]); posts = [sh.Polygon(np.array([(k0, -2), (k1, -2), (k1, 2), (k0, 2)]) * [q, 1] @ rot(a - 90) + c) for q in (-1, 1) for k0, k1 in ((7.15, 8.85), (11.4, 12.6))]
        if not min(shell_d(box('ChinatownGate', *c, a - 90), 5), 5) > .5 or any(near_other(g) or hits(LOW, g, .1) for g in posts): continue
        if any(g.distance(sh.Point(q[0] / 100, q[1] / 100)) < .6 for g in posts for v in load(OUT / 'signals.json')['pieces'].values() for q in v): continue
        z = GROUND.z(np.vstack([np.array(g.exterior.coords) for g in posts]))
        if np.isfinite(z).all(): best.append((np.ptp(z), abs(c[0] - 1183), *c, z.min(), a, min(lane_d(g) for g in posts)))
say('gate places', len(best))
if best: g = min(best, key=lambda q: round(q[0], 1) * 100 + q[1]); say('gate at', np.round(g[2:4], 1), 'height difference between posts', round(g[0], 2), 'posts to lane centre', round(g[6], 2)); add('ChinatownGate', g[2], g[3], g[4], g[5] - 90, (.88, .86, .82))
# Freighters: on the anchor places of the old block ships
h = mesh('westcoast16', next(k for k in load(DT / 'westcoast16.json')['meshes'] if 'Freighter_Hull' in k)); m = h.mean(1)[:, :2]; lab = fcluster(linkage(m, 'single'), 90, 'distance')
for i in set(lab):
    q = h[lab == i].reshape(-1, 3)[:, :2]; r = np.array(sh.MultiPoint(q).minimum_rotated_rectangle.exterior.coords); e = max(r[1] - r[0], r[2] - r[1], key=lambda v: np.hypot(*v)); c = r[:4].mean(0); say('old freighter', c.round(), round(float(np.hypot(*e)))); add('BulkFreighter', *c, WATER, ang(e) - 90, (.85, .85, .82))
# ---- checks
for i, (n, f, z) in enumerate(feet):
    gz = GROUND.z(grid_in(f, max(.4, math.sqrt(f.area) / 15))); fin = gz[np.isfinite(gz)]; say(n, 'lane', round(lane_d(f), 2), 'building', round(shell_d(f), 2), 'water sheet', SHEETS.contains(f), 'ground - base', (fin - z).min().round(2) if len(fin) else None, (fin - z).max().round(2) if len(fin) else None, 'to landing/boats', round(min([f.distance(sh.Point(q[0] / 100, q[1] / 100)) for k, v in load(OUT / 'water.json')['pieces'].items() for q in v]), 1), 'overlaps', [feet[j][0] for j in range(i) if feet[j][1].intersection(f).area > .5])
# ---- old looks
M = 5000; around = lambda x0, y0, x1, y1: [[-M, -M, x0, M], [x1, -M, M, M], [-M, -M, M, y0], [-M, y1, M, M]]; clock = around(cx - 1.05, cy - 1.05, cx + 1.05, cy + 1.05)
rem = [('Landmark11_ScienceWorld_', None), ('Skyline15_HarbourCentre_', None), ('Civic24_Civic_Limestone', None), ('Civic24_Civic_Copper', None), ('District13_SteamClockBrass', None), ('District13_GastownIron_3_1', clock), ('District13_MarqueeSign_3_1', clock), ('GranvilleIsland29_GI29_MarketYellow', None), ('GranvilleIsland29_GI29_MarketRed', None), ('GranvilleIsland29_GI29_Glow', around(-1012.5, 158, -881.5, 243.5)), ('WestCoast16_Freighter_', None)]
if best: rem += [('Civic24_Chinatown_', None), ('Civic24_Civic_Dark', [[-M, -M, 1045, M]]), ('Civic24_Civic_Glow', [[-M, -M, 1045, M]])]
remove = [dict(actor=a, why='replaced by a Duet landmark or ship', **({'keep_boxes_m': k} if k else {})) for a, k in rem]
# ---- views: a real lane point at about the wanted distance, looking at the target
def view(name, x, y, z, dist, text, fov=60):
    c = []
    for l in game['lanes']:
        p = np.array(l['pts']) / 100
        for i in range(len(p) - 1):
            d = np.array([x, y]) - p[i, :2]; r = np.hypot(*d); u = unit(ang(p[i + 1, :2] - p[i, :2]))
            if r < 2.5 * dist and u @ d / max(r, 1) > .5: c.append((abs(r - dist), i, p, u))
    c.sort(key=lambda q: q[0]); see = lambda q: sum(sh.LineString([q[2][q[1], :2], (x, y)]).intersection(shells[k]).length for k in SHELL.query(sh.LineString([q[2][q[1], :2], (x, y)])))
    _, i, p, u = min(c[:60], key=see); d = np.array([x, y]) - p[i, :2]; v = np.array([-u[1], u[0]]); views[name] = [f'{p[i, 0] * 100:.0f} {p[i, 1] * 100:.0f} {p[i, 2] * 100 + 60:.0f} {ang(u):.0f}', f'150,0,190,{d @ u * 100:.0f},{d @ v * 100:.0f},{(z - p[i, 2] - .6) * 100:.0f},{fov}', text]
view('escience', 1346, 126.6, 12, 400, 'Science dome'); view('elookout', 748.5, -1128.5, 150, 330, 'Lookout saucer on its tower'); view('egallery', 128, -932, 36, 110, 'Gallery dome above its building'); view('eclock', cx, cy, .5, 16, 'Steam clock'); view('emarket', -941.6, 210, 3, 130, 'Public market halls'); view('eships', *feet[-1][1].centroid.coords[0], 5, 900, 'Freighters at anchor in English Bay', 40)
if best: view('egate', g[2], g[3], g[4] + 6, 35, 'Chinatown gate over Pender Street')
(OUT / 'landmarks.json').write_text(json.dumps(dict(pieces=pcs, remove=remove), default=float)); (OUT / 'views_landmarks.json').write_text(json.dumps(views, indent=1)); say({k: len(v) for k, v in pcs.items()}, list(views))
