"""Step 5 of BUILDING_VARIETY_PLAN.md: roofs, cornices and tower tops for the 1,985 outer buildings. Visual only.
  uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_roofs.py [table.json] [out.json]
Reads buildings47.json (identities.py) and shells.json. Writes geo_roofs.json: meshes, tops (b -> tower top), skipped (b -> why).
Roles: Bld_* shared building material, TrimFar_* silhouette pieces, TrimNear_* small pieces. Layouts are in CONTRACT.md.
geo_depth.py imports the mesh helpers from this file. Work is in metres, the file is in centimetres."""
import json, math, random, sys, time
from collections import Counter
from pathlib import Path
import numpy as np, shapely as sh
from scipy.spatial import cKDTree
import os; R3 = (lambda v: '49' if v == '1' else v)(os.environ.get('VAR_R3', ''))      # round 3 inputs come from round3.py
HERE = Path(__file__).resolve().parent; DT = HERE.parents[1] / 'Downtown'; ROOT = HERE.parents[2]
CH = 96000.0; UP, DOWN = (0, 0, 1.), (0, 0, -1.); t0 = time.time()
load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time()-t0:5.1f}s', *a, flush=True)
STEEL, DARK, WHITE, TIMBER = (.52, .54, .55), (.13, .14, .15), (.86, .86, .84), (.42, .30, .20)
COPPER, LEAF, LEAF2, SOIL = (.38, .60, .52), (.24, .36, .16), (.33, .44, .20), (.24, .19, .15)
CARRIAGEWAY = 5.3           # half width of the driven road, measured from the road's centre line


class Mesh:
    """Flat-shaded faces per role. Winding always follows the normal that is passed in."""
    def __init__(s): s.r = {}; s.count = Counter()
    def face(s, role, pts, n, uv, attr, tag=None):
        """pts: 3 or more points of a flat convex face. attr: everything per face as (uv1, uv2, uv3, uv4, col)."""
        a, b, c = pts[0], pts[1], pts[2]; e, f = (b[0]-a[0], b[1]-a[1], b[2]-a[2]), (c[0]-a[0], c[1]-a[1], c[2]-a[2])
        if len(pts) == 4: d = pts[3]; e, f = f, (d[0]-b[0], d[1]-b[1], d[2]-b[2])       # diagonals, so a very narrow end cannot confuse it
        k = (f[1]*e[2]-f[2]*e[1], f[2]*e[0]-f[0]*e[2], f[0]*e[1]-f[1]*e[0]); L = math.sqrt(k[0]*k[0]+k[1]*k[1]+k[2]*k[2])
        if L < 1e-5 and len(pts) == 3: return
        if k[0]*n[0]+k[1]*n[1]+k[2]*n[2] < 0: pts, uv = pts[::-1], uv[::-1]
        r = s.r.setdefault(role, dict(v=[], t=[], n=[], uv=[], a=[])); i = len(r['v'])
        r['v'] += pts; r['n'] += [n] * len(pts); r['uv'] += uv; r['a'] += [attr] * len(pts); fan = [(0, q, q+1) for q in range(1, len(pts)-1)]
        if len(pts) == 4:                       # corners that crossed over on a very short wall: other diagonal, or leave the bad half out
            def ok(t): a, b, c = (pts[q] for q in t); e, f = [b[x]-a[x] for x in (0, 1, 2)], [c[x]-a[x] for x in (0, 1, 2)]; return (f[1]*e[2]-f[2]*e[1])*n[0] + (f[2]*e[0]-f[0]*e[2])*n[1] + (f[0]*e[1]-f[1]*e[0])*n[2] > 0
            if not (ok(fan[0]) and ok(fan[1])): alt = [(0, 1, 3), (1, 2, 3)]; fan = alt if ok(alt[0]) and ok(alt[1]) else [t for t in fan if ok(t)]
        r['t'] += [(i+a, i+b, i+c) for a, b, c in fan]; s.count[tag or role] += len(fan)
    def save(s, path, **extra):
        out = {}
        for role, r in s.r.items():
            bld = role == 'Bld'; V, N, UV, T = np.array(r['v'], float) * 100, np.array(r['n'], float), np.array(r['uv'], float), np.array(r['t']); A = np.array([sum(a, ()) for a in r['a']], float)
            N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; key = np.floor((V[T].mean(1)[:, :2] + [300000, 480000]) / CH).astype(int)
            q = V[T]; side = np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1); big = np.linalg.norm(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]), axis=1) > np.maximum(2, side * .4); T, key = T[big], key[big]
            for k in np.unique(key, axis=0):
                t = T[(key == k).all(1)]; u, inv = np.unique(t, return_inverse=True); d = dict(v=V[u].round(1).tolist(), t=inv.reshape(-1, 3).tolist(), n=N[u].round(3).tolist(), uv=UV[u].round(3).tolist()); c = 0
                for name in ('uv1', 'uv2', 'uv3', 'uv4') if bld else ('uv1', 'uv2'): d[name] = A[u, c:c+2].round(3).tolist(); c += 2
                d['col'] = A[u, c:c+4].round(3).tolist(); out[f'{role}_{k[0]}_{k[1]}'] = d
        Path(path).write_text(json.dumps(dict(meshes=out, **extra), separators=(',', ':')), encoding='utf8'); return out


def trim(col, rough=.7, metal=0., glow=0., b=0): return ((rough, metal), (glow, float(b)), tuple(col[:3]) + (1.,))
def shade(c, k): return tuple(min(1., max(0., x * k)) for x in c)
def bld(r, wall=None, win=None, bay=None, roof=False, floor=None, tint=None, ground_h=None, height=None):
    """Attributes of the shared building material for a table row."""
    if roof: q = .34 + .30 * ((r['seed']*7.13) % 1); e = .04 * ((r['seed']*3.7) % 1) - .01; wall, tint = 8, tint or (q+e, q, q-e)       # same grey as the roof below, see geo_skin.py
    return ((r['wall'] if wall is None else wall, -1 if roof or win is None else win), (floor or r['floor_h'], bay or r['bay_w']), (r['seed'], height or r['height']), (r['ground_h'] if ground_h is None else ground_h, float(r['b'])), tuple(tint or r['tint'])[:3] + (0. if roof else 1.,))
def is_bld(attr): return len(attr) == 5


def wall_quad(M, role, a, b, z0, z1, n, attr, g, s0=0., tag=None):
    """Upright quad from a to b. z0 and z1 may each be a pair (at a, at b). g = ground height, for uv0."""
    L = math.hypot(b[0]-a[0], b[1]-a[1]); (za, zb), (ya, yb) = (z if isinstance(z, tuple) else (z, z) for z in (z0, z1))
    if L < .02 or (ya - za < .015 and yb - zb < .015): return
    M.face(role, [(a[0], a[1], za), (a[0], a[1], ya), (b[0], b[1], yb), (b[0], b[1], zb)], (n[0], n[1], 0.), [(s0, za-g), (s0, ya-g), (s0+L, yb-g), (s0+L, zb-g)], attr, tag)
def flat(M, role, poly, z, attr, up=True, tag=None):
    """Polygon of any shape. z is a height or a function of x, y."""
    f = z if callable(z) else (lambda x, y: z); n = UP if up else DOWN
    for t in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
        q = [(x, y, f(x, y)) for x, y in t.exterior.coords[:3]]
        if callable(z):
            m = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0])); m = m * np.sign(m[2] or 1) * (1 if up else -1); l = np.linalg.norm(m)
            if l < 1e-5: continue
            n = tuple(m / l)
        M.face(role, q, n, [(x, y) for x, y, _ in q], attr, tag)


def edges(ring):
    """(index, a, b, direction, outward normal, length) of a counter-clockwise closed ring."""
    for i in range(len(ring)-1):
        a, b = ring[i], ring[i+1]; L = math.hypot(b[0]-a[0], b[1]-a[1])
        if L > .02: u = ((b[0]-a[0])/L, (b[1]-a[1])/L); yield i, a, b, u, (u[1], -u[0]), L
