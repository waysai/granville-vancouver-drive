"""Agent WATER: places the still waterfront pieces (boats, docks, ferry landings, rails, life rings, beach and park things, bike racks, station entrances) and writes Saved/Gfx/duet/water.json.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/place_water.py
All sums are in metres here, centimetres in the file. Map directions: x and y as in Unreal, yaw from +x towards +y. In Unreal a piece's front (Blender -Y) is local +Y and its Blender +X stays +X.
A tilted gangway cannot be written with yaw alone: "tilted" holds rows of 14 numbers, the usual 13 and then the pitch in degrees, Rotator(pitch, yaw, roll 0).
The first run reads the map's source files (about a minute) and keeps what it needs in Saved/Gfx/duet/_water_cache.npz; delete that file after the map changes."""
import json, math, random, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, shapely as sh
from scipy.spatial import cKDTree
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]; DT = ROOT / 'Tools/Downtown'; OUT = ROOT / 'Saved/Gfx/duet'; CACHE = OUT / '_water_cache.npz'
T0 = time.time(); say = lambda *a: print(f'{time.time() - T0:5.1f}s', *a, flush=True); load = lambda p: json.loads(Path(p).read_text(encoding='utf8'))
WATER = -8.2                                                       # Landmark11_Water_FalseCreek and _CoalHarbour, WestCoast16_Water_EnglishBay: -820 cm in the map


# ---------------------------------------------------------------- what is in the map
def tris(m): return (np.asarray(m['v'], float)[:, :3] / 100)[np.asarray(m['t'])]
def build_cache():
    """ground triangles (kind 0 road and land surface, 1 sidewalk, 2 Stanley Park, 3 beach sand), solid points near the ground, and what stands in the water"""
    d = load(DT / 'district.json')['meshes']; g12 = load(DT / 'street_ground12.json')['meshes']; st = load(DT / 'stanley22.json')['meshes']; wc = load(DT / 'westcoast16.json')['meshes']; lm = load(DT / 'landmarks11.json')['meshes']
    G = [(0, tris(d['Road']))] + [(1, tris(m)) for k, m in g12.items() if k.startswith('OuterSidewalk')] + [(1, tris(d['Pavement']))] + [(2, tris(st[k])) for k in ('Stanley_Terrain', 'Stanley_Road')] + [(3, tris(wc['WestCoast_Sand']))]
    geo = load(ROOT / 'Tools/Gfx/geo45.json')['meshes']; G += [(2, tris(m)) for k, m in geo.items() if k.startswith('Land')]
    kind = np.concatenate([np.full(len(t), k, 'i1') for k, t in G]); T = np.vstack([t for _, t in G]).astype('f4')
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ok = np.abs(n[:, 2]) > .5 * np.linalg.norm(n, axis=1) + 1e-9; T, kind = T[ok], kind[ok]; say('ground triangles', len(T))
    rv = T[kind != 1].reshape(-1, 3).astype(float); rt = cKDTree(rv[:, :2]); low, wet = [], []
    def add(t):
        p = np.vstack([t.reshape(-1, 3), t.mean(1)] + [(t[:, i] + t[:, (i + 1) % 3]) / 2 for i in range(3)])
        w = p[(p[:, 2] < 1) & (p[:, 2] > -10.5)]; wet.append(np.unique(w.round(1), axis=0)); q, j = rt.query(p[:, :2], distance_upper_bound=12); f = np.isfinite(q); h = p[f, 2] - rv[j[f], 2]; low.append(np.unique(p[f][(h > .4) & (h < 3)].round(1), axis=0))
    for f in ('granville_island29', 'bridges23', 'landmarks11', 'civic_skytrain24', 'skyline15', 'westcoast16', 'districts13', 'street_detail11'):
        x = load(DT / f'{f}.json'); x = x.get('meshes', x)
        for k, m in x.items():
            if isinstance(m, dict) and m.get('v') and not any(s in k for s in ('Water', 'NorthShore', 'Stanley', 'LionsGate')) and not k.startswith('Bridge_'): add(tris(m))   # Bridge_Cambie and Bridge_Granville were replaced by GI29
    for k, m in g12.items():
        if not k.startswith(('MistHalo', 'OuterSidewalk')): add(tris(m))
    for k, m in geo.items():
        if not k.startswith(('Land', 'ParkFrond', 'ParkLeaf')): add(tris(m))
    for k in ('Stanley_Rail', 'Stanley_LampMetal', 'Stanley_Stone', 'Stanley_Timber'): t = tris(st[k]); low.append(np.unique(np.vstack([t.reshape(-1, 3), t.mean(1)]).round(1), axis=0))
    for k in ('Dock', 'Stone', 'Slate', 'Sand', 'Awning', 'Mullion'): add(tris(d[k]))
    for f in ('34', '35', '37', '38', '39'):
        for m in load(DT / f'corridors{f}.json')['meshes'].values(): add(tris(m))
        say('corridors', f)
    np.savez_compressed(CACHE, T=T, kind=kind, low=np.unique(np.vstack(low), axis=0).astype('f4'), wet=np.unique(np.vstack(wet), axis=0).astype('f4'), rail=np.vstack([np.asarray(m['v'], float) for k, m in g12.items() if k.startswith('SeawallRail')])[:, :3] / 100,
                        **{'w_' + k: tris(m) for k, m in dict(fc=lm['Water_FalseCreek'], ch=lm['Water_CoalHarbour'], eb=wc['Water_EnglishBay']).items()}); say('cache written')


