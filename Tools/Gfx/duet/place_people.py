"""Walking paths, bike routes and standing people for the whole city (Duet people).
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/place_people.py [--fresh]
--fresh reads the big city files again (about a minute); without it the cached obstacles in Saved/Gfx/duet/people_obst.npz are used.
Writes Content/Yaletown/Data/people_paths.json (read by YaletownDuetPeople.cpp), Saved/Gfx/duet/people.json (static people, CONTRACT format), and check pictures people_map*.png.
If plants.json or water.json exist, paths and people keep clear of what they place, so run this last.
People never cross roads. Paths are loops along the block edges, cut where the sidewalk is blocked."""
import collections, csv, json, math, random, re, sys, time
from pathlib import Path
import numpy as np, shapely as sh
from scipy.spatial import cKDTree
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; DT = ROOT / 'Tools/Downtown'; OUT = ROOT / 'Saved/Gfx/duet'; OUT.mkdir(parents=True, exist_ok=True)
sys.dont_write_bytecode = True; sys.path.insert(0, str(DT))
from street_ground12 import RoadSurface
T0 = time.time(); load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time() - T0:5.1f}s', *a, flush=True)
CURB, ROAD_GAP, WALL_GAP, PROP_GAP = 5.35, .60, .72, .45       # metres: slab edge from the lane centre, then the smallest gaps to curb, wall and prop

# ---- streets
city = load(ROOT / 'Content/Yaletown/Data/downtown.json'); district = load(DT / 'district.json')['meshes']; ground12 = load(DT / 'street_ground12.json')['meshes']
RS = RoadSurface(district['Road']); lanes = [(l['from'], l['street'], np.asarray(l['pts'], float) / 100) for l in city['lanes']]
NOWALK = re.compile(r'Viaduct|Bridge|Stanley|Lions|Approach|Overlook|Island|Vanier|Off-Ramp|Loop')
plain = [(s, p) for f, s, p in lanes if f.startswith('dt') and not NOWALK.search(s)]; decks = [(s, p) for f, s, p in lanes if f.startswith(('sp_', 'br_', 'gi_', 'lg_')) or NOWALK.search(s)]
Y = ROOT / 'Tools/Yaletown'; prof = load(Y / 'profiles.json')['profiles']; widths = {v['link']: v for v in csv.DictReader((Y / 'widths.csv').open(encoding='utf8'))}
parts = []                                                      # carriageway of the first district, as Tools/FirstDrive/geometry.py builds it
for l in prof:
    if l['mode'] == 'plaza': continue
    line = sh.LineString([v[:2] for v in l['xyz']]); w = widths[l['a'] + '-' + l['b']]; parts += [line.buffer(-float(w['left_m']), single_sided=True), line.buffer(float(w['right_m']), single_sided=True)]
core_road = sh.union_all(parts + [sh.Point(n['xy']).buffer(7) for n in load(Y / 'network.json')['nodes'].values()]).buffer(4, quad_segs=4).buffer(-4, quad_segs=4).simplify(.12)
low = []                                                        # bridge and ramp decks a person could not walk under
for s, p in decks:
    q = np.asarray(sh.LineString(p[:, :2]).segmentize(4).coords); s0 = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]; s1 = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    k = np.interp(s1, s0, p[:, 2]) - RS.z_at(q) < 4.5; low += [sh.LineString(q[i:i + 2]).buffer(8) for i in range(len(q) - 1) if k[i] or k[i + 1]]
ROADS = sh.union_all([sh.LineString(p[:, :2]).buffer(CURB) for _, p in plain] + [core_road] + low); sh.prepare(ROADS)
def dense(p, step=2.): s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]; x = np.arange(0, s[-1] + step, step); return np.c_[np.interp(x, s, p[:, 0]), np.interp(x, s, p[:, 1])]
walkable = plain + [(l['street'], np.asarray(l['xyz'], float)) for l in prof if l['mode'] != 'plaza']
LP = [(s, dense(p)) for s, p in walkable]; lane_pts = np.vstack([p for _, p in LP]); lane_name = np.concatenate([[s] * len(p) for s, p in LP]); lane_t = cKDTree(lane_pts); say('lanes', len(plain), 'decks', len(decks), 'low deck pieces', len(low))

# ---- walking surface: raised slabs where they exist, road mesh elsewhere
def slabs():
    out = []
    for m in [m for k, m in ground12.items() if k.startswith('OuterSidewalk')] + [district['Pavement'], district['PlazaBrick']]:
        v = np.asarray(m['v'], float) / 100; t = v[np.asarray(m['t'])]; a = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); flat = np.abs(a[:, 2]) > .7 * np.linalg.norm(a, axis=1); out.append(t[flat & (np.abs(a[:, 2]) > 1e-4)])
    return np.vstack(out)
