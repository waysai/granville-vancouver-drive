"""Street crossings for the whole city: which ones get traffic lights, who goes first at the others, new light masts and places where people cross.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/place_crossings.py   (after place_people.py)
Writes Content/Yaletown/Data/crossings.json (read by YaletownCrossings.cpp) and Saved/Gfx/duet/signals.json (masts, for layer_duet.py). Metres here, cm in the files.
Directions: Unreal is left handed, so the right hand side of a direction (x, y) is (-y, x)."""
import collections, json, math, time
from pathlib import Path
import numpy as np, shapely as sh
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial import cKDTree
ROOT = Path(__file__).resolve().parents[3]; T0 = time.time(); load = lambda p: json.loads((ROOT / p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time() - T0:5.1f}s', *a, flush=True)
BUSY = {'Granville St', 'Robson St', 'Davie St', 'W Georgia St', 'Burrard St', 'Pacific St', 'Pacific Boulevard', 'W Pender St', 'W Hastings St', 'Denman St', 'Howe St', 'Seymour St', 'Hornby St', 'Nelson St', 'Smithe St', 'Dunsmuir St', 'Thurlow St', 'Cambie St', 'Richards St', 'Homer St', 'Beach Av', 'W Cordova St', 'Beatty St', 'Expo Boulevard'}
TOP = ('W Georgia St', 'Burrard St', 'Granville St', 'Robson St', 'Davie St', 'Pacific Boulevard', 'Pacific St', 'Cambie St', 'W Hastings St', 'W Pender St', 'Howe St', 'Seymour St')
NOLIGHT = ('Viaduct', 'Bridge', 'Stanley', 'Lions', 'Island', 'Approach', 'Overlook', 'Loop', 'Alley', 'Lane', 'Mews')
LINE, CLOSE_LINE = 10.2, 8.4                    # stop line to the middle of the crossing; Robson, Granville and Davie have their bars painted closer
city = load('Content/Yaletown/Data/downtown.json'); L = city['lanes']; P = [np.asarray(l['pts'], float) / 100 for l in L]; street = [l['street'] for l in L]
unit = lambda v: v / max(1e-6, float(np.hypot(*v)))
S = [sh.LineString(np.vstack([p[0, :2] - unit(p[1, :2] - p[0, :2]) * 9, p[:, :2], p[-1, :2] + unit(p[-1, :2] - p[-2, :2]) * 9])) for p in P]; TREE = sh.STRtree(S)


def near(i, q):
    """Height and direction of lane i beside q."""
    p = P[i]; k = int(np.argmin(np.hypot(*(p[:, :2] - q).T))); return p[k, 2], unit(p[min(k + 1, len(p) - 1), :2] - p[max(k - 1, 0), :2])


# ---- crossings: where lanes of two streets meet at the same height
hits = []
for i, j in zip(*TREE.query(S, predicate='intersects')):
    if i >= j or street[i] == street[j]: continue
    for q in np.atleast_2d(sh.get_coordinates(sh.intersection(S[i], S[j]))):
        (za, a), (zb, b) = near(i, q), near(j, q)
        if abs(za - zb) < 2.2 and abs(a @ b) < .87: hits.append((*q, i, j))
hits = np.array(hits); label = fcluster(linkage(hits[:, :2], 'average'), 15, 'distance'); C = np.array([hits[label == k, :2].mean(0) for k in range(1, label.max() + 1)]); members = [sorted({int(v) for v in hits[label == k, 2:].ravel()}) for k in range(1, label.max() + 1)]
names = [{street[i] for i in m} for m in members]; heads = np.array([h['pos'] for h in city['signal_heads']]) / 100; head_axis = [h['axis'] for h in city['signal_heads']]; CT = cKDTree(C); hd, hn = CT.query(heads[:, :2]); core = {int(n) for n, d in zip(hn, hd) if d < 15}
light = [k in core or (len(names[k] & BUSY) >= 2 and not any(w in s for s in names[k] for w in NOLIGHT)) for k in range(len(C))]
rank = lambda s: TOP.index(s) if s in TOP else 50 if s in BUSY else 99
ref, z0 = [], []
for k, m in enumerate(members):
    main = min(m, key=lambda i: (rank(street[i]), i)); d = near(main, C[k])[1]
    if k in core:                              # the first district keeps the directions its lights already have
        own = [i for i in m if L[i].get('end_signal') and np.hypot(*(P[i][-1, :2] - C[k])) < 14]
        if own: d = near(own[0], C[k])[1]; d = d if L[own[0]]['signal_axis'] == 0 else np.array([-d[1], d[0]])
    ref.append(d); z0.append(float(np.median([near(i, C[k])[0] for i in m])))
axis = lambda k, d: 0 if abs(ref[k] @ d) >= .7071 else 1
group = [0 if k in core else int(round((C[k] @ np.array([.7071, .7071])) / 95)) % 4 for k in range(len(C))]      # neighbours along a street change one after the other
say('crossings', len(C), 'with lights', sum(light), 'first district', len(core))

# ---- where each lane has to stop
stops = []
for i, p in enumerate(P):
    line = sh.LineString(p[:, :2]); cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; flat = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    for k in CT.query_ball_point(p[:, :2].mean(0), line.length / 2 + 40):
        if abs(near(i, C[k])[0] - z0[k]) > 2.2: continue
        s = line.project(sh.Point(C[k])); past = 0.
        if line.distance(sh.Point(C[k])) > 6:
            past = line.length - s                                     # a lane that ends just before the middle still has to stop
            if past > .01 or line.distance(sh.Point(C[k])) > 12 or unit(C[k] - p[-1, :2]) @ unit(p[-1, :2] - p[-2, :2]) < .8: continue
            s = line.length + line.distance(sh.Point(C[k]))
        at = s - (CLOSE_LINE if street[i] in ('Robson St', 'Granville St', 'Davie St') else LINE)
        if at < 1.5: continue                                          # the lane starts here
        d = near(i, C[k])[1]; through = s < line.length - 12; major = rank(street[i]) + (0 if through else .5)
        stops.append([i, round(float(np.interp(min(at, line.length), flat, cum)) * 100), k, axis(k, d), major])
best = collections.defaultdict(lambda: [999, 999])
for _, _, k, a, r in stops: best[k][a] = min(best[k][a], r)
stops = [[i, s, k, a, 1 if best[k][a] < best[k][1 - a] - .3 else 0] for i, s, k, a, r in stops]; say('stops', len(stops), 'on', len({s[0] for s in stops}), 'lanes, at', len({s[2] for s in stops}), 'crossings')

# ---- masts and lamps at the new lights
obst = np.load(ROOT / 'Saved/Gfx/duet/people_obst.npz'); PROP, WALL = cKDTree(obst['prop'] / 10. if np.abs(obst['prop']).max() > 20000 else obst['prop'] / 10.), cKDTree(obst['wall'] / 10.)
dense = np.vstack([np.asarray(s.segmentize(2).coords) for s, n in zip(S, street) if 'SkyTrain' not in n]); LANE = cKDTree(dense)
paths = load('Content/Yaletown/Data/people_paths.json'); W = [np.asarray(w['p'], float).reshape(-1, 6) / [100, 100, 100, 1, 1, 1] for w in paths['walks']]
wp, wi, ws = [], [], []
for n, w in enumerate(W):
    c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(w[:, :3], axis=0), axis=1))]; x = np.unique(np.r_[c, np.arange(0, c[-1], .5)]); wp.append(np.c_[[np.interp(x, c, w[:, j]) for j in range(3)]].T); wi += [n] * len(x); ws.append(x)
