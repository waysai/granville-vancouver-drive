"""Four hero crowns again, as upper floors joined to the tower below them; the fifth hung beside the real 217 m tower, so it is gone (the old glass boxes floated above lower towers and glowed blue), plus the three waterfront halls.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_crowns.py   -> geo_crowns.json. Replaces every HeroCrown_* piece."""
import json, math, sys
from pathlib import Path
import shapely as sh
HERE = Path(__file__).resolve().parent; DT = HERE.parents[1] / 'Downtown'; sys.path.insert(0, str(DT))
import landmarks11 as lm; cs = lm.CoordSystem()
load = lambda p: json.loads(p.read_text(encoding='utf8')); S = load(DT / 'shells.json'); B = load(HERE / 'buildings47.json')['buildings']; poly = [sh.make_valid(sh.Polygon(s['outline'])) for s in S]
d = dict(v=[], t=[], n=[], uv=[], uv1=[], uv2=[], uv3=[], uv4=[], col=[]); Y = math.radians(-38)


def add(P, tris, n, uv, wall, win, b, H, bw, tint, a, fh):
    o = len(d['v']); k = len(P); d['v'] += [[round(c * 100, 1) for c in p] for p in P]; d['t'] += [[o + i for i in t] for t in tris]; d['n'] += [n] * k; d['uv'] += uv
    d['uv1'] += [[wall, win]] * k; d['uv2'] += [[fh, bw]] * k; d['uv3'] += [[b['seed'], H]] * k; d['uv4'] += [[b['ground_h'], b['b']]] * k; d['col'] += [[*tint, a]] * k


def prism(ring, z0, z1, b, wall, win, tint, bay, fh):
    """ring anticlockwise; same corner order as geo_skin.py"""
    g = b['ground']; H = z1 - g; s0 = 0; round_ = len(ring) > 8
    for i in range(len(ring)):
        a, c = ring[i], ring[(i + 1) % len(ring)]; L = math.dist(a, c); u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L); bw = bay if round_ else L / max(1, round(L / bay)); s = s0 if round_ else 0
        add([[*a, z0], [*a, z1], [*c, z1], [*c, z0]], [[0, 1, 2], [0, 2, 3]], [u[1], -u[0], 0.], [[s, z0 - g], [s, z1 - g], [s + L, z1 - g], [s + L, z0 - g]], wall, win, b, H, bw, tint, 1, fh); s0 += L
    add([[*p, z1] for p in ring], [[0, i + 1, i] for i in range(1, len(ring) - 1)], [0., 0., 1.], [list(p) for p in ring], 15, -1, b, H, bay, [.5, .5, .5], 0, fh)


