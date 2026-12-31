"""Construction sites on three gravel lots -> Saved/Gfx/duet/sites.json. Run after ground61.py, same uv command. Nothing has collision."""
import json, math; from pathlib import Path; import numpy as np, shapely as sh; from scipy.spatial import cKDTree
from PIL import Image; from scipy.ndimage import label
R = Path(__file__).resolve().parents[3]; O = R / 'Saved/Gfx/duet'; Z = np.load(O / '_ground61.npz'); V = Z['V'].astype(float); t = cKDTree(V[:, :2]); px = 3400 / 4096
def z(p): d, i = t.query(p, k=6); w = 1 / (d + .05) ** 2; return float((V[i, 2] * w).sum() / w.sum())
S = [(sh.make_valid(sh.Polygon(s['outline'])), s['roof']) for s in json.load(open(R / 'Tools/Downtown/shells.json')) if len(s['outline']) > 3]; tree = sh.STRtree([s[0] for s in S])
lanes = sh.MultiLineString([np.asarray(l['pts'], float)[:, :2] / 100 for l in json.load(open(R / 'Content/Yaletown/Data/downtown.json'))['lanes'] if len(l['pts']) > 1])
lab, _ = label(Z['grav']); P = {}; lin = lambda c: [round((v / 255) ** 2.2, 4) for v in c]; GREEN, YEL, WHITE, PLY = lin((40, 66, 52)), lin((237, 178, 26)), lin((220, 222, 214)), lin((237, 204, 158)); SL = {}
def put(n, p, yaw, col, zz=None): P.setdefault(f'SM_Site_{n}_01', []).append([round(p[0] * 100, 1), round(p[1] * 100, 1), round((z(p) if zz is None else zz) * 100, 1), round((yaw + 180) % 360 - 180, 1), 1, *col, *col, 0, 1])
for name, cx, cy, floors in (('Beatty', 743, -567, 4), ('Homer slope', 174, -420, 0), ('Smithe', 23, -840, 2)):
    i, j = int((cy + 2300) / px), int((cx + 1780) / px); w = lab[i - 45:i + 46, j - 45:j + 46]; w = w[w > 0]
    if not len(w): print(name, 'no gravel here'); continue
    k = np.bincount(w).argmax(); y, x = np.nonzero(lab == k); q = np.c_[x, y] * px + [-1780, -2300]; poly = sh.unary_union(sh.points(q[::3]).tolist() and sh.buffer(sh.points(q[::3]), 1.6)).buffer(-1.5)
    mr = sh.minimum_rotated_rectangle(poly); c = np.array(mr.exterior.coords); e = c[1] - c[0]; a = math.atan2(e[1], e[0]); u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); best = None
    for m in sh.get_coordinates(sh.segmentize(poly.boundary, 8)).tolist()[:0] + q[::max(1, len(q) // 250)].tolist():      # largest upright rectangle of whole 2.4 m panels around a tried centre
        for lx in range(8, 30, 2):
            for ly in range(8, 30, 2):
                if best and lx * ly <= best[0]: continue
                h = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * [lx * 1.2, ly * 1.2]; r = sh.Polygon(np.array(m) + h[:, :1] * u + h[:, 1:] * v)
                if poly.buffer(.8).contains(r) and not len(tree.query(r.buffer(1), 'intersects')): best = (lx * ly, lx, ly, np.array(m))
    if not best: print(name, 'no room'); continue
    _, lx, ly, m = best; at = lambda p, q_: m + p * u + q_ * v; hx, hy = lx * 1.2, ly * 1.2; deg = math.degrees(a); sides = [(-v, u, hy, lx, hx), (u, v, hx, ly, hy), (v, -u, hy, lx, hx), (-u, -v, hx, ly, hy)]      # outward, along, distance, panels, half length
    gate = min(range(4), key=lambda s: lanes.distance(sh.Point(m + sides[s][0] * sides[s][2])))
    for s, (o, al, d, cnt, half) in enumerate(sides):
        yaw = math.degrees(math.atan2(o[1], o[0])) - 90; mid = cnt // 2
        for g in range(cnt):
            off = -half + 1.2 + g * 2.4
            if s == gate and abs(off) < 4.9: continue          # the gate is 8.6 m wide
            put('HoardingPanel', m + o * d + al * off, yaw, GREEN)
        if s == gate: put('SiteGate', m + o * d, yaw, YEL); inward, along, gd = -o, al, d
    L, D = (hx, hy) if gate in (0, 2) else (hy, hx); A = lambda p, q_: m + along * p + inward * q_; gy = math.degrees(math.atan2(-inward[1], -inward[0])) - 90
    tower = floors and L > 16 and D > 16; f = m + inward * (D - 14) + along * (L - 14) if tower else None
    if tower: b = z(f); [put('TowerFloor', f, gy, PLY, b + 4 * n) for n in range(floors)]
    cr = A(-L + 6, D - 6); roofs = lambda ang: sum(S[i][1] > z(cr) + 40 for i in tree.query(sh.LineString([cr + np.array([math.cos(ang), math.sin(ang)]) * r for r in (-14, 52)]).buffer(2), 'intersects'))
    yaw = min(range(0, 360, 15), key=lambda g: (roofs(math.radians(g + 90)) + roofs(math.radians(g - 90)), abs((g - gy + 180) % 360 - 180))); hit = roofs(math.radians(yaw + 90)) + roofs(math.radians(yaw - 90))
    if hit == 0: put('TowerCrane', cr, yaw, YEL)
    put('OfficeCabin', A(-L + 5, -D + 4), gy + 90, WHITE); put('Excavator', A(L * .1 if tower else L * .4, -D * .25), gy + 35, YEL); put('MaterialStack', A(L - 6, -D + 4), gy, PLY); put('MaterialStack', A(-L + 7, 0), gy + 90, PLY)
    if not tower: put('Excavator', A(-L * .1, D * .3), gy - 110, YEL)
    print(name, f'{lx * 2.4:.0f} x {ly * 2.4:.0f} m at', m.round(), 'tower', bool(tower), 'crane', hit == 0, 'nearest lane', round(lanes.distance(sh.Point(m + sides[gate][0] * gd)), 1), 'height range', round(max(z(at(i * hx, j * hy)) for i in (-1, 1) for j in (-1, 1)) - min(z(at(i * hx, j * hy)) for i in (-1, 1) for j in (-1, 1)), 1))
    n = lanes.distance(sh.Point(m)); g0 = sh.get_coordinates(sh.shortest_line(sh.Point(m), lanes))[1]; h = math.degrees(math.atan2(*(m - g0)[::-1])); SL['gsite' + str(len(SL))] = [f'{g0[0] * 100:.0f} {g0[1] * 100:.0f} {z(g0) * 100 + 110:.0f} {h:.0f}', '-900,500,700,4000,0,500,78', 'construction site ' + name]
json.dump(dict(pieces=P), open(O / 'sites.json', 'w')); p = R / 'Tools/Gfx/duet/views.json'; d = json.loads(p.read_text(encoding='utf8')); d.update(SL); p.write_text(json.dumps(d, indent=1), encoding='utf8'); print({k: len(v) for k, v in P.items()})