wp = np.vstack(wp); wi = np.array(wi); ws = np.concatenate(ws); WT = cKDTree(wp[:, :2])
new = [r[:2] for f in ('people', 'plants', 'water') for n, v in load(f'Saved/Gfx/duet/{f}.json')['pieces'].items() if not any(s in n for s in ('Boat', 'Dock', 'Ivy')) for r in v]; NEW = cKDTree(np.array(new, float) / 100)
import sys; sys.path.insert(0, str(ROOT / 'Tools/Downtown')); from street_ground12 import RoadSurface
RS = RoadSurface(load('Tools/Downtown/district.json')['meshes']['Road'])


def arms(k):
    """Ways out of the crossing that have a road, as unit directions, one per side of each street."""
    out = []
    for i in members[k]:
        line = S[i]; c = sh.Point(C[k]); s = line.project(c)
        for t in (s - 20, s + 20):
            if 0 <= t <= line.length:
                q = np.asarray(line.interpolate(t).coords[0]); d = unit(q - C[k])
                if np.hypot(*(q - C[k])) > 12 and all(d @ e[0] < .8 for e in out): out.append((d, street[i]))
    return out


masts, lamps, links, bad = [], [], [], 0; ARM = {k: arms(k) for k in range(len(C)) if light[k]}
for k in ARM:
    if k in core: continue
    for a, name in ARM[k]:
        t = -a; r = np.array([-t[1], t[0]]); found = None      # t: the way the driver comes in, r: to the driver's right
        for d, w in sorted(((d, w) for d in (7.4, 8.2, 6.6, 9.2, 10.4, 5.8) for w in (6.2, 6.7, 7.3, 8.0)), key=lambda v: abs(v[0] - 7.4) + 1.3 * abs(v[1] - 6.2)):
            q = C[k] + t * d + r * w
            if LANE.query(q)[0] < 5.75 or PROP.query(q)[0] < .55 or WALL.query(q)[0] < .5 or NEW.query(q)[0] < 1.0 or WT.query(q)[0] < .6 or any(np.hypot(*(q - m)) < 1.2 for m in (np.array(x[:2]) / 100 for x in masts)): continue
            found = q; break
        if found is None: bad += 1; continue
        z = float(np.ravel(RS.z_at(found[None]))[0]); yaw = math.degrees(math.atan2(-t[0], t[1])); masts.append([round(found[0] * 100, 1), round(found[1] * 100, 1), round(z * 100, 1), round(yaw, 2), 1, 1, 1, 1, 1, 1, 1, 0, 0])
        lamps.append([*masts[-1][:4], axis(k, a), group[k]])