def ring_of(poly): return [tuple(p) for p in sh.get_coordinates(sh.orient_polygons(poly).exterior)]
def offset(ring, d):
    """Move every edge i of a closed ring outward by d[i], keeping mitred corners. One point per corner."""
    P = np.array(ring[:-1]); m = len(P); E = np.roll(P, -1, 0) - P; L = np.maximum(np.hypot(*E.T), 1e-9); U = E / L[:, None]; N = np.c_[U[:, 1], -U[:, 0]]; out = []
    for i in range(m):
        j = i - 1; n0, n1, d0, d1 = N[j], N[i], d[j], d[i]; c = n0[0]*n1[1] - n0[1]*n1[0]
        if (d0 == 0) != (d1 == 0) and abs(c) < .75: q = n0 * d0 + n1 * d1        # ends squarely beside a wall that has no moulding
        elif abs(c) < .12: q = n0 * d0 if d0 == d1 else (n0 + n1) / 2 * max(d0, d1, key=abs)
        else:
            q = np.array([(d0*n1[1] - d1*n0[1]) / c, (n0[0]*d1 - n1[0]*d0) / c]); lim = 2.0 * max(abs(d0), abs(d1)); w = math.hypot(*q)
            if w > lim: q *= lim / w
        out.append((P[i][0] + q[0], P[i][1] + q[1]))
    return out + out[:1]


def extrude(M, role, poly, z0, z1, attr, g, top=None, tag=None, under=False):
    """Upright block on any outline. top = attributes of its lid, None for no lid."""
    for _, a, b, u, n, L in edges(ring_of(poly)):
        at = attr if not is_bld(attr) else taller(attr, z1-g)
        if is_bld(attr) and attr[0][1] >= 0: bays = max(1, round(L / attr[1][1])); at = (at[0], (attr[1][0], L / bays)) + at[2:]
        wall_quad(M, role, a, b, z0, z1, n, at, g, 0., tag)
    if top: flat(M, role, poly, z1, top, tag=tag)
    if under: flat(M, role, poly, z0, attr, up=False, tag=tag)
