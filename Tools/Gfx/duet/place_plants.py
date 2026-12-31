"""Places the 14 Duet plants across the city: street trees instead of the old ones, a front row of real conifers in Stanley Park, and hedges, shrubs, ferns, planter filling and ivy.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/place_plants.py [--quick]
Reads geo45.json, foliage43.json, district.json, street_ground12.json, shells.json, buildings49.json, downtown.json and the Duet FBX files. Writes Saved/Gfx/duet/plants.json (what CONTRACT.md asks for)
and Saved/Gfx/duet/plants_check.json, plants_map.png, plants_zoom.png. --quick skips the slow furniture test (small plants then may touch street furniture; only for trying things out).
If street.json (place_street.py), signals.json and crossings.json exist, small plants that touch those pieces are left out; plants never stand in front of an entrance. Order: plants, street, plants.
Lengths here are metres in Unreal's axes; the output is in centimetres. The numbers in CAPITALS below are the rules that decide what fits."""
import json, math, pickle, random, struct, sys, time, zlib
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, shapely as sh
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; DT = ROOT / 'Tools/Downtown'; GFX = ROOT / 'Tools/Gfx'; VAR = GFX / 'variety'; OUT = ROOT / 'Saved/Gfx/duet'; OUT.mkdir(parents=True, exist_ok=True); QUICK = '--quick' in sys.argv
t0 = time.time(); load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time() - t0:5.1f}s', *a, flush=True); rng = random.Random(5959)
CURB, WALK = 5.35, 8.15          # road centre to kerb, and to the far side of the sidewalk, on streets outside inner Yaletown (street_ground12.py)
LANE_AIR, LANE_HALF = 4.5, 3.9   # nothing lower than this over the driven part of the road
FRONT = 17.                      # park trees this close to a drivable road become Duet trees
CUT = 3.5                        # half the square cut out of the old forest around each replaced park tree
BOX = (-175, -285, 255, 85)      # Mainland and Hamilton Streets keep their look


# ---- the Duet meshes themselves: shapes for the fit test, triangles and leaf area for the cost
def fbx(path):
    b = path.read_bytes(); big = struct.unpack('<I', b[23:27])[0] >= 7500; H = 25 if big else 13
    def node(o):
        end, n, l = struct.unpack('<QQQ' if big else '<III', b[o:o + H - 1]); nl = b[o + H - 1]; p = o + H
        if not end: return None, p
        name = b[p:p + nl].decode(); p += nl; q = p; props = []
        for _ in range(n):
            t = chr(b[q]); q += 1
            if t in 'YCIFDL': s = {'Y': 2, 'C': 1, 'I': 4, 'F': 4, 'D': 8, 'L': 8}[t]; props.append(None); q += s
            elif t in 'fdlib':
                _, e, z = struct.unpack('<III', b[q:q + 12]); q += 12; raw = b[q:q + z]; q += z; props.append(np.frombuffer(zlib.decompress(raw) if e else raw, {'f': '<f4', 'd': '<f8', 'l': '<i8', 'i': '<i4', 'b': '?'}[t]))
            else: s = struct.unpack('<I', b[q:q + 4])[0]; props.append(b[q + 4:q + 4 + s]); q += 4 + s
        p += l; kids = []
        while p < end:
            k, p = node(p)
            if k: kids.append(k)
        return (name, props, kids), end
    o = 27; get = lambda n, name: next((k for k in n[2] if k[0] == name), None)
    while True:
        k, o = node(o)
        if k[0] == 'Objects': break
    for g in k[2]:
        if g[0] != 'Geometry' or g[1][1].startswith(b'UBX'): continue
        v = get(g, 'Vertices')[1][0].reshape(-1, 3) * [1, -1, 1]; ix = get(g, 'PolygonVertexIndex')[1][0]; ends = np.flatnonzero(ix < 0); start = np.r_[0, ends[:-1] + 1]; assert (ends - start == 2).all(), path; t = np.where(ix < 0, -ix - 1, ix).reshape(-1, 3)
        m = get(get(g, 'LayerElementMaterial'), 'Materials')[1][0]; return v, t, m if len(m) == len(t) else np.repeat(m[:1], len(t))


KIT = {}
for f in sorted((ROOT / 'Tools/PhotoAsset/Incoming/DuetJobs').glob('Job4_Batch*/*/FBX/*.fbx')):
    v, t, m = fbx(f); a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]; area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2; name, lod = (f.stem[:-5], int(f.stem[-1])) if '_LOD' in f.stem else (f.stem, 0)
    k = KIT.setdefault(name, dict(tris=[0] * 3, leaf=[0] * 3, pts=[], size=0.)); k['tris'][lod] = len(t); k['leaf'][lod] = float(area[m == m.max()].sum()); k['pts'].append(v)
for k in KIT.values():           # outline points per 0.6 m of height, over all three LODs
    v = np.vstack(k.pop('pts')); k['size'] = float(np.linalg.norm(np.ptp(v, axis=0))); k['height'] = float(v[:, 2].max()); keep = []
    for z in np.arange(-.2, v[:, 2].max(), .6):
        q = v[(v[:, 2] >= z) & (v[:, 2] < z + .6)]
        if len(q) > 2: h = sh.get_coordinates(sh.convex_hull(sh.multipoints(q[:, :2]))); keep.append(np.c_[h, np.full(len(h), max(z, 0))])
    k['hull'] = np.vstack(keep); k['reach'] = float(np.hypot(*k['hull'][:, :2].T).max())
P = 'SM_Plants_'; SMALL, MEDIUM, LARGE, CHERRY, BARE, FIR, CEDAR, FERN, FILL, IVY, HEDGE, CORNER, RHODO, SPIREA = (P + n + '_01' for n in ('StreetMapleSmall', 'StreetMapleMedium', 'StreetMapleLarge', 'FloweringCherry', 'BareWinterTree', 'DouglasFir', 'WesternRedcedar', 'FernGroup', 'PlanterFill', 'IvyPanel', 'HedgeStraight', 'HedgeCorner', 'ShrubRhododendron', 'ShrubSpirea'))
assert len(KIT) == 14, sorted(KIT); say('Duet meshes', {k[10:-3]: (v['tris'], round(v['reach'], 1)) for k, v in KIT.items()})

# ---- roads, buildings, ground
down = load(ROOT / 'Content/Yaletown/Data/downtown.json'); district = load(DT / 'district.json')['meshes']; g12 = load(DT / 'street_ground12.json')['meshes']; shells = load(DT / 'shells.json'); B = load(VAR / 'buildings49.json'); TYPES = B['types']; B = B['buildings']
lane = [(l['street'], np.asarray(l['pts'], float) / 100) for l in down['lanes'] if len(l['pts']) > 1]; street_of, lp, ld = [], [], []
for s, p in lane:
    q = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]; x = np.arange(0, q[-1] + 1, 1.); r = np.stack([np.interp(x, q, p[:, i]) for i in range(3)], 1); d = np.gradient(r[:, :2], axis=0) if len(r) > 1 else np.zeros((1, 2)); street_of += [s] * len(r); lp.append(r); ld.append(d / np.maximum(np.hypot(*d.T), 1e-6)[:, None])
lp, ld, street_of = np.vstack(lp), np.vstack(ld), np.array(street_of); LT = cKDTree(lp[:, :2]); lane_d = lambda q: LT.query(np.atleast_2d(q)[:, :2])[0]
quiet = cKDTree(lp[[s.split()[0] in ('Mainland', 'Hamilton') for s in street_of], :2]); brick = cKDTree(np.array(load(DT / 'districts13.json')['meshes']['GastownBrickRoad_3_1']['v'])[:, :2] / 100)
protected = lambda x, y: BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3] or quiet.query((x, y))[0] < 34 or brick.query((x, y))[0] < 14
poly, roof, owner = [], [], []
for i, s in enumerate(shells):
    if i not in (187, 852): poly.append(sh.make_valid(sh.Polygon(s['outline']))); roof.append(s['roof']); owner.append(i)      # those two were taken off the bridge
for b in load(ROOT / 'Tools/Yaletown/buildings.json')['buildings']:
    if b['height_m']:
        r = b['rings'][0] if not isinstance(b['rings'], str) else json.loads(b['rings'])[0]; z = float(b['base_z_m']) + float(b['height_m']); poly.append(sh.make_valid(sh.Polygon(r))); roof.append(z); owner.append(-1)
roof = np.array(roof); PT = sh.STRtree(poly); say('lanes', len(lane), 'buildings', len(poly))