def rect(x, y, l, w, yaw): c, s = math.cos(yaw), math.sin(yaw); return [(x + i * l / 2 * c - j * w / 2 * s, y + i * l / 2 * s + j * w / 2 * c) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
def under(x, y): i = min(range(len(S)), key=lambda k: poly[k].distance(sh.Point(x, y))); return B[i], S[i]['roof'], poly[i].distance(sh.Point(x, y))


GLASS = (13, 8); NAVY, SILVER, BLACK = [.42, .52, .62], [.70, .76, .80], [.20, .21, .23]; T = dict(v=[], t=[], n=[], uv=[], uv1=[], uv2=[], col=[])


def trim(ring, z0, z1, col, glow, b):
    for i in range(len(ring) + 1):
        if i < len(ring): a, c = ring[i], ring[(i + 1) % len(ring)]; L = math.dist(a, c); P = [[*a, z0], [*a, z1], [*c, z1], [*c, z0]]; n = [(c[1] - a[1]) / L, -(c[0] - a[0]) / L, 0.]; F = [[0, 1, 2], [0, 2, 3]]
        else: P = [[*p, z1] for p in ring]; n = [0., 0., 1.]; F = [[0, i_ + 1, i_] for i_ in range(1, len(ring) - 1)]
        o = len(T['v']); k = len(P); T['v'] += [[round(q * 100, 1) for q in p] for p in P]; T['t'] += [[o + j for j in f] for f in F]; T['n'] += [n] * k; T['uv'] += [[p[0] + p[1], p[2]] for p in P]; T['uv1'] += [[.3, .5]] * k; T['uv2'] += [[glow, b]] * k; T['col'] += [[*col, 1]] * k


def tower(i, l, w):
    """Middle and direction of building i, and the largest l x w block that stays on it."""
    q = poly[i]; m = sh.minimum_rotated_rectangle(q).exterior.coords; yaw = math.atan2(m[1][1] - m[0][1], m[1][0] - m[0][0]); k = sh.maximum_inscribed_circle(q).coords[0]; c = q.centroid.coords[0] if q.contains(q.centroid) and q.exterior.distance(q.centroid) > .9 * q.exterior.distance(sh.Point(k)) else k; f = 1.
    while f > .3 and not q.buffer(.3).contains(sh.Polygon(rect(*c, l * f, w * f, yaw))): f -= .02
    g = 1.
    while g > .3 and not q.buffer(.3).contains(sh.Polygon(rect(*c, w * g, l * g, yaw))): g -= .02
    if g > f: yaw += math.pi / 2; f = g
    print(f"b {i}: roof {S[i]['roof']:.0f} m, block {l * f:.0f} x {w * f:.0f} m"); return c, yaw, f, B[i], S[i]['roof'] - .3


GOLD, GREEN, RED = [.95, .80, .45], [.25, .90, .50], [1, .12, .08]
c, y, f, b, r = tower(520, 26, 22); own = (b['wall'], b['win'], b['tint'], 3.2, b['floor_h'])      # Marine: stepped stone with a small lit gold top
prism(rect(*c, 19 * f, 16 * f, y), r, r + 11, b, *own); prism(rect(*c, 14 * f, 12 * f, y), r + 11, r + 18, b, *own); trim(rect(*c, 14.6 * f, 12.6 * f, y), r + 17.4, r + 18.2, GOLD, .5, 520); trim(rect(*c, 7 * f, 6 * f, y), r + 18.2, r + 25, GOLD, .35, 520); trim(rect(*c, .5, .5, y), r + 25, r + 30, RED, .8, 520)
c, y, f, b, r = tower(1210, 25, 22)                                                              # twisting glass floors, joined to the tower
for t in range(5): prism(rect(*c, (25 - t * .5) * f, (22 - t * .4) * f, y + math.radians(t * 5)), r + t * 11.5, r + (t + 1) * 11.5, b, *GLASS, NAVY, 1.8, 3.4); trim(rect(*c, (25.4 - t * .5) * f, (22.4 - t * .4) * f, y + math.radians(t * 5)), r + (t + 1) * 11.5 - .3, r + (t + 1) * 11.5 + .1, SILVER, .25, 1210)
trim(rect(*c, .6, .6, y), r + 57.5, r + 62, RED, .8, 1210)
c, y, f, b, r = tower(1234, 32, 21); k, s = math.cos(y), math.sin(y); ring = lambda q: [(c[0] + 16 * f * q * math.cos(a) * k - 10.5 * f * q * math.sin(a) * s, c[1] + 16 * f * q * math.cos(a) * s + 10.5 * f * q * math.sin(a) * k) for a in (2 * math.pi * i / 24 for i in range(24))]
prism(ring(1), r, r + 48, b, *GLASS, NAVY, 1.8, 3.4); trim(ring(.9), r + 48, r + 50, GOLD, .3, 1234); trim(rect(*c, .6, .6, y), r + 50, r + 55, RED, .8, 1234)      # oval glass tower
c, y, f, b, r = tower(626, 34, 34); prism(rect(*c, 34 * f, 34 * f, y), r, r + 24, b, 13, 8, BLACK, 1.8, 3.7); trim(rect(*c, 34.6 * f, 34.6 * f, y), r + 23, r + 24.3, GREEN, .7, 626)      # black tower with its green line
for x, y, l, w, h in ((560, -1620, 135, 48, 26), (405, -1710, 110, 42, 22), (745, -1440, 72, 44, 36)): b, r, far = under(x, y); print('hall', b['b'], round(far)); prism(rect(x, y, l, w, math.radians(-112)), -4, h - 4, b, *GLASS, SILVER, 2.4, 4.4)
bad = 0
for D, t in [(D, t) for D in (d, T) for t in D['t']]:
    p = [D['v'][i] for i in t]; e = [p[2][k] - p[0][k] for k in range(3)]; f = [p[1][k] - p[0][k] for k in range(3)]; n = D['n'][t[0]]; bad += (e[1]*f[2]-e[2]*f[1])*n[0] + (e[2]*f[0]-e[0]*f[2])*n[1] + (e[0]*f[1]-e[1]*f[0])*n[2] <= 0
print(len(d['t']) + len(T['t']), 'triangles, wound wrong', bad); assert not bad
(HERE / 'geo_crowns.json').write_text(json.dumps({'meshes': {'Bld_9_9': d, 'TrimFar_9_9': T}}))