SLAB = slabs(); SLAB_T = sh.STRtree(sh.polygons(SLAB[:, :, :2]))
def surface(P):
    """Height of the ground a person stands on, and whether it is a raised slab."""
    P = np.atleast_2d(np.asarray(P, float))[:, :2]; z = np.asarray(RS.z_at(P), float).ravel().copy(); on = np.zeros(len(P), bool); i, j = SLAB_T.query(sh.points(P), predicate='intersects'); a, b, c = SLAB[j, 0], SLAB[j, 1], SLAB[j, 2]; p = P[i]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); u = ((p[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d; v = ((b[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[:, 0] - a[:, 0])) / d
    h = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]); ok = np.abs(h - z[i]) < .6; np.maximum.at(z, i[ok], h[ok]); on[i[ok]] = True; return z, on

# ---- everything that stands on the sidewalk between ankle and head height
def obstacles():
    x0, y0 = lane_pts.min(0) - 60; n = np.ceil((lane_pts.max(0) + 60 - [x0, y0]) / 2).astype(int); gx, gy = np.meshgrid(np.arange(n[0]), np.arange(n[1]), indexing='ij'); g = np.c_[gx.ravel(), gy.ravel()] * 2. + [x0, y0]; near = lane_t.query(g, distance_upper_bound=26)[0] < 26; Z = np.full(len(g), np.nan); Z[near] = surface(g[near])[0]; Z = Z.reshape(n); say('ground raster', n)
    def ground(p): i = np.rint((p[:, :2] - [x0, y0]) / 2).astype(int); ok = ((i >= 0) & (i < n)).all(1); o = np.full(len(p), np.nan); o[ok] = Z[i[ok, 0], i[ok, 1]]; return o
    got = collections.defaultdict(list)
    def add(kind, quads):
        q = np.asarray(quads, float); c = ground(q.mean(1)); lo, hi = q[:, :, 2].min(1), q[:, :, 2].max(1); q = q[(hi > c + .25) & (lo < c + 2.05)]
        if not len(q): return
        e = np.maximum(np.linalg.norm(q[:, 1] - q[:, 0], axis=1), np.linalg.norm(q[:, 2] - q[:, 3], axis=1)); f = np.maximum(np.linalg.norm(q[:, 3] - q[:, 0], axis=1), np.linalg.norm(q[:, 2] - q[:, 1], axis=1)); a, b = (np.clip(np.ceil(x / .22), 1, 90).astype(int) for x in (e, f))
        for m, k in {tuple(x) for x in np.c_[a, b].tolist()}:
            s = q[(a == m) & (b == k)]; u, w = np.meshgrid(np.linspace(0, 1, m + 1), np.linspace(0, 1, k + 1)); u, w = u.ravel()[None, :, None], w.ravel()[None, :, None]
            for r in np.array_split(s, max(1, len(s) * u.size // 4000000)):
                p = ((1 - u) * (1 - w) * r[:, None, 0] + u * (1 - w) * r[:, None, 1] + u * w * r[:, None, 2] + (1 - u) * w * r[:, None, 3]).reshape(-1, 3); h = p[:, 2] - ground(p); p = p[(h > .25) & (h < 2.05)]; got[kind].append(np.unique(np.rint(p[:, :2] / .1).astype(np.int32), axis=0))
    def mesh(kind, m): v = np.asarray(m['v'], float).reshape(-1, 3) / 100; t = np.asarray(m['t']).reshape(-1, 3); add(kind, v[t[:, [0, 1, 2, 2]]])
    for k in ('Pole', 'TreeTrunk', 'Hydrant', 'Dock', 'PatioHeater', 'Stone', 'Brick', 'Sand', 'Slate', 'Cornice', 'Mullion', 'SignStreet', 'SignBlue', 'BannerRed'): mesh('prop' if k in ('Pole', 'TreeTrunk', 'Hydrant', 'Dock', 'PatioHeater') else 'wall', district[k])
    for k, m in ground12.items():
        if k.startswith(('OuterPole', 'OuterSignalPole', 'SeawallRail', 'WaterfrontTrunk', 'BridgePier')): mesh('prop', m)
    for f in ('districts13', 'landmarks11', 'civic_skytrain24', 'westcoast16', 'parked14', 'bridges23'):
        d = load(DT / f'{f}.json')
        for k, m in d.get('meshes', d).items():
            if isinstance(m, dict) and m.get('t') and not re.search('Mist|Plume|Foliage|Water|BrickRoad', k): mesh('prop', m)
    for k, m in load(DT / 'foliage43.json')['meshes'].items():
        if 'Trunk' in k: mesh('prop', m)
    for k, m in load(HERE.parent / 'geo45.json')['meshes'].items():
        if k.startswith(('WestTrunk', 'ParkTrunk')): mesh('prop', m)
    for k, m in load(HERE.parent / 'geo46.json')['meshes'].items():
        if k.startswith(('Prop', 'Hero', 'Arch', 'Festoon', 'Valance')): mesh('prop', m)
    say('props read', {k: sum(map(len, v)) for k, v in got.items()}); big = (HERE.parent / 'variety/geo_street.json').read_text()
    for m in re.finditer(r'"(Street[A-Za-z0-9_\-]+)":\{"v":\[\[', big):
        if 'ShopRoom' in m.group(1): continue                   # rooms behind the glass
        j = big.index(']]', m.end()); v = np.fromstring(big[m.end():j].replace('[', '').replace(']', ''), sep=','); add('prop', v.reshape(-1, 4, 3) / 100)
    del big; kit = load(ROOT / 'Saved/Gfx/kit_cityK3.json')['pieces']      # new shopfronts and porches stand up to 30 cm (porch 1.8 m) in front of the wall line
    for k, rows in kit.items():
        if not k.startswith(('Ground_', 'Balcony_WoodHousePorch')): continue
        r = np.asarray([x[:5] for x in rows], float); a = np.radians(r[:, 3]); n_ = np.c_[-np.sin(a), np.cos(a)]; u = np.c_[np.cos(a), np.sin(a)]; d = 1.8 if 'Porch' in k else .3
        for s in np.linspace(-2, 2, 21): p = r[:, :2] / 100 + u * (s * r[:, 4:5]) + n_ * d; got['wall'].append(np.rint(p / .1).astype(np.int32))
    out = {k: np.unique(np.vstack(v), axis=0).astype(np.int32) for k, v in got.items()}; say('obstacle points', {k: len(v) for k, v in out.items()}); return out
cache = OUT / 'people_obst.npz'
if '--fresh' in sys.argv or not cache.exists(): O = obstacles(); np.savez_compressed(cache, **O)
O = np.load(cache); prop = [O['prop'] * .1]; wall_p = [O['wall'] * .1]
PLANT = {r['name']: r['size_m'] for f in (ROOT / 'Tools/PhotoAsset/Incoming/DuetJobs').rglob('manifest.csv') for r in csv.DictReader(f.open(encoding='utf8')) if r.get('name') and r.get('size_m')}
for f in ('plants', 'water'):                                   # what the other Duet layers place on the ground
    if (OUT / f'{f}.json').exists():
        for k, rows in load(OUT / f'{f}.json')['pieces'].items():
            if 'Ivy' in k or not rows: continue
            r = np.asarray([r[:5] for r in rows], float); p = r[:, :3] / 100; r = r[np.abs(surface(p)[0] - p[:, 2]) < 1.5]; w, d = (.5, .5) if re.search('Tree|Maple|Cherry|Fir|cedar', k) else [float(x) for x in PLANT.get(k, '.6 x .6 x 1').split('x')[:2]]; a = np.radians(r[:, 3])
            for u in np.linspace(-w / 2, w / 2, int(w / .25) + 2):
                for v in np.linspace(-d / 2, d / 2, int(d / .25) + 2): prop.append(np.c_[r[:, 0] / 100 + (u * np.cos(a) - v * np.sin(a)) * r[:, 4], r[:, 1] / 100 + (u * np.sin(a) + v * np.cos(a)) * r[:, 4]])
prop = np.vstack(prop); shells = load(DT / 'shells.json'); area = [b['area'] for b in load(HERE.parent / 'variety/buildings49.json')['buildings']]
blds = [sh.make_valid(sh.Polygon(s['outline'])) for s in shells] + [sh.make_valid(sh.Polygon(b['rings'][0], b['rings'][1:])) for b in load(Y / 'buildings.json')['buildings'] if b['height_m']]
EDGE = cKDTree(np.vstack([dense(np.asarray(g.coords, float), .12) for q in sh.get_parts(ROADS) for g in [q.exterior, *q.interiors]]))
def road_gap(P): return EDGE.query(P, workers=-1)[0] * np.where(sh.intersects_xy(ROADS, P[:, 0], P[:, 1]), -1, 1)
BT = sh.STRtree(blds); AT = cKDTree([sh.Polygon(s['outline']).centroid.coords[0] for s in shells]); wall_p += [dense(np.asarray(g.coords, float), .15) for b in blds for q in sh.get_parts(b) if q.geom_type == 'Polygon' for g in [q.exterior, *q.interiors]]; PT, WT = cKDTree(prop), cKDTree(np.vstack(wall_p)); say('prop points', len(prop), 'wall points', WT.n)
def room(P):
    """Smallest spare distance past the gaps to road, wall and prop (negative = not allowed)."""
    P = np.asarray(P, float); g = sh.points(P); r = road_gap(P) - ROAD_GAP; w = WT.query(P, workers=-1)[0] - WALL_GAP; o = PT.query(P, workers=-1)[0] - PROP_GAP; i, _ = BT.query(g, predicate='intersects'); w[i] = -9; return np.minimum(np.minimum(r, w), o)
def district_of(p): return area[AT.query(p)[1]]
BUSY = [(r'Granville St$|Robson|Water St', 34), (r'Denman|Davie|^Mainland|^Hamilton', 26), (r'W Georgia|Burrard St$|W Hastings|Abbott|Carrall|Keefer St|E Pender', 16), (r'Howe|Hornby|Seymour|Homer|W Pender|Dunsmuir|Pacific B|Alberni|Thurlow|Cambie', 12)]
def busy(s): return next((v for r, v in BUSY if re.search(r, s)), 8)

# ---- loops along the block edges, then the best line inside the free strip
def paths():
    band = ROADS.buffer(1.6 + 1.5).buffer(-1.5); rings = [r for p in sh.get_parts(band) for r in [p.exterior, *p.interiors]]; OFF = np.arange(-1.0, 2.76, .25); K = len(OFF); res = []
    for r in rings:
        n = int(r.length / 1.0)
        if n < 40: continue
        c = np.array([r.interpolate(i / n, normalized=True).coords[0] for i in range(n)]); t = np.roll(c, -1, 0) - np.roll(c, 1, 0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]; m = np.c_[-t[:, 1], t[:, 0]]; probe = road_gap(c + m * .5) - road_gap(c); m = m * np.sign(probe.sum() or 1)
        near = lane_t.query(c)[0] < 9.5; C = c[:, None] + m[:, None] * OFF[None, :, None]; F = room(C.reshape(-1, 2)).reshape(n, K); z, on = surface(C.reshape(-1, 2)); on = on.reshape(n, K); ok = (F >= 0) & near[:, None]; cost = .25 * OFF[None] ** 2 + 1.6 * np.maximum(0, .45 - F) + np.where(on, 0, .9) * on.any(1)[:, None]; cost = np.where(ok, cost, np.inf)
        jump = np.abs(OFF[:, None] - OFF[None]); step = np.where(jump <= .51, 1.4 * jump, np.inf); whole = ok.any(1).all(); order = np.arange(2 * n) % n if whole else (np.arange(n) + int(np.argmin(ok.any(1)))) % n
        best = np.full(K, np.inf); back = []; run = []; pieces = []
        def close():
            if len(run) > 1:
                k = int(np.argmin(best)); ks = [k]
                for b in back[:0:-1]: k = int(b[k]); ks.append(k)
                pieces.append([(i, q) for i, q in zip(run, ks[::-1])])
        for i in order:
            tot = best[:, None] + step; b = tot.argmin(0); new = tot.min(0) + cost[i]
            if run and np.isfinite(new).any(): best = new; back.append(b); run.append(i); continue
            close(); run, back, best = [], [], np.full(K, np.inf)
            if np.isfinite(cost[i]).any(): run, back, best = [i], [np.zeros(K, int)], cost[i].copy()
        close()
        for pc in pieces:
            loop = whole and len(pieces) == 1 and len(pc) == 2 * n
            if loop: h = n // 2; pc = pc[h:h + n]; loop = abs(OFF[pc[0][1]] - OFF[pc[-1][1]]) < .6
            p = np.array([C[i, k] for i, k in pc])
            if len(p) < 18: continue
            q = np.vstack([p, p[:1]]) if loop else p; s = q.copy(); s[1:-1] = .25 * q[:-2] + .5 * q[1:-1] + .25 * q[2:]; good = room(s) >= -.02; s[~good] = q[~good]; res.append((dense(s, .5), loop))
    return res
def measure(lines):
    """Heights, side room (left, right) and how busy the street is at every point of all lines at once."""
    p = np.vstack(lines); right = []
    for l in lines: t = np.gradient(l, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]; right.append(np.c_[-t[:, 1], t[:, 0]])
    right = np.vstack(right); z, _ = surface(p); side = []
    for s in (-1, 1):
        w = np.zeros(len(p)); go = np.flatnonzero(np.ones(len(p), bool))
        for d in (.15, .3, .45, .6, .75, .9): q = p[go] + right[go] * s * d; ok = room(q) >= 0; ok[ok] = np.abs(surface(q[ok])[0] - z[go[ok]]) < .06; go = go[ok]; w[go] = d
        side.append(w)
    name = {str(n): busy(str(n)) for n in set(lane_name.tolist())}; b = np.array([name[str(lane_name[k])] for k in lane_t.query(p, workers=-1)[1]]); at = np.cumsum([len(l) for l in lines])[:-1]
    return list(zip(lines, *(np.split(x, at) for x in (z, *side, b))))
def finish(p, z, left, right, b):
    """As few points as keep the shape and height within 4 cm."""
    side = [np.min([np.roll(w, k) for k in (-2, -1, 0, 1, 2)], axis=0) for w in (left, right)]; keep = [0]; i = 0; P3 = np.c_[p, z]
    while i < len(p) - 1:
        e = i + 1
        while e + 1 < len(p) and e + 1 - i <= 24 and b[e + 1] == b[i]:
            f = np.linspace(0, 1, e + 2 - i)[:, None]; seg = P3[i:e + 2]; dev = np.abs(seg - (seg[0] + f * (seg[-1] - seg[0]))).max(); wide = max(np.ptp(side[0][i:e + 2]), np.ptp(side[1][i:e + 2]))
            if dev > .04 or wide > .31: break
            e += 1
        keep.append(e); i = e
    L = [min(side[0][max(0, a - 1):c + 1].min(), 9) for a, c in zip([0] + keep[:-1], keep[1:] + [keep[-1]])]; R = [side[1][max(0, a - 1):c + 1].min() for a, c in zip([0] + keep[:-1], keep[1:] + [keep[-1]])]
    return [[*np.rint(P3[k] * 100).astype(int).tolist(), int(round(l * 100)), int(round(r * 100)), int(b[k])] for k, l, r in zip(keep, L, R)]
raw = paths(); say('paths', len(raw), 'loops', sum(l for _, l in raw), 'metres', int(sum(len(p) * .5 for p, _ in raw)))

# ---- people who stand or sit still
rng = random.Random(58); lin = lambda h: [round((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4), 4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))]
MAN = {r['name']: r for f in sorted((ROOT / 'Tools/PhotoAsset/Incoming/DuetJobs').glob('Job2_People_Batch*/manifest.csv')) for r in csv.DictReader(f.open(encoding='utf8'))}
TINT = {k: [lin(x) for x in re.findall(r'#[0-9A-Fa-f]{6}', v['tint_colours'])[:2]] for k, v in MAN.items()}
TOPS = ['#2F5D50', '#8C3B45', '#CFC7B8', '#2C3E5A', '#9C8A6A', '#5B5146', '#B8862E', '#4B4F55', '#6E7F8C', '#7A3B2E', '#D8D4CC', '#3F5A3C']; BOTTOMS = ['#3A4A63', '#3B3A36', '#2B2D33', '#5A5D62', '#6B5E4B', '#1F2226', '#2E3D57']
def clothes(name):
    out = []
    for own, pool in zip(TINT[name], (TOPS, BOTTOMS)): c = own if rng.random() < .4 else lin(rng.choice(pool)); f = rng.uniform(.8, 1.2); out += [round(min(.9, max(.008, x * f)), 4) for x in c]
    return out
PIECES = collections.defaultdict(list); STILL = []              # STILL: x, y, z, facing, name, district
def put(name, p, z, face, where): PIECES[name].append([round(p[0] * 100, 1), round(p[1] * 100, 1), round(z * 100, 1), round((math.degrees(face) - 90 + 180) % 360 - 180, 1), round(rng.uniform(.96, 1.04), 3), *clothes(name), 0, 0]); STILL.append((p[0], p[1], z, face, name, where))
PHONE, WAIT, UMB, COFFEE = (f'SM_Ped_{n}_01' for n in ('StandPhoneF', 'StandWaitM', 'StandUmbrellaM', 'StandCoffeeF'))
quiet = cKDTree(np.vstack([p for s, p in LP if s.split()[0] in ('Mainland', 'Hamilton')]))
def protected(P): P = np.atleast_2d(P); return ((P[:, 0] > -180) & (P[:, 0] < 260) & (P[:, 1] > -290) & (P[:, 1] < 90)) | (quiet.query(P)[0] < 34)
way = cKDTree(np.vstack([p for p, _ in raw])); taken = [(-1e6, -1e6)]
def free(P, wall=1.25, off_path=.85): P = np.atleast_2d(P); z, _ = surface(P); return (room(P) >= .1) & (WT.query(P, workers=-1)[0] >= wall) & (way.query(P, workers=-1)[0] >= off_path) & ~protected(P)
def to_road(p): q = lane_pts[lane_t.query(p)[1]] - p; return math.atan2(q[1], q[0])
# shelters: benches are 2.4 x 0.45 m boxes in the shelter mesh, 52 cm above their base
seats = []; zones = np.asarray(load(ROOT / 'Saved/Gfx/kit_cityK3.json')['zones'], float)
for k, m in load(DT / 'districts13.json')['meshes'].items():
    if not k.startswith('MarqueeFrame'): continue
    v = np.asarray(m['v'], float).reshape(-1, 3) / 100; t = v[np.asarray(m['t'])]
    for a, b, c in t:
        e = sorted([np.linalg.norm(a - b), np.linalg.norm(b - c), np.linalg.norm(c - a)])
        if abs(e[0] - .45) < .02 and abs(e[1] - 2.4) < .03 and np.ptp([a[2], b[2], c[2]]) < .01:
            i = int(np.argmax([np.linalg.norm(b - c), np.linalg.norm(c - a), np.linalg.norm(a - b)])); x = [a, b, c]; mid = (x[(i + 1) % 3] + x[(i + 2) % 3]) / 2; long = max((x[(i + 1) % 3] - x[i], x[(i + 2) % 3] - x[i]), key=np.linalg.norm); seats.append((*mid, *(long[:2] / np.linalg.norm(long[:2]))))
seats = np.array(seats); g = np.rint(seats[:, :2] * 4).astype(int); seats = np.array([seats[(g == u).all(1)][seats[(g == u).all(1)][:, 2].argmax()] for u in np.unique(g, axis=0)])
def cut_away(p): d = p * 100 - zones[:, :2]; s_, o_ = (d * zones[:, 2:4]).sum(1), (d * zones[:, 4:6]).sum(1); return ((s_ > -150) & (s_ < zones[:, 6] + 150) & (o_ < 370) & (o_ > -100)).any()
seats = np.array([s for s in seats if not cut_away(s[:2]) and not protected(s[:2])[0]]); say('shelter benches still whole', len(seats)); order = list(range(len(seats))); rng.shuffle(order)
sat = 0
for n, i in enumerate(order):
    x, y, top, ux, uy = seats[i]; p = np.array([x, y]); u = np.array([ux, uy]); face = to_road(p); f = np.array([math.cos(face), math.sin(face)]); nrm = np.array([-uy, ux]); nrm = nrm * (1 if nrm @ f > 0 else -1); face = math.atan2(nrm[1], nrm[0]); z = float(surface(p)[0][0]); where = district_of(p)
    if not .40 < top - z < .56: continue
    if sat < 34 and n % 2 == 0:
        a = ('SM_Ped_SeatedBenchM_01', 'SM_Ped_SeatedBenchF_01')[sat % 2]; s = rng.uniform(-.7, .7); put(a, p + u * s + nrm * .03, z + (top - z - .45) * .5, face, where); sat += 1
        if rng.random() < .3: s2 = s - .85 if s > 0 else s + .85; put('SM_Ped_SeatedBenchF_01' if 'M_' in a else 'SM_Ped_SeatedBenchM_01', p + u * s2 + nrm * .03, z + (top - z - .45) * .5, face, where); sat += 1
    for s in rng.sample((-3.3, -2.7, 2.7, 3.3, 4.1), 2 if n % 3 else 1):
        q = p + u * s + nrm * rng.uniform(-.1, .5)
        if n % 5 < 3 and (room(q[None])[0] >= .1) and way.query(q)[0] > .6 and cKDTree(taken).query(q)[0] > .9: put(rng.choice((WAIT, WAIT, UMB, PHONE)), q, float(surface(q)[0][0]), face + rng.uniform(-.5, .5), where); taken.append(tuple(q))
say('seated', sat, 'waiting at stops', len(STILL) - sat)
# candidates: shopfronts, corners, everywhere else on the walking strips
fronts = np.vstack([np.asarray([r[:2] for r in v], float) / 100 for k, v in load(ROOT / 'Saved/Gfx/kit_cityK3.json')['pieces'].items() if k.startswith('Ground_')]); FT = cKDTree(fronts); nodes = np.array([p[i] for _, p in LP for i in (0, -1)]); near_nodes = cKDTree(nodes); crossing = np.array([len(near_nodes.query_ball_point(p, 5)) > 2 for p in nodes]); NT = cKDTree(nodes[crossing])
cand = np.vstack([p[::7] for p, _ in raw]); cand = np.vstack([cand + [d * math.cos(a), d * math.sin(a)] for a in np.arange(0, 6.28, .524) for d in (.95, 1.3, 1.8, 2.5)]); cand = cand[free(cand)]; dist_c = np.array([district_of(p) for p in cand]) if len(cand) < 1 else np.array(area)[AT.query(cand)[1]]
name_c = lane_name[lane_t.query(cand)[1]]; shop = FT.query(cand)[0] < 5.5; corner = (NT.query(cand)[0] > 9) & (NT.query(cand)[0] < 17); score = 1 + 2.5 * shop + 2.2 * corner + np.array([busy(str(s)) for s in name_c]) / 7.; say('standing spots', len(cand), dict(collections.Counter(dist_c)))
QUOTA = dict(granville=46, gastown=46, robson=40, core=48, yaletown=24, westend=48, coal=22, chinatown=20, other=6)
for where, want in QUOTA.items():
    ids = np.flatnonzero(dist_c == where)
    if not len(ids): continue
    keys = np.random.default_rng(len(where) * 7 + want).random(len(ids)) ** (1 / score[ids] ** 1.5); have = sum(s[5] == where and 'Seated' not in s[4] for s in STILL); spots = []
    for i in ids[np.argsort(-keys)]:
        if have >= want: break
        p = cand[i]
        if cKDTree(taken).query(p)[0] < 9 or (spots and cKDTree(spots).query(p)[0] < (24 if where in ('westend', 'core', 'coal') else 14)): continue
        size = rng.choices((1, 2, 3), (.5, .36, .14))[0]; road = to_road(p)
        if size > 1:                                            # small group round a point, facing each other
            r = .48 if size == 2 else .62; a0 = rng.uniform(0, 6.28); ring = [p + [r * math.cos(a0 + k * 2 * math.pi / size), r * math.sin(a0 + k * 2 * math.pi / size)] for k in range(size)]
            if not (free(ring, off_path=.7).all() and np.ptp(surface(ring)[0]) < .08): size = 1
            else:
                kinds = rng.sample((WAIT, COFFEE, PHONE, COFFEE, WAIT) if size == 3 else (WAIT, COFFEE, WAIT, COFFEE, UMB), size); kinds = kinds if len(set(kinds)) == size or size == 3 else [WAIT, COFFEE]
                for q, k in zip(ring, kinds): put(k, q, float(surface(q)[0][0]), math.atan2(p[1] - q[1], p[0] - q[0]) + rng.uniform(-.2, .2), where); taken.append(tuple(q))
        if size == 1:
            if corner[i]: k = rng.choice((UMB, WAIT, PHONE, UMB)); a = road + rng.uniform(-.5, .5)
            else: k = rng.choice((PHONE, PHONE, COFFEE, UMB, WAIT)); a = road + rng.choice((0, 1.57, -1.57, 0)) + rng.uniform(-.5, .5)
            put(k, p, float(surface(p)[0][0]), a, where); taken.append(tuple(p))
        have += size; spots.append(tuple(p))
say('standing', dict(collections.Counter(s[5] for s in STILL if 'Seated' not in s[4])), 'kinds', {k: len(v) for k, v in PIECES.items()})
prop = np.vstack([prop] + [np.array([[s[0] + .25 * math.cos(a), s[1] + .25 * math.sin(a)] for a in np.arange(0, 6.28, .785)]) for s in STILL]); PT = cKDTree(prop)      # walkers step round them
WALKS = [dict(loop=int(l), p=finish(*m)) for m, (_, l) in zip(measure([p for p, _ in raw]), raw)]; say('path points', sum(len(w['p']) for w in WALKS))

# ---- bike routes: right-hand edge of the road, on the green lanes first
CANON = {'Richards': (-1, 1), 'Hornby': (-1, 1), 'Dunsmuir': (1, 1), 'Pacific': (-1, .35)}; green = cKDTree(np.vstack([np.asarray(m['v'], float)[:, :2] / 100 for k, m in load(DT / 'street_detail11.json')['meshes'].items() if k.startswith('BikeLaneGreen')])); BIKE_OFF = 4.1
cars = np.array([[c['pos'][0] / 100, c['pos'][1] / 100, math.radians(c['yaw'])] for c in city['parked_cars']]); segs = []; sig = [(np.asarray(l['pts'][-1], float)[:2] / 100, l.get('signal_axis', 0)) for l in city['lanes'] if l.get('end_signal')]
for s, p in plain + [(l['street'], np.asarray(l['xyz'], float)) for l in prof if l['street'] in ('Richards', 'Pacific')]:
    c = next((v for k, v in CANON.items() if s.startswith(k)), None); q = p[:, :2]
    if c and (q[-1] - q[0]) @ np.array(c) < 0: q = q[::-1]
    if not re.search('Alley|Lane|Mews|Way|Quay|Mall', s): segs.append([s.split()[0] if s.split()[0] != 'W' else s, [q]])
joined = True
while joined:
    joined = False; start = collections.defaultdict(list)
    for i, (s, qs) in enumerate(segs): start[s].append((qs[0][0], i))
    for i, (s, qs) in enumerate(segs):
        a, d = qs[-1][-1], qs[-1][-1] - qs[-1][-2]; d = d / np.linalg.norm(d); hit = None
        for b, j in start[s]:
            e = segs[j][1][0][1] - segs[j][1][0][0]
            if j != i and np.linalg.norm(b - a) < 7 and d @ e / np.linalg.norm(e) > .85: hit = j; break
        if hit is not None: segs[i][1] = qs + segs[hit][1]; segs.pop(hit); joined = True; break
def rider_ok(P):
    d = P[:, None] - cars[None, :, :2]; c, s = np.cos(cars[:, 2]), np.sin(cars[:, 2]); x = np.abs(d[..., 0] * c + d[..., 1] * s); y = np.abs(-d[..., 0] * s + d[..., 1] * c); hit = ((x < 3.6) & (y < 1.35)).any(1); return ~hit & sh.intersects_xy(ROADS, P[:, 0], P[:, 1]) & (road_gap(P) < -.55) & (PT.query(P)[0] > .6)
BIKES = []
for s, qs in segs:
    q = dense(np.vstack(qs), 2.); q = q[np.r_[True, np.linalg.norm(np.diff(q, axis=0), axis=1) > .3]]
    if len(q) < 30: continue
    for _ in range(2): q[1:-1] = .25 * q[:-2] + .5 * q[1:-1] + .25 * q[2:]
    t = np.gradient(q, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; P = q + np.c_[-t[:, 1], t[:, 0]] * BIKE_OFF; low_deck = np.array([bool(NOWALK.search(str(s)))] * len(P)); ok = rider_ok(P) & ~low_deck; on_green = green.query(P)[0] < 2.2; i = 0
    while i < len(P):
        if not ok[i]: i += 1; continue
        j = i
        while j + 1 < len(P) and ok[j + 1]: j += 1
        if j - i > 40:
            R = P[i:j + 1]; z = RS.z_at(R); z[1:-1] = .25 * z[:-2] + .5 * z[1:-1] + .25 * z[2:]; keep = [0]; a = 0; R3 = np.c_[R, z]
            while a < len(R) - 1:
                e = a + 1
                while e + 1 < len(R) and e + 1 - a < 20 and np.abs(R3[a:e + 2] - (R3[a] + np.linspace(0, 1, e + 2 - a)[:, None] * (R3[e + 1] - R3[a]))).max() < .05: e += 1
                keep.append(e); a = e
            cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=1))]; stops = []; tr = t[i:j + 1]
            for c, ax in sig:
                d = np.linalg.norm(q[i:j + 1] - c, axis=1); k = int(d.argmin())
                if d[k] < 6 and 9 < cum[k]: stops.append((int((cum[k] - 7.5) * 100), int(ax)))
            stops = sorted({(a_, b_) for a_, b_ in stops}); stops = [x for n, x in enumerate(stops) if n == 0 or x[0] - stops[n - 1][0] > 2500]
            BIKES.append(dict(street=s, green=round(float(on_green[i:j + 1].mean()), 2), p=np.rint(R3[keep] * 100).astype(int).tolist(), stops=[v for x in stops for v in x]))
        i = j + 1
say('bike routes', len(BIKES), 'metres', int(sum(np.linalg.norm(np.diff(np.array(b['p'])[:, :2], axis=0), axis=1).sum() / 100 for b in BIKES)), 'on green', sum(b['green'] > .5 for b in BIKES))

# ---- save
flat = lambda p: [v for r in p for v in r]
(ROOT / 'Content/Yaletown/Data/people_paths.json').write_text(json.dumps(dict(walks=[dict(l=w['loop'], p=flat(w['p'])) for w in WALKS], bikes=[dict(w=5 if b['green'] > .5 else 1, s=b['stops'], p=flat(b['p'])) for b in BIKES]), separators=(',', ':')))
views = {}
for where, short in (('gastown', 'gas'), ('granville', 'gra'), ('robson', 'rob'), ('westend', 'west'), ('core', 'core'), ('coal', 'coal')):
    S = np.array([s[:3] for s in STILL if s[5] == where]); best = None
    if not len(S): continue
    T = cKDTree(S[:, :2])
    for i, p in enumerate(S):
        d, j = lane_t.query(p[:2]); a = lane_pts[j]; e = lane_pts[min(j + 1, len(lane_pts) - 1)] - a; L = np.linalg.norm(e)
        if not .5 < L < 2.5 or d > 12: continue
        e = e / L; car = a - e * 11 + np.array([-e[1], e[0]]) * 2.1
        if road_gap(car[None])[0] > -2: continue
        n_ = len(T.query_ball_point(p[:2], 13)); k = n_ + (busy(str(lane_name[j])) / 20)
        if best is None or k > best[0]: best = (k, p, car, e, str(lane_name[j]))
    if best:
        _, p, car, e, s = best; z = float(RS.z_at(car)); q = p[:2] - car; views['dped' + short] = [f'{car[0] * 100:.0f} {car[1] * 100:.0f} {z * 100 + 60:.0f} {math.degrees(math.atan2(e[1], e[0])):.0f}', f'150,0,130,{(q @ e) * 100:.0f},{(q @ np.array([-e[1], e[0]])) * 100:.0f},{(p[2] - z) * 100 + 40:.0f},60', f'Standing people on {s} ({where}); walkers pass when pedestrians are on']
(OUT / 'people.json').write_text(json.dumps(dict(pieces=PIECES, remove=[], views=views), separators=(',', ':'))); say('saved', (ROOT / 'Content/Yaletown/Data/people_paths.json').stat().st_size // 1000, 'KB paths')

# ---- checks, made from the saved files only
J = load(ROOT / 'Content/Yaletown/Data/people_paths.json'); A = [np.array(w['p'], float).reshape(-1, 6) for w in J['walks']]; pts = []; extreme = []
for a in A:
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a[:, :3], axis=0), axis=1))]; x = np.arange(0, s[-1], 37.); P = np.c_[[np.interp(x, s, a[:, k]) / 100 for k in range(5)]].T; pts.append(P); t = np.c_[np.interp(x + 5, s, a[:, 0]) - np.interp(x - 5, s, a[:, 0]), np.interp(x + 5, s, a[:, 1]) - np.interp(x - 5, s, a[:, 1])]; t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]; r_ = np.c_[-t[:, 1], t[:, 0]]; extreme += [P[:, :2] - r_ * P[:, 3:4], P[:, :2] + r_ * P[:, 4:5]]
P = np.vstack(pts); E = np.vstack(extreme); inside = lambda q: np.isin(np.arange(len(q)), BT.query(sh.points(q), predicate='intersects')[0]); q3 = lambda v: [round(float(x), 3) for x in np.percentile(v, (0, .1, 1, 50))]
for n_, Q in (('path line', P[:, :2]), ('outer edge of side room', E)): say(n_, 'samples', len(Q), 'gap to road min/0.1%/1%/median', q3(road_gap(Q)), 'to wall', q3(WT.query(Q, workers=-1)[0]), 'to prop', q3(PT.query(Q, workers=-1)[0]), 'inside buildings', int(inside(Q).sum()))
dz = P[:, 2] - surface(P[:, :2])[0]; say('height error cm: median', round(float(np.median(np.abs(dz)) * 100), 1), '99%', round(float(np.percentile(np.abs(dz), 99) * 100), 1), 'max', round(float(np.abs(dz).max() * 100), 1), 'share over 5 cm', round(float((np.abs(dz) > .05).mean()), 4)); D_ = np.array(area)[AT.query(P[:, :2])[1]]; say('path metres per district', {k: int(v * .37) for k, v in collections.Counter(D_).items()})
S = np.array([s[:3] for s in STILL if 'Seated' not in s[4]]); say('standing: road', q3(road_gap(S[:, :2])), 'wall', q3(WT.query(S[:, :2])[0]), 'height', q3(np.abs(S[:, 2] - surface(S[:, :2])[0])), 'closest pair', round(float(cKDTree(S[:, :2]).query(S[:, :2], k=2)[0][:, 1].min()), 2), 'inside', int(inside(S[:, :2]).sum()))
B = [np.array(b['p'], float).reshape(-1, 3) / 100 for b in J['bikes']]; BP = np.vstack([dense(b) for b in B]); say('bikes: road edge gap', q3(-road_gap(BP)), 'lane centre', q3(lane_t.query(BP)[0]), 'props', q3(PT.query(BP)[0]), 'z', q3(np.abs(np.vstack(B)[:, 2] - RS.z_at(np.vstack(B)[:, :2]))))
from PIL import Image, ImageDraw
def picture(name, x0, y0, w, h, k):
    im = Image.new('RGB', (int(w * k), int(h * k)), (236, 232, 222)); d = ImageDraw.Draw(im); f = lambda c: [((x - x0) * k, (y - y0) * k) for x, y in np.asarray(c)[:, :2]]; box = sh.box(x0, y0, x0 + w, y0 + h)
    for g in sh.get_parts(ROADS.intersection(box)):
        if g.geom_type == 'Polygon': d.polygon(f(g.exterior.coords), fill=(150, 150, 155)); [d.polygon(f(r.coords), fill=(236, 232, 222)) for r in g.interiors]
    for i in SLAB_T.query(box): d.polygon(f(SLAB[i]), fill=(205, 212, 205))
    for i in BT.query(box): [d.polygon(f(q.exterior.coords), fill=(196, 160, 130)) for q in sh.get_parts(blds[i]) if q.geom_type == 'Polygon']
    o = prop[(prop[:, 0] > x0) & (prop[:, 0] < x0 + w) & (prop[:, 1] > y0) & (prop[:, 1] < y0 + h)]
    if k > 3: d.point([((x - x0) * k, (y - y0) * k) for x, y in o], fill=(60, 90, 60))
    for a in A: d.line(f(a / 100), fill=(20, 90, 220), width=max(1, int(k * .18)))
    for b in B: d.line(f(b), fill=(30, 160, 60), width=max(1, int(k * .2)))
    for s in STILL: x, y = (s[0] - x0) * k, (s[1] - y0) * k; r = max(2, k * .3); d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 30, 30) if 'Seated' not in s[4] else (200, 0, 200)); d.line((x, y, x + math.cos(s[3]) * r * 2.4, y + math.sin(s[3]) * r * 2.4), fill=(0, 0, 0), width=1)
    im.save(OUT / name)
lo, hi = P[:, :2].min(0) - 20, P[:, :2].max(0) + 20; picture('people_map.png', *lo, *(hi - lo), .6)
for n_, x, y in (('gastown', 940, -1130), ('granville', -60, -640), ('core', -60, -160), ('westend', -1100, -1300)): picture(f'people_map_{n_}.png', x - 70, y - 60, 140, 120, 9)
say('done')