class Ground:
    """Height of the top visible surface out of named triangle sets, and NaN where there is none."""
    def __init__(s, meshes):
        T = np.vstack([(np.asarray(m['v'], float) / 100)[np.asarray(m['t'])] for m in meshes]); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); keep = np.abs(n[:, 2]) > .25 * np.linalg.norm(n, axis=1); s.T = T[keep]; s.n = n[keep]; s.tree = sh.STRtree(sh.polygons(s.T[:, :, :2]))
    def __call__(s, q):
        q = np.atleast_2d(np.asarray(q, float))[:, :2]; i, j = s.tree.query(sh.points(q), predicate='intersects'); z = s.T[j, 0, 2] - ((q[i] - s.T[j, 0, :2]) * s.n[j, :2]).sum(1) / s.n[j, 2]; out = np.full(len(q), -np.inf); np.maximum.at(out, i, z); return np.where(np.isfinite(out), out, np.nan)


g45 = load(GFX / 'geo45.json')['meshes']; f43 = load(DT / 'foliage43.json')['meshes']; say('old trees read')
base_g = Ground([district['Road']]); walk_g = Ground([m for k, m in g12.items() if k.startswith('OuterSidewalk')] + [district['Pavement']])
park_g = Ground([m for k, m in g45.items() if k.startswith('Land_')] + [load(DT / 'stanley22.json')['meshes']['Stanley_Terrain'], load(DT / 'westcoast16.json')['meshes']['Stanley_Ground']]); say('ground')
def ground(q):
    """Sidewalk or road surface in the city, park land elsewhere."""
    a, w, p = base_g(q), walk_g(q), park_g(q); a = np.where(np.abs(w - a) < .6, np.fmax(a, w), a); return np.where(np.isnan(a), p, a)
def ground_low(q, r):
    """Lowest of five points, so nothing hangs over a slope."""
    q = np.atleast_2d(q)[:, :2]; return np.min([ground(q + d) for d in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r))], 0)


# ---- the old trees, one by one: x, y, z of the foot, kind, height, actors
def trunks(src, pre, n):         # foliage43 writes every tree with the same number of corners
    v = np.vstack([np.asarray(m['v'], float) / 100 for k, m in src.items() if k.startswith(pre)]).reshape(-1, n, 3); z = v[:, :, 2].min(1); foot = v[:, :, 2] < z[:, None] + .06; c = (v[:, :, :2] * foot[..., None]).sum(1) / foot.sum(1)[:, None]; return np.c_[c, z, v[:, :, 2].max(1) - z]
def rings(pre, r):               # geo45 cuts trees at square edges, so collect the feet of the limbs (uv.y = 0) again
    p = np.vstack([(np.asarray(m['v'], float) / 100)[np.asarray(m['uv'])[:, 1] < 1e-6] for k, m in g45.items() if k.startswith(pre)]); T = cKDTree(p[:, :2]); left = np.ones(len(p), bool); out = []
    for i in np.argsort(p[:, 2], kind='stable'):
        if left[i]: j = np.array(T.query_ball_point(p[i, :2], r)); q = p[j]; foot = q[q[:, 2] < p[i, 2] + .06]; left[j] = False; out.append((*((foot[:, :2].min(0) + foot[:, :2].max(0)) / 2), p[i, 2], np.ptp(q[:, 2]), len(q)))
    return np.array(out)
urban = trunks(f43, 'UrbanTrunk', 222); forest = trunks(f43, 'ConiferTrunk', 72); west = rings('WestTrunk', .75); park = rings('ParkTrunk', 2.2); leafy = park[:, 4] > 45
v = np.asarray(district['TreeTrunk']['v'], float).reshape(-1, 12, 3) / 100; core = np.c_[v[:, :, :2].mean(1), v[:, :, 2].min(1) + .1, np.ptp(v[:, :, 2], axis=1)]
ntri = lambda src, pre: sum(len(m['t']) for k, m in src.items() if k.startswith(pre)); say('old trees: urban', len(urban), 'west', len(west), 'inner Yaletown', len(core), 'forest', len(forest), 'park conifers', int((~leafy).sum()), 'park broadleaf', int(leafy.sum()))
assert len(west) * 74 == ntri(g45, 'WestTrunk') and int((~leafy).sum()) * 24 + int(leafy.sum()) * 74 == ntri(g45, 'ParkTrunk'), 'tree count does not match the trunk triangles'

# ---- does a tree fit? Outline points, at every turn, against walls and against the air over the driven lanes
YAWS = np.arange(0, 360, 20)
def free_turns(kind, x, y, z, turn, s, wall=.2, low_wall=.95, air=LANE_AIR + .1):
    h = KIT[kind]['hull'] * s; h = h[h[:, 2] > 1.2]; a = np.radians(turn + YAWS)[:, None]; q = np.stack([h[:, 0] * np.cos(a) - h[:, 1] * np.sin(a) + x, h[:, 0] * np.sin(a) + h[:, 1] * np.cos(a) + y], 2); hz = h[:, 2] + z; r = KIT[kind]['reach'] * s + 1; ok = np.ones(len(YAWS), bool)
    for j in PT.query(sh.Point(x, y).buffer(r)): ok &= ~((sh.distance(sh.points(q), poly[j]) < np.where(h[:, 2] < 4.4, low_wall, wall)) & (hz < roof[j] + .3)).any(1)
    near = LT.query_ball_point((x, y), r + LANE_HALF); low = h[:, 2] < LANE_AIR + 3
    if near and ok.any(): d, j = cKDTree(lp[near][:, :2]).query(q[:, low]); rz = lp[near][j, 2]; ok &= ~((d < LANE_HALF) & (hz[low] < rz + air) & (np.abs(rz - z) < 3)).any(1)      # a road on a bridge high above does not count
    return ok


tint = lambda r, lo=.85, hi=1.1: tuple(r.uniform(lo, hi) for _ in range(3)); pieces = defaultdict(list); info = defaultdict(list)      # info: district, group and check data beside each copy
area_tree = cKDTree([np.mean(s['outline'], 0) for s in shells]); district_at = lambda x, y: 'park' if not np.isnan(park_g((x, y)))[0] and area_tree.query((x, y))[0] > 60 else B[area_tree.query((x, y))[1]]['area'] if area_tree.query((x, y))[0] < 120 else 'other'
def put(kind, x, y, z, yaw, s, col, group, sink=.03):
    pieces[kind].append([round(x * 100, 1), round(y * 100, 1), round((z - sink) * 100, 1), round(yaw % 360, 1), round(s, 3), *(round(c, 3) for c in col), 1., 1., 1., 0, 0]); info[kind].append((group, district_at(x, y)))
def base_col(key): r = random.Random(key); g = r.uniform(.9, 1.04); return (min(1.1, g * r.uniform(.95, 1.08)), g, g * r.uniform(.92, 1.02))
def vary(c, r): k = r.uniform(.94, 1.06); return tuple(min(1.1, max(.85, q * k * r.uniform(.98, 1.02))) for q in c)


# Shopfronts: walls where a Duet ground-floor piece stands, plus the older shopping-street kits. (kit_topK3.json lists every dressed wall, homes too.)
k3 = load(ROOT / 'Saved/Gfx/kit_cityK3.json'); front = np.array([r[:2] for n, v in k3['pieces'].items() if n.startswith('Ground_') for r in v]) / 100; shop_lines = [sh.Point(p) for p in front]
for f in ('34', '35'): shop_lines += [sh.LineString([(w[0] - w[2] * w[4], w[1] - w[3] * w[4]), (w[0] + w[2] * w[4], w[1] + w[3] * w[4])]) for w in load(DT / f'corridors{f}.json')['trim_walls']]
SHOP = sh.STRtree(shop_lines); by_shop = lambda x, y: len(SHOP.query(sh.Point(x, y), predicate='dwithin', distance=9)) > 0; say('shopfront walls', len(shop_lines))