if not CACHE.exists(): build_cache()
Z = np.load(CACHE); T, KIND = Z['T'].astype(float), Z['kind']
class Surface:
    """Exact height of the top ground surface at points, by kinds."""
    def __init__(s, kinds): s.T = T[np.isin(KIND, kinds)]; s.tree = sh.STRtree(sh.box(*s.T[:, :, 0:2].min(1).T, *s.T[:, :, 0:2].max(1).T))
    def z(s, p):
        p = np.atleast_2d(np.asarray(p, float)); i, k = s.tree.query(sh.points(p)); a, b, c = s.T[k, 0], s.T[k, 1], s.T[k, 2]; q = p[i]; den = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); den = np.where(np.abs(den) < 1e-9, np.nan, den)
        u = ((q[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (q[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / den; v = ((b[:, 0] - a[:, 0]) * (q[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (q[:, 0] - a[:, 0])) / den
        ok = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001); out = np.full(len(p), -np.inf); np.maximum.at(out, i[ok], (a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]))[ok]); return out
GROUND = Surface([0, 1, 2, 3]); BASE = Surface([0]); WALK = Surface([1])
def poly_of(t): return sh.unary_union(sh.make_valid(sh.polygons(t[:, :, :2])))
SHEETS = sh.unary_union([poly_of(Z['w_' + k]) for k in ('fc', 'ch', 'eb')])
shells = [sh.make_valid(sh.Polygon(s['outline'])) for s in load(DT / 'shells.json')]; SHELL = sh.STRtree(shells); game = load(ROOT / 'Content/Yaletown/Data/downtown.json')
LANES = [sh.LineString(np.asarray(l['pts'], float)[:, :2] / 100) for l in game['lanes'] if len(l['pts']) > 1]; LANE = sh.STRtree(LANES); LOW = cKDTree(Z['low'][:, :2].astype(float)); WET = cKDTree(Z['wet'][:, :2].astype(float)); say('map loaded', len(T), 'ground triangles,', len(Z['low']), 'solid points')


# ---------------------------------------------------------------- pieces: size in Unreal axes (x0, x1, y0, y1), metres
BOX = {'SM_Boat_Sailboat_01': (-4.3, 4.3, -1.43, 1.43), 'SM_Boat_Motorboat_01': (-3.56, 3.56, -1.22, 1.22), 'SM_Dock_FloatSection_01': (-3, 3, -1.2, 1.2), 'SM_Dock_Gangway_01': (-5, 5, -.67, .67), 'SM_Dock_PilingGroup_01': (-.68, .68, -.7, .7),
       'SM_Dock_FerryDock_01': (-4.93, 4.93, -2, 2), 'SM_Transport_Floatplane_01': (-6.81, 6.81, -5.08, 4.75), 'SM_Seawall_RailSection_01': (-1.5, 1.5, -.09, .09), 'SM_Seawall_LifeRingPost_01': (-.4, .4, -.2, .2), 'SM_Park_ViewingBinoculars_01': (-.32, .32, -.27, .26),
       'SM_Park_PicnicTable_01': (-.9, .9, -.76, .76), 'SM_Park_KayakRack_01': (-2.2, 2.2, -.78, .78), 'SM_Park_BikeRack_01': (-1.65, 1.65, -.9, .89), 'SM_Park_DriftwoodLogs_01': (-4.67, 4.67, -2.33, 2.33), 'SM_Park_Sign_01': (-1.82, 1.82, -.36, .36),
       'SM_Transport_StationEntrance_01': (-6, 6, -4.64, 4), 'SM_Ped_SeatedBenchM_01': (-.3, .3, -.3, .6), 'SM_Ped_SeatedBenchF_01': (-.3, .3, -.3, .5)}
def lin(h): return tuple(round((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4), 4) for c in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))
HULL = ['EDEDE8'] * 5 + ['C9CDD0', '1F2A44', '1F2A44', '23402F', '8E1F1F']; WOOD = ['9E9180', '8F8C86']; R = random.Random(59); pieces, placed, tilted = defaultdict(list), [], defaultdict(list); skipped = []
rot = lambda a: np.array([[math.cos(math.radians(a)), math.sin(math.radians(a))], [-math.sin(math.radians(a)), math.cos(math.radians(a))]])      # rows: local x and y axis in the world
def foot(n, x, y, yaw, s=1, pad=0): a, b, c, d = BOX[n]; return sh.Polygon(np.array([(a * s - pad, c * s - pad), (b * s + pad, c * s - pad), (b * s + pad, d * s + pad), (a * s - pad, d * s + pad)]) @ rot(yaw) + [x, y])
def put(n, x, y, z, yaw, tint='FFFFFF', tint2='FFFFFF', lights=1, s=1, where=''):
    pieces[n].append([round(x * 100, 1), round(y * 100, 1), round(z * 100, 1), round((yaw + 180) % 360 - 180, 1), s, *lin(tint), *lin(tint2), 0, lights]); placed.append((n, foot(n, x, y, yaw, s), where, z))
near = lambda tree, geoms, g, r: min([geoms[i].distance(g) for i in tree.query(g.buffer(r))] + [r])
lane_d = lambda g, r=60: near(LANE, LANES, g, r); shell_d = lambda g, r=40: near(SHELL, shells, g, r)
def hits(tree, g, pad=0):
    b = g.buffer(pad); c = b.centroid; r = max(math.dist((c.x, c.y), q) for q in b.exterior.coords); k = tree.query_ball_point((c.x, c.y), r); return int(sh.contains_xy(b, *tree.data[k].T).sum()) if k else 0
def clear_of_mine(g, gap): return all(g.distance(q) >= gap for _, q, _, _ in placed)
def grid_in(g, step=1.): x0, y0, x1, y1 = g.bounds; p = np.array([(x, y) for x in np.arange(x0, x1 + step, step) for y in np.arange(y0, y1 + step, step)]); return np.vstack([p[sh.contains_xy(g, *p.T)], np.array(g.exterior.coords)[:-1]])


# ---------------------------------------------------------------- ferry lanes: closed loops, same numbers as in YaletownDuetTransit.cpp (written by ferry_lanes below)
from water_lanes import LOOPS                                                             # {name: (points in metres, half width in metres)}
FERRY = {k: sh.Polygon(p).exterior for k, (p, w) in LOOPS.items()}
def water_ok(g, why=None, lane=12, gap=.3, ferry=1.5):
    """really on one of the -8.2 m water sheets, nothing solid in or over it, clear of bridges' edges, buildings and the ferries"""
    t = [('off the water', not SHEETS.contains(g.buffer(.5))), ('ground under it', (GROUND.z(grid_in(g.buffer(1.))) > WATER - .3).any()), ('something solid', hits(WET, g, 1.)), ('building', shell_d(g, 4) < 2.5), ('road above', lane_d(g, 30) < lane), ('ferry lane', any(FERRY[k].distance(g) < LOOPS[k][1] + ferry for k in FERRY)), ('own piece', not clear_of_mine(g, gap))]
    bad = [n for n, x in t if x]
    if why is not None: why.update(bad)
    return not bad
CORE = sh.box(-175 - 34, -285 - 34, 255 + 34, 85 + 34)                                     # Mainland and Hamilton with everything facing them
BCP = sh.box(626, -349, 857, -131).buffer(25); BRICK = sh.unary_union([LANES[i].buffer(18) for i, l in enumerate([l for l in game['lanes'] if len(l['pts']) > 1]) if l['street'] in ('Water St', 'Trounce Alley')])
def others():
    """what the other agents have placed so far: people 45 cm round, plants by their size, trees 70 cm"""
    out = []
    for f in ('people', 'plants'):
        if not (OUT / f'{f}.json').exists(): say(f, 'not placed yet'); continue
        for k, v in load(OUT / f'{f}.json')['pieces'].items(): r = .45 if f == 'people' else 1.1 if any(w in k for w in ('Hedge', 'Shrub', 'Fern', 'Ivy', 'Ground', 'Planter')) else .7; out += [(q[0] / 100, q[1] / 100, r) for q in v]
    return np.array(out or [(1e6, 1e6, 0)])
OTHER = others(); OTREE = cKDTree(OTHER[:, :2]); say('pieces of the other agents', len(OTHER))
def near_other(g): c = g.centroid; return any(g.distance(sh.Point(OTHER[i, :2])) < OTHER[i, 2] for i in OTREE.query_ball_point((c.x, c.y), 9))
def land_ok(g, flat, why=None, curb=5.95, wall=1.25, gap=.5, low=.3, surf=None):
    p = grid_in(g, .7); z = (surf or GROUND).z(p); t = [('off the ground', not np.isfinite(z).all()), ('slope', not np.isfinite(z).all() or np.ptp(z) > flat), ('under water', (z < WATER + .5).any()), ('road', lane_d(g, 20) < curb), ('wall', shell_d(g, 8) < wall), ('thing in the way', hits(LOW, g, low)), ('protected', g.intersects(CORE) or g.intersects(BCP) or g.intersects(BRICK)), ('own piece', not clear_of_mine(g, gap)), ('person or plant', near_other(g))]
    bad = [n for n, x in t if x]
    if why is not None: why.update(bad)
    return not bad
def ground_at(g): z = GROUND.z(grid_in(g, .7)); return float(np.median(z))
unit = lambda a: np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]); ang = lambda v: math.degrees(math.atan2(v[1], v[0]))
FACE = lambda out: ang(out) - 90                                                           # yaw that points local +Y (the front) along "out"


# ---------------------------------------------------------------- the shore: edge of the city ground, 42-44 m from the streets
SHORE = OUT / '_water_shore.npz'
if not SHORE.exists():
    P = sh.polygons(T[KIND == 0][:, :, :2]); land = max(sh.get_parts(sh.unary_union(P[sh.area(P) > 1e-6], grid_size=.01)), key=lambda p: p.area); np.savez(SHORE, xy=np.array(land.exterior.coords)); say('shore written')
LAND = sh.Polygon(np.load(SHORE)['xy'])
def along(inset, step):
    """points along the shore, moved inland: (xy, outward direction, distance along)"""
    line = LAND.buffer(-inset).simplify(.8); line = max(sh.get_parts(line), key=lambda p: p.area).exterior; s = np.arange(0, line.length - 1, step); p = np.array([line.interpolate(a).coords[0] for a in s]); a = np.array([line.interpolate(max(0, x - 2)).coords[0] for x in s]); b = np.array([line.interpolate(min(line.length, x + 2)).coords[0] for x in s])
    u = b - a; u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]; n = np.c_[u[:, 1], -u[:, 0]]; n[sh.contains_xy(LAND.buffer(-inset), *(p + n * .5).T)] *= -1; return p, n, s