say('masts', len(masts), 'no room for', bad)

# ---- where people cross: at lights, straight over one street, between two walking paths
MT = cKDTree(np.array([m[:2] for m in masts]) / 100)
for k in ARM:
    for a, name in ARM[k]:
        r = np.array([-a[1], a[0]]); got = None
        for d in ((6.6, 7.4, 8.2) if name in ('Robson St', 'Granville St', 'Davie St') else (8.2, 9.0, 7.4, 6.8)):
            ends = []
            for side in (1, -1):
                q = C[k] + a * d + r * side * 5.9; dist, n = WT.query(q, k=60); ok = [(u, m) for u, m in zip(dist, n) if u < 4.5 and (wp[m, :2] - C[k] - a * d) @ r * side > 5.3]
                if not ok: break
                m = min(ok)[1]; ends.append((m, q))
            if len(ends) < 2: continue
            (m1, q1), (m2, q2) = ends; line = sh.LineString([wp[m1, :2], q1, q2, wp[m2, :2]]).segmentize(.3); s = np.asarray(line.coords)
            if abs(wp[m1, 2] - wp[m2, 2]) > 1.2 or min(MT.query(s)[0]) < .45 or min(PROP.query(s)[0]) < .3 or min(WALL.query(s)[0]) < .3: continue
            got = (m1, q1, m2, q2); break
        if not got: continue
        m1, q1, m2, q2 = got; links.append([int(wi[m1]), round(ws[m1] * 100), int(wi[m2]), round(ws[m2] * 100), *(round(v * 100) for v in (*q1, wp[m1, 2], *q2, wp[m2, 2])), k, axis(k, a)])
say('places to cross', len(links), 'at', len({l[-2] for l in links}), 'crossings')

# ---- bike routes also stop at the new lights
bikes = []
for n, b in enumerate(paths['bikes']):
    p = np.asarray(b['p'], float).reshape(-1, 3) / 100; line = sh.LineString(p[:, :2]); old = b.get('s', [])[::2]
    for k in range(len(C)):
        if not light[k] or line.distance(sh.Point(C[k])) > 7: continue
        s = line.project(sh.Point(C[k])); q = np.asarray(line.interpolate(s).coords[0]); d = unit(np.asarray(line.interpolate(min(s + 1, line.length)).coords[0]) - np.asarray(line.interpolate(max(s - 1, 0)).coords[0]))
        if s < 14 or any(abs(o / 100 - s) < 22 for o in old) or abs(np.interp(s, np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))], p[:, 2]) - z0[k]) > 2.5: continue
        bikes.append([n, round((s - LINE) * 100), axis(k, d), group[k]])
say('bike stops', len(bikes))
(ROOT / 'Content/Yaletown/Data/crossings.json').write_text(json.dumps(dict(lanes=len(L), nodes=[[round(c[0] * 100), round(c[1] * 100), round(z * 100), int(g), q, round(float(d[0]), 4), round(float(d[1]), 4)] for c, z, g, q, d in zip(C, z0, light, group, ref)], stops=stops, lamps=lamps, walks=links, bikes=bikes), separators=(',', ':')))
(ROOT / 'Saved/Gfx/duet/signals.json').write_text(json.dumps(dict(pieces={'SM_Signal_Mast': masts}, remove=[dict(actor='StreetGround12_OuterSignalPole', why='replaced by SM_Signal_Mast'), dict(actor='StreetGround12_OuterSignalGlow', why='always showed green')])))

# ---- check picture
from PIL import Image, ImageDraw
lo, hi = np.array([-1250., -1900.]), np.array([1250., 250.]); K = 1.4; im = Image.new('RGB', tuple(((hi - lo) * K).astype(int)), (25, 28, 34)); g = ImageDraw.Draw(im); px = lambda q: tuple(((np.asarray(q)[:2] - lo) * K).tolist())
for p in P: g.line([px(q) for q in p], fill=(95, 100, 110), width=2)
for k, c in enumerate(C): x, y = px(c); q = 5 if light[k] else 3; g.ellipse((x - q, y - q, x + q, y + q), fill=((255, 90, 60), (255, 170, 40), (90, 220, 90), (80, 170, 255))[group[k]] if light[k] else (170, 170, 170))
for l in links: g.line([px((l[4] / 100, l[5] / 100)), px((l[7] / 100, l[8] / 100))], fill=(255, 255, 255), width=2)
im.save(ROOT / 'Saved/Gfx/duet/crossings_map.png')
for s in ('Robson St', 'Granville St', 'Davie St', 'W Georgia St', 'Burrard St', 'Pacific St', 'Pacific Boulevard'): print(s, 'lights at', sum(light[k] for k in range(len(C)) if s in names[k]), 'of', sum(s in n for n in names))