def box(M, role, c, u, sx, sy, z0, z1, attr, g=0., faces='fbslt', tag=None, top=None):
    """Turned box. c = middle in plan, u = direction of its length, faces: f b (long sides) s l (ends) t u (top, under)."""
    v = (-u[1], u[0]); P = [(c[0]+u[0]*i*sx/2+v[0]*j*sy/2, c[1]+u[1]*i*sx/2+v[1]*j*sy/2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for k, (i, j, n) in dict(f=(0, 1, (-v[0], -v[1])), s=(1, 2, u), b=(2, 3, v), l=(3, 0, (-u[0], -u[1]))).items():
        if k in faces: wall_quad(M, role, P[i], P[j], z0, z1, n, attr, g, tag=tag)
    if 't' in faces: M.face(role, [(*p, z1) for p in P], UP, [(x-c[0], y-c[1]) for x, y in P], top or attr, tag)
    if 'u' in faces: M.face(role, [(*p, z0) for p in P], DOWN, [(x-c[0], y-c[1]) for x, y in P], attr, tag)
def tube(M, role, c, r, z0, z1, attr, n=6, r1=None, cap=True, tag=None, cone=0.):
    """Round upright part with n sides, an optional other top radius, and a flat or pointed cap."""
    r1 = r if r1 is None else r1; D = [(math.cos(2*math.pi*(i+.5)/n), math.sin(2*math.pi*(i+.5)/n)) for i in range(n)]
    for i in range(n):
        a, b = D[i], D[(i+1) % n]; m = (a[0]+b[0], a[1]+b[1], 2*(r-r1)/max(.01, z1-z0)); L = r * 2 * math.sin(math.pi/n)
        M.face(role, [(c[0]+a[0]*r, c[1]+a[1]*r, z0), (c[0]+a[0]*r1, c[1]+a[1]*r1, z1), (c[0]+b[0]*r1, c[1]+b[1]*r1, z1), (c[0]+b[0]*r, c[1]+b[1]*r, z0)], m, [(i*L, z0), (i*L, z1), (i*L+L, z1), (i*L+L, z0)], attr, tag)
        if cone: M.face(role, [(c[0]+a[0]*r1*1.08, c[1]+a[1]*r1*1.08, z1-.02), (c[0]+b[0]*r1*1.08, c[1]+b[1]*r1*1.08, z1-.02), (c[0], c[1], z1+cone)], (m[0]*cone, m[1]*cone, 2*r1), [(0, 0), (L, 0), (L/2, r1)], attr, tag)
    if cap and not cone: M.face(role, [(c[0]+x*r1, c[1]+y*r1, z1) for x, y in D], UP, [(x*r1, y*r1) for x, y in D], attr, tag)
def bush(M, c, r, z, col, tag=None, b=0):
    num = b
    for i in range(4):
        a, b = (math.pi/2*(i+q)+.5 for q in (0, 1)); p, q = ((c[0]+math.cos(x)*r, c[1]+math.sin(x)*r, z+r*.75) for x in (a, b)); m = (math.cos((a+b)/2), math.sin((a+b)/2))
        M.face('TrimNear', [p, q, (c[0], c[1], z+r*1.7)], (m[0], m[1], .8), [(0, 0)]*3, trim(col, .95, b=num), tag); M.face('TrimNear', [p, q, (c[0], c[1], z)], (m[0], m[1], -.8), [(0, 0)]*3, trim(shade(col, .75), .95, b=num), tag)


# ---- sloping roofs: height above the eaves = the lowest of several planes (ax + by + c), so gables, hips, slants and vaults share one routine
def clip(poly, planes, k):
    """Part of a convex polygon where plane k is the lowest."""
    for j, q in enumerate(planes):
        if j == k or len(poly) < 3: continue
        d = [(planes[k][0]-q[0])*x + (planes[k][1]-q[1])*y + planes[k][2]-q[2] for x, y in poly]; out = []
        for i in range(len(poly)):
            a, b, da, db = poly[i-1], poly[i], d[i-1], d[i]
            if (da <= 0) != (db <= 0): t = da / (da - db); out.append((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t))
            if db <= 0: out.append(b)
        poly = out
    return poly
def low(planes, x, y): return min(a*x + b*y + c for a, b, c in planes)
def pitched(M, role, cover, body, planes, z, top, g, wall=None, eave=0., tag=None):
    """Sloping roof over `cover`, walls under it along `body`. eave = thickness of the overhanging edge, 0 for a flush roof."""
    x0, y0, x1, y1 = cover.bounds; sq = [(x0-1, y0-1), (x1+1, y0-1), (x1+1, y1+1), (x0-1, y1+1)]; under = top[:2] + (shade(top[2][:3], .8) + (1.,),)
    for k, (a, b, c) in enumerate(planes):
        q = clip(sq, planes, k)
        if len(q) < 3: continue
        for p in sh.get_parts(sh.make_valid(sh.intersection(cover, sh.Polygon(q).buffer(0)))):
            if p.geom_type != 'Polygon' or p.area < .02: continue
            flat(M, role, p, lambda x, y: z + a*x + b*y + c, top, tag=tag)
            if eave: flat(M, role, p, lambda x, y: z + a*x + b*y + c - eave, under, up=False, tag=tag)
    def along(ring, lo, hi, role, attr):
        for _, a, b, u, n, L in edges(ring):
            ts = {0., 1.}
            for i, p in enumerate(planes):
                for q in planes[:i]:
                    da, db = (((p[0]-q[0])*w[0] + (p[1]-q[1])*w[1] + p[2]-q[2]) for w in (a, b))
                    if da * db < 0: ts.add(da / (da - db))
            ts = sorted(ts); h = [low(planes, a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for t in ts]
            keep = [0] + [i for i in range(1, len(ts)-1) if ts[i+1] - ts[i-1] > 1e-6 and abs(h[i] - (h[i-1] + (h[i+1]-h[i-1])*(ts[i]-ts[i-1])/(ts[i+1]-ts[i-1]))) > .01] + [len(ts)-1]; at = attr
            if is_bld(attr) and attr[0][1] >= 0: at = (attr[0], (attr[1][0], L / max(1, round(L / attr[1][1])))) + attr[2:]
            for i, j in zip(keep, keep[1:]): wall_quad(M, role, *((a[0]+(b[0]-a[0])*ts[e], a[1]+(b[1]-a[1])*ts[e]) for e in (i, j)), (lo(h[i]), lo(h[j])), (hi(h[i]), hi(h[j])), n, at, g, ts[i]*L, tag)
    if wall: along(ring_of(body), lambda h: z, lambda h: z + max(0., h), 'Bld', taller(wall, z + max(low(planes, *q) for q in ring_of(body)) - g + 1))
    if eave: along(ring_of(cover), lambda h: z + h - eave, lambda h: z + h, role, top)


class Frame:
    """Middle, long direction and half sizes of the smallest turned rectangle round a shape."""
    def __init__(s, poly):
        q = sh.get_coordinates(sh.minimum_rotated_rectangle(poly))[:4]; e, f = q[1]-q[0], q[2]-q[1]
        if math.hypot(*e) < math.hypot(*f): e, f = f, e
        s.a, s.b = math.hypot(*e)/2, math.hypot(*f)/2; s.c = q.mean(0); s.u = tuple(e / max(1e-9, 2*s.a)); s.v = (-s.u[1], s.u[0])
    def plane(s, kx, ky, c):
        """kx * along + ky * across + c, in world coordinates."""
        a, b = kx*s.u[0] + ky*s.v[0], kx*s.u[1] + ky*s.v[1]; return a, b, c - a*s.c[0] - b*s.c[1]
    def at(s, x, y): return s.c[0]+s.u[0]*x+s.v[0]*y, s.c[1]+s.u[1]*x+s.v[1]*y
    def rect(s, a, b, x=0., y=0.): return sh.Polygon([s.at(x+i*a, y+j*b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def main_part(g):
    p = [q for q in sh.get_parts(g) if q.geom_type == 'Polygon' and q.area > 1]; return max(p, key=lambda q: q.area) if p else None
def shrink(poly, d):
    """Set back from every wall, tidied, or None when nothing useful is left."""
    q = main_part(poly.buffer(-d, join_style='mitre', mitre_limit=2)); return main_part(sh.orient_polygons(q.simplify(.25))) if q is not None else None
def thick(poly): return float(sh.maximum_inscribed_circle(poly, tolerance=.5).length)      # radius of the largest circle that fits
def inner_rect(poly, fr):
    """Largest rectangle in the shape, lined up with its frame: (half length, half width, x, y)."""
    n = 26; xs, ys = np.linspace(-fr.a, fr.a, n+1), np.linspace(-fr.b, fr.b, n+1); mx, my = (xs[1:]+xs[:-1])/2, (ys[1:]+ys[:-1])/2; X, Y = np.meshgrid(mx, my, indexing='ij')
    ok = sh.contains_xy(poly, fr.c[0]+fr.u[0]*X+fr.v[0]*Y, fr.c[1]+fr.u[1]*X+fr.v[1]*Y); h = np.zeros(n, int); best = (0, 0, 0, 0, 0)
    for i in range(n):
        h = np.where(ok[i], h+1, 0)
        for j in range(n):
            m = int(h[j])
            for k in range(j, n):
                m = min(m, int(h[k]))
                if m == 0: break
                if m * (k-j+1) > best[0]: best = (m * (k-j+1), i-m+1, i+1, j, k+1)
    if not best[0]: return None
    _, i0, i1, j0, j1 = best; a, b, x, y = (xs[i1]-xs[i0])/2, (ys[j1]-ys[j0])/2, (xs[i1]+xs[i0])/2, (ys[j1]+ys[j0])/2
    for k in (1, .96, .92, .85, .75):
        if sh.contains(poly.buffer(.03), fr.rect(a*k, b*k, x, y)): return a*k, b*k, x, y
    return None


# ---- shared city context
class City:
    def __init__(s, table):
        s.shells = load(DT / 'shells.json'); s.rows = load(table)['buildings']; assert len(s.rows) == len(s.shells); down = load(ROOT / 'Content/Yaletown/Data/downtown.json'); s.lanes = down['lanes'] + load(DT / 'routes.json')
        s.ring = [[tuple(p) for p in x['outline']] for x in s.shells]; s.poly = [sh.Polygon(r) for r in s.ring]; assert all(p.exterior.is_ccw for p in s.poly)
        s.tree = sh.STRtree(s.poly); s.roof = np.array([x['roof'] for x in s.shells]); pts, names = [], []
        for l in s.lanes: q = sh.get_coordinates(sh.segmentize(sh.LineString(np.array(l['pts'])[:, :2] / 100), 1.5)); pts.append(q); names += [l['street']] * len(q)
        s.road_xy = np.vstack(pts); s.road = cKDTree(s.road_xy); s.street = names; R = lambda k: np.array([p['pos'][:2] for p in down[k]]) / 100
        s.drive = cKDTree(np.vstack([R('tour_route'), R('loop_route')])); inner = [sh.LineString(np.array(l['pts'])[:, :2] / 100) for l in down['lanes'] if l['street'] in ('Mainland', 'Hamilton')]; s.inner = sh.union_all(inner).buffer(22); sh.prepare(s.inner)
        s.drive_d = np.array([s.drive.query(np.array(r))[0].min() for r in s.ring])       # how close each building is to the main drives
        for r, x in zip(s.rows, s.shells): r['roof'] = x['roof']
    def outside(s, b, q, gap=.03):
        """Part of q that no other building occupies."""
        o = [s.poly[j].buffer(gap) for j in s.tree.query(q) if j != b]; return main_part(sh.difference(q, sh.union_all(o))) if o else q
    def over_road(s, pts): return s.road.query(np.asarray(pts)[:, :2])[0].min() < CARRIAGEWAY
    def protected(s, b): return sh.intersects(s.inner, s.poly[b])
    def modelled_tops(s):
        """Buildings that already carry a modelled top, found from the shapes themselves."""
        found = {}
        for f in ('landmarks11', 'civic_skytrain24', 'skyline15'):
            for k, m in load(DT / f'{f}.json')['meshes'].items():
                if not m.get('v') or k.startswith(('Crown', 'Marina', 'NorthShore', 'Water', 'SkyTrain', 'AviationRed')) or 'Bridge' in k: continue
                q = np.array(m['v'], float)[np.array(m['t'])] / 100; g = sh.polygons(np.concatenate([q[:, :, :2], q[:, :1, :2]], 1)); z = q[:, :, 2].max(1); i, j = s.tree.query(g)
                for a, b in zip(i, j):
                    if z[a] > s.roof[b] - .3 and g[a].area > .01: found.setdefault(int(b), [f, 0.])[1] += sh.area(sh.intersection(g[a].buffer(0), s.poly[b]))
        return {b: f for b, (f, area) in found.items() if area > min(12., s.poly[b].area * .08)}


TOPS = ('stepped', 'slanted', 'curved', 'mechanical', 'copper', 'lit', 'fins', 'penthouse')
LIKES = {2: 'copper stepped penthouse', 5: 'penthouse mechanical curved stepped', 6: 'mechanical stepped fins penthouse lit', 7: 'slanted lit curved stepped fins', 8: 'penthouse curved stepped slanted lit mechanical', 9: 'fins slanted penthouse lit curved stepped', 12: 'copper stepped fins', 13: 'mechanical fins', 4: 'penthouse mechanical copper', 11: 'penthouse stepped mechanical', 0: 'mechanical penthouse stepped', 1: 'copper mechanical stepped', 10: 'mechanical penthouse fins', 3: 'copper penthouse'}


def taller(attr, h): return attr[:2] + ((attr[2][0], h + .3),) + attr[3:]      # the material draws windows only below this height, so a part above the roof needs its own


class Roofs:
    def __init__(s, city): s.c = city; s.M = Mesh(); s.tops = {}; s.skipped = {}; s.n = Counter(); s.cornices = []
    def kind(s, r): return str(r.get('roof_kind', '')).lower()      # read by keyword, so its exact wording may change

    def choose_tops(s, towers):
        C = s.c; mid = np.array([p.centroid.coords[0] for p in C.poly]); T = cKDTree(mid[towers]); use = Counter()
        for b in sorted(towers, key=lambda b: -C.rows[b]['height']):
            r = C.rows[b]; fr = Frame(C.poly[b]); slim = fr.b < 7.5; near = sorted((np.hypot(*(mid[b]-mid[towers[j]])), towers[j]) for j in T.query_ball_point(mid[b], 130) if towers[j] != b)[:7]; taken = [s.tops[j] for _, j in near if j in s.tops]
            want = s.kind(r).replace('mech_crown', 'mechanical'); like = LIKES.get(r['type'], '').split(); full = C.poly[b].area / max(1, 4*fr.a*fr.b)
            def cost(t): return (9 * taken.count(t) + (0 if t in want else 2.5) + (like.index(t) * .35 if t in like else 5) + use[t] * .012 + (4 if t == 'copper' and full < .8 else 0) + (3 if slim and t in ('stepped', 'penthouse') else 0) + (2 if t == 'curved' and full < .75 else 0), t)
            t = min(TOPS, key=cost); s.tops[b] = t; use[t] += 1

    # -- edges of flat roofs
    def parapet(s, r, h, cornice, coping, t=.28):
        """Low wall round the roof with a coping. Edges in `cornice` have their own moulding instead."""
        C, M, b = s.c, s.M, r['b']; ring = C.ring[b]; m = len(ring)-1; party = set(r['party']); z = r['roof']; g = r['ground']; a_wall = bld(r); a_cop = trim(coping, .75, b=b)
        L = [math.dist(ring[i], ring[i+1]) for i in range(m)]; t = min(t, thick(C.poly[b]) * .25); hide = [False] * m
        for i in party:     # nobody sees the parapet between two joined buildings when the other one is higher
            q = np.add(ring[i], ring[i+1]) / 2; e = np.subtract(ring[i+1], ring[i]) / max(L[i], 1e-6); p = q + [e[1]*.6, -e[0]*.6]
            hide[i] = any(j != b and C.roof[j] > z + h - .1 and sh.contains_xy(C.poly[j], *p) for j in C.tree.query(sh.Point(p)))
        inner = offset(ring, [-t]*m); lip = offset(ring, [0. if i in party or i in cornice or i not in r['street_sides'] else .045 for i in range(m)])
        for i, p, q, u, n, l in edges(ring):
            if hide[i]: continue
            j = (i+1) % m; wall_quad(M, 'Bld', p, q, z, z+h, n, a_wall, g, tag='parapet'); o0, o1 = (p, q) if i in cornice else (lip[i], lip[j])
            M.face('TrimFar', [(*o0, z+h), (*o1, z+h), (*inner[j], z+h), (*inner[i], z+h)], UP, [(0, 0), (l, 0), (l, t), (0, t)], a_cop, 'parapet')
            if i in r['street_sides'] and i not in cornice: wall_quad(M, 'TrimFar', lip[i], lip[j], z+h-.16, z+h, n, a_cop, g, tag='parapet')
            if l > 2.2 and b not in s.tops and C.drive_d[b] < 140: wall_quad(M, 'TrimFar', inner[i], inner[j], z, z+h, (-n[0], -n[1]), trim(shade(r['tint'], .8), .9, b=b), g, tag='parapet')
        s.n['parapets'] += 1

    def cornice(s, r, h, deep):
        """Moulded street cornice. Returns the edges that got one."""
        C, M, b = s.c, s.M, r['b']; ring = C.ring[b]; m = len(ring)-1; z = r['roof'] + h; D = {0: .34, 1: .55, 2: .82}[deep]; H = {0: .55, 1: .9, 2: 1.25}[deep]; mask = [0.]*m
        for i, p, q, u, n, l in edges(ring):
            if i not in r['street_sides'] or i in r['party'] or l < 3: continue
            o = [(p[0]+n[0]*D+u[0]*k*l, p[1]+n[1]*D+u[1]*k*l) for k in (0, .5, 1)]; strip = sh.Polygon([(p[0]+n[0]*.1, p[1]+n[1]*.1), (q[0]+n[0]*.1, q[1]+n[1]*.1), o[2], o[0]])
            if C.over_road(o) or any(j != b and C.roof[j] > z-H and C.poly[j].intersection(strip).area > .02 for j in C.tree.query(strip)): continue
            mask[i] = 1.
        if not any(mask): return {}
        P = [(0, -H), (D*.22, -H*.86), (D*.28, -H*.42), (D*.86, -H*.24), (D, -H*.2), (D, 0), (0, 0)] if deep else [(0, -H), (D*.35, -H*.8), (D*.45, -H*.35), (D, -H*.25), (D, 0), (0, 0)]
        rings = [offset(ring, [d*k for k in mask]) for d, _ in P]; at = trim(r['trim'], .7, b=b)
        for i, p, q, u, n, l in edges(ring):
            if not mask[i]: continue
            j = (i+1) % m
            for k in range(len(P)-1):
                (d0, z0), (d1, z1) = P[k], P[k+1]; no = z1-z0; nn = (n[0]*no, n[1]*no, d0-d1) if abs(no) > 1e-6 else UP
                M.face('TrimFar', [(*rings[k][i], z+z0), (*rings[k+1][i], z+z1), (*rings[k+1][j], z+z1), (*rings[k][j], z+z0)], nn, [(0, z0), (0, z1), (l, z1), (l, z0)], at, 'cornice')
            for e, other, sg in ((i, i-1, -1), (j, (i+1) % m, 1)):       # close the end where the next wall has no cornice
                if not mask[other]:
                    for k in range(1, len(P)-2): M.face('TrimFar', [(*ring[e], z)] + [(*rings[w][e], z+P[w][1]) for w in (k, k+1)], (u[0]*sg, u[1]*sg, 0), [(0, 0), P[k], P[k+1]], at, 'cornice')
            s.cornices.append((b, i)); s.n['cornices'] += 1
            if deep == 2 or (deep == 1 and b % 3 == 0):                 # brackets
                m_b = max(2, round(l / (1.6 if C.drive_d[b] < 60 else 2.6))); w, bd, bh = .17, D*.72, H*.62
                for k in range(m_b): x = (k+.5)*l/m_b; c = (p[0]+u[0]*x+n[0]*bd/2, p[1]+u[1]*x+n[1]*bd/2); box(M, 'TrimNear', c, u, w, bd, z-H*.92, z-H*.92+bh, trim(shade(r['trim'], .88), .7, b=b), faces='fslu', tag='bracket')
        return {i for i in range(m) if mask[i]}

    def pediment(s, r, h, style):
        """Raised middle of the street parapet: stepped, pointed or arched."""
        C, M, b = s.c, s.M, r['b']; side = [e for e in edges(C.ring[b]) if e[0] in r['street_sides'] and e[5] > 5]
        if not side: return
        _, p, q, u, n, l = max(side, key=lambda e: e[5]); w = min(l*.4, 5.5) / 2; H = min(1.7, w*.62); z = r['roof'] + h; x = l/2; t = .3
        prof = {0: [(-w, 0), (-w, H*.45), (-w*.55, H*.45), (-w*.55, H), (w*.55, H), (w*.55, H*.45), (w, H*.45), (w, 0)], 1: [(-w, 0), (-w, H*.18), (0, H), (w, H*.18), (w, 0)], 2: [(-w*math.cos(a), H*math.sin(a)) for a in np.linspace(0, math.pi, 8)]}[style]
        P = lambda a, k: (p[0]+u[0]*(x+a)-n[0]*k, p[1]+u[1]*(x+a)-n[1]*k); at, back = bld(r), trim(shade(r['tint'], .8), .9, b=b)
        for tr in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(prof))):
            c = tr.exterior.coords[:3]; M.face('Bld', [(*P(a, 0), z+k) for a, k in c], (*n, 0), [(x+a, z+k-r['ground']) for a, k in c], at, 'pediment'); M.face('TrimFar', [(*P(a, t), z+k) for a, k in c], (-n[0], -n[1], 0), [(a, k) for a, k in c], back, 'pediment')
        for (a0, k0), (a1, k1) in zip(prof, prof[1:]):
            e = (-(k1-k0), a1-a0); M.face('TrimFar', [(*P(a0, -.05), z+k0+.02), (*P(a1, -.05), z+k1+.02), (*P(a1, t), z+k1+.02), (*P(a0, t), z+k0+.02)], (u[0]*e[0], u[1]*e[0], e[1]), [(0, 0), (1, 0), (1, t), (0, t)], trim(r['trim'], .7, b=b), 'pediment')
        s.n['pediments'] += 1

    # -- houses
    def house(s, r, hip):
        C, M, b = s.c, s.M, r['b']; P = C.poly[b]; fr = Frame(P); rng = random.Random(b*17+3); k = min(rng.uniform(.62, .88), 4.2 / fr.b); z, g = r['roof'], r['ground']
        rise = [fr.plane(0, -k, k*fr.b), fr.plane(0, k, k*fr.b)] + ([fr.plane(-k, 0, k*fr.a), fr.plane(k, 0, k*fr.a)] if hip else [])
        cover = C.outside(b, P.buffer(.42, join_style='mitre', mitre_limit=2)); cover = P if cover is None or not cover.covers(P.buffer(-.1)) or C.over_road(sh.get_coordinates(cover)) else cover
        col = trim(rng.choice(((.23, .23, .25), (.30, .25, .22), (.26, .31, .29), (.36, .33, .30), (.42, .24, .20), (.20, .24, .30))), .92, b=b); pitched(M, 'TrimFar', cover, P, rise, z, col, g, wall=bld(r), eave=.16, tag='house roof'); s.n['hip roofs' if hip else 'gable roofs'] += 1
        q = shrink(P, .7)
        if q is not None and rng.random() < .75:         # chimney
            for _ in range(12):
                p = fr.at(rng.uniform(-.7, .7)*fr.a, rng.uniform(-.35, .35)*fr.b)
                if sh.contains_xy(q, *p): brick = rng.choice((0, 1, 3)); box(M, 'Bld', p, fr.u, .75, .55, z+low(rise, *p)-.5, z+k*fr.b+.8, bld(r, wall=brick, tint=(.50, .32, .26)), g, tag='chimney', top=bld(r, wall=brick, roof=True, tint=DARK)); s.n['chimneys'] += 1; break
        if fr.b < 3 or r['height'] < 5: return
        for sg in (-1, 1):                               # dormers on the slopes that face a street
            out = (fr.v[0]*sg, fr.v[1]*sg)
            if C.road.query(fr.at(0, sg*fr.b))[0] > 34 or rng.random() < .35: continue
            for x in ((0,) if fr.a < 6 else (-.42*fr.a, .42*fr.a)):
                y = fr.b*.62; w, dh = .95, min(1.5, k*fr.b*.62); front = fr.at(x, sg*y); h0 = low(rise, *front); ht = h0 + dh; back = y - dh/k
                if back < .1 or not sh.contains_xy(P, *front) or not sh.contains_xy(P, *fr.at(x, sg*back)) or abs(low(rise, *fr.at(x, sg*back)) - ht) > .05: continue
                A, B = fr.at(x-w, sg*y), fr.at(x+w, sg*y); F = fr.at(x, sg*(y+.18)); G = fr.at(x, sg*max(.02, y-(dh+.55)/k)); y0 = r['ground_h']; at = bld(r, win=10, bay=2*w, floor=2.2, height=y0+4)
                M.face('Bld', [(*A, z+h0), (*A, z+ht), (*B, z+ht), (*B, z+h0)], (*out, 0), [(0, y0+.4), (0, y0+1.9), (2*w, y0+1.9), (2*w, y0+.4)], at, 'dormer'); M.face('Bld', [(*A, z+ht), (*B, z+ht), (*front, z+ht+.55)], (*out, 0), [(0, 0), (1, 0), (.5, .5)], bld(r), 'dormer')
                for e_, sd in ((A, -1), (B, 1)):
                    bk = fr.at(x+sd*w, sg*back); M.face('Bld', [(*e_, z+h0), (*e_, z+ht), (*bk, z+ht)], (fr.u[0]*sd, fr.u[1]*sd, 0), [(0, 0), (0, 1), (1, 1)], bld(r), 'dormer'); o0, o1 = fr.at(x+sd*(w+.15), sg*(y+.18)), fr.at(x+sd*(w+.15), sg*back)
                    M.face('TrimFar', [(*F, z+ht+.57), (*o0, z+ht-.07), (*o1, z+ht-.07), (*G, z+ht+.57)], (fr.u[0]*sd*.55, fr.u[1]*sd*.55, w), [(0, 0), (1, 0), (1, 1), (0, 1)], col, 'dormer')
                s.n['dormers'] += 1

    # -- loose items on flat roofs
    def place(s, spot, fr, used, sx, sy, rng, tries=26, near=None):
        """A free place for an sx by sy item, lined up with the building. near = pull towards a point."""
        best = None
        for _ in range(tries):
            u = fr.u if rng.random() < .5 or sx == sy else fr.v; p = fr.at(rng.uniform(-1, 1)*fr.a, rng.uniform(-1, 1)*fr.b)
            if not sh.contains_xy(spot, *p): continue
            v = (-u[1], u[0]); q = sh.Polygon([(p[0]+u[0]*i*sx/2+v[0]*j*sy/2, p[1]+u[1]*i*sx/2+v[1]*j*sy/2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            if not spot.contains(q) or any(q.intersects(o) for o in used): continue
            d = math.dist(p, near) if near is not None else 0
            if best is None or d < best[0]: best = (d, p, u, q)
            if near is None: break
        if best: used.append(best[3].buffer(.5, join_style='mitre')); return best[1], best[2]
    def tank(s, r, p, z):
        M = s.M; b = r['b']; wood, leg = trim(TIMBER, .9, b=b), trim(DARK, .6, .5, b=b); R, h = 1.55, 3.1
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)): box(M, 'TrimFar', (p[0]+i*1.05, p[1]+j*1.05), (1, 0), .16, .16, z, z+2.2, leg, faces='fbsl', tag='water tank')
        box(M, 'TrimFar', p, (1, 0), 2.7, 2.7, z+2.2, z+2.38, leg, faces='fbslu', tag='water tank'); tube(M, 'TrimFar', p, R, z+2.38, z+2.38+h, wood, 10, r1=R*.94, cone=1.0, tag='water tank')
        for y in (3.3, 4.5): tube(M, 'TrimNear', p, R*1.01, z+y, z+y+.12, leg, 10, cap=False, tag='water tank')
        s.n['water tanks'] += 1
    def rail(s, r, ring, z, h=1.05):
        M = s.M; at = trim(DARK, .5, .6, b=r['b'])
        for _, p, q, u, n, l in edges(ring):
            if l < .5: continue
            box(M, 'TrimNear', ((p[0]+q[0])/2, (p[1]+q[1])/2), u, l, .06, z+h-.07, z+h, at, faces='fbt', tag='roof deck'); m = max(1, round(l/3.2))
            for k in range(m): x = k*l/m; box(M, 'TrimNear', (p[0]+u[0]*x, p[1]+u[1]*x), u, .06, .06, z, z+h-.07, at, faces='fbsl', tag='roof deck')
    def items(s, r, rng, z=None, rich=1.):
        """Stair box, machine box, vents, ducts, tank, deck and garden, by type and size."""
        C, M, b = s.c, s.M, r['b']; P = C.poly[b]; z = r['roof'] if z is None else z; g = r['ground']; fr = Frame(P); spot = shrink(P, .9 if P.area > 120 else .55); ty = r['type']; k = s.kind(r); A = P.area
        if spot is None or spot.area < 7 or C.drive_d[b] > 420: return
        sh.prepare(spot); used = []; road = C.road_xy[C.road.query(fr.c)[1]]; gal = trim(STEEL, .5, .4, b=b)
        if A > 200 and ty in (0, 1, 11) and ('tank' in k or rng.random() < .13):
            f = s.place(spot, fr, used, 3.3, 3.3, rng, near=road)
            if f: s.tank(r, f[0], z)
        if A > 130 and ty not in (3, 13) and ('deck' in k or 'garden' in k or rng.random() < {8: .16, 9: .22, 11: .3, 4: .1, 5: .1, 6: .08}.get(ty, .04)):
            garden = 'garden' in k or ('deck' not in k and rng.random() < .45); sx = min(rng.uniform(5, 10), fr.a*1.1); sy = min(rng.uniform(4, 6.5), fr.b*1.1); f = s.place(spot, fr, used, sx, sy, rng, near=road)
            if f:
                p, u = f; v = (-u[1], u[0]); at = lambda x, y: (p[0]+u[0]*x+v[0]*y, p[1]+u[1]*x+v[1]*y); box(M, 'TrimNear', p, u, sx, sy, z, z+.18, trim(TIMBER if not garden else (.55, .54, .50), .85, b=b), tag='roof deck'); s.rail(r, [at(x*sx/2, y*sy/2) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))], z+.18)
                for x, y, w, d in [(-sx/2+.7, 0, .9, sy*.8)] + ([(sx/2-.7, 0, .9, sy*.8), (0, sy/2-.7, sx*.5, .8)] if garden else []):
                    box(M, 'TrimNear', at(x, y), u, w, d, z+.18, z+.68, trim(SOIL if not garden else (.48, .46, .42), .9, b=b), tag='roof garden', top=trim(LEAF, .95, b=b)); m = max(2, round(max(w, d)/1.5))
                    for i in range(m): t = (i+.5)/m-.5; bush(M, at(x+t*w*(w > d), y+t*d*(d >= w)), rng.uniform(.38, .62), z+.6, rng.choice((LEAF, LEAF2)), 'roof garden', b)
                if garden:
                    for x in (-.25, .28): q = at(x*sx, rng.uniform(-.2, .2)*sy); tube(M, 'TrimNear', q, .07, z+.18, z+2.3, trim(TIMBER, .9, b=b), 4, cap=False, tag='roof garden'); leaf = rng.choice((LEAF, LEAF2)); [bush(M, (q[0]+dx, q[1]+dy), rr, z+dz, shade(leaf, kk), 'roof garden', b) for dx, dy, dz, rr, kk in ((-.35, .1, 1.5, .8, .9), (.4, -.2, 1.65, .75, 1.), (.05, .35, 1.9, .7, 1.1), (0, -.1, 2.3, .6, 1.15))]
                s.n['roof gardens' if garden else 'roof decks'] += 1
        if A > 90 and ty != 3 and rich > .5:
            f = s.place(spot, fr, used, 3.8, 2.7, rng)
            if f:
                h = rng.uniform(2.4, 2.9); v = (-f[1][1], f[1][0]); box(M, 'Bld', f[0], f[1], 3.8, 2.7, z, z+h, bld(r, wall=r['wall'] if ty in (0, 1) else rng.choice((7, 10, 12, 13))), g, tag='stair box', top=bld(r, roof=True))
                box(M, 'TrimNear', (f[0][0]-v[0]*1.37, f[0][1]-v[1]*1.37), f[1], 1., .06, z, z+2.1, trim(shade(r['trim'], .6), .6, b=b), faces='fsl', tag='stair box'); s.n['stair boxes'] += 1
        if A > 260 and rich > .5:
            for _ in range(1 + (A > 1100)):
                sx, sy = min(rng.uniform(4, 9), fr.a), min(rng.uniform(3, 5.5), fr.b); f = s.place(spot, fr, used, sx, sy, rng)
                if not f: continue
                h = rng.uniform(1.8, 3.4); box(M, 'TrimFar', f[0], f[1], sx, sy, z+.25, z+h, trim(rng.choice(((.60, .61, .60), (.48, .50, .52), (.70, .68, .62), (.35, .37, .39))), .6, .3, b=b), tag='machine box'); s.n['machine boxes'] += 1; m = min(2, max(1, int(sx // 3))) if C.drive_d[b] < 160 else 0
                for i in range(m): x = ((i+.5)/m-.5)*sx; tube(M, 'TrimNear', (f[0][0]+f[1][0]*x, f[0][1]+f[1][1]*x), min(.9, sy*.32), z+h, z+h+.35, trim(DARK, .6, .4, b=b), 6, tag='machine box')
        if A > 420 and rng.random() < .6 and C.drive_d[b] < 250:                # a duct run that turns down into the roof
            l = min(rng.uniform(4, 9), fr.a); f = s.place(spot, fr, used, l, .9, rng)
            if f: box(M, 'TrimNear', f[0], f[1], l, .7, z+.4, z+1.05, gal, tag='duct'); e = (f[0][0]+f[1][0]*(l/2-.35), f[0][1]+f[1][1]*(l/2-.35)); box(M, 'TrimNear', e, f[1], .7, .7, z, z+.4, gal, faces='fbsl', tag='duct'); s.n['ducts'] += 1
        for _ in range(min(3, 1 + int(A // 300)) if C.drive_d[b] < 160 and r['height'] < 30 else 0):
            f = s.place(spot, fr, used, .7, .7, rng, 6)
            if not f: continue
            h = rng.uniform(.6, 1.3); s.n['vents'] += 1
            if rng.random() < .5: tube(M, 'TrimNear', f[0], .16, z, z+h, gal, 5, cap=False, tag='vent'); tube(M, 'TrimNear', f[0], .3, z+h, z+h+.16, gal, 5, tag='vent')
            else: box(M, 'TrimNear', f[0], f[1], .75, .75, z, z+h*.8, gal, tag='vent')

    # -- tower tops
    def tower(s, r, top):
        C, M, b = s.c, s.M, r['b']; P = C.poly[b]; fr = Frame(P); R = thick(P); z, g = r['roof'], r['ground']; rng = random.Random(b*13+7); lid = bld(r, roof=True); big = min(1.5, max(.6, r['height']/65)); glassy = r['type'] in (7, 8, 9) or rng.random() < .4
        skin = bld(r, win=r['win'] if r['win'] in (4, 7, 8, 9) else 8 if glassy else None); glass = bld(r, wall=15, win=8, tint=r['glass']); at = lambda c, *a, **k: trim(c, *a, b=b, **k); T = 'tower top'
        if top == 'stepped':
            q, zz = P, z
            for i in range(3 if big > .8 else 2):
                q2 = shrink(q, min(2.6, R*.2) if i else min(3.2, R*.24)); h = (5.2, 4.2, 3.4)[i] * big
                if q2 is None or q2.area < 25: break
                extrude(M, 'Bld', q2, zz, zz+h, skin, g, lid, T); q, zz = q2, zz+h
                for _, p, w, u, n, l in edges(ring_of(q)): wall_quad(M, 'TrimFar', (p[0]+n[0]*.04, p[1]+n[1]*.04), (w[0]+n[0]*.04, w[1]+n[1]*.04), zz-.3, zz+.12, n, at(r['trim'], .5, .2), g, tag=T)
            if q is P: return False
            tube(M, 'TrimFar', q.representative_point().coords[0], .14, zz, zz+5*big, at(STEEL, .4, .7), 4, r1=.05, tag=T)
        elif top == 'slanted':
            h0, h1 = 1.2, min(11., max(5., fr.b*.9)*big); sg = rng.choice((-1, 1)); al = rng.random() < .35 and fr.a < 16; k = (h1-h0)/2/(fr.a if al else fr.b); pl = [fr.plane(sg*k, 0, (h0+h1)/2) if al else fr.plane(0, sg*k, (h0+h1)/2)]
            pitched(M, 'TrimFar', P, P, pl, z, at((.46, .52, .54) if glassy else (.40, .41, .42), .35, .3), g, wall=glass if glassy else skin, tag=T)
            for _, p, q, u, n, l in edges(ring_of(P)):   # bright line along the sloping edge
                y = [z + low(pl, *w) for w in (p, q)]; o = .05; wall_quad(M, 'TrimFar', (p[0]+n[0]*o, p[1]+n[1]*o), (q[0]+n[0]*o, q[1]+n[1]*o), (y[0]-.35, y[1]-.35), (y[0]+.1, y[1]+.1), n, at(r['trim'], .4, .3), g, tag=T)
        elif top == 'curved':
            H = min(8.5, fr.b*.75)*big; n = 8; x = [-math.cos(math.pi*i/n)*fr.b for i in range(n+1)]; y = [.8 + H*math.sin(math.pi*i/n) for i in range(n+1)]; pl = [fr.plane(0, (y[i+1]-y[i])/(x[i+1]-x[i]), y[i]-x[i]*(y[i+1]-y[i])/(x[i+1]-x[i])) for i in range(n)]
            pitched(M, 'TrimFar', P, P, pl, z, at(COPPER if rng.random() < .15 else (.62, .66, .68), .3, .6), g, wall=glass if glassy else skin, tag=T)
        elif top == 'mechanical':
            q = shrink(P, min(2.6, R*.22)) or P; h = min(8., 5.2*big+rng.uniform(0, 1.5)); extrude(M, 'Bld', q, z, z+h, bld(r, wall=rng.choice((12, 13, 12)), tint=rng.choice(((.30, .32, .34), (.55, .57, .58), (.42, .40, .37)))), g, lid, T); ri = ring_of(q); o = offset(ri, [.16]*(len(ri)-1))
            for i in range(3):                            # louvre bands
                zz = z + 1 + i*(h-1.6)/2.4
                for e, p, w, u, n, l in edges(ri):
                    if l > 1.2: wall_quad(M, 'TrimFar', o[e], o[e+1], zz, zz+.34, n, at(STEEL, .45, .5), g, tag=T); M.face('TrimFar', [(*o[e], zz), (*o[e+1], zz), (*w, zz), (*p, zz)], DOWN, [(0, 0)]*4, at(shade(STEEL, .6), .6, .3), T)
            qq = shrink(q, .8); used = []
            for _ in range(3):
                f = s.place(qq, Frame(qq), used, 2.6, 2.6, rng) if qq is not None and qq.area > 9 else None
                if f: tube(M, 'TrimFar', f[0], 1.15, z+h, z+h+1.5, at((.62, .63, .62), .5, .4), 8, r1=1.0, tag=T)
        elif top == 'copper':
            rect = inner_rect(P, fr); body = fr.rect(*rect) if rect and rect[0]*rect[1]*4 > P.area*.45 else None; q = P if body is None or P.area/(4*fr.a*fr.b) > .9 else body; f2 = Frame(q); k = rng.uniform(1.15, 1.5); H = min(11., f2.b*k*.8); base = 2.6 if r['height'] > 38 else .9
            pl = [f2.plane(*w) for w in ((0, -k, k*f2.b), (0, k, k*f2.b), (-k, 0, k*f2.a), (k, 0, k*f2.a), (0, 0, H))]; extrude(M, 'Bld', q, z, z+base, bld(r), g, None, T); green = at(rng.choice((COPPER, (.42, .62, .53), (.34, .55, .50))), .6, .1)
            cover = C.outside(b, q.buffer(.4, join_style='mitre', mitre_limit=2)); cover = q if cover is None or C.over_road(sh.get_coordinates(cover)) else cover; pitched(M, 'TrimFar', cover, q, pl, z+base, green, g, eave=.35, tag=T)
            for sd in (-1, 1):                           # row of dormers
                m = max(1, int(f2.a*2 // 6)); y = f2.b*.72; dh = 1.7; d = dh/k
                for i in range(m):
                    x = ((i+.5)/m-.5)*2*f2.a*.72; c = f2.at(x, sd*y); h0 = low(pl, *c); zb, zt = z+base+h0, z+base+h0+dh
                    if not sh.contains_xy(q, *c) or h0 < .3 or h0 > H-1.8: continue
                    box(M, 'Bld', f2.at(x, sd*(y-d/2)), f2.u, 1.7, d, zb-.02, zt, bld(r), g, faces='fbsl', tag=T); box(M, 'TrimFar', f2.at(x, sd*(y+.03)), f2.u, 1.0, .06, zb+.35, zb+1.4, at((.16, .20, .22), .15, .1), faces='fb', tag=T); rA, rB = f2.at(x, sd*(y+.15)), f2.at(x, sd*(y-d-.5))
                    for sg in (-1, 1): M.face('TrimFar', [(*f2.at(x+sg, sd*(y+.15)), zt), (*f2.at(x+sg, sd*(y-d-.4)), zt), (*rB, zt+.7), (*rA, zt+.7)], (f2.u[0]*sg*.7, f2.u[1]*sg*.7, 1), [(0, 0)]*4, green, T)
                    M.face('Bld', [(*f2.at(x-.85, sd*y), zt), (*f2.at(x+.85, sd*y), zt), (*f2.at(x, sd*y), zt+.6)], (f2.v[0]*sd, f2.v[1]*sd, 0), [(0, 0), (1, 0), (.5, 1)], bld(r), T)
            if rng.random() < .6: tube(M, 'TrimFar', f2.c, .16, z+base+min(H, k*f2.b)-.3, z+base+H+6*big, green, 5, r1=.04, tag=T)
        elif top == 'lit':
            q = shrink(P, min(1.7, R*.15)) or P; h = min(7.5, 4.6*big+rng.uniform(0, 1.2)); extrude(M, 'Bld', q, z, z+h, glass, g, lid, T); hue = rng.choice(((1., .84, .58), (1., .93, .80), (.70, .90, 1.), (.62, .95, .86))); ri = ring_of(q)
            for z0, z1, o, gl in ((.05, .4, .06, .55), (h-.15, h+.5, .12, .9)):
                oo = offset(ri, [o]*(len(ri)-1))
                for e, p, w, u, n, l in edges(ri): wall_quad(M, 'TrimFar', oo[e], oo[e+1], z+z0, z+z1, n, at(hue, .4, glow=gl), g, tag=T)
            for _, p, w, u, n, l in edges(ri):
                m = max(1, round(l/5.5))
                for i in range(m): x = i*l/m; box(M, 'TrimFar', (p[0]+u[0]*x+n[0]*.1, p[1]+u[1]*x+n[1]*.1), u, .22, .2, z, z+h+.5, at(r['trim'], .4, .4), faces='fsl', tag=T)
            f = Frame(q); rr = inner_rect(q, f)
            if rr: box(M, 'TrimFar', f.at(rr[2], rr[3]), f.u, rr[0], rr[1], z+h, z+h+2.6*big, at((.40, .42, .44), .5, .4), tag=T)
        elif top == 'fins':
            q = shrink(P, .45) or P; h = min(6.8, 4.4*big+rng.uniform(0, 1)); c = at(r['trim'] if sum(r['trim']) > 1.2 else (.80, .81, .80), .45, .4); step = max(2.4, q.exterior.length/38)
            for _, p, w, u, n, l in edges(ring_of(q)):
                m = max(1, round(l/step))
                for i in range(m): x = (i+.5)*l/m; box(M, 'TrimFar', (p[0]+u[0]*x, p[1]+u[1]*x), u, .14, .6, z, z+h, c, faces='fbsl', tag=T)
                if l > .8: box(M, 'TrimFar', ((p[0]+w[0])/2, (p[1]+w[1])/2), u, l, .3, z+h, z+h+.3, c, faces='fbtu', tag=T)
            i = shrink(P, min(4., R*.36))
            if i is not None: extrude(M, 'Bld', i, z, z+h*.7, bld(r, wall=12, tint=(.34, .36, .38)), g, lid, T)
        elif top == 'penthouse':
            q = shrink(P, min(3.4, R*.3)); o = shrink(P, min(1.0, R*.08))
            if q is None or o is None or q.area < 20: return False
            h = 3.7 if big < 1 else 6.4; extrude(M, 'Bld', q, z, z+h, glass, g, None, T); c = at(r['trim'] if sum(r['trim']) > 1.4 else WHITE, .6); extrude(M, 'TrimFar', o, z+h, z+h+.42, c, g, at((.58, .58, .57), .9), T, under=True)
            for _, p, w, u, n, l in edges(ring_of(o)):
                if l > 5: box(M, 'TrimFar', (p[0]+u[0]*.6-n[0]*.5, p[1]+u[1]*.6-n[1]*.5), u, .3, .3, z, z+h, c, faces='fbsl', tag=T)
            f = Frame(q); rr = inner_rect(q, f)
            if rr: box(M, 'TrimFar', f.at(rr[2]+rr[0]*.2, rr[3]), f.u, rr[0]*.9, rr[1]*.9, z+h+.42, z+h+3.2*big, at((.52, .53, .53), .6, .3), tag=T)
        s.n['top: ' + top] += 1; return True

    def beacon(s, r, first, tall):
        """Red light on the highest point, on a mast for the tallest towers. first = where this tower's faces start."""
        M, b = s.M, r['b']; v = [p for k in ('Bld', 'TrimFar') if k in M.r for p in M.r[k]['v'][first.get(k, 0):]]; c = s.c.poly[b].centroid.coords[0]
        if not v: return
        zt = max(p[2] for p in v); hi = [p for p in v if p[2] > zt-.25]; q = min(hi, key=lambda p: math.dist(p[:2], c)); d = math.dist(q[:2], c); k = min(1., .8/max(d, .01)) if len(hi) > 8 or d > 1 else 0.; x, y = q[0]+(c[0]-q[0])*k, q[1]+(c[1]-q[1])*k; h = 1.6
        if tall: h = 7 + 9*((r['seed']*5.3) % 1); tube(M, 'TrimFar', (x, y), .24, zt-1.2, zt+h*.55, trim(STEEL, .45, .6, b=b), 5, r1=.15, cap=False, tag='mast'); tube(M, 'TrimFar', (x, y), .13, zt+h*.55, zt+h, trim(STEEL, .45, .6, b=b), 4, r1=.05, cap=False, tag='mast'); s.n['masts'] += 1
        else: tube(M, 'TrimFar', (x, y), .07, zt-.8, zt+h, trim(DARK, .5, .4, b=b), 4, cap=False, tag='mast')
        for z, w in ((zt+h, .42),) + (((zt+h*.55, .3),) if tall else ()): box(M, 'TrimFar', (x, y), (1, 0), w, w, z, z+w, trim((1., .10, .06), .4, glow=1., b=b), faces='fbslt', tag='mast')
        s.n['red lights'] += 1

    def run(s):
        C = s.c; have = C.modelled_tops(); names = dict(skyline_crowns17='has a HeroCrown', landmarks11='landmark', civic_skytrain24='civic landmark', skyline15='Harbour Centre or Canada Place'); gone = set(map(str, load(DT / 'landmarks11.json')['overlap_shell_ids']))
        for b, x in enumerate(C.shells):
            if str(x['id']) in gone: s.skipped[b] = 'replaced by a landmark'
            elif b in have: s.skipped[b] = names[have[b]]
            elif C.protected(b): s.skipped[b] = 'Mainland or Hamilton front'
        for b in load(HERE / f'excluded{R3}.json'): s.skipped[b] = 'replaced by a landmark'
        for b in (520, 1210, 1234, 626): s.skipped[b] = 'HeroCrown from geo_crowns.py'
        ok = [b for b in range(len(C.rows)) if b not in s.skipped]; towers = [b for b in ok if C.rows[b]['height'] >= 27 and 130 < C.poly[b].area < 5200 and C.rows[b]['type'] not in (0, 1, 3, 4) and thick(C.poly[b]) > 4]
        masts = set(sorted(towers, key=lambda b: -C.rows[b]['height'])[:120:2]) | set(sorted(towers, key=lambda b: -C.rows[b]['height'])[:14]); s.choose_tops(towers); say(len(towers), 'towers get a top,', len(s.skipped), 'buildings skipped')
        for b in ok:
            r = C.rows[b]; k = s.kind(r); ty = r['type']; rng = random.Random(b*7919 + int(r['seed']*1e5)); P = C.poly[b]; fr = Frame(P); fill = P.area / max(1, 4*fr.a*fr.b)
            if b in s.tops:
                t = s.tops[b]; first = {k: len(v['v']) for k, v in s.M.r.items()}
                if not s.tower(r, t): s.tops[b] = t = 'mechanical'; s.tower(r, t)
                if t not in ('slanted', 'curved') and not (t == 'copper' and fill > .9): s.parapet(r, rng.uniform(.5, .95), {}, r['trim'], .2)
                if r['height'] >= 68: s.beacon(r, first, b in masts)
                continue
            if (any(w in k for w in ('gable', 'hip', 'pitched')) or (ty == 3 and 'flat' not in k)) and 1.5 < fr.b < 9.5 and fill > .5 and r['height'] < 16: s.house(r, 'hip' in k or ('gable' not in k and rng.random() < .35) or fr.a/fr.b < 1.12); continue
            deep = 2 if 'deep' in k or 'bracket' in k else 1 if 'cornice' in k else 0 if ty == 4 and rng.random() < .4 else None
            h = {0: rng.uniform(.8, 1.3), 1: rng.uniform(.7, 1.1), 2: 1.2, 4: rng.uniform(.5, .9), 5: rng.uniform(.3, .55), 10: rng.uniform(.6, 1.8), 13: 1.1}.get(ty, rng.uniform(.45, 1.1)); done = s.cornice(r, h, deep) if deep is not None else {}
            s.parapet(r, h, done, r['trim'] if ty in (0, 1, 2, 4, 11) else shade(r['trim'], .92))
            if ty in (0, 1, 2) and r['height'] < 24 and ('pediment' in k or 'stepped' in k or rng.random() < .33): s.pediment(r, h, rng.randrange(3))
            s.items(r, rng)
        return s


def checks(city, meshes):
    """Prints and returns the numeric self-checks for a finished mesh file."""
    bad = Counter()
    for k, m in meshes.items():
        v, t, n = np.array(m['v']), np.array(m['t']), np.array(m['n']); q = v[t]; f = np.cross(q[:, 2]-q[:, 0], q[:, 1]-q[:, 0]); L = np.linalg.norm(f, axis=1); d = (f * n[t[:, 0]]).sum(1) / np.maximum(L, 1e-9)
        bad['wound against normal'] += int(((d < .5) & (L > 40)).sum()); bad['slivers'] += int((L < 2).sum()); bad['not finite'] += int(sum((~np.isfinite(np.array(m[x], float))).sum() for x in m)); bad['bad normals'] += int((abs(np.linalg.norm(n, axis=1)-1) > .02).sum())
        b = np.array(m['uv4'] if k.startswith('Bld') else m['uv2'])[:, 1].astype(int); p = sh.points(v[:, :2]/100); near = city.road.query(v[:, :2]/100)[0] < CARRIAGEWAY-.05; bad['over a road'] += int((near & (sh.distance(p, np.array(city.poly, object)[b]) > .06)).sum()); bad['own footprint already in the road'] += int(near.sum()); bad.update({f'road: building {q}': 1 for q in set(b[near & (sh.distance(p, np.array(city.poly, object)[b]) > .06)])})
    say('checks', dict(bad)); return bad
def role_count(meshes):
    c = Counter()
    for k, m in meshes.items(): c[k.split('_')[0]] += len(m['t'])
    return c


if __name__ == '__main__':
    table = sys.argv[1] if len(sys.argv) > 1 else HERE / f"buildings{R3 or '47'}.json"; out = sys.argv[2] if len(sys.argv) > 2 else HERE / f'geo_roofs{R3}.json'
    city = City(table); say('loaded'); R = Roofs(city).run(); say('built'); meshes = R.M.save(out, tops={str(b): t for b, t in R.tops.items()}, skipped={str(b): w for b, w in R.skipped.items()}); say('saved', len(meshes), 'chunks')
    role = role_count(meshes); say('triangles', sum(role.values()), dict(role)); say(dict(R.M.count)); say(dict(R.n)); bad = checks(city, meshes); worst = []; stick = Counter()                                       # how far anything reaches past its own building
    for k, m in meshes.items(): v = np.array(m['v']); b = np.array(m['uv4'] if k.startswith('Bld') else m['uv2'])[:, 1].astype(int); d = sh.distance(sh.points(v[:, :2]/100), np.array(city.poly, object)[b]); w = d; stick['over 5 cm'] += int((w > .07).sum()); stick['over 90 cm'] += int((w > .9).sum()); worst += [(round(float(w[i]), 2), int(b[i]), k) for i in np.where(w > .9)[0][:3]]
    say('reach past the outline (corners)', dict(stick), '; cornice walls', len(R.cornices), sorted(worst)[-6:]); mid = np.array([p.centroid.coords[0] for p in city.poly]); T = sorted(R.tops); tree = cKDTree(mid[T]); same = [(T[i], T[j]) for i, j in tree.query_pairs(75) if R.tops[T[i]] == R.tops[T[j]]]
    say('towers within 75 m with the same top', len(same), 'of', len(tree.query_pairs(75)), 'pairs'); say('skipped', dict(Counter(R.skipped.values()))); assert not bad['not finite'] and not bad['wound against normal']