EP, EN, ES = along(.3, 2.); ok = sh.contains_xy(SHEETS, *(EP + EN * 3).T); EP, EN = EP[ok], EN[ok]; EZ = BASE.z(EP); say('shore points on the water', len(EP))


# ---------------------------------------------------------------- docks and boats
DECK = WATER + .5; GANG = []
def gangway(p, u, z0, where, dry=False):
    """from the ground at p down to a float: returns where the first float starts"""
    drop = z0 - DECK; s = 1. if drop < 4.2 else 1.35; th = 0.
    for _ in range(30): th = math.asin(min(.9, max(-.9, (drop + .2 * s * (1 - math.cos(th))) / (9.93 * s))))
    c, q = math.cos(th), math.sin(th); mid = p + u * (4.93 * s * c - .2 * s * q); z = z0 + .2 * s - 4.93 * s * q - .2 * s * c; end = 9.93 * s * c - .2 * s * q - 1.2
    if dry: return end, math.degrees(th)
    GANG.append((where, np.array(p, float), np.array(u, float), z0, th, end, s))
    n = 'SM_Dock_Gangway_01'
    if abs(th) < math.radians(1.5): put(n, *mid, DECK, ang(u), 'B8BABC', s=s, where=where)
    else:
        tilted[n].append([round(mid[0] * 100, 1), round(mid[1] * 100, 1), round(z * 100, 1), round(ang(u), 1), s, *lin('B8BABC'), 1, 1, 1, 0, 1, round(-math.degrees(th), 2)]); placed.append((n + '*', foot(n, *mid, ang(u), s), where, z))
    return end, math.degrees(th)
def dock_plan(a, u, n, fingers=(), sides=(1, -1)):
    """floats of a straight dock from a along u; every second joint carries one finger on each side"""
    v = np.array([-u[1], u[0]]); f = [(a + u * (3 + 6 * i), ang(u)) for i in range(n)]; g = [(a + u * (6 + 12 * j) + v * k * 4.2, ang(u) + 90, j, k) for j in fingers for k in sides]; return f, g, v
def dock_ok(a, u, n, fingers=(), sides=(1, -1), why=None, lane=12):
    f, g, v = dock_plan(a, u, n, fingers, sides); F = 'SM_Dock_FloatSection_01'
    return all(water_ok(foot(F, *p, y), why, lane=lane, gap=1.) for p, y in f) and all(water_ok(foot(F, *p, y), why, lane=lane, gap=1.) for p, y, *_ in g)
def dock(a, u, n, where, fingers=(), sides=(1, -1), fill=.86, sail=.6):
    f, g, v = dock_plan(a, u, n, fingers, sides); col = R.choice(WOOD); F = 'SM_Dock_FloatSection_01'
    for p, y in f: put(F, *p, WATER, y, col, where=where)
    for p, y, *_ in g: put(F, *p, WATER, y, col, where=where)
    boats = 0
    for p, y, j, k in g:
        for e in (1, -1):
            if R.random() > fill: continue
            m = 'SM_Boat_Sailboat_01' if R.random() < sail else 'SM_Boat_Motorboat_01'; L, H = BOX[m][1], BOX[m][3]; q = a + u * (6 + 12 * j + e * (1.2 + .4 + H)) + v * k * (1.2 + .45 + L); yaw = ang(v * k) + (0 if R.random() < .6 else 180) + R.uniform(-1.5, 1.5); b = foot(m, *q, yaw)
            if water_ok(b, gap=.12): put(m, *q, WATER, yaw, R.choice(HULL), where=where); boats += 1
        if j % 2 == 0:
            q = a + u * (6 + 12 * j) + v * k * 8.0; b = foot('SM_Dock_PilingGroup_01', *q, ang(u))
            if water_ok(b, gap=.02): put('SM_Dock_PilingGroup_01', *q, WATER, ang(u) + 90 * R.randrange(4), where=where)
    q = a + u * (6 * n + .85); b = foot('SM_Dock_PilingGroup_01', *q, ang(u))
    if water_ok(b, gap=.02): put('SM_Dock_PilingGroup_01', *q, WATER, ang(u) + 90 * R.randrange(4), where=where)
    return boats