# ---- street trees: one kind per block of about 170 m of a street
street = [(*t[:3], h, src) for src, T in (('urban', urban), ('west', west), ('core', core)) for t, h in ((t, t[3]) for t in T)]; blocks = defaultdict(list); kept = []; off_road = 0; HOMES = ('Barclay', 'Comox', 'Haro', 'Pendrell', 'Burnaby', 'Harwood', 'Cardero', 'Beach Cr', 'Pacific St', 'Helmcken', 'Richards')
for x, y, z, h, src in street:
    d, j = LT.query((x, y))
    if protected(x, y): kept.append((x, y, src)); continue
    if d < CURB + .3 and src != 'core': off_road += 1; continue                    # a few old trees stood on a road: taken out, not replaced
    t = ld[j]; t = t if t[0] + t[1] * .01 > 0 else -t; blocks[street_of[j].replace(' St', '').replace(' Av', ''), int((x * t[0] + y * t[1]) // 170)].append((x, y, src, j, h))
trees = []; fall = Counter(); used_kind = {}
def best(kind, x, y, z, r, n, tries):
    """First free turn, then smaller, then up to 0.7 m nearer the kerb."""
    turn = r.uniform(0, 360)
    for s, k in tries:
        px, py = x + n[0] * k, y + n[1] * k
        ok = free_turns(kind, px, py, z, turn, s)
        if ok.any(): return px, py, turn + YAWS[ok.argmax()], s
for key in sorted(blocks):
    T = blocks[key]; r = random.Random(str(key)); name = key[0]; shops = np.mean([by_shop(x, y) for x, y, *_ in T]); homes = name.startswith(HOMES); lot = r.random()
    if shops > .34: like = [MEDIUM, LARGE, SMALL] if lot < .86 else [LARGE, MEDIUM, SMALL] if lot < .94 else [BARE, SMALL]
    elif homes: like = [CHERRY, MEDIUM, SMALL] if lot < .52 else [MEDIUM, LARGE, SMALL] if lot < .84 else [LARGE, MEDIUM, SMALL] if lot < .95 else [BARE, MEDIUM, SMALL]
    elif name.startswith(('Beach', 'Pacific')): like = [CHERRY, MEDIUM, SMALL] if lot < .3 else [LARGE, MEDIUM, SMALL] if lot < .5 else [MEDIUM, LARGE, SMALL]
    else: like = [MEDIUM, SMALL]
    if T[0][2] == 'core': like = [CHERRY, SMALL] if lot < .4 else [MEDIUM, SMALL]      # these stand close together and near the kerb: no large ones, and small ones where the next trunk is within 6 m
    res = {}
    for kind in like:
        q = []
        for x, y, src, j, h in T:
            z = float(ground_low((x, y), .3)[0]) - .08; v = lp[j, :2] - (x, y); d = np.hypot(*v); n = v / max(d, 1e-6); room = 0 if src == 'core' else max(0., min(.7, d - CURB - .62)); rr = random.Random(f'{x:.1f}{y:.1f}'); s0 = rr.uniform(.85, 1.) if kind == LARGE else rr.uniform(.92, 1.15)      # a full-size large maple is 13 m tall with twice the leaf area of a medium one
            q.append(best(kind, x, y, z, rr, n, ((s0, 0), (max(.88, s0 * .9), 0), (.87, 0), (.9, room), (.85, room))))
        res[kind] = q
        if np.mean([a is not None for a in q]) >= .6: break
    else: kind = max(res, key=lambda k: (sum(a is not None for a in res[k]) + (.4 if k != SMALL else 0)))
    col = base_col(str(key)); used_kind[key] = kind; second = [k for k in (kind, MEDIUM if kind != CHERRY else SMALL, SMALL)]
    for i, (x, y, src, j, h) in enumerate(T):
        rr = random.Random(f'{x:.1f}/{y:.1f}'); k = kind
        if src == 'core' and min(math.hypot(x - a, y - b) for a, b in core[:, :2] if abs(a - x) + abs(b - y) > .1) < 6: k = SMALL
        elif rr.random() < .025 and kind != CHERRY: k = BARE                           # now and then one that lost its leaves
        z = float(ground_low((x, y), .3)[0]) - .08; v = lp[j, :2] - (x, y); d = np.hypot(*v); n = v / max(d, 1e-6); room = 0 if src == 'core' else max(0., min(.7, d - CURB - .62)); s0 = rr.uniform(.9, 1.15); got = res[k][i] if k in res else None
        for k in [k, *second]:
            got = res[k][i] if k in res and res[k][i] else best(k, x, y, z, rr, n, ((s0, 0), (.87, 0), (.85, room)))
            if got: break
        if not got:
            fall['no room, ' + src] += 1
            if src == 'core': kept.append((x, y, src))                               # its solid trunk stays, so it keeps its old crown too
            continue
        if k != kind: fall['other kind than its block'] += 1
        px, py, yaw, s = got; z = float(ground_low((px, py), .25 * s)[0]); put(k, px, py, z, yaw, s, vary(col, rr), src); trees.append((px, py, k, src))
say('street trees', len(trees), 'blocks', len(blocks), Counter(k[10:-3] if k else None for *_, k, _ in trees), dict(fall), 'on a road, dropped', off_road, 'kept in protected streets', Counter(s for *_, s in kept)); print('   blocks by kind', Counter(k[10:-3] for k in used_kind.values()))


# ---- Stanley Park: the first trees beside each drivable road become Duet trees, the forest behind them stays
old_park = np.vstack([np.c_[park[:, :3], leafy, np.zeros(len(park))], np.c_[forest[:, :3], np.zeros(len(forest)), np.ones(len(forest))]]); od = lane_d(old_park); swap = od <= FRONT; swapped = old_park[swap]; stay = old_park[~swap]; front_trees = []; drift = []
for x, y, z, leaf, src in swapped:
    r = random.Random(f'{x:.1f}+{y:.1f}'); j = LT.query((x, y))[1]; patch = random.Random(f'{x // 70}{y // 70}').random(); kind = (LARGE if r.random() < .6 else MEDIUM) if leaf else FIR if r.random() < (.85 if patch < .6 else .35) else CEDAR; s0 = r.uniform(.88, 1.15); c = float(ground((x, y))[0]); g = max(float(ground_low((x, y), .4)[0]), c - .5); drift.append(c - z)      # the park land added in Drive50 lies up to 5 m above the feet of some old trees; new ones stand on what can be seen
    if np.isnan(c): fall['no ground, park'] += 1; continue
    v = lp[j, :2] - (x, y); n = -v / max(np.hypot(*v), 1e-6)
    got = best(kind, x, y, g, r, n, ((s0, 0), (.9, 0), (.86, .6), (.85, 1.2))); col = vary(base_col(f'park{x // 40}{y // 40}'), r)
    if not got: fall['no room, park'] += 1; continue
    put(kind, got[0], got[1], g, got[2], got[3], col, 'front row'); front_trees.append((got[0], got[1], g))
say('park: trees within', FRONT, 'm of a road', len(swapped), 'placed', len(front_trees), 'left as they are', len(stay), 'ground against old foot (5, 50, 95%)', np.nanquantile(drift, [.05, .5, .95]).round(2))


# ---- old actors to take out. A merged actor that also holds trees which stay gets the squares to keep, worked out from squares to cut around each replaced tree
def outside(cuts, box):
    """The box minus the cut squares, as rectangles (bands between all square edges, joined where equal)."""
    cuts = [c for c in cuts if c[0] < box[2] and c[2] > box[0] and c[1] < box[3] and c[3] > box[1]]; ys = sorted({box[1], box[3], *(min(max(v, box[1]), box[3]) for c in cuts for v in (c[1], c[3]))}); out, live = [], {}
    for y0, y1 in zip(ys[:-1], ys[1:]):
        m = (y0 + y1) / 2; x = box[0]; row = []
        for a, b in sorted((c[0], c[2]) for c in cuts if c[1] < m < c[3]):
            if a > x: row.append((x, a))
            x = max(x, b)
        if x < box[2]: row.append((x, box[2]))
        for k in [k for k in live if k not in row]: out.append([k[0], live.pop(k), k[1], y0])
        for k in row: live.setdefault(k, y0)
    return [[round(v, 2) for v in r] for r in out + [[k[0], y, k[1], box[3]] for k, y in live.items()]]
inside = lambda c, boxes: ((c[:, None, 0] >= np.array(boxes)[None, :, 0]) & (c[:, None, 0] < np.array(boxes)[None, :, 2]) & (c[:, None, 1] >= np.array(boxes)[None, :, 1]) & (c[:, None, 1] < np.array(boxes)[None, :, 3])).any(1) if len(boxes) else np.zeros(len(c), bool)
square = lambda x, y, h: [x - h, y - h, x + h, y + h]; probe = [r for r in load(ROOT / 'Saved/probe57.json') if r[4] == 'NoCollision']; remove, cutlog = [], Counter(); sd11 = load(DT / 'street_detail11.json')['meshes']
def take(prefix, key, src, why, keep=(), cut=()):
    """Checks the squares on the real triangles before they go into the list."""
    for lab in sorted(r[0] for r in probe if r[0].startswith(prefix)):
        m = src(lab) if src else None
        if m is None: remove.append(dict(actor=lab, why=why)); cutlog[key + ': whole actors'] += 1; continue
        tri = np.vstack([(np.asarray(q['v'], float) / 100)[np.asarray(q['t'])] for q in m]); c = tri.mean(1); lo, hi = tri.reshape(-1, 3)[:, :2].min(0) - 1, tri.reshape(-1, 3)[:, :2].max(0) + 1; box = [*lo.tolist(), *hi.tolist()]
        boxes = [q for q in keep if q[2] > lo[0] and q[0] < hi[0] and q[3] > lo[1] and q[1] < hi[1]] if len(keep) else outside(cut, box); on = inside(tri.reshape(-1, 3), boxes).reshape(-1, 3).all(1)      # as layer_duet.py does it: a triangle stays only with all three corners inside
        if on.all(): continue
        cutlog[key + ': triangles taken out'] += int((~on).sum()); cutlog[key + ': triangles kept'] += int(on.sum()); remove.append(dict(actor=lab, why=why, **({} if not on.any() else dict(keep_boxes_m=[[round(v, 2) for v in q] for q in boxes])), **({} if not (len(cut) and on.any()) else dict(cut_boxes_m=[[round(v, 2) for v in q] for q in cut if q[2] > lo[0] and q[0] < hi[0] and q[3] > lo[1] and q[1] < hi[1]])))); yield lab, c, on
keep_u = [square(x, y, 5.5) for x, y, s in kept if s == 'urban']
for _ in take('PNW_Tree43_UrbanTrunk', 'street trunks', lambda l: [f43[l[11:]]], 'street trees, now Duet trees', keep_u or [square(1e6, 0, 1)]): pass
for _ in take('Gfx45_Leaf_', 'street crowns', lambda l: [g45[l[6:]]], 'street trees, now Duet trees', keep_u or [square(1e6, 0, 1)]): pass
for _ in take('Gfx45_West', 'West End trees', None, 'street trees, now Duet trees'): pass
ct = cKDTree(core[:, :2]); card = np.vstack([(np.asarray(m['v'], float) / 100)[np.asarray(m['t'])] for k, m in sd11.items() if k.startswith('FoliageCard')]); own = ct.query(card.mean(1)[:, :2])[1]; keep_c = []
for x, y, s in kept:
    if s == 'core': v = card[own == ct.query((x, y))[1]].reshape(-1, 3); keep_c.append([*(v[:, :2].min(0) - .05).tolist(), *(v[:, :2].max(0) + .05).tolist()])      # the exact square of that crown
is_kept = np.array([any(abs(x - a) + abs(y - b) < .1 for a, b, s in kept if s == 'core') for x, y in core[:, :2]]); wrong = 0
for lab, c, on in take('StreetDetail_FoliageCard', 'inner Yaletown crowns', lambda l: [m for k, m in sd11.items() if k.startswith('FoliageCard')], 'crowns of the inner Yaletown trees; the solid trunks (TreeTrunk) stay, inside the new trunks', keep_c): wrong += int((is_kept[ct.query(c[:, :2])[1]] != on).sum())
cuts = [square(x, y, CUT) for x, y, *_ in swapped]; pt = cKDTree(old_park[:, :2]); loose = Counter()
for pre, src in (('Gfx45_ParkTrunk', g45), ('Gfx45_ParkFrond', g45), ('Gfx45_ParkLeaf', g45), ('Gfx45_Frond_', g45), ('PNW_Tree43_ConiferTrunk', f43)):
    for lab, c, on in take(pre, 'park ' + pre.split('_')[1], lambda l: [src[l[6:] if l.startswith('Gfx45') else l[11:]]], 'first trees beside the park roads, now Duet trees', cut=cuts):
        own = swap[pt.query(c[:, :2])[1]]; loose[pre + ' left over'] += int((own & on).sum()); loose[pre + ' taken from trees that stay'] += int((~own & ~on).sum())
say('taken out', dict(cutlog)); say('inner Yaletown crown triangles on the wrong side', wrong, 'park triangles', dict(loose), 'squares', sum(len(r.get('keep_boxes_m', ())) for r in remove), 'in', len(remove), 'actors')


# ---- what already stands on the sidewalks and in front of walls: points up to 3.4 m above the ground
SMALL_KINDS = (FERN, FILL, IVY, HEDGE, CORNER, RHODO, SPIREA); pts = []
cell = lambda q: (np.clip((q[:, 0] + 2700) // 4, 0, 1199).astype(int), np.clip((q[:, 1] + 4400) // 4, 0, 1199).astype(int))
gx, gy = np.meshgrid(np.arange(1200) * 4 - 2698., np.arange(1200) * 4 - 4398., indexing='ij'); near = LT.query(np.c_[gx.ravel(), gy.ravel()], distance_upper_bound=45); gz = np.where(np.isfinite(near[0]), lp[np.minimum(near[1], len(lp) - 1), 2], np.nan).reshape(1200, 1200)
def low(q): z = gz[cell(q)]; q = q[(q[:, 2] > z - 3) & (q[:, 2] < z + 5.5)]; return q
if not QUICK:
    for n in ('geo_street', 'geo_unique', 'geo_depth', 'geo_crowns', 'districts13', 'civic_skytrain24', 'landmarks11'): pts.append(low(np.load(ROOT / f'Saved/Gfx/variety/extras_cache/{n}.npz')['p'].astype('f4') * .2))
extra = [m for k, m in g12.items() if k.startswith(('OuterPole', 'OuterSignalPole', 'SeawallRail'))] + list(load(DT / 'parked14.json')['meshes'].values()) + [m for k, m in load(GFX / 'geo46.json')['meshes'].items() if k.startswith(('Prop', 'Hero', 'Valance', 'Arch'))] + [m for k, m in load(VAR / 'geo_extras.json')['meshes'].items()]
for m in extra:
    if isinstance(m, dict) and m.get('v'): v = np.asarray(m['v'], float) / 100; pts.append(low(np.vstack([v, v[np.asarray(m['t'])].mean(1)])))
pts.append(np.c_[front, gz[cell(front)] + 1] if len(front) else np.zeros((0, 3))); OB = np.vstack(pts); OB = OB[np.isfinite(OB).all(1)]; OT = cKDTree(OB[:, :2], balanced_tree=False, compact_nodes=False); say('points of street furniture and fronts', len(OB))
walkers = sh.STRtree([sh.LineString(np.array(p['pts'])[:, :2] / 100) for p in down['ped_paths']]); cars = cKDTree(np.array([c['pos'][:2] for c in down['parked_cars']]) / 100); trunk_t = cKDTree(np.array([t[:2] for t in trees] + [t[:2] for t in front_trees] + [t[:2] for t in stay] + [k[:2] for k in kept])); taken = defaultdict(list); why = Counter()
walk_poly = sh.STRtree(walk_g.tree.geometries)


def clear(x, y, z, r, line=None, wall=.5, street=True):
    """Room for a small plant of radius r. line = (ux, uy, half length, half depth) for hedges."""
    q = np.array([(x, y)]) if line is None else np.array([(x + line[0] * k, y + line[1] * k) for k in np.linspace(-line[2], line[2], 5)]); half = r if line is None else line[3]
    if street and (lane_d(q) < WALK + .2 + half).any(): why['sidewalk or road'] += 1; return False
    if street and any(len(walk_poly.query(sh.Point(p).buffer(half + .1), predicate='intersects')) for p in q): why['sidewalk'] += 1; return False
    for p in q:
        g = sh.Point(p)
        if len(PT.query(g, predicate='dwithin', distance=half + wall)): why['wall'] += 1; return False
        if len(walkers.query(g, predicate='dwithin', distance=half + 1.2)): why['footpath'] += 1; return False
    if street and any(protected(*p) for p in q): why['protected'] += 1; return False
    if (trunk_t.query(q)[0] < half + .55).any(): why['tree'] += 1; return False
    if (cars.query(q)[0] < half + 2.8).any(): why['parked car'] += 1; return False
    for j in OT.query_ball_point(q, half + .12):
        if j and ((OB[j, 2] > z + .18) & (OB[j, 2] < z + 1.9)).any(): why['furniture'] += 1; return False
    for i in (-1, 0, 1):
        for k in (-1, 0, 1):
            for a, b, c in taken[int(x // 4) + i, int(y // 4) + k]:
                if math.hypot(a - x, b - y) < c + r: why['another plant'] += 1; return False
    return True
def hold(x, y, r): taken[int(x // 4), int(y // 4)].append((x, y, r))
def even(x, y, r, most=.3):
    """Ground height, or None on a slope or where there is no ground."""
    z = ground([(x, y), (x + r, y), (x - r, y), (x, y + r), (x, y - r)]); return None if np.isnan(z).any() or np.ptp(z) > most else float(z[0] * .5 + z.min() * .5)


# ---- front yards: hedges along the back of the sidewalk, shrub beds behind them
HOME = {TYPES.index(n) for n in ('wood_house', 'brick_walkup', 'midcentury_slab', 'green_glass_condo', 'slim_modern_condo')}; SHOPPING = ('Robson', 'Denman', 'Davie', 'Granville', 'Water', 'Mainland', 'Hamilton', 'Alberni'); NOT_OLD = set(load(VAR / 'excluded49.json')) | {187, 852}; polys = {o: p for o, p in zip(owner, poly) if o >= 0}
INNER = sh.box(-290, -526, 320, 150); LIMIT = {'westend': .27, 'coal': .42, 'other': .5, 'robson': .4, 'core': .5, 'yaletown': .5, 'granville': .4, 'gastown': 0, 'chinatown': 0}; yards = 0
def edges(b):
    r = np.asarray(shells[b]['outline'], float); r = r[:-1] if np.allclose(r[0], r[-1]) else r; r = r if sh.Polygon(r).exterior.is_ccw else r[::-1]
    for i in range(len(r)):
        a, c = r[i], r[(i + 1) % len(r)]; L = float(np.hypot(*(c - a)))
        if L > .8: u = (c - a) / L; yield i, a, u, np.array([u[1], -u[0]]), L
lane_lines = sh.STRtree([sh.LineString(p[:, :2]) for _, p in lane])
def shrub(x, y, kind, r, col, group, s=None, wall=.35, street=True):
    s = s or r.uniform(.72, 1.05); R = (.95 if kind == RHODO else .75) * s; z = even(x, y, R * .7)
    if z is None or not clear(x, y, z, R, wall=wall, street=street): return False
    put(kind, x, y, z, r.uniform(0, 360), s, vary(col, r), group); hold(x, y, R * .85); return True
for b in sorted(range(len(shells)), key=lambda b: (b * 7919) % 1985):
    row = B[b]; r = random.Random(b * 31 + 7)
    if b in NOT_OLD or row['type'] not in HOME or r.random() > LIMIT.get(row['area'], 0) or INNER.contains(polys[b].centroid): continue
    look = r.random(); col = base_col(f'yard{b}'); done = 0
    for i, a, u, n, L in edges(b):
        if L < 5.5 or i in row['party']: continue
        m = a + u * L / 2; ray = sh.LineString([m + n * .5, m + n * 34]); hit = lane_lines.query(ray, predicate='intersects')
        if not len(hit) or protected(*m): continue
        g = min(hit, key=lambda h: sh.Point(m).distance(ray.intersection(lane_lines.geometries[h]))); d = sh.Point(m).distance(ray.intersection(lane_lines.geometries[g])); name = lane[g][0]
        if name.startswith(SHOPPING) or len(PT.query(sh.LineString([m + n * .5, m + n * d]), predicate='intersects')) or len(SHOP.query(sh.LineString([a, a + u * L]), predicate='dwithin', distance=.7)): continue
        depth = d - WALK - .25                                                    # from the wall to the back of the sidewalk
        if depth < 1.2: continue
        line = min(depth - .45, 7.) if depth >= 1.9 else None; made = 0; door = L / 2 if r.random() < .6 else L * r.choice((.3, .7)); gaps = [door] + [door + k * 17 for k in (-3, -2, -1, 1, 2, 3)]
        if line and look < .68:                                                   # hedge: 2 m pieces, open at the door and about every 17 m
            N = int((L - .6) // 2); s0 = (L - 2 * N) / 2 + 1; run = []
            for k in range(N):
                x = s0 + 2 * k; p = m + u * (x - L / 2) + n * line
                if any(abs(x - q) < 2.3 for q in gaps): run.append(None); continue
                e = ground([p - u, p, p + u]); ok = not np.isnan(e).any() and np.ptp(e) < .24 and clear(*p, float(e[1]), .9, (*u, 1.0, .42), wall=.75); run.append((p, float(e.min() * .5 + e.mean() * .5)) if ok else None)
            for k, q in enumerate(run):
                if q is None or not ((k and run[k - 1]) or (k + 1 < N and run[k + 1])): continue       # no single pieces
                p, z = q; first, last = not (k and run[k - 1]), not (k + 1 < N and run[k + 1]); yaw = math.degrees(math.atan2(u[1], u[0])); turned = False
                if line > 2.3 and (first or last) and r.random() < .45:             # the end turns back towards the house. Corner arms: +X and -Y in Unreal
                    c = p + u * (0 if first else 0); w = -n if first else -u; back = p - n * .55
                    if clear(*back, z, .4, (*n, .5, .42), wall=.3): put(CORNER, *c, z, math.degrees(math.atan2(w[1], w[0])), 1., vary(col, r), 'yard'); turned = True
                if turned: hold(*p, .9); made += 1; continue
                put(HEDGE, *p, z, yaw + (180 if r.random() < .5 else 0), 1., vary(col, r), 'yard'); hold(*p, .9); made += 1
        if look > .42 or not made:                                                # shrub beds, in groups of three to five
            kind = RHODO if r.random() < .5 else SPIREA; off = max(1.25, min(line - 1.35, 2.6)) if line and made and line > 2.6 else (min(depth - 1.0, 2.2) if not made else None)
            if off:
                x = r.uniform(1.2, 3.)
                while x < L - 1:
                    for _ in range(r.choice((3, 4, 5))):
                        if x > L - 1: break
                        if min(abs(x - q) for q in gaps) > 1.9: p = a + u * x + n * (off + r.uniform(-.25, .25)); made += shrub(*p, kind if r.random() < .8 else FERN if r.random() < .3 else SPIREA, r, col, 'yard')
                        x += r.uniform(1.35, 1.9)
                    x += r.uniform(2.5, 7)
        done += made
    yards += done > 0
say('front yards', yards, {k[10:-3]: len(v) for k, v in pieces.items() if k in SMALL_KINDS}, 'turned down', dict(why)); why.clear()

# ---- ferns and rhododendrons under the first park trees
for x, y, g in front_trees:
    r = random.Random(f'f{x:.1f}{y:.1f}'); j = LT.query((x, y))[1]; v = lp[j, :2] - (x, y); d = np.hypot(*v); n = v / d; t = np.array([-n[1], n[0]])
    for _ in range(r.choice((1, 1, 1, 2))):
        off = d - r.uniform(8.3, min(12, max(8.6, d - .9))); p = np.array((x, y)) + n * off + t * r.uniform(-3.5, 3.5); z = even(*p, .5, .55)
        if z is None or z < -5.5 or lane_d(p)[0] < 7.9 or not clear(*p, z, .7, street=False): continue
        kind = FERN if r.random() < .86 else RHODO; put(kind, *p, z, r.uniform(0, 360), r.uniform(.9, 1.35) if kind == FERN else r.uniform(.8, 1.1), vary(base_col(f'park{x // 40}'), r), 'park floor'); hold(*p, .7)

# ---- filling for the sidewalk planters: the old green block stays and gets flowers and grass on top
Z = np.array(k3['zones'], float); zc = Z[:, :2] / 100; tops = []
for f in ('34', '35', '37', '38', '39'):
    for k, m in load(DT / f'corridors{f}.json')['meshes'].items():
        if k.startswith('Shrub') and m['v']: q = np.asarray(m['v'], float).reshape(-1, 4, 3) / 100; flat = np.ptp(q[:, :, 2], axis=1) < .004; e = np.linalg.norm(q[:, 1] - q[:, 0], axis=1), np.linalg.norm(q[:, 2] - q[:, 1], axis=1); ok = flat & (np.abs(np.maximum(*e) - .74) < .04) & (np.abs(np.minimum(*e) - .46) < .04); tops += [(q[i], *(q[i][1] - q[i][0] if e[0][i] > e[1][i] else q[i][2] - q[i][1])[:2]) for i in np.flatnonzero(ok)]
mid = np.array([q.mean(0) for q, *_ in tops]); T = cKDTree(mid[:, :2]); boxes = [(i, max([i, *T.query_ball_point(mid[i, :2], .05)], key=lambda j: mid[j, 2])) for i in range(len(mid))]; boxes = [i for i, j in boxes if i == j]; planters = []
for i in boxes:
    c = mid[i]; w = (c[:2] - zc); al, ou = (w * Z[:, 2:4]).sum(1), (w * Z[:, 4:6]).sum(1); gone = (al > -.2) & (al < Z[:, 6] / 100 + .2) & (ou > -.7) & (ou < 2.4) & (c[2] > Z[:, 7] / 100 - .3) & (c[2] < Z[:, 8] / 100 + .3)
    if not gone.any() and not protected(*c[:2]) and not len(PT.query(sh.Point(c[:2]), predicate='dwithin', distance=.55)) and 6.6 < lane_d(c)[0] < 13: planters.append(i)
r = random.Random(77); spread = defaultdict(int)
for i in sorted(planters, key=lambda i: r.random()):
    c = mid[i]; k = (c[0] // 60, c[1] // 60)
    if len(info[FILL]) >= 300 or spread[k] >= 4: continue
    spread[k] += 1; q, ux, uy = tops[i]; put(FILL, *c, math.degrees(math.atan2(uy, ux)) + r.choice((0, 180)), .68, vary(base_col(f'pl{k}'), r), 'planter', sink=.05)
say('planters found', len(boxes), 'still there and usable', len(planters), 'filled', len(info[FILL]))

# ---- ivy panels on walls without windows: walls shared with a lower or missing neighbour, and the walls that carry a mural
ex = load(VAR / 'geo_extras.json'); has_ivy = {p['b'] for p in ex['places'] if p['name'].startswith('ivy')}; art = np.vstack([np.array(m['v'], float).reshape(-1, 4, 3) / 100 for k, m in ex['meshes'].items() if k.startswith('Mural')]); blank = {tuple(q) for q in load(VAR / 'blank49.json')}; uq = load(VAR / 'geo_unique.json'); special = {int(b) for b in uq['replace']} | set(uq['drop_kits']) | {int(b) for b in uq['rows']}; walls = Counter()
for b in range(len(shells)):
    row = B[b]
    if b in NOT_OLD or b in special or b in has_ivy or INNER.contains(polys[b].centroid): continue
    for i, a, u, n, L in edges(b):
        party = i in row['party']
        if L < 4.5 or not (party or (b, i) in blank): continue
        walls['blank'] += 1; m = a + u * L / 2; r = random.Random(b * 101 + i)
        if protected(*m) or len(PT.query(sh.LineString([m + n * .3, m + n * 2.6]), predicate='intersects')) or len(SHOP.query(sh.LineString([a, a + u * L]), predicate='dwithin', distance=.6)): walls['no gap in front, a shop, or a protected street'] += 1; continue
        eye = [j for j in LT.query_ball_point(m, 85)[::6] if (lp[j, :2] - m) @ n > .25 * np.hypot(*(lp[j, :2] - m))]; eye = [j for j in eye if not len(PT.query(sh.LineString([m + n * .5, lp[j, :2]]), predicate='intersects'))]
        if len(eye) < 2: walls['not seen from a road'] += 1; continue
        s = r.uniform(.95, 1.2); N = int((L - .5) // (2 * s)); fill = r.uniform(.5, .9); start = r.random() < .5; count = 0
        for k in range(N):
            if (k if start else N - 1 - k) > N * fill or count >= 9: continue
            p = a + u * (.25 + s + 2 * s * k) + n * .015; g = ground([p + n * .4, p + n * .4 + u * s, p + n * .4 - u * s]); z = float(np.min(g))
            if np.isnan(z) or np.ptp(g) > .5 or lane_d(p)[0] < 7: walls['no ground'] += 1; continue
            for up in range(1 + (r.random() < .45) * (row['height'] > 8)):
                z1 = z + 2.75 * s * up; q = (art.reshape(-1, 3)[:, :2] - a); zone = [w for w in art if abs((w[0, :2] - a) @ n) < .3 and min((w[:, :2] - a) @ u) < (p - a) @ u + s and max((w[:, :2] - a) @ u) > (p - a) @ u - s and min(w[:, 2]) < z1 + 3 * s and max(w[:, 2]) > z1]
                near = [j for j in OT.query_ball_point(p, s) if -.05 < (OB[j, :2] - p) @ n < .7 and z1 + .3 < OB[j, 2] < z1 + 3 * s - .2]
                if zone or len(near) > 3 or z1 + 3.1 * s > shells[b]['roof'] - .2: walls['mural or something on the wall'] += 1; break
                put(IVY, *p, z1, math.degrees(math.atan2(n[1], n[0])) - 90, s, vary(base_col(f'ivy{b}'), r), 'wall', sink=0); count += 1
        walls['with ivy'] += count > 0
say('ivy walls', dict(walls), 'panels', len(info[IVY]))


# ---- entrances stay open: every small plant that stands on the way from a door to the sidewalk goes, everything else stays copy for copy
DOOR_AIR, REACH = 2.5, 9.        # free width either side of the middle of an entrance, and how far out from the wall
def entrances():
    """Middle of each entrance, direction along the wall, where it comes from.
    Old shopfront kit: the bays that show a lobby or foyer behind the glass, and bay n // 2 of every wall (the portal bay in corridor_kit.py). New kit: the door in each Ground_ piece. Plain walls: the doors of geo_street_new.py."""
    out = []; zones = np.array(k3['zones'], float); lobby = {('39', 0), ('39', 1), ('37', 1)}      # rows of the room picture: Edwardian foyers, 1960s lobbies, grand lobbies
    for f in ('34', '35', '37', '38', '39'):
        d = load(DT / f'corridors{f}.json'); bays = []
        for k, m in d['meshes'].items():
            if not k.startswith('Interior') or not m['v']: continue
            q = np.asarray(m['v'], float).reshape(-1, 4, 3)[:, :, :2] / 100; row = (np.asarray(m['uv'], float).reshape(-1, 4, 2)[:, :, 1].mean(1) * 4).astype(int); a = q[np.arange(len(q)), np.linalg.norm(q - q[:, :1], axis=2).argmax(1)] - q[:, 0]; bays += [(*c, *(v / np.hypot(*v)), r) for c, v, r in zip(q.mean(1), a, row)]
        bays = np.array(bays); w = bays[:, None, :2] * 100 - zones[None, :, :2]; s, o = (w * zones[:, 2:4]).sum(2), (w * zones[:, 4:6]).sum(2); bays = bays[~((s > -10) & (s < zones[:, 6] + 10) & (np.abs(o) < 60)).any(1)]      # where the new kit stands the old bays are gone
        BT_ = cKDTree(bays[:, :2])
        for x, y, ux, uy, half, nx, ny in d['trim_walls']:
            on = [i for i in BT_.query_ball_point((x, y), half) if abs((bays[i, 0] - x) * nx + (bays[i, 1] - y) * ny) < .3]
            if on: on.sort(key=lambda i: (bays[i, 0] - x) * ux + (bays[i, 1] - y) * uy); i = on[len(on) // 2]; out.append((*bays[i, :4], 'middle bay'))
        out += [(*b[:4], 'lobby bay') for b in bays if (f, int(b[4])) in lobby]
    DOOR = dict(CafeFront=-1.23, RestaurantFront=-1.19, ModernGlass=1.13)               # metres from the middle of a 4 m piece (build_ground.py); the others have it in the middle
    for n, rows in k3['pieces'].items():
        if n.startswith('Ground_') or 'Porch' in n:
            for r in rows: a = math.radians(r[3]); u = np.array([math.cos(a), math.sin(a)]); out.append((*(np.array(r[:2]) / 100 + u * next((v for k, v in DOOR.items() if k in n), 0) * r[4]), *u, 'kit front'))
    for k, m in load(VAR / 'geo_street.json')['meshes'].items():
        if not k.startswith('StreetNew_'): continue
        q = np.asarray(m['v'], float).reshape(-1, 4, 3) / 100; e = np.linalg.norm(q[:, 1, :2] - q[:, 0, :2], axis=1); h = np.ptp(q[:, :, 2], axis=1)
        for w, lo in ((1.12, 2.1), (3.1, 3.), (5.5, 2.8)):                              # front door, loading door, parkade: width and least height of the leaf
            for v in q[(np.abs(e - w) < .02) & (h > lo)]: u = v[1, :2] - v[0, :2]; out.append((*v[:, :2].mean(0), *(u / np.hypot(*u)), 'front door'))
    return out
gate = entrances(); GX = np.array([g[:4] for g in gate]); gone = Counter(); gone_why = Counter(); left_out = []
masts = np.array([r[:2] for v in load(OUT / 'signals.json')['pieces'].values() for r in v]) / 100 if (OUT / 'signals.json').exists() else np.zeros((0, 2)); cross = ROOT / 'Content/Yaletown/Data/crossings.json'; street_f = OUT / 'street.json'; mids = {}
cross = sh.STRtree([sh.LineString([(l[4] / 100, l[5] / 100), (l[7] / 100, l[8] / 100)]).buffer(1.2) for l in load(cross)['walks']] if cross.exists() else [])
stand = sh.STRtree([sh.Polygon(q) for q in load(street_f).get('feet', [])] if street_f.exists() else [])      # outlines of what place_street.py puts on the ground
def outline(k, r):
    h = KIT[k]['hull'][:, :2] * r[4]; a = math.radians(r[3]); return sh.convex_hull(sh.multipoints(np.c_[h[:, 0] * math.cos(a) - h[:, 1] * math.sin(a) + r[0] / 100, h[:, 0] * math.sin(a) + h[:, 1] * math.cos(a) + r[1] / 100]))
def middle_of_wall(p):
    """Middle of the nearest wall when nothing is known about its doors: that is where the door of a plain building is taken to be."""
    j = PT.query_nearest(sh.Point(p))[0]
    if owner[j] < 0: return None
    best_ = min(edges(owner[j]), key=lambda e: sh.LineString([e[1], e[1] + e[2] * e[4]]).distance(sh.Point(p))); _, a, u, n, L = best_; key = owner[j], best_[0]
    if key not in mids: w = GX[:, :2] - a; mids[key] = None if ((np.abs(w @ n) < .8) & (w @ u > 0) & (w @ u < L)).any() else (*(a + u * L / 2), *u)
    return mids[key]
def blocks(q, g):
    s = (q[:, :2] - g[:2]) @ g[2:4]; o = np.abs((q[:, :2] - g[:2]) @ np.array([-g[3], g[2]])); return s.min() < DOOR_AIR and s.max() > -DOOR_AIR and o.min() < REACH
GT = cKDTree(GX[:, :2])
for k in SMALL_KINDS:
    if k == IVY: continue
    keep = []
    for i, (r, (g, _)) in enumerate(zip(pieces[k], info[k])):
        o = outline(k, r); q = sh.get_coordinates(o); p = np.array(r[:2]) / 100; reason = None
        if g != 'park floor':
            hit = next((j for j in GT.query_ball_point(p, 14) if blocks(q, GX[j]) and not len(PT.query(sh.LineString([p, GX[j, :2] + (p - GX[j, :2]) * .1]), predicate='intersects'))), None)
            if hit is not None: reason = gate[hit][4]
            elif g == 'yard': m = middle_of_wall(p); reason = 'middle of a plain wall' if m and blocks(q, np.array(m)) else None
        if not reason and len(masts) and np.hypot(*(masts - p).T).min() < .5 + float(np.hypot(*(q - p).T).max()): reason = 'light mast'
        if not reason and len(cross.query(o, predicate='intersects')): reason = 'place to cross'
        if not reason and len(stand.query(o, predicate='dwithin', distance=.1)): reason = 'street piece'
        if reason: gone[k[10:-3]] += 1; gone_why[reason] += 1; left_out.append([k, *r[:4], reason])
        else: keep.append(i)
    pieces[k] = [pieces[k][i] for i in keep]; info[k] = [info[k][i] for i in keep]
say('entrances', dict(Counter(g[4] for g in gate)), 'plants left out', dict(gone), dict(gone_why))


# ---- checks, worked out again from the finished list
def dump(o, f): (OUT / f).write_text(json.dumps(o, separators=(',', ':')), encoding='utf8')
TREES = (SMALL, MEDIUM, LARGE, CHERRY, BARE, FIR, CEDAR); report = {'count': {k: len(v) for k, v in pieces.items()}, 'left out for entrances, masts, crossings and street pieces': {'kinds': gone, 'reasons': gone_why}, 'by district': {}, 'problems': {}}; bad = report['problems']
for k, v in info.items():
    for g, d in v: report['by district'].setdefault(d, Counter())[k[10:-3]] += 1
for k, rows in pieces.items():
    q = np.array(rows); xy = q[:, :2] / 100; z = q[:, 2] / 100; s = q[:, 4]; d = lane_d(xy); g = ground(xy)
    if k not in (IVY, FILL): e = z - g; report.setdefault('height minus ground (min, median, max)', {})[k[10:-3]] = [round(float(x), 2) for x in (np.nanmin(e), np.nanmedian(e), np.nanmax(e))]; bad[k[10:-3] + ': no ground, or floating over 10 cm, or buried over 60 cm'] = int((np.isnan(g) | (e > .1) | (e < -.6)).sum())
    w = np.array([min([sh.distance(sh.Point(p), poly[j]) for j in PT.query(sh.Point(p).buffer(12))] or [99]) for p in xy]); report.setdefault('distance to road centre (min, 5%, median)', {})[k[10:-3]] = np.quantile(d, [0, .05, .5]).round(2).tolist(); report.setdefault('distance to nearest wall (min, 5%, median)', {})[k[10:-3]] = np.quantile(w, [0, .05, .5]).round(2).tolist()
    bad[k[10:-3] + ': pivot within 0.6 m of the kerb or on the road'] = int(((d < CURB + .6) & ~np.array([a == 'core' for a, _ in info[k]])).sum()); bad[k[10:-3] + ': inside a building'] = int((w <= 0).sum()) if k != IVY else int((w > .05).sum()); bad[k[10:-3] + ': in a protected street'] = int(sum(protected(*p) for p in xy))
    if k in TREES: bad[k[10:-3] + ': crown in a wall or low over a lane'] = int(sum(not free_turns(k, *p, a, r[3], r[4], .15, .9, LANE_AIR)[0] for p, a, r in zip(xy, z, rows))); bad[k[10:-3] + ': scale outside 0.85-1.15'] = int(((s < .849) | (s > 1.151)).sum())
for k in SMALL_KINDS:                                                               # the real outline of every small plant: off the sidewalk, outside buildings, ivy in front of its wall
    h = KIT[k]['hull'][:, :2]; out_road = in_wall = 0; least = 99.
    for (x, y, z, yaw, s, *_), (g, _) in zip(pieces[k], info[k]):
        c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); q = np.c_[h[:, 0] * c - h[:, 1] * n, h[:, 0] * n + h[:, 1] * c] * s + [x / 100, y / 100]; m = float(lane_d(q).min()); least = min(least, m); out_road += m < (WALK if g == 'yard' else 6.); j = PT.query(sh.points(q), predicate='intersects'); in_wall += (len(set(j[0])) > .2 * len(q)) if k == IVY else len(j[0]) > 0
    report.setdefault('nearest edge of any copy to a road centre', {})[k[10:-3]] = round(least, 2); bad[k[10:-3] + ': edge on a sidewalk or road'] = int(out_road); bad[k[10:-3] + ': edge inside a building'] = int(in_wall)
report['problems'] = {k: v for k, v in bad.items() if v}
CR = {}
for k in TREES:
    for r, (g, _) in zip(pieces[k], info[k]):
        if g == 'core': CR[k[10:-3]] = CR.get(k[10:-3], 0) + 1
report['inner Yaletown trees, whose old solid trunk (0.15 m) stands inside the new one'] = CR

# ---- cost at sample places: triangles and leaf layers (leaf area seen, in screens) inside a 74 degree view, nothing hidden by buildings
SW = {'as delivered': (.25, .08), 'suggested for trees': (.45, .16)}; FAR = {**{k: 900 for k in TREES}, FIR: 2000, CEDAR: 2000, HEDGE: 130, CORNER: 130, RHODO: 110, SPIREA: 110, FERN: 60, FILL: 60, IVY: 150}
def seen(q, eye, f, far): v = q - eye; d = np.hypot(*v.T); return (d < far) & (d > 2) & ((v @ f) > d * math.cos(math.radians(37))), d
layer = lambda area, d: area * .5 * (1.327 * .5) ** 2 / np.maximum(d, 4) ** 2 * (16 / 9)      # share of a 16:9 screen that this much leaf covers
OLD = [(np.array([t[:2] for t in street if t[4] != 'core']), 186, 229, 900), (core[:, :2], 42, 60, 260), (park[~leafy, :2], 24 + 183, 800, 2000), (park[leafy, :2], 186, 199, 1200), (forest[:, :2], 214, 1006, 2000)]
stay_p = lambda T: T[lane_d(T) > FRONT]; keep_street = np.array([k[:2] for k in kept if k[2] == 'urban']).reshape(-1, 2); keep_core = np.array([k[:2] for k in kept if k[2] == 'core']).reshape(-1, 2)
NEW = [(keep_street, 186, 229, 900), (keep_core, 42, 60, 260), (stay_p(park[~leafy, :2]), 207, 800, 2000), (stay_p(park[leafy, :2]), 186, 199, 1200), (stay_p(forest[:, :2]), 214, 1006, 2000)]
def cost(eye, f, sw):
    a = [0, 0.]; b = [0, 0.]; small = 0
    for L, c in ((OLD, a), (NEW, b)):
        for q, t, ar, far in L:
            if len(q): on, d = seen(q, eye, f, far); c[0] += int(on.sum()) * t; c[1] += float(layer(ar, d[on]).sum())
    for k, rows in pieces.items():
        q = np.array(rows); on, d = seen(q[:, :2] / 100, eye, f, FAR[k]); d = d[on]; size = 1.18 * KIT[k]['size'] * q[on, 4] / np.maximum(d, 1); lo = SW['as delivered'] if k not in TREES else sw; l = np.where(size > lo[0], 0, np.where(size > lo[1], 1, 2)); n = int(np.array(KIT[k]['tris'])[l].sum()); b[0] += n; b[1] += float(layer(np.array(KIT[k]['leaf'])[l] * q[on, 4] ** 2, d).sum()); small += n if k not in TREES else 0
    return dict(old_triangles=a[0], new_triangles=b[0], of_which_small_plants=small, old_leaf_layers=round(a[1], 2), new_leaf_layers=round(b[1], 2))
allq = {k: np.array(v)[:, :2] / 100 for k, v in pieces.items()}
def spot(kinds, reach, names, side=True):
    """The road point with the most of these plants ahead, on named roads."""
    q = np.vstack([allq[k] for k in kinds]); T = cKDTree(q); c = [j for j in range(0, len(lp), 7) if street_of[j].startswith(names) and not protected(*lp[j, :2])]; a = lp[c, :2] + ld[c] * reach; n = [len(x) for x in T.query_ball_point(a, reach * .8)]; return c[int(np.argmax(n))]
WESTEND = ('Barclay', 'Comox', 'Haro', 'Pendrell', 'Burnaby', 'Harwood', 'Nelson', 'Jervis', 'Nicola', 'Broughton', 'Bute', 'Cardero', 'Gilford', 'Chilco', 'Bidwell')
at = {'dcherry': (spot([CHERRY], 40, WESTEND), 'West End block with flowering cherries'), 'dmaple': (spot([MEDIUM, LARGE], 45, ('Beach Av', 'Pacific B', 'Denman', 'Robson')), 'Big street maples beside the shopping and beach streets'), 'dyard': (spot([HEDGE, CORNER, RHODO, SPIREA], 16, WESTEND + ('Thurlow', 'Pacific', 'Beach')), 'Front yards with hedges and shrub beds'), 'dpark': (spot([FIR, CEDAR], 45, ('Stanley Park Dr',)), 'Duet conifers as the front row in Stanley Park, old forest behind'), 'dcore': (spot([MEDIUM, LARGE, CHERRY, SMALL], 40, ('Homer', 'Richards', 'Cambie', 'Drake', 'Smithe', 'Nelson')), 'Trees in inner Yaletown')}
report['cost'] = {}; views = {}
for name, (j, what) in at.items():
    f = ld[j]; e = lp[j, :2]; report['cost'][name] = {'street': str(street_of[j]), **{n: cost(e, f, sw) for n, sw in SW.items()}}; rt = np.array([-f[1], f[0]]); side = 0
    if name == 'dyard': q = np.vstack([allq[k] for k in (HEDGE, CORNER, RHODO, SPIREA)]) - (e + f * 12); q = q[np.hypot(*q.T) < 18]; side = 1 if (q @ rt > 0).sum() * 2 > len(q) else -1
    cam = f'250,{-side * 60},190,1900,{side * 1000},150,74' if side else '250,0,190,4000,0,650,74'; views[name] = [f'{e[0] * 100:.0f} {e[1] * 100:.0f} {lp[j, 2] * 100 + 60:.0f} {math.degrees(math.atan2(f[1], f[0])):.0f}', cam, what]
vines = []
for x, y, z, yaw, *_ in pieces[IVY]:                                               # a road point that looks along its own street at an ivy wall
    n = np.array([math.cos(math.radians(yaw + 90)), math.sin(math.radians(yaw + 90))]); w = np.array([x, y]) / 100
    for j in LT.query_ball_point(w, 40)[::5]:
        v = w - lp[j, :2]; d = np.hypot(*v)
        if d > 9 and v @ ld[j] > .5 * d and -(v @ n) > .4 * d and not len(PT.query(sh.LineString([w + n * .5, lp[j, :2]]), predicate='intersects')): vines.append((round(-(v @ n) / d - d / 60, 3), int(j), x, y, z))
if vines:
    _, j, x, y, z = max(vines); f = ld[j]; rt = np.array([-f[1], f[0]]); v = np.array([x, y]) / 100 - lp[j, :2]; views['divy'] = [f'{lp[j, 0] * 100:.0f} {lp[j, 1] * 100:.0f} {lp[j, 2] * 100 + 60:.0f} {math.degrees(math.atan2(f[1], f[0])):.0f}', f'250,0,190,{v @ f * 100:.0f},{v @ rt * 100:.0f},{z + 250 - lp[j, 2] * 100:.0f},60', 'Ivy on a windowless side wall']
report['view distance suggested, m'] = {k[10:-3]: v for k, v in FAR.items()}; report['total'] = {'trees': sum(len(pieces[k]) for k in TREES), 'small plants': sum(len(pieces[k]) for k in SMALL_KINDS)}
dump({'pieces': pieces, 'remove': remove, 'views': views, 'left_out': left_out}, 'plants.json'); (OUT / 'plants_check.json').write_text(json.dumps(report, indent=1), encoding='utf8'); say('written'); print(json.dumps(report, indent=1)); print(json.dumps(views, indent=1))

# ---- pictures from above
COL = {SMALL: (120, 200, 70), MEDIUM: (60, 160, 50), LARGE: (25, 110, 35), CHERRY: (240, 120, 170), BARE: (140, 100, 70), FIR: (20, 80, 90), CEDAR: (0, 130, 120), FERN: (180, 220, 60), FILL: (230, 160, 0), IVY: (200, 0, 0), HEDGE: (0, 90, 0), CORNER: (0, 60, 0), RHODO: (160, 40, 160), SPIREA: (240, 210, 60)}
def picture(name, x0, y0, x1, y1, px):
    k = px / (x1 - x0); im = Image.new('RGB', (px, int((y1 - y0) * k)), (243, 241, 236)); d = ImageDraw.Draw(im); P2 = lambda q: [((x - x0) * k, (y - y0) * k) for x, y in q]
    for _, p in lane: d.line(P2(p[:, :2]), fill=(205, 205, 205), width=max(1, int(10.7 * k)))
    for p in poly:
        for g in getattr(p, 'geoms', [p]):
            if g.geom_type == 'Polygon': d.polygon(P2(g.exterior.coords), fill=(190, 196, 205))
    for x, y, *_ in stay: d.ellipse([(x - x0 - 2) * k, (y - y0 - 2) * k, (x - x0 + 2) * k, (y - y0 + 2) * k], fill=(200, 215, 205))
    for x, y, s in kept: d.ellipse([(x - x0 - 2) * k, (y - y0 - 2) * k, (x - x0 + 2) * k, (y - y0 + 2) * k], outline=(0, 0, 255))
    for kind, rows in sorted(pieces.items(), key=lambda q: q[0] in TREES):
        for x, y, z, yaw, s, *_ in rows:
            x, y = x / 100, y / 100
            if not (x0 < x < x1 and y0 < y < y1): continue
            if kind in (HEDGE, CORNER, IVY): a = math.radians(yaw); h = (1, .42) if kind != IVY else (1, .15); q = [(x + i * h[0] * s * math.cos(a) - j * h[1] * s * math.sin(a), y + i * h[0] * s * math.sin(a) + j * h[1] * s * math.cos(a)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; d.polygon(P2(q), fill=COL[kind])
            else: r = max(KIT[kind]['reach'] * s * (.8 if kind in TREES else .8) * k, 1.3); c = P2([(x, y)])[0]; (d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=COL[kind], width=2) if kind in TREES and k > 3 else d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=COL[kind]))
    im.save(OUT / name)
picture('plants_map.png', -2700, -4350, 1650, 700, 1500)
for n in ('dyard', 'dcore', 'dpark'): e = lp[at[n][0], :2]; picture(f'plants_zoom_{n}.png', e[0] - 80, e[1] - 60, e[0] + 80, e[1] + 60, 1400)
say('pictures')