def marina(where, zone, n, sail=.6, turn=(0, 10, -10, 20, -20, 30, -30, 45, -45), fingers=None, sides=(1, -1)):
    """tries every shore point in the zone and keeps the one with a gentle gangway and a street close by"""
    fingers = range(n // 2) if fingers is None else fingers; best = None; why = Counter(); x0, y0, x1, y1 = zone
    for i in np.nonzero((EP[:, 0] > x0) & (EP[:, 0] < x1) & (EP[:, 1] > y0) & (EP[:, 1] < y1) & (EZ > -7.95) & (EZ < -2.1))[0]:
        if shell_d(sh.Point(EP[i]), 6) < 4: continue
        for t in turn:
            u = unit(ang(EN[i]) + t); end, th = gangway(EP[i], u, EZ[i], where, True); cost = abs(t) * .2 + max(0, th - 8) * .8 + .1 * lane_d(sh.Point(EP[i]), 120)
            if (best is None or cost < best[0]) and dock_ok(EP[i] + u * end, u, n, fingers, sides, why): best = (cost, i, u, end, th)
    if best is None: skipped.append(f'{where}: no free water ({dict(why.most_common(3))})'); return None
    _, i, u, end, th = best; gangway(EP[i], u, EZ[i], where); b = dock(EP[i] + u * end, u, n, where, fingers, sides, sail=sail); say(where, 'dock at', EP[i].round(), 'shore', round(float(EZ[i]), 1), 'gangway', round(th), 'deg, boats', b); return EP[i] + u * end, u

def landing(x, y, yaw, where, roof='3F6A9C'): put('SM_Dock_FerryDock_01', x, y, WATER, yaw, roof, where=where)
gi = lambda a, b: np.array([-941.6, 218.]) + a * unit(-18) + b * unit(72)                  # Granville Island market: its own axes, see granville_island29.py
# ferry landings beside the stops in water_lanes.py, each tied to the shore
FLOAT, PILE = 'SM_Dock_FloatSection_01', 'SM_Dock_PilingGroup_01'
def walk(p, u, z0, n, where, roof):
    """gangway from the edge p out along u, n floats, two floats across, and the landing on their far side, 6 m to the left of the way out"""
    ax = unit(FACE(u)); end, th = gangway(p, u, z0, where); b = end + 6 * n
    for i in range(n): put(FLOAT, *(p + u * (end + 6 * i + 3)), WATER, ang(u), WOOD[0], where=where)
    for k in (-3, 3): put(FLOAT, *(p + u * (b + 1.2) + ax * k), WATER, ang(ax), WOOD[0], where=where)
    for q in (ax * 6.85 + u * (b + 1.2), -ax * 12.0 + u * (b + 4.4)): put(PILE, *(p + q), WATER, ang(ax), where=where)
    c = p + u * (b + 4.4) - ax * 6; landing(*c, FACE(u), where, roof); say(where, 'gangway', round(th), 'deg, landing', c.round(1), 'boat side', (p + u * (b + 6.4)).round(1)); return c
walk(gi(15, -71), -unit(72), -2.7, 0, 'Granville Island ferry stop', '3F6A9C')            # from the market boardwalk, between two lamp posts
walk(np.array([975., -1178.1]), np.array([0., -1.]), float(BASE.z([(975., -1178.)])[0]), 1, 'SeaBus landing', 'B3B0A8')     # from the shore beside the real SeaBus terminal
# Science World: the west rim of the deck is a closed glowing band, so the gangway leaves the south side and two floats lead west
end, th = gangway(np.array([1279., 143.2]), np.array([0., 1.]), -5.4, 'Science World ferry stop'); y = 143.2 + end + 1.2; say('Science World gangway', round(th), 'deg, floats at y', round(y, 2))
for x in (1272.5, 1278.5): put(FLOAT, x, y, WATER, 0, WOOD[0], where='Science World ferry stop')
put(PILE, 1282.35, y, WATER, 0, where='Science World ferry stop'); landing(1267.5, y - 3.1, 90, 'Science World ferry stop')
from water_lanes import STOPS
def beside(loop, stop, side, off, where, roof='3F6A9C', yaw=None):
    """a landing alongside the boat where it stops; side 1 = right of the way it is heading"""
    l = FERRY[loop]; e = STOPS[loop][stop]; q0, q1 = (np.array(l.interpolate((e + k) % l.length).coords[0]) for k in (-3, 3)); h = (q1 - q0) / np.hypot(*(q1 - q0)); v = np.array([-h[1], h[0]]) * side; c = (q0 + q1) / 2 + v * off; landing(*c, FACE(-v) if yaw is None else yaw, where, roof); return c, v
W_DOCK, _ = beside('Creek_A', 0, -1, 2.7 + .8 + 2.0, 'Yaletown ferry stop west', yaw=-90); E_DOCK, _ = beside('Creek_B', 1, 1, 2.7 + .8 + 2.0, 'Yaletown ferry stop east', yaw=90)
# Yaletown: walkway from the shore to the west ferry stop, boats along its first part
def straight(where, hinge_x=None, hinge_y=None, u=None, stop=None, fingers=(), sides=(1, -1), pick=None):
    i = int(np.argmin(np.hypot(*(EP - pick).T))); cut = LAND.exterior.intersection(sh.LineString([(pick[0], EP[i][1] - 6), (pick[0], EP[i][1] + 6)])); p = np.array([pick[0], max(q.y for q in sh.get_parts(cut)) - .15]); z0 = float(BASE.z([p - u * .1])[0]); end, th = gangway(p, u, z0, where, True); a = p + u * end; n = max(1, math.ceil((stop + EP[i][1] - p[1] - end - .01) / 6)) if stop else 1; why = Counter()
    if not dock_ok(a, u, n, fingers, sides, why): say(where, 'blocked', dict(why))
    gangway(p, u, z0, where); say(where, 'gangway', round(th), 'deg, sections', n, 'boats', dock(a, u, n, where, fingers, sides))
x = W_DOCK[0] - 3.22; i = int(np.argmin(np.abs(EP[:, 0] - x) + (np.abs(EP[:, 1] - 192) > 25) * 1e3)); straight('Quayside marina', u=np.array([0., 1.]), stop=W_DOCK[1] - EP[i][1], fingers=range(0, 6), pick=np.array([x, EP[i][1]]))
x = E_DOCK[0] + 3.22; i = int(np.argmin(np.abs(EP[:, 0] - x) + (np.abs(EP[:, 1] - 201) > 12) * 1e3)); straight('Yaletown east dock', u=np.array([0., 1.]), stop=E_DOCK[1] - EP[i][1], fingers=range(1, 4), sides=(-1,), pick=np.array([x, EP[i][1]]))
marina('Marinaside', (185, 140, 500, 200), 8)
u = -unit(72); a = gi(-48, -71); end, th = gangway(a, u, -2.7, 'Granville Island docks'); say('Granville Island docks', round(th), 'deg, boats', dock(a + u * end, u, 8, 'Granville Island docks', range(4), sail=.5), 'fits', dock_ok(a + u * end, u, 8, range(4)) or 'checked again below')
def offshore(where, spots, u, n, fingers, sail=.7):
    for a in spots:
        if dock_ok(np.array(a, float), np.array(u, float), n, fingers): say(where, a, 'boats', dock(np.array(a, float), np.array(u, float), n, where, fingers, sail=sail)); return
    skipped.append(f'{where}: no free water')
offshore('Heather and Stamps', [(x, y) for y in (548, 540, 530, 520) for x in (300, 280, 385, 360, 250)], (0, -1), 8, range(4))
marina('Coal Harbour west', (-1075, -2290, -900, -2190), 8); marina('Coal Harbour east', (-860, -2160, -560, -2060), 8); marina('Coal Harbour, old marina place', (-500, -2000, -180, -1780), 8, sail=.7)
b = marina('Seaplane dock', (-1000, -2230, -860, -2070), 5, fingers=()) or marina('Seaplane dock', (-620, -2150, -430, -1930), 5, fingers=())
if b:
    a, u = b; v = np.array([-u[1], u[0]]); P = 'SM_Transport_Floatplane_01'
    for k, s in ((1, 8.5), (-1, 22.)):
        for q in [a + u * (s + e) + v * k * 3.1 for e in (0, 3, -3, 6)]:
            yaw = FACE(u * R.choice((1, -1))); wing, hull = foot(P, *q, yaw), foot('SM_Boat_Sailboat_01', *q, ang(u))
            if water_ok(wing, gap=-1) and all(wing.distance(g) > .4 or n == 'SM_Dock_FloatSection_01' or n.startswith('SM_Dock_Gang') for n, g, _, _ in placed): put(P, *q, WATER, yaw, R.choice(('E8C52A', 'EDEDE8')), lights=0, where='Seaplane dock'); break
def anchored(where, spots, gap=28):
    """boats at anchor all lie into the same light wind"""
    n = 0
    for x, y in spots:
        for _ in range(12):
            q = (x + R.uniform(-12, 12), y + R.uniform(-12, 12)); yaw = 205 + R.uniform(-14, 14); g = foot('SM_Boat_Sailboat_01', *q, yaw)
            if water_ok(g, lane=25, ferry=9) and all(o.distance(g) > gap for m, o, w, _ in placed if w == where) and clear_of_mine(g, 14): put('SM_Boat_Sailboat_01', *q, WATER, yaw, R.choice(HULL), where=where); n += 1; break
    say(where, 'at anchor', n)
anchored('English Bay', [(-1600, -1020), (-1555, -930), (-1500, -850), (-1440, -790), (-1390, -720), (-1330, -640), (-1650, -1090), (-1270, -540), (-1215, -455)]); anchored('False Creek', [(-600, 330), (330, 300), (400, 345), (270, 345), (640, 250), (900, 150)])


# ---------------------------------------------------------------- the seawall
RAIL = 'SM_Seawall_RailSection_01'; OLD = cKDTree(Z['rail'][:, :2])
def rails(where, zone, most):
    line = LAND.buffer(-.9).simplify(.5); line = max(sh.get_parts(line), key=lambda p: p.area).exterior; x0, y0, x1, y1 = zone; s = 0.; n = 0; last = None; P = lambda a: np.array(line.interpolate(a % line.length).coords[0])
    while s < line.length and n < most:
        a = P(s)
        if not (x0 < a[0] < x1 and y0 < a[1] < y1): s += 3; last = None; continue
        t = s + 3.                                                                        # next post exactly one tile away in a straight line
        for _ in range(6): t += 3. - np.hypot(*(P(t) - a))
        b = P(t); m = (a + b) / 2; u = (b - a) / np.hypot(*(b - a)); out = np.array([u[1], -u[0]]); out = -out if LAND.contains(sh.Point(m + out * 1.5)) else out; g = foot(RAIL, *m, FACE(-out)); z = BASE.z([a, m, b]); e = m + out * 3
        good = np.isfinite(z).all() and SHEETS.contains(sh.Point(e)) and z.min() > WATER + 1.2 and np.ptp(z) < .3 and OLD.query(m)[0] > 12 and shell_d(g, 6) > 1.5 and not hits(LOW, g, .3) and not near_other(g) and all(o.distance(g) > .9 for k, o, _, _ in placed if k.startswith('SM_Dock_Gangway'))
        if good: put(RAIL, *m, float(z.min()) if np.ptp(z) < .06 else float(z.mean()) - .02, FACE(-out), '2E3033', where=where); n += 1
        s = t
    say('rail', where, n)
rails('Marinaside', (185, 100, 515, 215), 105); rails('Quayside', (-215, 150, -60, 260), 60); rails('Coal Harbour', (-1075, -2290, -850, -2150), 75)
def spaced(name, where_of, inset, step, turn, tint, flat, keep=None, most=99, gap=.5, lights=1, tries=(0, 6, -6, 12, -12, 20, -20)):
    """one piece about every "step" metres along the shore, "inset" metres inland"""
    p, n, s = along(inset, 2.); on = sh.contains_xy(SHEETS, *(p + n * (inset + 3)).T); last = -1e9; k = 0
    for i in range(len(p)):
        if s[i] - last < step or not on[i] or k >= most or (keep and not keep(*p[i])): continue
        g = foot(name, *p[i], turn(n[i])); z = GROUND.z(p[i][None])[0]
        if z > WATER + 1 and land_ok(g, flat, gap=gap): put(name, *p[i], ground_at(g), turn(n[i]), tint() if callable(tint) else tint, lights=lights, where=where_of(*p[i])); last = s[i]; k += 1
    say(name, k)
def place_of(x, y):
    for n, b in (('English Bay', (-1700, -1400, -1400, -860)), ('Sunset Beach', (-1400, -900, -1000, -300)), ('Granville slopes', (-1000, -300, -500, 300)), ('Yaletown', (-500, 90, 170, 500)), ('Marinaside', (170, 90, 560, 300)), ('East False Creek', (560, -400, 1600, 300)), ('Coal Harbour', (-1500, -2400, -100, -1700)), ('Central waterfront', (-100, -1900, 800, -1300)), ('Gastown shore', (800, -1300, 1700, -900))):
        if b[0] <= x < b[2] and b[1] <= y < b[3]: return n
    return 'Stanley Park' if y < -1750 else 'City'
inland = lambda n: FACE(-n)
spaced('SM_Seawall_LifeRingPost_01', place_of, 1.7, 150, inland, lambda: R.choice(('E2561B', 'E2561B', 'C8281E')), .25)
def nearest(name, target, turn, flat, r=60, where='', tint='FFFFFF', step=3., lights=1, gap=.6, need=None, curb=5.95, low=.3):
    """the free, flat spot closest to a wanted place"""
    n = int(r / step); c = sorted(((i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1)), key=lambda q: math.hypot(*q)); why = Counter()
    for dx, dy in c:
        q = (target[0] + dx, target[1] + dy); yaw = turn(q) if callable(turn) else turn; g = foot(name, *q, yaw)
        if (need is None or need(q)) and land_ok(g, flat, why, gap=gap, curb=curb, low=low): put(name, *q, ground_at(g), yaw, tint, lights=lights, where=where); return q, yaw
    skipped.append(f'{name} at {where}: {dict(why.most_common(3))}'); return None
def to_shore(q): i = int(np.argmin(np.hypot(*(EP - q).T))); return EN[i]
FLAT = [i for i, l in enumerate(LANES) if (lambda r, m: np.isfinite(m) and abs(r - m) < 1.2)(np.asarray([x for x in game['lanes'] if len(x['pts']) > 1][i]['pts'], float)[len(l.coords) // 2, 2] / 100, GROUND.z([l.coords[len(l.coords) // 2]])[0])]     # streets on the ground, not bridges
FTREE = sh.STRtree([LANES[i] for i in FLAT])
def lane_at(q):
    k = FTREE.query_nearest(sh.Point(q)); l = LANES[FLAT[int(np.atleast_1d(k)[0])]]; s = l.project(sh.Point(q)); a, b = (np.array(l.interpolate(min(l.length, max(0, s + e))).coords[0]) for e in (-2, 2)); u = (b - a) / max(1e-6, np.hypot(*(b - a))); return np.array(l.interpolate(s).coords[0]), u, l.distance(sh.Point(q))
# the way from the street
off_road = lambda q: unit(ang(np.array(q) - lane_at(q)[0]))
# viewing binoculars look out over the water
for where, q, out in (('Canada Place', (590, -1512), None), ('Coal Harbour', (-917, -2203), None), ('Coal Harbour', (-440, -1946), None), ('English Bay', (-1536, -1190), None), ('English Bay', (-1484, -962), None), ('Sunset Beach', (-1285, -742), None), ('Marinaside', (420, 182), None),
                      ('Brockton Point', (352, -2880), 'road'), ('Prospect Point', (-1530, -4200), (0, -1)), ('Second Beach', (-2620, -2790), 'road'), ('Third Beach', (-2500, -3420), 'road')):
    turn = (lambda q: inland(to_shore(q))) if out is None else (lambda q: inland(off_road(q))) if out == 'road' else inland(np.array(out, float))
    nearest('SM_Park_ViewingBinoculars_01', q, turn, .2, where=where, tint=R.choice(('1F4A33', '1F4A33', '1E4E79')), step=2., r=70, need=(lambda q: LAND.boundary.distance(sh.Point(q)) < 5) if out is None else (lambda q: 6.5 < lane_at(q)[2] < 16), low=.6)
# picnic tables on the grass between road and water, and people at some of them (seat height 45 cm in both files)
tables = []
for where, q, k in (('Sunset Beach', (-1190, -640), 4), ('Sunset Beach', (-1085, -470), 3), ('English Bay', (-1510, -1130), 3), ('Marinaside', (300, 135), 3), ('Marinaside', (450, 165), 2), ('Coal Harbour', (-1000, -2195), 3), ('Coal Harbour', (-1230, -2125), 2), ('Second Beach', (-2560, -2760), 3), ('Brockton Point', (330, -2850), 2)):
    for i in range(k):
        t = nearest('SM_Park_PicnicTable_01', (q[0] + R.uniform(-9, 9), q[1] + R.uniform(-9, 9)), R.uniform(0, 180), .16, where=where, tint=R.choice(('8C6A4E', '8F8B83')), gap=3.2, r=45, curb=11, low=.8)
        if t: tables.append((t, where))
COAT = ['4B4F55', '5A2E35', '2E4A3C', '7A6A4F', '27374D']; LEG = ['36435A', '2F3033', '4A443C']; seated = 0
for i, ((q, yaw), where) in enumerate(tables):
    if i % 5 in (1, 3): continue
    for seat, side in R.sample([(-.42, 1), (.42, 1), (-.42, -1), (.42, -1)], R.choice((1, 2, 2, 3))):
        p = np.array([seat, side * .655]) @ rot(yaw) + q; n = R.choice(('SM_Ped_SeatedBenchM_01', 'SM_Ped_SeatedBenchF_01')); put(n, *p, placed_z := [z for m, g, _, z in placed if m == 'SM_Park_PicnicTable_01' and g.contains(sh.Point(p))][0], FACE(np.array([0, -side]) @ rot(yaw)), R.choice(COAT), R.choice(LEG), where=where); seated += 1
say('tables', len(tables), 'people', seated)
for where, q in (('English Bay', (-1528, -1165)), ('English Bay', (-1480, -965)), ('Sunset Beach', (-1130, -520)), ('Marinaside', (230, 165)), ('Yaletown', (-190, 190)), ('Coal Harbour', (-930, -2195)), ('Second Beach', (-2600, -2740)), ('Coal Harbour', (-745, -2125))):
    nearest('SM_Park_KayakRack_01', q, lambda q: inland(to_shore(q)), .3, where=where, tint=R.choice(('E0622A', '9CC53B', 'C8312B', 'E9B92E')), r=60, curb=9, need=(lambda q: LAND.boundary.distance(sh.Point(q)) < 12) if 'Second' not in where else None, low=.5)
# driftwood: on the sand of English Bay, on the low shore of Sunset Beach, where the park meets the water at Second and Third Beach
SAND = Surface([3]); LOG = 'SM_Park_DriftwoodLogs_01'; n = 0
def log(q, yaw, where, flat, s=1.):
    g = foot(LOG, *q, yaw, s); z = GROUND.z(grid_in(g, 1.))
    if np.isfinite(z).all() and np.ptp(z) < flat and z.min() > WATER + .15 and lane_d(g, 20) > 9 and shell_d(g, 8) > 2 and not hits(LOW, g, .3) and clear_of_mine(g, 4) and not near_other(g): put(LOG, *q, float(np.percentile(z, 35)), yaw, s=s, where=where); return 1
    return 0
c = np.array([(x, y) for x in np.arange(-1665, -1475, 5.) for y in np.arange(-1365, -1095, 5.)]); zs, zb = SAND.z(c), BASE.z(c); c = c[np.isfinite(zs) & (zs > WATER + .35) & ~np.isfinite(zb)]; R.shuffle(c := c.tolist()); sand_n = 0
for q in c:
    if sand_n >= 11: break
    if all(math.dist(q, p[1].centroid.coords[0]) > 20 for p in placed if p[0] == LOG): sand_n += log(q, -56 + R.uniform(-25, 25) + R.choice((0, 180)), 'English Bay', .5)
S2 = Surface([2]); found = Counter({'English Bay': sand_n})
for where, x0, y0, x1, y1, most in (('Sunset Beach', -1230, -660, -1060, -400, 5), ('Second Beach', -2720, -2860, -2350, -2520, 5), ('Third Beach', -2560, -3650, -2300, -3150, 4), ('Stanley Park, English Bay side', -2150, -2450, -1880, -1950, 5)):
    c = [(x, y) for x in np.arange(x0, x1, 4.) for y in np.arange(y0, y1, 4.)]; R.shuffle(c)
    for q in c:
        if found[where] >= most: break
        if where == 'Sunset Beach':
            if not (LAND.contains(sh.Point(q)) and LAND.boundary.distance(sh.Point(q)) < 9): continue
            yaw = ang(to_shore(q)) + 90
        else:
            z = S2.z([q])[0]
            if not (WATER + .3 < z < WATER + 3.6): continue
            yaw = ang(lane_at(q)[1])
        if all(math.dist(q, p[1].centroid.coords[0]) > 16 for p in placed if p[0] == LOG): found[where] += log(q, yaw + R.uniform(-12, 12), where, .75, .7 if 'Beach' in where and where != 'Sunset Beach' else 1.)
say('driftwood', dict(found))
# park signs beside the street, facing along it
for where, q in (('Stanley Park, Georgia entrance', (-1085, -2215)), ('Stanley Park, Beach entrance', (-1880, -1990)), ('English Bay', (-1500, -1200)), ('Sunset Beach', (-1215, -690)), ('Second Beach', (-2590, -2740)), ('Prospect Point', (-1500, -4170)), ('Marinaside', (400, 145)), ('Coal Harbour', (-950, -2165)), ('Brockton Point', (330, -2860))):
    nearest('SM_Park_Sign_01', q, lambda q: FACE(lane_at(q)[1]), .3, where=where, tint=R.choice(('9E9A8F', 'B5A88E')), r=70, step=2., curb=6.2, need=lambda q: 7.9 < lane_at(q)[2] < 13, low=.5)


# ---------------------------------------------------------------- bike racks
RACK = 'SM_Park_BikeRack_01'; BIKE = ('2E736B', 'D9CFB4', 'A8322D', '8A9E7E'); area = [b['area'] for b in load(ROOT / 'Tools/Gfx/variety/buildings49.json')['buildings']]; ctr = cKDTree([s.centroid.coords[0] for s in shells]); want = Counter(core=13, yaletown=9, westend=9, robson=3, gastown=3, granville=2, coal=1); why = Counter(); cand = []
def crossing(p, own): return min([l.distance(p) for i in LANE.query(p.buffer(30)) for l in [LANES[i]] if i != own and l.distance(LANES[own]) < 3 and abs(np.cross(*[(lambda a, b: (np.array(b) - a) / max(1e-6, math.dist(a, b)))(k.coords[0], k.coords[-1]) for k in (l, LANES[own])])) > .35] + [30])
np.cross = lambda a, b: a[0] * b[1] - a[1] * b[0]
for i, l in enumerate(LANES):
    if l.length < 45: continue
    for s in np.arange(18, l.length - 18, 6.):
        a, b = (np.array(l.interpolate(s + e).coords[0]) for e in (-1.7, 1.7)); u = (b - a) / np.hypot(*(b - a)); v = np.array([-u[1], u[0]])
        for k in (1, -1): cand.append((i, (a + b) / 2 + v * k * 6.9, FACE(v * k), v * k))
R.shuffle(cand); got = []; got_area = Counter()
for i, p, yaw, out in cand:
    if sum(got_area.values()) >= 40: break
    ar = area[ctr.query(p)[1]]
    if got_area[ar] >= want[ar] or any(math.dist(p, q) < 85 for q in got): continue
    g = foot(RACK, *p, yaw); back = sh.LineString([p + out * 1.2 - 2 * unit(yaw), p + out * 1.2 + 2 * unit(yaw)]).buffer(1e-3); walk = sh.Polygon([p + out * d + unit(yaw) * e for d, e in ((.9, -3), (.9, 3), (3.1, 3), (3.1, -3))])
    if not land_ok(g, .14, why, low=.45): continue
    if shell_d(walk, 4) < .3 or hits(LOW, walk): why['no room to walk behind'] += 1; continue
    if WALK.z([p + out * .4])[0] < -100: why['no sidewalk'] += 1; continue
    if crossing(sh.Point(p), i) < 13: why['near a crossing'] += 1; continue
    put(RACK, *p, ground_at(g), yaw, R.choice(BIKE), where=ar); got.append(p); got_area[ar] += 1
say('street bike racks', dict(got_area), dict(why.most_common(6)))
for where, q in (('English Bay', (-1512, -1080)), ('English Bay', (-1500, -1240)), ('Sunset Beach', (-1200, -660)), ('Sunset Beach', (-1070, -450)), ('Marinaside', (330, 140)), ('Quayside', (-160, 175)), ('Coal Harbour', (-900, -2180)), ('Coal Harbour', (-770, -2115)), ('Second Beach', (-2570, -2720))):
    nearest(RACK, q, lambda q: FACE(lane_at(q)[1]) + 90, .2, where=where, tint=R.choice(BIKE), r=60, step=2., curb=7.5, low=.5)


# ---------------------------------------------------------------- station entrances
ST = 'SM_Transport_StationEntrance_01'; why = {}
for where, q, r in (('Stadium-Chinatown', (955, -475), 110), ('Main Street-Science World', (1576, 160), 100), ('Burrard', (157, -1242), 120), ('Granville', (434, -975), 70), ('Waterfront', (754, -1264), 100), ('Vancouver City Centre', (252, -875), 120), ('Yaletown-Roundhouse', (19, 4), 100)):
    w = Counter(); best = None
    for dx in np.arange(-r, r + 1, 3.):
        for dy in np.arange(-r, r + 1, 3.):
            p = np.array(q, float) + (dx, dy); d = math.hypot(dx, dy)
            if d > r or (best and d > best[0]): continue
            if lane_d(sh.Point(p), 60) > 45: w['far from a street'] += 1; continue
            foot_l, u, dist = lane_at(p); yaw = FACE(foot_l - p)                             # the opening looks at the street
            g = foot(ST, *p, yaw, pad=.8)
            if land_ok(g, .3, w, curb=8.6, wall=1.5, low=.0): best = (d, p, yaw, g)
    if best is None: skipped.append(f'{where} station: ' + ', '.join(f'{k} {v}' for k, v in w.most_common(4))); continue
    d, p, yaw, g = best; put(ST, *p, float(np.max(GROUND.z(grid_in(g, .7)))) - .1, yaw, 'C7CCD1', where=where + ' station'); say(where, 'station', p.round(), 'ground', round(float(GROUND.z([p])[0]), 1), 'street', [x for x in game['lanes'] if len(x['pts']) > 1][int(np.atleast_1d(LANE.query_nearest(sh.Point(p)))[0])]['street'], f'{d:.0f} m from the real place')


# ---------------------------------------------------------------- checks, made again from the written numbers
data = {'pieces': dict(pieces), 'tilted': dict(tilted), 'remove': [{'actor': 'SkylineCrown17_Marina_Pier', 'why': 'plain block piers, replaced by float docks in Coal Harbour and at Quayside'}, {'actor': 'SkylineCrown17_Marina_YachtHull', 'why': '21 block yachts, replaced by the new boats; the False Creek half stood under the land'}, {'actor': 'SkylineCrown17_Marina_YachtMast', 'why': 'masts of the same yachts'}, {'actor': 'SkylineCrown17_Marina_YachtGlow', 'why': 'lights of the same yachts'}]}
AFLOAT = ('SM_Boat', 'SM_Dock_Float', 'SM_Dock_Piling', 'SM_Dock_Ferry', 'SM_Transport_Floatplane'); rep = Counter(); worst = defaultdict(float); lo = defaultdict(lambda: 1e9); bad = []
allp = [(n, np.array(r[:2]) / 100, r[2] / 100, foot(n, r[0] / 100, r[1] / 100, r[3], r[4])) for n, v in pieces.items() for r in v]
for n, p, z, g in allp:
    if n.startswith(AFLOAT):
        rep['afloat'] += 1; gz = GROUND.z(grid_in(g, .7)); e = [w for w, x in (('height', abs(z - WATER) > .001), ('sheet', not SHEETS.contains(g)), ('ground', (gz > WATER - .05).any()), ('solid', hits(WET, g, .2)), ('building', shell_d(g, 4) < 1), ('road', lane_d(g, 20) < 8), ('ferry', any(FERRY[k].distance(g) < LOOPS[k][1] + .3 for k in FERRY))) if x]
        lo['water: building'] = min(lo['water: building'], shell_d(g, 60)); lo['water: lane'] = min(lo['water: lane'], lane_d(g, 200)); lo['water: ferry side'] = min(lo['water: ferry side'], min(FERRY[k].distance(g) - LOOPS[k][1] for k in FERRY))
    elif 'Gangway' in n: continue
    else:
        rep['ashore'] += 1; q = grid_in(g, .7); gz = GROUND.z(q); up = float((z - gz).max()); down = float((gz - z).max()); fam = n.split('_')[2]; worst[fam + ' above ground'] = max(worst[fam + ' above ground'], up); worst[fam + ' below ground'] = max(worst[fam + ' below ground'], down)
        e = [w for w, x in (('no ground', not np.isfinite(gz).all()), ('water', (gz < WATER + .1).any()), ('road', lane_d(g, 20) < 5.9), ('building', shell_d(g, 8) < 1.2), ('protected', g.intersects(CORE) or g.intersects(BCP) or g.intersects(BRICK)), ('solid', hits(LOW, g) and 'Driftwood' not in n)) if x]
        lo['land: lane'] = min(lo['land: lane'], lane_d(g, 60)); lo['land: building'] = min(lo['land: building'], shell_d(g, 40))
    if e: bad.append((n, p.round(1).tolist(), e))
# gangways: top end on something real, bottom end on a float, nothing in or under the way. Two of them start on decks that are not city ground
def deck_z(name, key, p):
    m = load(DT / name)['meshes'][key]; v = np.asarray(m['v'], float)[:, :3] / 100; t = v[np.asarray(m['t'])]; q = sh.Point(p); z = []
    for a in t:
        g = sh.Polygon(a[:, :2])
        if g.area > 1e-6 and g.distance(q) < .02: k = np.linalg.solve(np.c_[a[:, :2], np.ones(3)], a[:, 2]); z.append(k @ [p[0], p[1], 1])
    return max(z, default=float('nan'))
floats = [g for n, p, z, g in allp if n in ('SM_Dock_FloatSection_01',)]; rest = [(n, g) for n, p, z, g in allp if n != 'SM_Dock_FloatSection_01' and 'Gangway' not in n]
for w, p, u, z0, th, end, s in GANG:
    top = max([z for z in (float(GROUND.z([p])[0]), deck_z('granville_island29.json', 'GI29_Wood', p), deck_z('landmarks11.json', 'ScienceWorld_Deck', p)) if np.isfinite(z)], default=float('nan')); g = sh.LineString([p + u * 1.2, p + u * (end + 1.2)]).buffer(.67 * s, cap_style='flat'); foot_on = any(f.buffer(.05).contains(sh.Point(p + u * (end + .6))) for f in floats)
    q = np.array([p + u * a + np.array([-u[1], u[0]]) * b for a in np.arange(1.5, end + 1, .5) for b in (-.6 * s, 0, .6 * s)]); line = z0 - np.tan(th) * ((q - p) @ u); gz = GROUND.z(q); above = float(np.nanmax(np.where(np.isfinite(gz), gz - line, -9)))
    e = [k for k, x in (('hinge height', not abs(top - z0) < .35), ('no float at the end', not foot_on), ('ground in the way', above > .15), ('solid', hits(WET, g)), ('building', shell_d(g, 6) < 1), ('road', lane_d(g, 20) < 8), ('ferry', any(FERRY[k].distance(g) < LOOPS[k][1] + 1 for k in FERRY)), ('piece', [n for n, h in rest if h.distance(g) < .1])) if x]; rep['gangways'] += 1
    print(f'gangway {w}: {math.degrees(th):.0f} deg, shore {top:.2f}, hinge {z0:.2f}, building {shell_d(g, 60):.0f} m', e or 'ok')
    if e: bad.append((w, 'gangway', e))
# every landing touches a float, and every float chain reaches a gangway
hard = [('F', g) for g in floats] + [('L', g) for n, p, z, g in allp if 'FerryDock' in n]; seen = [any(g.intersects(sh.Point(p + u * (end + .6))) for _, p, u, _, _, end, _ in GANG) for _, g in hard]
for _ in range(99): seen = [a or any(b and g.distance(h) < .35 for (_, h), b in zip(hard, seen)) for (_, g), a in zip(hard, seen)]
print('landings tied to the shore', sum(a for (k, _), a in zip(hard, seen) if k == 'L'), 'of 5; floats not tied', Counter(next(w for n, h, w, _ in placed if h.equals(g)) for (k, g), a in zip(hard, seen) if not a))
tree = sh.STRtree([a[3] for a in allp]); pair = Counter()
for i, j in tree.query([a[3] for a in allp], predicate='intersects').T:
    if i < j and allp[i][3].intersection(allp[j][3]).area > .06:
        a, b = sorted((allp[i][0], allp[j][0]))
        if (a, b) == ('SM_Dock_FloatSection_01', 'SM_Transport_Floatplane_01') or ('Seated' in b and 'Picnic' in a) or ('Seated' in a and 'Picnic' in b) or (a, b) == ('SM_Dock_FloatSection_01', 'SM_Dock_Gangway_01'): continue
        pair[a, b] += 1; bad.append((a, b, allp[i][1].round(1).tolist(), round(allp[i][3].intersection(allp[j][3]).area, 2)))
TRI = {'SM_Boat_Sailboat_01': 9013, 'SM_Boat_Motorboat_01': 6436, 'SM_Dock_FloatSection_01': 1970, 'SM_Dock_Gangway_01': 3112, 'SM_Dock_PilingGroup_01': 3168, 'SM_Dock_FerryDock_01': 5178, 'SM_Transport_Floatplane_01': 10236, 'SM_Seawall_RailSection_01': 700, 'SM_Seawall_LifeRingPost_01': 2236, 'SM_Park_ViewingBinoculars_01': 2872, 'SM_Park_PicnicTable_01': 1238, 'SM_Park_KayakRack_01': 6944, 'SM_Park_BikeRack_01': 8674, 'SM_Park_DriftwoodLogs_01': 2861, 'SM_Park_Sign_01': 866, 'SM_Transport_StationEntrance_01': 9517, 'SM_Ped_SeatedBenchM_01': 4600, 'SM_Ped_SeatedBenchF_01': 4600}
print('\ncounts', {n: len(v) for n, v in sorted(pieces.items())}, 'tilted', {k: len(v) for k, v in tilted.items()}, 'all', sum(map(len, pieces.values())) + sum(map(len, tilted.values())), 'triangles at full detail', sum(TRI[n] * len(v) for n, v in pieces.items()))
by = defaultdict(Counter)
for n, g, w, z in placed: by[w][n.split('_', 1)[1].replace('_01', '')] += 1
for w, c in by.items(): print(f'  {w}: {dict(c)}')
print('checked', dict(rep)); print('worst height error m', {k: round(v, 2) for k, v in worst.items()}); print('closest m', {k: round(v, 2) for k, v in lo.items()}); print('problems', len(bad), bad[:25]); print('skipped', *skipped, sep='\n  ')


# ---------------------------------------------------------------- pictures the lead can take: car on a real lane, camera and target given from the car
def view(target, cam, what, fov=74):
    t, c = np.array(target, float), np.array(cam, float); k = min(FLAT, key=lambda i: LANES[i].distance(sh.Point(c[:2])) + (0 if LANES[i].length > 20 else 50)); l = LANES[k]; s = min(max(l.project(sh.Point(c[:2])), 3), l.length - 3); a, b = (np.array(l.interpolate(s + e).coords[0]) for e in (-1, 1)); yaw = ang(b - a); p = (a + b) / 2; raw = np.asarray([x for x in game['lanes'] if len(x['pts']) > 1][k]['pts'], float) / 100; z = float(raw[np.argmin(np.hypot(*(raw[:, :2] - p).T)), 2]); near_z = BASE.z([p])[0]; z = near_z if np.isfinite(near_z) and abs(near_z - z) < 3 else z
    f = lambda q: np.r_[rot(yaw) @ (q[:2] - p), q[2] - (z + .6)] * 100
    return [f'{p[0] * 100:.0f} {p[1] * 100:.0f} {z * 100 + 60:.0f} {yaw:.0f}', ','.join(f'{x:.0f}' for x in (*f(c), *f(t))) + f',{fov}', what]
st = [(g.centroid, w) for n, g, w, _ in placed if n == ST]; stad = next((g for g, w in st if 'Stadium' in w), None)
VIEWS = {'dquay': view((-160, 255, -7), (-128, 188, 1.5), 'Quayside marina: docks, boats, gangway, rail, west ferry stop'), 'dcoal': view((-1010, -2310, -7), (-1015, -2225, 2), 'Coal Harbour west: docks, boats, rail, floatplanes to the right'), 'dmarina': view((292, 185, -7), (330, 140, -1), 'Marinaside: rail, life ring, docks, tables'), 'dbay': view((-1590, -1200, -7), (-1500, -1165, 1), 'English Bay: sand, driftwood, sailboats at anchor'), 'dmarket': view((-985, 125, -7), (-930, 150, 1), 'Granville Island: docks and ferry stop')}
if stad is not None: g = next(g for n, g, w, _ in placed if n == ST and 'Stadium' in w); yw = [r[3] for r in pieces[ST]][0]; k = np.array([stad.x, stad.y]) + unit(yw + 90) * 17 + unit(yw) * 9; zz = GROUND.z([(stad.x, stad.y)])[0]; VIEWS['dstation'] = view((stad.x, stad.y, zz + 2.5), (*k, zz + 2.2), 'Stadium-Chinatown station entrance')
VIEWS['dgiferry'] = view((-951, 134, -7), (-925, 108, 0), 'Granville Island ferry landing: gangway from the boardwalk, floats, landing'); VIEWS['dscience'] = view((1272, 150, -7), (1245, 178, 0), 'Science World ferry landing: gangway from the south side of the deck'); VIEWS['dseabus'] = view((979, -1192, -7), (1012, -1212, 1), 'SeaBus landing on the shore south-east of the real terminal')
data['views'] = VIEWS; (OUT / 'water.json').write_text(json.dumps(data)); say('written', OUT / 'water.json'); print(json.dumps(VIEWS, indent=1))


# ---------------------------------------------------------------- top-down pictures
from PIL import Image, ImageDraw
COL = {'Boat_S': (255, 255, 255), 'Boat_M': (255, 190, 60), 'Dock_Fl': (170, 120, 70), 'Dock_G': (255, 0, 255), 'Dock_P': (60, 30, 10), 'Dock_Fe': (0, 230, 230), 'Transport_F': (255, 230, 0), 'Seawall_R': (255, 0, 0), 'Seawall_L': (255, 120, 0), 'Park_V': (0, 0, 0), 'Park_P': (150, 60, 0), 'Park_K': (255, 0, 160), 'Park_B': (0, 60, 255), 'Park_D': (250, 240, 200), 'Park_S': (0, 90, 0), 'Transport_S': (255, 0, 0), 'Ped': (0, 0, 0)}
land3 = LAND.simplify(.5)
def picture(name, x0, y0, x1, y1, k):
    im = Image.new('RGB', (int((x1 - x0) * k), int((y1 - y0) * k)), (30, 40, 100)); d = ImageDraw.Draw(im); q = lambda a: [((x - x0) * k, (y - y0) * k) for x, y in np.asarray(a)[:, :2]]; box = sh.box(x0, y0, x1, y1)
    def fill(g, c):
        for p in sh.get_parts(g.intersection(box)):
            if p.geom_type == 'Polygon' and not p.is_empty: d.polygon(q(p.exterior.coords), fill=c)
    fill(SHEETS, (90, 140, 210)); fill(land3, (120, 160, 100)); s2 = T[np.isin(KIND, (2, 3))]; m = s2.mean(1); s2 = s2[(m[:, 0] > x0) & (m[:, 0] < x1) & (m[:, 1] > y0) & (m[:, 1] < y1) & (m[:, 2] > WATER)]
    for t in s2: d.polygon(q(t), fill=(150, 170, 110) if t[:, 2].mean() > -6 else (215, 200, 140))
    for i in SHELL.query(box): fill(shells[i], (130, 90, 80))
    for i in LANE.query(box): d.line(q(LANES[i].coords), fill=(70, 70, 70), width=max(1, int(3.2 * k)))
    for v, w in LOOPS.values(): d.line(q(v + v[:1]), fill=(0, 255, 255), width=1)
    for n, g, w, _ in placed:
        if g.intersects(box): d.polygon(q(g.exterior.coords), fill=next(c for a, c in COL.items() if n[3:].startswith(a)), outline=(0, 0, 0) if k > 2.5 else None)
    im.save(OUT / f'water_{name}.png')
picture('map_creek', -1100, 60, 520, 580, 1.2); picture('map_coal', -1120, -2340, -300, -1880, 2.2); picture('map_quay', -240, 160, -50, 330, 8); picture('map_marinaside', 180, 90, 520, 230, 5); picture('map_bay', -1700, -1400, -1000, -380, 1.6); picture('map_core', -1100, -1700, 1100, 200, .9); picture('map_giferry', -1010, 85, -900, 175, 8); picture('map_science', 1235, 100, 1325, 175, 8); picture('map_seabus', 930, -1260, 1060, -1160, 8); picture('map_coalw', -1090, -2330, -880, -2170, 8)
