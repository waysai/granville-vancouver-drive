"""Step 9 of BUILDING_VARIETY_PLAN.md: twelve one-of-a-kind buildings. Visual only: the old invisible boxes stay solid.
  uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_unique.py [--render [name ...]]
Reads shells.json, buildings47.json, kit_top.json, routes.json, district.json. Writes geo_unique.json:
  meshes      UBld_* (shared building layout), UTrim_* and UTrimNear_* (Trim layout, Near = hide beyond 250 m), 960 m chunks, cm
  replace     building indexes whose skin, roof, depth and balconies are left out
  drop_kits   the ones that also need their street kit (posts, canopy, shop windows, signs, StreetNew) left out: they have their own ground floor
  rows        changes to the building table {b: {tint, trim, glass, wall, win, type}} so that the table texture gives the right frames and glass
  places      a road camera for each building
Inspired by Vancouver, not copies. The names are invented. Work is in metres, z is measured from the building's own ground."""
import json, math, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, shapely as sh, shapely.ops
from scipy.spatial import cKDTree
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent; DT = HERE.parents[1] / 'Downtown'; ROOT = HERE.parents[2]; sys.path.insert(0, str(DT))
t0 = time.time(); load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time()-t0:5.1f}s', *a, flush=True)
SH = load(DT / 'shells.json'); BB = load(HERE / 'buildings47.json')['buildings']; KT = {(b, w): h for b, w, h in load(HERE / 'kit_top.json')['walls']}
CH = 96000.0; UP, DOWN = (0, 0, 1.), (0, 0, -1.)
COPPER, WHITE, DARK, STEEL, GOLD = (.36, .60, .52), (.88, .87, .83), (.07, .075, .085), (.52, .54, .56), (.80, .62, .28)
LEAF, LEAF2 = (.24, .38, .17), (.34, .46, .21)
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)


class Buf:
    def __init__(s): s.r = defaultdict(lambda: dict(v=[], n=[], uv=[], a=[], t=[])); s.b = -1
    def face(s, role, P, N, uv, attr):
        """Convex face. N: one normal or one per corner. Winding follows the normal."""
        P = np.asarray(P, float); N = np.asarray(N, float); N = np.tile(N, (len(P), 1)) if N.ndim == 1 else N; uv = np.asarray(uv, float); r = s.r[role, s.b]; i = len(r['v']); m = N.mean(0); T = []
        for k in range(1, len(P) - 1):
            c = np.cross(P[k+1] - P[0], P[k] - P[0]); L = np.linalg.norm(c)
            if L < 1e-5: continue
            T.append((i, i+k, i+k+1) if c @ m > 0 else (i, i+k+1, i+k))
        if not T: return
        r['v'] += P.tolist(); r['n'] += N.tolist(); r['uv'] += uv.tolist(); r['a'] += [attr] * len(P); r['t'] += T
G = Buf()


class Bd:
    """One plot: ring counter-clockwise as in geo_skin.py, wall w runs from corner w to w + 1."""
    def __init__(s, b):
        x = BB[b]; s.b, s.x, s.g, s.h, s.seed = b, x, x['ground'], x['height'], x['seed']; r = np.asarray(SH[b]['outline'], float); r = r[:-1] if np.allclose(r[0], r[-1]) else r
        s.ring = r if sh.Polygon(r).exterior.is_ccw else r[::-1]; s.poly = sh.Polygon(s.ring); s.c = np.array(s.poly.centroid.coords[0]); G.b = b
        s.top = max([h for (q, _), h in KT.items() if q == b] or [0]); s.kits = {w: h for (q, w), h in KT.items() if q == b}
    def F(s, w): return Fr(s.ring[w], s.ring[(w + 1) % len(s.ring)])
class Fr:
    """Wall frame: s along, o outward, z up."""
    def __init__(s, a, b): s.a = np.asarray(a, float)[:2]; d = np.asarray(b, float)[:2] - s.a; s.L = float(np.hypot(*d)); s.u = d / s.L; s.n = np.array([s.u[1], -s.u[0]])
    def P(s, x, o, z): return [*(s.a + s.u * x + s.n * o), z]
    def V(s, x, o, z=0): return [*(s.u * x + s.n * o), z]
    def sub(s, o): f = Fr(s.a, s.a + s.u); f.a = s.a + s.n * o; f.L = s.L; return f


def B(wall, win, tint, fh=3.5, bw=3.2, gh=3.0, H=50., alpha=1): return ('B', wall, win, fh, bw, H, gh, *tint, alpha)
def T(col, rough=.6, metal=0., glow=0.): return ('T', rough, metal, glow, *col, 1)
def bays(m, a, fit=True):
    a = list(a); a[4] = m / max(1, round(m / a[4])) if fit else a[4]; return tuple(a)
def role(a, near=False): return 'UBld' if a[0] == 'B' else 'UTrimNear' if near else 'UTrim'


def quad(f, a, s0, s1, o0, o1, z0, z1, near=False, fit=True, us=0.):
    """Vertical strip in a wall frame from (s0, o0) to (s1, o1): faces outward."""
    p, q = f.P(s0, o0, 0)[:2], f.P(s1, o1, 0)[:2]; L = math.hypot(q[0]-p[0], q[1]-p[1])
    if L < .01 or z1 - z0 < .005: return
    n = [(q[1]-p[1]) / L, -(q[0]-p[0]) / L, 0]; a = bays(L, a, fit) if a[0] == 'B' else a
    G.face(role(a, near), [[*p, z0], [*p, z1], [*q, z1], [*q, z0]], n, [[us, z0], [us, z1], [us+L, z1], [us+L, z0]], a)
def box(f, a, s0, s1, o0, o1, z0, z1, near=False, skip='k', top=None):
    """Box in a wall frame. skip: f front, k back, l, r, t, b."""
    r = role(a, near); fa = {'f': ([(s0, o1, z0), (s0, o1, z1), (s1, o1, z1), (s1, o1, z0)], (0, 1, 0)), 'k': ([(s0, o0, z0), (s0, o0, z1), (s1, o0, z1), (s1, o0, z0)], (0, -1, 0)), 'l': ([(s0, o0, z0), (s0, o0, z1), (s0, o1, z1), (s0, o1, z0)], (-1, 0, 0)),
          'r': ([(s1, o0, z0), (s1, o0, z1), (s1, o1, z1), (s1, o1, z0)], (1, 0, 0)), 't': ([(s0, o0, z1), (s0, o1, z1), (s1, o1, z1), (s1, o0, z1)], (0, 0, 1)), 'b': ([(s0, o0, z0), (s0, o1, z0), (s1, o1, z0), (s1, o0, z0)], (0, 0, -1))}
    for k, (P, n) in fa.items():
        if k in skip: continue
        uv = [(x, y) if k in 'tb' else (x if k in 'fk' else y, z) for x, y, z in P]; at = top if top and k == 't' else a; G.face(role(at, near), [f.P(*p) for p in P], f.V(*n), uv, at)
def beam(p, q, w, h, a, near=False, side=None):
    """Square bar from p to q (any direction)."""
    p, q = np.asarray(p, float), np.asarray(q, float); d = unit(q - p); x = unit(side) if side is not None else unit(np.cross(d, (0, 0, 1)) if abs(d[2]) < .95 else (1, 0, 0)); x = unit(x - d * (x @ d)); y = np.cross(d, x); L = np.linalg.norm(q - p)
    for m, o, k in ((x, y, h), (y, x, w), (-x, y, h), (-y, x, w)):
        c = m * ((w if m is x or np.allclose(abs(m @ x), 1) else h) / 2); G.face(role(a, near), [p + c - o*k/2, p + c + o*k/2, q + c + o*k/2, q + c - o*k/2], m, [(0, 0), (k, 0), (k, L), (0, L)], a)
def cap(poly, z, a, up=True, near=False):
    for part in sh.get_parts(poly):
        if part.geom_type != 'Polygon' or part.area < .01: continue
        for t in sh.get_parts(sh.constrained_delaunay_triangles(part)): q = np.asarray(t.exterior.coords)[:3]; G.face(role(a, near), np.c_[q, np.full(3, z)], UP if up else DOWN, q, a)
ROOF = lambda g=.42: B(8, -1, (g + .02, g, g - .02), 3, 3, 3, 50, 0)
def tube(c, prof, n, a, near=False, a0=0., a1=2*math.pi, smooth=True, captop=False):
    """Round shape about a vertical line. prof: (radius, z) from bottom to top."""
    th = np.linspace(a0, a1, n + 1); D = np.c_[np.cos(th), np.sin(th)]; R = max(r for r, _ in prof); s = th * R
    A = list(a);
    if a[0] == 'B': L = R * (a1 - a0); A[4] = L / max(1, round(L / A[4]))
    A = tuple(A)
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        L = math.hypot(r1-r0, z1-z0)
        if L < 1e-4: continue
        nr, nz = (z1-z0) / L, (r0-r1) / L
        for i in range(n):
            j = i + 1; P = [[c[0]+D[k, 0]*r, c[1]+D[k, 1]*r, z] for k, r, z in ((i, r0, z0), (i, r1, z1), (j, r1, z1), (j, r0, z0))]; m = unit(D[i] + D[j]); N = [[*(D[k]*nr), nz] for k in (i, i, j, j)] if smooth else [*(m*nr), nz]
            uv = [(s[k], z if a[0] == 'B' or abs(nz) < .7 else z0 + (L if z == z1 else 0)) for k, z in ((i, z0), (i, z1), (j, z1), (j, z0))]; G.face(role(a, near), P, N, uv, A)
    if captop: r, z = prof[-1]; G.face(role(a, near), [[c[0]+D[k, 0]*r, c[1]+D[k, 1]*r, z] for k in range(n)], UP, D[:n] * r, a if a[0] == 'T' else ROOF())
def mitre(pts, closed):
    """Outward offset direction for each corner of a line whose outside is on its right."""
    p = np.asarray(pts, float); d = np.roll(p, -1, 0) - p; d = d if closed else d[:-1]; n = np.c_[d[:, 1], -d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
    a, b = (np.roll(n, 1, 0), n) if closed else (np.vstack([n[:1], n]), np.vstack([n, n[-1:]])); m = a + b; return m / np.maximum((m * a).sum(1), .35)[:, None], n
def sweep(pts, prof, a, closed=True, near=False, smooth=False, ends=True):
    """Moulding: profile (outward, z) run along a line. Profile goes bottom to top round the outside."""
    p = np.asarray(pts, float); M, n = mitre(p, closed); k = len(p); vn = np.array([unit(m) for m in M]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))]
    for (o0, z0), (o1, z1) in zip(prof, prof[1:]):
        L = math.hypot(o1-o0, z1-z0); nh, nz = (z1-z0) / L, (o0-o1) / L
        for i in range(k if closed else k - 1):
            j = (i+1) % k; P = [[*(p[i]+M[i]*o0), z0], [*(p[i]+M[i]*o1), z1], [*(p[j]+M[j]*o1), z1], [*(p[j]+M[j]*o0), z0]]; N = [[*(vn[q]*nh), nz] for q in (i, i, j, j)] if smooth else [*(n[i]*nh), nz]; w = z0 if abs(nh) > .3 else 0; G.face(role(a, near), P, N, [(s[i], w), (s[i], w+L), (s[i+1], w+L), (s[i+1], w)], a)
    if not closed and ends:
        for i, sg in ((0, -1), (k-1, 1)): d = unit(p[1]-p[0] if i == 0 else p[-1]-p[-2]) * sg; Q = [[*(p[i]+M[i]*o), z] for o, z in prof]; G.face(role(a, near), Q, [*d, 0], [(o, z) for o, z in prof], a)
def strip(pts, nrm, z0, z1, a, near=False, fit=True, u0=0.):
    """Smooth curved wall. uv runs on in metres and the window bays are fitted to its length."""
    p, N = np.asarray(pts, float), np.asarray(nrm, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; a = bays(s[-1], a) if a[0] == 'B' and fit else a
    for i in range(len(p) - 1): G.face(role(a, near), [[*p[i], z0], [*p[i], z1], [*p[i+1], z1], [*p[i+1], z0]], [[*N[i], 0], [*N[i], 0], [*N[i+1], 0], [*N[i+1], 0]], [(u0+s[i], z0), (u0+s[i], z1), (u0+s[i+1], z1), (u0+s[i+1], z0)], a)
def rounded(ring, rad, seg=5):
    """Ring with rounded corners as runs: ('w', two points, normals) and ('c', arc points, normals). rad: radius per corner."""
    p = np.asarray(ring, float); k = len(p); _, n = mitre(p, True); cut = []; arcs = []
    for i in range(k):
        a, b = p[i] - p[i-1], p[(i+1) % k] - p[i]; ang = math.acos(np.clip(unit(a) @ unit(b), -1, 1)); r = rad[i] if hasattr(rad, '__len__') else rad; t = r * math.tan(ang / 2) if r else 0; cut.append(t)
        if r: c = p[i] - unit(a) * t - n[i-1] * r; t0_, t1_ = math.atan2(*n[i-1][::-1]), math.atan2(*n[i][::-1]); d = (t1_ - t0_ + math.pi) % (2*math.pi) - math.pi; th = np.linspace(t0_, t0_ + d, seg + 1); N = np.c_[np.cos(th), np.sin(th)]; arcs.append(('c', c + N * r, N))
        else: arcs.append(None)
    out = []
    for i in range(k):
        if arcs[i]: out.append(arcs[i])
        a, b = p[i], p[(i+1) % k]; u = unit(b - a); out.append(('w', np.array([a + u * cut[i], b - u * cut[(i+1) % k]]), np.array([n[i], n[i]])))
    return out
def line(runs):
    q = []
    for _, p, _ in runs:
        for x in p:
            if not q or np.linalg.norm(x - q[-1]) > .02: q.append(x)
    return np.array(q if np.linalg.norm(q[0] - q[-1]) > .02 else q[:-1])
def ringwalls(d, z0, z1, a, blank=(), only=None, plain=False):
    """The plot's own outline. Behind a street kit windows only show from far away, as in geo_skin.py."""
    for w in range(len(d.ring)):
        if only is not None and w not in only: continue
        f = d.F(w)
        if f.L < .05: continue
        win = a[2] if w not in blank and f.L > 2.4 else -1; A = lambda x: (*a[:2], x, *a[3:]); kt = d.kits.get(w, 0)
        if plain: quad(f, A(-1), 0, f.L, 0, 0, z0, z1); continue
        kt = z1 if kt and z1 - kt < 2.6 else kt
        if win >= 0 and kt > z0: quad(f, A(-(win + 2)), 0, f.L, 0, 0, z0, min(kt, z1)); quad(f, A(win), 0, f.L, 0, 0, min(kt, z1), z1)
        else: quad(f, A(win), 0, f.L, 0, 0, z0, z1)
ICO = None
def blob(c, r, col, seed=0, near=False, sub=1):
    global ICO
    if ICO is None:
        g = (1 + 5**.5) / 2; v = [unit(x) for x in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
        t = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),(3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]; ICO = [(v, t)]; w = list(v); idx = {}
        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in idx: idx[k] = len(w); w.append(unit(v[a] + v[b]))
            return idx[k]
        s = []; [s.extend(((a, mid(a, b), mid(a, c)), (b, mid(b, c), mid(a, b)), (c, mid(a, c), mid(b, c)), (mid(a, b), mid(b, c), mid(a, c)))) for a, b, c in t]; ICO.append((w, s))
    v, t = ICO[sub]; R = np.random.default_rng(seed); r = np.asarray(r, float) * np.ones(3); q = [np.asarray(c) + x * r * R.uniform(.80, 1.12) for x in v]; a = T(col, .9)
    for f in t: G.face(role(a, near), [q[i] for i in f], [unit(v[i] / r + (0, 0, .25)) for i in f], [(q[i][0] + q[i][1], q[i][2]) for i in f], a)
FONT = {'V': [(0, 7, 2, 0), (2, 0, 4, 7)], 'E': [(0, 0, 0, 7), (0, 7, 4, 7), (0, 3.6, 3.2, 3.6), (0, 0, 4, 0)], 'S': [(4, 7, 0, 7), (0, 7, 0, 3.6), (0, 3.6, 4, 3.6), (4, 3.6, 4, 0), (4, 0, 0, 0)], 'P': [(0, 0, 0, 7), (0, 7, 4, 7), (4, 7, 4, 3.4), (4, 3.4, 0, 3.4)], 'R': [(0, 0, 0, 7), (0, 7, 4, 7), (4, 7, 4, 3.4), (4, 3.4, 0, 3.4), (1.6, 3.4, 4, 0)],
        'A': [(0, 0, 2, 7), (2, 7, 4, 0), (.8, 2.6, 3.2, 2.6)], 'L': [(0, 7, 0, 0), (0, 0, 4, 0)], 'T': [(0, 7, 4, 7), (2, 7, 2, 0)], 'U': [(0, 7, 0, 0), (0, 0, 4, 0), (4, 0, 4, 7)]}
def text(f, word, s, z, h, o, a, down=False, near=False, th=.17):
    """Letters built from flat strokes on a wall frame, centred on s, o in front of it. down: one under the other. Seen from outside, s runs to the left."""
    k = -h / 7; x = s + (h*2/7 if down else (len(word)*.82 - .25)*h/2)
    for c in word:
        for x0, y0, x1, y1 in FONT.get(c, []):
            p, q = np.array([x + x0*k, z - y0*k]), np.array([x + x1*k, z - y1*k]); d = unit(q - p); m = np.array([-d[1], d[0]]) * h * th / 2; e = d * h * th / 2; P = [p - e - m, p - e + m, q + e + m, q + e - m]; G.face(role(a, near), [f.P(*(v[0], o, v[1])) for v in P], f.V(0, 1), P, a)
        if down: z -= h * 1.32
        else: x -= h * .82
def rail(pts, z, h, a, closed=False, near=True): sweep(pts, [(0, z), (.05, z), (.05, z+h), (0, z+h)], a, closed, near)
ROWS, PLACES, DROP, REPL, INFO = {}, [], [], [], {}
def row(d, **k): ROWS[d.b] = {**k}; REPL.append(d.b)
def arch(f, s0, s1, z0, z1, o, a, seg=6, near=False, depth=.4):
    """Panel with a round-headed opening cut from it: spandrel over an arch springing at z0."""
    r = (s1 - s0) / 2; c = (s0 + s1) / 2; th = np.linspace(math.pi, 0, seg + 1); X = [(c + r*math.cos(t), z0 + min(r, z1 - z0 - .12)*math.sin(t)) for t in th]
    for p, q in zip(X, X[1:]):
        P = [(p[0], p[1]), (p[0], z1), (q[0], z1), (q[0], q[1])]; G.face(role(a, near), [f.P(x, o, z) for x, z in P], f.V(0, 1), P, a); m = ((p[0]+q[0])/2 - c, (p[1]+q[1])/2 - z0); G.face(role(a, near), [f.P(p[0], o, p[1]), f.P(q[0], o, q[1]), f.P(q[0], o-depth, q[1]), f.P(p[0], o-depth, p[1])], f.V(-m[0], 0, -m[1]), [(0, 0), (1, 0), (1, depth), (0, depth)], a)


# =================================================================== 1. wedge-shaped brick corner, Gastown
def wedge():
    d = Bd(1734); name = 'Keeler Block'; red, cream, green = (.66, .36, .28), (.86, .80, .67), (.17, .27, .23); row(d, tint=red, trim=cream, glass=(.22, .27, .30), wall=0, win=1, type=1)
    base = max(d.top + .15, 5.3); ringwalls(d, -5, base, B(0, 1, red, 3.5, 3.0, base, 21), blank=()); fh = 3.05; top = base + fh*3 + 3.0
    q = d.ring[[0, 1, 2]].copy(); f1, f3 = d.F(1), d.F(3); A = np.array([f1.u, -f3.u]).T; t = np.linalg.solve(A, d.ring[0] - d.ring[1]); q[2] = d.ring[1] + f1.u * t[0]      # sharp point of the two street walls
    runs = rounded(q, [1.0, 0, 2.3], 7); ln = line(runs)
    for z0, z1, win, fh in ((base, base + fh*3, 1, fh), (base + fh*3, top, 0, 3.0)):
        for k, p, n in runs: strip(p, n, z0, z1, B(0, win, red, fh, 2.0 if k == 'c' else 2.9, z0, z1 + .3))
    sweep(d.ring, [(0, base-.5), (.35, base-.25), (.42, base+.05), (0, base+.1)], T(cream, .7)); cap(d.poly, base + .06, T(cream, .8))
    sweep(ln, [(0, base+fh*3-.12), (.22, base+fh*3), (.22, base+fh*3+.2), (0, base+fh*3+.26)], T(cream, .7), smooth=False)
    # deep cornice on brackets, stepped parapet over the prow
    sweep(ln, [(0, top), (.25, top+.12), (.35, top+.5), (1.0, top+.75), (1.1, top+1.15), (0, top+1.2)], T(green, .55)); sweep(ln, [(0, top+1.2), (0, top+1.95), (-.3, top+1.95)], B(0, -1, red, 3, 3, 3, 40)); cap(sh.Polygon(ln), top + 1.3, ROOF(.36))
    for k, p, n in runs:                                                       # brackets and brick piers
        L = np.linalg.norm(p[-1] - p[0]); f = Fr(p[0], p[-1])
        if k == 'w':
            m = max(1, round(L / 2.9)); st = L / m
            for i in range(m + 1): s = min(max(i * st, .3), L - .3); box(f, B(0, -1, red, 3, 3, 3, 40), s-.3, s+.3, 0, .16, base+.1, top, skip='kbt'); box(f, T(cream, .7), s-.14, s+.14, 0, .78, top+.1, top+.72, near=True)
            for i in range(m * 2): s = (i + .5) * st / 2; box(f, T(cream, .7), s-.09, s+.09, 0, .6, top+.35, top+.68, near=True, skip='kt')
    k, p, n = runs[-2] if runs[-2][0] == 'c' else [r for r in runs if r[0] == 'c'][-1]; c = p.mean(0) - n.mean(0) * 1.6; H = d.h*1.25; tube(c, [(1.9, top+1.2), (1.9, top+1.75), (2.15, top+1.85), (2.15, top+2.0)], 14, T(cream, .7)); tube(c, [(2.05, top+2.0), (1.75, top+2.0+(H-top-2.4)*.45), (1.05, H-.65), (.18, H-.4), (.03, H)], 14, T(COPPER, .5, .1))
    for ch in ((.35, .5), (.6, .45)): x = q[0]*(1-ch[0]) + (q[1]*ch[1] + q[2]*(1-ch[1]))*ch[0]; g = Fr(x, x + d.F(0).u); box(g, B(0, -1, red, 3, 3, 3, 40), -.8, .8, -.5, .5, top+1.3, top+2.7, skip='b'); box(g, T(cream, .7), -.95, .95, -.65, .65, top+2.7, top+2.9, skip='')
    return d, name, 'wedge'


# =================================================================== 2. grand hotel with green copper roofs, Burrard and Georgia
def hotel():
    d = Bd(587); name = 'The Grand Cordillera'; stone, pale = (.80, .75, .65), (.86, .82, .73); row(d, tint=stone, trim=(.60, .56, .48), glass=(.24, .30, .33), wall=4, win=1, type=2); cu, cu2 = T(COPPER, .55, .1), T((.30, .52, .45), .6, .1)
    o = d.ring[9]; e2 = unit(d.ring[10] - o); e1 = unit(d.ring[15] - d.ring[14]); base = 13.2; X = lambda a, b: o + e1*a + e2*b
    ringwalls(d, -5, base, B(4, 0, stone, 3.75, 3.4, 5.7, base + .3), blank=(17,)); cap(d.poly, base, ROOF(.45)); sweep(d.ring, [(0, base-.55), (.45, base-.2), (.5, base+.15), (.1, base+.2), (.1, base+.9), (-.2, base+.9)], T(pale, .75)); sweep(d.ring, [(0, 5.75), (.18, 5.85), (.18, 6.15), (0, 6.2)], T(pale, .75))
    def block(a0, a1, b0, b1, ev, rise, ins, sides='fblr', dm=(), roof=True, z=base):
        """Stone body with string courses, eaves and a steep bell-shaped copper roof."""
        R = np.array([X(a0, b0), X(a0, b1), X(a1, b1), X(a1, b0)]); R = R if sh.Polygon(R).exterior.is_ccw else R[::-1]; fh = 3.5
        for i in range(4): f = Fr(R[i], R[(i+1) % 4]); quad(f, B(4, 1, stone, (ev-3.6-z)/round((ev-3.6-z)/fh), 2.9, z, ev-3.3), 0, f.L, 0, 0, z, ev-3.6); quad(f, B(4, 0, pale, 3.6, 2.9, ev-3.6, ev+.3), 0, f.L, 0, 0, ev-3.6, ev)
        sweep(R, [(0, ev-3.75), (.28, ev-3.6), (.28, ev-3.4), (0, ev-3.35)], T(pale, .75)); sweep(R, [(0, ev-.35), (.6, ev-.05), (.7, ev+.3), (0, ev+.35)], T(pale, .75))
        M, _ = mitre(R, True); lv = [(-.45, ev+.35), (.7, ev+2.0), (ins, ev+rise)]
        for (i0, z0), (i1, z1) in zip(lv, lv[1:]): sweep(R, [(-i0, z0), (-i1, z1)], cu)
        t = R - M*ins; cap(sh.Polygon(t), ev+rise, cu2); sweep(t, [(0, ev+rise-.15), (.22, ev+rise), (.22, ev+rise+.35), (0, ev+rise+.35)], cu2)
        for i in range(4):
            f = Fr(R[i], R[(i+1) % 4]); n = int(f.L / 1.6)                     # standing seams
            for k in range(1, n):
                s = f.L*k/n; e = min(1, max(0, (min(s, f.L-s) - .7) / max(ins - .7, .1))); p, q = np.array(f.P(s, -.68, ev+2.0)), np.array(f.P(s, -.7-(ins-.7)*e+.02, ev+2+(rise-2)*e)); beam(p, q, .09, .12, cu2, near=True, side=[*f.u, 0]) if e > .1 else None
            if dm == 'all' or i in dm:                                          # stone dormers with copper gables
                n = max(1, round(f.L / 5.6)); sl = (ins-.7) / (rise-2)
                for k in range(n):
                    s = f.L*(k+.5)/n; big = n > 2 and k in (0, n-1); w, h = (1.7, 4.3) if big else (1.15, 3.1); z0 = ev+.4; back = -.7 - max(0, h+.4+1.2-2)*sl - .3; fr = .02
                    quad(f, B(4, 1, pale, h, 2*w, z0, z0+h+1), s-w, s+w, fr, fr, z0, z0+h)
                    for sg in (-1, 1): G.face('UTrim', [f.P(s+sg*w, fr, z0), f.P(s+sg*w, fr, z0+h), f.P(s+sg*w, back, z0+h), f.P(s+sg*w, -.7, z0+1.7)], f.V(sg, 0), [(0, 0), (0, h), (3, h), (1, 0)], T(pale, .75)); G.face('UTrim', [f.P(s+sg*(w+.25), fr+.25, z0+h-.1), f.P(s, fr+.25, z0+h+w*1.25), f.P(s, back-w*1.2*sl, z0+h+w*1.25), f.P(s+sg*(w+.25), back, z0+h-.1)], f.V(sg*1.25, 0, 1), [(0, 0), (2, 0), (2, 3), (0, 3)], cu)
                    G.face('UTrim', [f.P(s-w-.12, fr+.02, z0+h), f.P(s, fr+.02, z0+h+w*1.2), f.P(s+w+.12, fr+.02, z0+h)], f.V(0, 1), [(-w, 0), (0, w), (w, 0)], T(pale, .75))
        return R
    W = block(0, 57.5, .4, 18.8, 39, 13.5, 6.4, dm='all'); E = block(0, 75.6, 58.9, 78.9, 39, 13.5, 6.4, dm='all'); C = block(16.4, 42, 15, 63, 46.5, 20, 8.6, dm='all')
    # round corner turrets with copper cones on the four Georgia Street corners, chimneys, a centre lantern
    for a, b in ((1.0, 1.4), (1.0, 17.8), (1.0, 59.9), (1.0, 77.9)): c = X(a, b); tube(c, [(.5, 20), (1.9, 23), (1.9, 23.2)], 10, T(pale, .75)); tube(c, [(1.85, 23.2), (1.85, 42.5)], 10, B(4, 1, pale, 3.7, 2.9, 23.2, 42.8)); tube(c, [(1.9, 42.4), (2.1, 42.8), (2.1, 43.2), (1.5, 45), (.08, 53.5)], 10, cu); tube(c, [(.05, 53.3), (.05, 55)], 4, T(GOLD, .35, .8), near=True)
    for a, b in ((22, 27), (22, 51), (36, 27), (36, 51), (47, 9.6), (64, 69)): c = X(a, b); f = Fr(c, c + e2); z = 60 if a < 40 else 50; box(f, B(4, -1, stone, 3, 3, 3, 90), -1.6, 1.6, -.7, .7, z-10, z+4.5, skip='b'); box(f, T(pale, .75), -1.8, 1.8, -.9, .9, z+4.5, z+5, skip='')
    c = X(29.2, 39); tube(c, [(1.6, 66.3), (1.6, 67.6), (1.9, 67.7), (1.2, 68.4), (.05, 69.4)], 8, cu2, smooth=False)
    # entrance forecourt: stone gate with a glowing glass canopy, above head height
    f = Fr(X(15.9, 20), X(15.9, 57)); f = f if f.n @ -e1 > 0 else Fr(X(15.9, 57), X(15.9, 20)); box(f, T((.30, .27, .20), .4, .6), 11, 26, 0, .9, 5.75, 6.15); box(f, T((1, .82, .55), .5, 0, .8), 11.3, 25.7, 0, .8, 5.68, 5.75, skip='kt')
    return d, name, 'hotel'


# =================================================================== 3. wavy glass tower, Coal Harbour end of West Hastings
def wave():
    d = Bd(1219); name = 'Tidewater Place'; gl, wh = (.62, .78, .80), (.90, .92, .91); row(d, tint=gl, trim=wh, glass=(.42, .66, .70), wall=15, win=8, type=9); fh = 3.45; base = max(d.top + .3, 6.6)
    ringwalls(d, -5, base, B(13, 8, (.80, .82, .82), 3.3, 3.2, base, base + 1)); sweep(d.ring, [(0, base-.5), (.25, base-.4), (.25, base+.05), (0, base+.1)], T(wh, .5)); cap(d.poly, base, T((.70, .72, .70), .8))
    q = np.asarray(d.poly.minimum_rotated_rectangle.exterior.coords)[:4]; q = q if sh.Polygon(q).exterior.is_ccw else q[::-1]; q = np.asarray(sh.Polygon(q).buffer(-3.0, join_style='mitre').exterior.coords)[:4]; q = q if sh.Polygon(q).exterior.is_ccw else q[::-1]
    ln = sh.LinearRing(line(rounded(q, 7, 8))); N = 68; L = ln.length; F = int((d.h*1.08 - base - 3) / fh)
    P0 = np.array([ln.interpolate(L*i/N).coords[0] for i in range(N)]); Nn = np.array([unit(P0[(i+1) % N] - P0[i-1]) for i in range(N)]); Nn = np.c_[Nn[:, 1], -Nn[:, 0]]; Nn = Nn if ((P0 - d.c)*Nn).sum() > 0 else -Nn; U = np.arange(N) / N * 2*math.pi
    def shape(z, k=1.): t = (z - base) / (F*fh); w = np.sin(4*U + 5.2*t + 1.1*np.sin(2*U)) * .72 + np.sin(2*U - 7.5*t) * .28; return P0 + Nn * (w * 3.9 * (.8 + .2*math.sin(math.pi*t)))[:, None]
    lim = d.poly.buffer(1.12); s = np.arange(N + 1) * L / N; bw = L / round(L / 3.0); A = B(15, 8, gl, fh, bw, base, base + F*fh + .3)
    def fitin(p): return np.array([x if lim.covers(sh.Point(x)) else np.array(sh.ops.nearest_points(lim, sh.Point(x))[0].coords[0]) for x in p])
    rings = [fitin(shape(base + k*fh)) for k in range(F + 1)]
    for k in range(0, F, 2):                                                     # glass skin, two floors per row
        a, b = rings[k], rings[min(F, k+2)]; z0, z1 = base + k*fh, base + min(F, k+2)*fh
        for i in range(N):
            j = (i+1) % N; m = lambda r, i: unit(np.r_[(lambda t: (t[1], -t[0]))(r[(i+1) % N] - r[i-1])]) ; sh_ = .55; ins = lambda r, i: r[i] - m(r, i)*sh_
            G.face('UBld', [[*ins(a, i), z0], [*ins(b, i), z1], [*ins(b, j), z1], [*ins(a, j), z0]], [[*m(a, i), 0], [*m(b, i), 0], [*m(b, j), 0], [*m(a, j), 0]], [(s[i], z0), (s[i], z1), (s[i+1], z1), (s[i+1], z0)], A)
    for k in range(1, F + 1): z = base + k*fh; sweep(rings[k], [(-.6, z-.28), (0, z-.28), (0, z+.22)] if k < F else [(-.6, z-.3), (0, z-.3), (.05, z+1.3), (-.5, z+1.3)], T(wh, .35), smooth=True)
    cap(sh.Polygon(rings[F]).buffer(-.3), base + F*fh + .1, ROOF(.5)); core = sh.Polygon(rings[F]).buffer(-7); r = np.asarray(core.simplify(.4).exterior.coords)[:-1]; r = r if sh.Polygon(r).exterior.is_ccw else r[::-1]; zt = base + F*fh
    for i in range(len(r)): f = Fr(r[i], r[(i+1) % len(r)]); quad(f, B(13, -1, (.72, .74, .74), 3, 3, 3, 200), 0, f.L, 0, 0, zt, zt+3.6)
    cap(sh.Polygon(r), zt + 3.6, ROOF(.45)); return d, name, 'wavy tower'


# =================================================================== 4. dark mirrored faceted tower, Robson and Richards
def facet():
    d = Bd(1181); name = 'Obsidian Centre'; tn = (.17, .20, .25); row(d, tint=tn, trim=(.12, .13, .15), glass=(.10, .15, .21), wall=15, win=8, type=7); base = max(d.top + .3, 7.); H = 146.; fh = 3.75
    ringwalls(d, -5, base, B(12, 8, (.25, .26, .28), 3.4, 3.2, base, base+1)); cap(d.poly, base, T((.16, .17, .18), .6)); sweep(d.ring, [(0, base-.5), (.3, base-.4), (.3, base+.1), (0, base+.15)], T((.14, .145, .15), .35, .7))
    R = d.ring; k = 4; e = [unit(R[(i+1) % 4] - R[i]) for i in range(4)]; Ln = [np.linalg.norm(R[(i+1) % 4] - R[i]) for i in range(4)]
    def ring8(z, cut, inset):
        """Each corner i is cut back by cut[i] metres. Inset pulls the long sides in."""
        out = []; c = d.c
        for i in range(4): p = R[i]*(1-inset) + c*inset; out += [p - e[i-1]*cut[i], p + e[i]*cut[i]]
        return [np.r_[x, z] for x in out]
    hi, lo = 14.5, 1.2; LV = [ring8(base, (lo, hi*.55, lo, hi*.55), 0), ring8(base + (H-base)*.36, (hi, lo, hi, lo), 0), ring8(base + (H-base)*.72, (lo, hi, lo, hi), .03), ring8(H, (hi*.9, 5, hi*.9, 5), .16)]
    tops = [H, H, H-5, H-12, H-20, H-20, H-12, H-5]                              # the top is one slanted plane
    ax = unit(R[0] - R[2]); pr = np.array([x[:2] @ ax for x in LV[3]]); pr = (pr - pr.min()) / np.ptp(pr)
    for x, t in zip(LV[3], pr): x[2] = H - 22*(1-t)
    edge = T((.42, .46, .52), .25, .9)
    for a, b in zip(LV, LV[1:]):
        for i in range(8):
            j = (i+1) % 8
            for tri in ((a[i], b[i], b[j]), (a[i], b[j], a[j])):
                n = np.cross(tri[2]-tri[0], tri[1]-tri[0]); L = np.linalg.norm(n)
                if L < .5: continue
                n /= L; n = n if n[:2] @ (np.mean(tri, 0)[:2] - d.c) > 0 else -n; u = unit([-n[1], n[0]]) if n[:2] @ n[:2] > 1e-6 else np.array([1, 0]); G.face('UBld', tri, n, [(p[:2] @ u, p[2]) for p in tri], B(15, 8, tuple(np.clip(np.array(tn)*(1 + .28*n[0] + .16*n[1] + .4*n[2]), 0, 1)), fh, 3.0, base, H + 5))
            beam(a[i], b[i], .22, .22, edge)
            if (i % 2 == 0) == (a is not LV[1]): beam(a[i], b[j], .16, .16, edge)
    t = LV[3]; c = np.mean(t, 0); n = unit(np.cross(t[4] - t[0], t[2] - t[0])); n = n if n[2] > 0 else -n
    for i in range(8): G.face('UTrim', [t[i] - n*1.0, t[(i+1) % 8] - n*1.0, c - n*1.0], n, [t[i][:2], t[(i+1) % 8][:2], c[:2]], T((.17, .18, .20), .4, .4)); beam(t[i], t[(i+1) % 8], .45, .45, T((.70, .85, 1.), .3, 0, .45))
    return d, name, 'dark faceted tower'


# =================================================================== 5. slim tower with terraces and a tree on top, Beach Avenue
def treetop():
    d = Bd(228); name = 'Arbutus Point'; cr, wh = (.80, .79, .75), (.92, .91, .88); row(d, tint=cr, trim=(.34, .36, .38), glass=(.34, .47, .52), wall=7, win=6, type=9); fh = 3.05; base = max(d.top + .3, 5.2)
    ringwalls(d, -5, base, B(7, 5, cr, 3.2, 3.6, base, base+1)); cap(d.poly, base, T((.62, .61, .57), .85)); sweep(d.ring, [(0, base-.45), (.22, base-.4), (.22, base+.9), (0, base+.9)], T(wh, .6))
    P = d.poly.simplify(1.5); oct_ = lambda i, r=1.2: (lambda q: q if sh.Polygon(q).exterior.is_ccw else q[::-1])(np.asarray(P.buffer(-i, join_style='mitre').exterior.coords)[:-1]); z = base; gl = T((.55, .70, .73), .12, .2); st = [(3.2, 21), (5.0, 3), (6.8, 3)]
    face_ = unit(np.array([-.9, .1])); shift = lambda q, k: q - face_ * k      # each terrace steps back from the water
    for si, (ins, nf) in enumerate(st):
        r = shift(oct_(ins), si*1.0); z1 = z + nf*fh
        for i in range(len(r)): f = Fr(r[i], r[(i+1) % len(r)]); quad(f, B(7, 6, cr, fh, 2.8, z, z1+.3), 0, f.L, 0, 0, z, z1)
        for k in range(1, nf + 1):
            y = z + k*fh; last = k == nf; sweep(r, [(0, y-.24), (1.35, y-.24), (1.35, y+.06), (0, y+.06)] if not last else [(0, y-.3), (1.5, y-.3), (1.5, y+.12), (0, y+.12)], T(wh, .6))
            sweep(r, [(1.27, y+.06), (1.27, y+1.0)], gl, smooth=False) if not last else sweep(r, [(1.4, y+.1), (1.4, y+.75), (.9, y+.75), (.9, y+.1)], T(wh, .6))
        for i in range(len(r)):                                                # white blades that tie the balconies together
            if i % 2 == 0: M, _ = mitre(r, True); p = r[i]; q = r[i] + M[i]*1.42; f = Fr(p, q); box(f, T(wh, .6), 0, f.L, -.14, .14, z+.06, z1+1.0, skip='bl')
        cap(sh.Polygon(r).buffer(.9, join_style='mitre'), z1 + .1, T((.50, .47, .38), .9)); nr = oct_(st[si+1][0]) if si + 1 < len(st) else None
        rr = [sh.Polygon(r).buffer(.45).exterior.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, 15)[:-1]]
        for k, x in enumerate(rr): blob([*x, z1+.95], (.95, .95, .75), LEAF if k % 2 else LEAF2, k + 40*si, sub=0)
        z = z1
    r = shift(oct_(6.8), 2.0); c = np.asarray(sh.Polygon(r).centroid.coords[0]) + face_*2.0; tube(c, [(3.3, z+.1), (3.3, z+1.3), (2.9, z+1.3), (2.9, z+1.15), (.02, z+1.16)], 12, T(wh, .6))
    bark = T((.36, .25, .18), .9); tube(c, [(.75, z+1), (.5, z+5), (.36, z+9.2)], 7, bark)
    for k in range(8): a = k*2*math.pi/8 + .3; rad = 3.1 + .8*(k % 2); zz = z + 9.2 + .9*(k % 3); p = np.r_[c + rad*np.array([math.cos(a), math.sin(a)]), zz]; beam([*c, z+5.2+.5*(k % 3)], p, .2, .2, bark, near=k % 2 == 0); blob(p, (2.8, 2.8, 1.75), LEAF if k % 2 else LEAF2, 90+k)
    for k, (dx, dy, dz, q) in enumerate(((0, 0, 12.3, 3.3), (1.4, -.9, 10.8, 3.1), (-1.5, .8, 11., 3.0))): blob([c[0]+dx, c[1]+dy, z+dz], (q, q, q*.68), LEAF2 if k == 0 else LEAF, 120+k)
    return d, name, 'tree-top tower'


# =================================================================== 6. curved mid-century apartments, Pacific Street
def curve():
    d = Bd(1258); name = 'Crescent Court'; cr, wh, acc = (.88, .84, .74), (.93, .91, .86), (.18, .47, .48); row(d, tint=cr, trim=(.40, .38, .34), glass=(.36, .46, .48), wall=10, win=5, type=5)
    base = max(d.top + .3, 7.3); ringwalls(d, -5, base, B(7, 5, (.70, .67, .60), 3., 3.4, base, base+1)); cap(d.poly, base, T((.42, .46, .33), .95)); sweep(d.ring, [(0, base-.3), (.2, base-.25), (.2, base+.6), (-.25, base+.6), (-.25, base)], T(wh, .7))
    q = np.asarray(d.poly.minimum_rotated_rectangle.exterior.coords)[:4]; f = max((Fr(q[i], q[(i+1) % 4]) for i in range(4)), key=lambda f: f.L*10 + f.n @ (.7, -.71)); f = f if f.n @ (.7, -.71) > 0 else Fr(f.a + f.u*f.L, f.a)
    best = None; mc = np.asarray(d.poly.minimum_rotated_rectangle.centroid.coords[0]); sh.prepare(d.poly)      # the biggest arc slab that stands on the plot; only its balconies overhang
    for Rr in (34, 38, 44):
        for D in (12.5, 14):
            for half in np.arange(38, 24, -1.):
                th = half / Rr; ang = np.linspace(-th, th, 13); dirs = np.outer(np.sin(ang), f.u) + np.outer(np.cos(ang), f.n)
                for off in np.arange(4, 17, 1.):
                    for s_ in np.arange(-6, 7, 1.5):
                        c = mc + f.u*s_ + f.n*(off - Rr); P = sh.Polygon(np.vstack([c + dirs*Rr, (c + dirs*(Rr-D))[::-1]])); sc = P.area * (1 + .6*th)
                        if (best is None or sc > best[0]) and d.poly.covers(P): best = (sc, Rr, D, th, c)
    _, Rr, D, th, c = best; fh = 2.85; F = int((d.h*1.25 - base - 1.6) / fh); top = base + F*fh; n = 22
    def outline(o, e=0., k=n):                                                 # convex street side, round ends, concave garden side
        a = np.linspace(th, -th, k+1); a = a if (np.cross(np.r_[f.u, 0], np.r_[f.n, 0])[2] < 0) else -a; dr = np.outer(np.sin(a), f.u) + np.outer(np.cos(a), f.n); P = np.vstack([c + dr*(Rr+o), (c + dr*(Rr-D-o))[::-1]]); return P if sh.Polygon(P).exterior.is_ccw else P[::-1]
    P = outline(0); k = n + 1; i0 = next(i for i in range(2*k) if np.linalg.norm(P[i-1] - P[i]) > D*.8 and np.linalg.norm(P[i-1]-c) < Rr - D/2 ); P = np.roll(P, -i0, 0); outer, inner = P[:k], P[k:]
    if np.linalg.norm(outer[0]-c) < Rr - D/2: outer, inner = inner, outer
    no, ni = np.array([unit(x-c) for x in outer]), np.array([-unit(x-c) for x in inner]); strip(outer, no, base, top, B(10, 5, cr, fh, 3.3, base, top+.3)); strip(inner, ni, base, top, B(10, 3, cr, fh, 3.3, base, top+.3))
    for a, b in ((outer[-1], inner[0]), (inner[-1], outer[0])): g = Fr(a, b); quad(g, B(6, -1, acc, fh, 3.3, base, top), 0, g.L, 0, 0, base, top+.9); quad(g, B(6, 9, acc, fh, 4, base, top), 0, g.L, .02, .02, base, top)
    for lv in range(F):                                                        # ribbon balconies: solid curved parapet and slab in one white band
        y = base + lv*fh; sweep(outer[1:-1], [(0, y-.22), (1.15, y-.22), (1.17, y+.95), (1.04, y+.95), (1.04, y+.02), (0, y+.02)] if lv else [(0, y-.05), (1.15, y-.05), (1.17, y+.95), (1.04, y+.95), (1.04, y+.02), (0, y+.02)], T(wh, .7), closed=False, smooth=True)
    sweep(outer, [(0, top-.2), (1.19, top-.15), (1.19, top+.22), (0, top+.3)], T(wh, .7), closed=False, smooth=True); PP = sh.Polygon(P); cap(PP, top+.28, ROOF(.5)); sweep(inner, [(0, top-.1), (.35, top-.1), (.35, top+.3), (0, top+.3)], T(wh, .7), closed=False, smooth=True)
    for i in range(3, n - 1, 4): p = outer[i]; m = unit(p-c); g = Fr(p, p + m); box(g, T(acc, .6), 0, 1.02, -.09, .09, base, top, skip='bt')       # coloured dividing walls
    a = [int(k*.38), int(k*.62)]; Q = np.vstack([outer[a[0]:a[1]+1] - no[a[0]:a[1]+1]*3, (outer[a[0]:a[1]+1] - no[a[0]:a[1]+1]*8.2)[::-1]]); Q = Q if sh.Polygon(Q).exterior.is_ccw else Q[::-1]; tz = min(top+2.9, d.h*1.25-.1)
    for i in range(len(Q)): g = Fr(Q[i], Q[(i+1) % len(Q)]); quad(g, B(10, -1, acc, 3, 3, top, 90), 0, g.L, 0, 0, top+.2, tz)
    cap(sh.Polygon(Q).buffer(.4, join_style='mitre'), tz, T(wh, .7)); sweep(Q, [(0, tz-.2), (.4, tz-.2), (.4, tz), (0, tz+.01)], T(wh, .7))
    left = d.poly.buffer(-1.2).difference(PP.buffer(2.2)); R = np.random.default_rng(3); mn = left.bounds; m = 0           # podium garden
    for _ in range(400):
        x = R.uniform(mn[0], mn[2]), R.uniform(mn[1], mn[3])
        if left.covers(sh.Point(x)): blob([*x, base+.6], (1.2, 1.2, .9), LEAF if m % 2 else LEAF2, m, sub=0); m += 1
        if m > 13: break
    return d, name, 'curved apartments'


# =================================================================== 7. red Chinatown corner with a turret and recessed balconies
def chinatown():
    d = Bd(767); name = 'Lucky Heron Building'; red, tr, gr, cream = (.70, .24, .19), (.16, .40, .32), T((.13, .42, .33), .45), (.88, .80, .62); row(d, tint=red, trim=cream, glass=(.22, .28, .28), wall=3, win=1, type=1); base = max(d.top + .15, 5.5); fh = 3.35; F = 3; top = base + F*fh; wl = lambda win, gh=base, H=60: B(3, win, red, fh, 3, gh, H)
    ringwalls(d, -5, base, wl(1, base, base+1), blank=(0,)); cap(d.poly, base, T((.45, .40, .34), .85)); sweep(d.ring, [(0, base-.4), (.35, base-.3), (.4, base+.02), (0, base+.06)], gr); PT = T((.74, .20, .15), .5)
    for w in (0, 1): f = d.F(w); quad(f, B(1, 1 if w == 1 else -1, (.62, .42, .34), fh, 3, base, top+.3), 0, f.L, 0, 0, base, top+1.0)
    rt, inn = 2.5, 1.42; corner = d.ring[3]; f2, f3 = d.F(2), d.F(3); C = corner - (f2.n + f3.n) / (1 + f2.n @ f3.n) * inn; clear = 3.7
    for f, a, b in ((f2, 0, f2.L-clear), (f3, clear, f3.L)):
        e0, e1 = a + (2.0 if f is f2 else .3), b - (.3 if f is f2 else 2.0); m = 4; st = (e1-e0)/m; dp = 1.7
        if f is f2: quad(f, wl(9), b, f.L-.9, 0, 0, base, top+.6); quad(f, wl(-1), a, e0, 0, 0, base, top+.6); quad(f, wl(-1), e1, b, 0, 0, base, top+.6)
        else: quad(f, wl(9), .9, a, 0, 0, base, top+.6); quad(f, wl(-1), a, e0, 0, 0, base, top+.6); quad(f, wl(-1), e1, b, 0, 0, base, top+.6)
        quad(f, B(3, 6, (.84, .70, .48), fh, st, base, top+.3), e0, e1, -dp, -dp, base, top); box(f, wl(-1), e0, e1, -dp, 0, top, top+.6, skip='klrt')
        for s, sg in ((e0, 1), (e1, -1)): G.face('UBld', [f.P(s, 0, base), f.P(s, 0, top), f.P(s, -dp, top), f.P(s, -dp, base)], f.V(sg, 0), [(0, base), (0, top), (dp, top), (dp, base)], wl(-1))
        for lv in range(F):
            y = base + lv*fh; box(f, T(cream, .7), e0, e1, -dp, .22, y-.18 if lv else y+.02, y+.12, skip='klr')
            for i in range(m):
                s0, s1 = e0 + i*st + .16, e0 + (i+1)*st - .16; box(f, gr, s0, s1, -.02, .05, y+.95, y+1.05, near=False); box(f, gr, s0, s1, -.01, .04, y+.2, y+.27, near=True)
                for v in np.linspace(s0, s1, 8)[1:-1]: box(f, gr, v-.025, v+.025, 0, .03, y+.27, y+.95, near=True, skip='ktb')
                if lv < F-1: box(f, gr, s0, s1, -.05, .02, y+fh-.55, y+fh-.18, skip='klrt')          # lattice valance
                else: arch(f, s0-.02, s1+.02, y+1.55, y+fh, .0, PT, 7)
        for i in range(m + 1): s = e0 + i*st; tube(f.P(s, -.14, 0)[:2], [(.19, base+.1), (.17, top)], 7, PT)
        # green tiled pent roof with an upturned edge
        L0, L1 = (a-.1, b+.6) if f is f2 else (a-.6, b+.1); pr = [(1.14, top+.95), (.75, top+1.0), (.02, top+2.25)]; box(f, T(cream, .6), a if f is f2 else a-.4, b if f is f3 else b+.4, 0, .3, top+.3, top+.85)
        for (o0, z0), (o1, z1) in zip(pr, pr[1:]): G.face('UTrim', [f.P(L0, o0, z0), f.P(L0, o1, z1), f.P(L1, o1, z1), f.P(L1, o0, z0)], f.V(0, z1-z0, o0-o1), [(0, 0), (0, 1), (9, 1), (9, 0)], gr)
        G.face('UTrim', [f.P(L0, 1.14, top+.80), f.P(L1, 1.14, top+.80), f.P(L1, 1.14, top+.95), f.P(L0, 1.14, top+.95)], f.V(0, 1), [(0, 0), (9, 0), (9, .2), (0, .2)], T(GOLD, .4, .5)); G.face('UTrim', [f.P(L0, 1.14, top+.80), f.P(L1, 1.14, top+.80), f.P(L1, 0, top+.72), f.P(L0, 0, top+.72)], DOWN, [(0, 0), (9, 0), (9, 1), (0, 1)], T((.55, .16, .12), .6))
        for sg, s in ((-1, L0), (1, L1)): G.face('UTrim', [f.P(s, 0, top+.8), f.P(s, 1.14, top+.8), f.P(s, 1.14, top+.95), f.P(s, .75, top+1.0), f.P(s, .02, top+2.25)], f.V(sg, 0), [(0, 0), (1, 0), (1, .1), (.7, .2), (0, 1.4)], PT)
        for s in np.arange(L0+.3, L1, .55): beam(f.P(s, 1.1, top+1.02), f.P(s, .05, top+2.3), .12, .1, T((.10, .34, .27), .45), near=True)
        for i in (1, m-1): s = e0 + i*st; tube(f.P(s-st/2, -.45, 0)[:2], [(.02, base+2.05), (.26, base+2.2), (.26, base+2.55), (.02, base+2.7)], 7, T((1, .28, .12), .5, 0, .9), near=True)       # lanterns
        mid = (e0+e1)/2; box(f, PT, mid-3, mid+3, -.3, .1, top+2.0, min(top+3.6, 20.4), skip='b'); box(f, T(GOLD, .4, .5), mid-1.8, mid+1.8, .1, .16, top+2.45, top+3.15)
    roof = d.poly; cap(roof, top+.6, ROOF(.38))
    for w in (2, 3): f = d.F(w); quad(f, B(3, -1, red, 3, 3, 3, 60), 0, f.L, -.02, -.02, top+.5, top+2.2); G.face('UTrim', [f.P(0, -.3, top+.6), f.P(f.L, -.3, top+.6), f.P(f.L, -.3, top+2.2), f.P(0, -.3, top+2.2)], f.V(0, -1), [(0, 0), (9, 0), (9, 1), (0, 1)], T(red, .8)); box(f, T(cream, .7), 0, f.L, -.34, 0, top+2.2, top+2.3)
    tz = top + 1.9; tube(C, [(.4, base-.1), (1.5, base+.35), (rt, base+1.0)], 14, T(cream, .7)); tube(C, [(rt, base+1.0), (rt, tz)], 14, B(3, 1, red, (tz-base-1)/3, 2.2, base+1.0, tz+.3))
    for z in (base+1.0, base+1+(tz-base-1)/3, base+1+(tz-base-1)*2/3): tube(C, [(rt, z-.12), (rt+.12, z-.05), (rt+.12, z+.12), (rt, z+.16)], 14, T(cream, .7))
    H = d.h*1.25; tube(C, [(rt, tz-.05), (rt+.12, tz+.02), (rt+.12, tz+.25)], 14, T(GOLD, .4, .5)); tube(C, [(rt+.15, tz+.20), (1.7, tz+.55), (.9, tz+1.7), (.12, H-.9)], 14, gr); tube(C, [(.02, H-1.0), (.26, H-.7), (.22, H-.45), (.02, H)], 7, T(GOLD, .3, .8))
    return d, name, 'Chinatown corner'


# =================================================================== 8. stone bank with giant columns, Pender and Hamilton
def bank():
    d = Bd(917); name = 'Vale Trust Bank'; st, pale = (.80, .77, .69), (.86, .83, .75); row(d, tint=st, trim=(.30, .27, .20), glass=(.20, .24, .25), wall=4, win=0, type=2); DROP.append(d.b); S = T(pale, .75); BZ = T((.17, .14, .10), .35, .6); dk = T((.05, .055, .06), .15, .3); W4 = B(4, -1, st, 4, 3, 3, 60); eb, et = 14.0, 15.9; dp = 1.25
    for w in (0, 3): f = d.F(w); quad(f, W4, 0, f.L, 0, 0, -5, et)
    for w in (1, 2):
        f = d.F(w); lo = 4.0 if w == 1 else 5.25; m = 4 if w == 1 else 9; st_ = (f.L - 3.0) / m; ed = 1.5; end = [(0, ed), (f.L-ed, f.L)]
        quad(f, W4, 0, f.L, 0, 0, -5, lo)
        for a, b in end: quad(f, W4, a, b, 0, 0, lo, eb); box(f, S, a+(.12 if a == 0 else 0), b-(.12 if a else 0), 0, .2, 1.3, eb, skip='kb')            # corner piers
        quad(f, B(4, 0, st, eb-lo-.1, st_, lo+.1, eb+.4), ed, f.L-ed, -dp, -dp, lo, eb)                     # tall arched windows behind the columns
        G.face('UTrim', [f.P(ed, .0, lo), f.P(f.L-ed, .0, lo), f.P(f.L-ed, -dp, lo+.15), f.P(ed, -dp, lo+.15)], UP, [(0, 0), (9, 0), (9, 1), (0, 1)], S)
        for s, sg in ((ed, 1), (f.L-ed, -1)): G.face('UBld', [f.P(s, 0, lo), f.P(s, 0, eb), f.P(s, -dp, eb), f.P(s, -dp, lo)], f.V(sg, 0), [(0, lo), (0, eb), (dp, eb), (dp, lo)], W4)
        box(f, S, 0, f.L, 0, .24, -5, 1.0, skip='klrb')                       # plinth
        for i in range(m + 1):                                                 # giant columns: their fronts stand 24 cm out of the wall
            s = ed + i*st_ if 0 < i < m else (ed + .55 if i == 0 else f.L-ed-.55); c = f.P(s, -.50, 0)[:2]; tube(c, [(.74, 1.0), (.74, 1.45), (.69, 1.6), (.70, 4.5), (.60, eb-1.1), (.70, eb-1.05), (.62, eb-.95), (.80, eb-.45)], 12, S); box(f, S, s-.82, s+.82, -1.2, .24, eb-.45, eb, skip='t')
        for i in range(m):                                                     # dark doors and windows between the columns
            c = ed + (i+.5)*st_; h = st_/2 - .85; door = w == 1 and i in (1, 2) or w == 2 and i == 4; z0 = 1.02 if not door else .02
            G.face('UTrim', [f.P(c-h, .02, z0), f.P(c-h, .02, lo-.4), f.P(c+h, .02, lo-.4), f.P(c+h, .02, z0)], f.V(0, 1), [(0, 0), (0, 3), (3, 3), (3, 0)], dk); box(f, BZ, c-h-.12, c+h+.12, 0, .12, lo-.45, lo-.25)
            for x in (c-h, c, c+h): box(f, BZ, x-.05, x+.05, 0, .08, z0, lo-.4, skip='ktb', near=x == c)
            if door: G.face('UTrim', [f.P(c-h+.1, .03, 2.7), f.P(c-h+.1, .03, 3.4), f.P(c+h-.1, .03, 3.4), f.P(c+h-.1, .03, 2.7)], f.V(0, 1), [(0, 0), (0, 1), (3, 1), (3, 0)], T((1, .74, .40), .4, 0, .6))
            elif w == 2: box(f, BZ, c-h, c+h, 0, .07, 2.4, 2.5, near=True)
        n = int(f.L/.62); [box(f, S, (i+.25)*f.L/n, (i+.75)*f.L/n, 0, .42, et-.72, et-.42, near=True, skip='kt') for i in range(n)]
        box(f, S, 0, f.L, -dp, .10, eb, eb+.02, skip='ktf')                     # soffit
    q = d.ring; sweep(q, [(0, eb), (.12, eb), (.12, eb+.5), (.2, eb+.55), (.2, et-.75), (.3, et-.7), (.55, et-.4), (.95, et-.3), (1.05, et), (0, et+.08)], S); cap(d.poly, et+.05, ROOF(.5))
    f = d.F(1); pk = min(d.h*1.25 - .1, et + 2.6); hw = f.L/2 + .95; D = 5.0       # pediment on the Pender Street front
    G.face('UTrim', [f.P(f.L/2-hw+.5, .25, et+.08), f.P(f.L/2, .25, pk-.28), f.P(f.L/2+hw-.5, .25, et+.08)], f.V(0, 1), [(-8, 0), (0, 2.5), (8, 0)], T(st, .85))
    for sg in (-1, 1):
        a, b = (f.L/2 + sg*hw, et+.05), (f.L/2, pk); m = f.V(sg*(pk-et), 0, hw); G.face('UTrim', [f.P(a[0], 1.05, a[1]), f.P(b[0], 1.05, b[1]), f.P(b[0], -D, b[1]), f.P(a[0], -D, a[1])], m, [(0, 0), (8, 0), (8, 5), (0, 5)], S)
        G.face('UTrim', [f.P(a[0], 1.05, a[1]), f.P(b[0], 1.05, b[1]), f.P(b[0], 1.05, b[1]-.42), f.P(a[0]-sg*1.3, 1.05, a[1])], f.V(0, 1), [(0, 0), (8, 0), (8, .4), (0, .4)], S); G.face('UTrim', [f.P(a[0]-sg*1.3, 1.05, a[1]), f.P(b[0], 1.05, b[1]-.42), f.P(b[0], .25, b[1]-.42), f.P(a[0]-sg*1.3, .25, a[1])], f.V(-sg*(pk-et), 0, -hw), [(0, 0), (8, 0), (8, 1), (0, 1)], S)
    G.face('UTrim', [f.P(f.L/2-hw, -D, et+.05), f.P(f.L/2, -D, pk), f.P(f.L/2+hw, -D, et+.05)], f.V(0, -1), [(-8, 0), (0, 2.5), (8, 0)], S); c = np.array(f.P(f.L/2, .25, et+1.0))
    P = [f.P(f.L/2 + .62*math.cos(t), .34, et+1.02+.62*math.sin(t)) for t in np.linspace(0, 2*math.pi, 13)[:-1]]; G.face('UTrim', P, f.V(0, 1), [(p[0], p[2]) for p in P], T(GOLD, .35, .7)); text(f, 'VALE', f.L/2+2.6, eb+.58, .56, .215, T((.24, .19, .11), .4, .7), near=True); text(f, 'TRUST', f.L/2-2.6, eb+.58, .56, .215, T((.24, .19, .11), .4, .7), near=True)
    return d, name, 'columned bank'


# =================================================================== 9. painted theatre front with a tall sign, Granville
def theatre():
    d = Bd(1735); name = 'Vesper Theatre'; teal, cream, coral = (.17, .43, .45), (.90, .82, .64), (.82, .36, .26); row(d, tint=teal, trim=cream, glass=(.16, .22, .26), wall=3, win=1, type=1); base = max(d.top + .15, 5.5); H = d.h*1.25; f = d.F(3); ringwalls(d, -5, base, B(3, 1, teal, 3.5, 3.2, base, base+1), blank=(0, 1, 2)); par = d.h
    for w in (0, 1, 2): g = d.F(w); quad(g, B(1, -1, (.60, .47, .38), 3.5, 3.2, base, 60), 0, g.L, 0, 0, base, par-1.2)
    cx = f.L/2; tw = 8.2; z1 = par - .2; C, K, Tl = T(cream, .6), T(coral, .55), T(teal, .6)
    for a, b in ((0, cx-tw), (cx+tw, f.L)):                                      # side wings: tall windows between flat piers
        quad(f, B(3, 1, teal, (z1-1.7-base), 3.3, base, z1), a, b, 0, 0, base, z1); m = round((b-a)/3.6)
        for i in range(m+1): s = min(max(a + (b-a)*i/m, a+.3), b-.3); box(f, C, s-.3, s+.3, 0, .28, base, z1-1.2, skip='kb'); box(f, K, s-.3, s+.3, 0, .34, z1-1.2, z1-.65, skip='k')
        box(f, C, a, b, 0, .5, z1-.35, z1); box(f, K, a, b, 0, .12, z1-.65, z1-.35, skip='kt')
    sm = (cx-tw, cx+tw); steps = [(tw, .12, z1+.6), (tw-1.7, .24, z1+1.4), (tw-3.4, .36, H-1.5), (tw-5.3, .46, H-.95)]     # stepped centre tower
    quad(f, B(3, -1, cream, 3.5, 3.2, base, 60), *sm, .12, .12, base, z1+.6)
    for w_, o, z in steps: box(f, B(3, -1, cream if o != .24 else teal, 3.5, 3.2, 3, 60), cx-w_, cx+w_, -.9, o, base+1.9, z, skip='b'); box(f, C if o == .24 else K, cx-w_-.06, cx+w_+.06, -.9, o+.07, z, z+.22, skip='b')
    for sg in (-1, 1):
        for k in range(3): s = cx + sg*(5.25 + k*.5 ); box(f, K, s-.11, s+.11, .24, .44, base+2.2, z1+.7-.5*k)
        for k in range(2): s = cx + sg*(7.0+k*.55); box(f, Tl, s-.1, s+.1, .12, .3, base+2.2, z1-.3-.6*k)
        s = cx + sg*3.1; 
        for k in range(5): box(f, T((.12, .20, .24), .15, .3), s-.75, s+.75, .36, .39, base+2.7+k*1.35, base+3.7+k*1.35, skip='k') if base+3.7+k*1.35 < H-1.9 else None
    # lit marquee with a band of bulbs
    mz0, mz1, ml = base+.35, base+1.65, 7.6; box(f, C, cx-ml, cx+ml, 0, 1.12, mz0, mz1); box(f, T((1, .93, .76), .4, 0, .75), cx-ml+.35, cx+ml-.35, 1.12, 1.15, mz0+.32, mz1-.3, skip='k'); box(f, K, cx-ml-.05, cx+ml+.05, 0, 1.18, mz1, mz1+.14); box(f, K, cx-ml-.05, cx+ml+.05, 0, 1.18, mz0-.1, mz0); box(f, T((1, .80, .48), .5, 0, .8), cx-ml+.2, cx+ml-.2, .1, 1.05, mz0-.13, mz0-.1, skip='kt')
    for s in np.linspace(cx-ml+.2, cx+ml-.2, 26): box(f, T((1, .86, .55), .4, 0, 1.6), s-.07, s+.07, 1.15, 1.19, mz0+.08, mz0+.22, near=True)
    for k in range(3): box(f, T((.20, .18, .17), .6), cx-ml+.9+k*4.8, cx-ml+.9+k*4.8+3.9, 1.15, 1.16, mz0+.5+.0*k, mz0+.72, near=True, skip='k')
    # tall vertical sign, folded to a V so that both faces read from the street in either direction
    zb, zt = base+1.95, H-.02; W, nose = 1.55, .14; blue = T((.12, .14, .24), .4, .3); neon, warm = T((1, .30, .18), .4, 0, 1.8), T((1, .88, .60), .4, 0, 2.2); V = [f.P(cx-W, .4, 0)[:2], f.P(cx-nose, 1.12, 0)[:2], f.P(cx+nose, 1.12, 0)[:2], f.P(cx+W, .4, 0)[:2]]; sweep(V, [(0, zb), (0, zt)], blue, closed=False, ends=False); tri_ = sh.Polygon(V); cap(tri_, zt, K); cap(tri_, zb, K, up=False); quad(Fr(V[3], V[0]), blue, 0, 2*W, 0, 0, zb, zt)
    lh = (zt-zb-.9) / (5*1.32 + 1)
    for p, q in ((V[0], V[1]), (V[2], V[3])):
        g = Fr(p, q); text(g, 'VESPER', g.L/2, zt-.45-lh, lh, .03, warm, down=True, th=.2)
        for x in (.1, g.L-.1): box(g, neon, x-.05, x+.05, 0, .05, zb+.1, zt-.1)
        for z in (zb+.12, zt-.12): box(g, neon, .1, g.L-.1, 0, .05, z-.05, z+.05)
    box(f, neon, cx-.05, cx+.05, 1.12, 1.19, zb+.1, zt-.1)
    cap(d.poly, par-1.4, ROOF(.4)); quad(f, B(1, -1, (.6, .47, .38), 3, 3, 3, 60), 0, f.L, -.3, -.3, par-1.4, z1); G.face('UTrim', [f.P(0, -.3, par-1.5), f.P(f.L, -.3, par-1.5), f.P(f.L, -.3, z1), f.P(0, -.3, z1)], f.V(0, -1), [(0, 0), (9, 0), (9, 1), (0, 1)], T((.5, .42, .36), .8)); return d, name, 'theatre'


# =================================================================== 10. timber-and-glass office, Richards
def timber():
    d = Bd(498); name = 'Cedar Exchange'; wd, gl = (.72, .49, .28), (.60, .72, .72); row(d, tint=gl, trim=(.50, .35, .22), glass=(.36, .47, .48), wall=15, win=8, type=6); base = max(d.top + .3, 6.); fh = 4.0; F = 5; top = base + F*fh; tm = T(wd, .7); tm2 = T((.60, .39, .22), .75); dp = 1.1
    ringwalls(d, -5, base, B(7, 5, (.60, .60, .58), 3.5, 3.4, base, base+1), blank=(0, 1, 4, 5)); cap(d.poly, base, T((.55, .55, .52), .85)); sweep(d.ring, [(0, base-.45), (.3, base-.4), (.3, base+.02), (0, base+.06)], T((.22, .22, .22), .5))
    inner = d.poly.simplify(4.5).buffer(-dp, join_style='mitre'); r = np.asarray(inner.exterior.coords)[:-1]; r = r if sh.Polygon(r).exterior.is_ccw else r[::-1]; front = d.F(3).n
    for i in range(len(r)):
        g = Fr(r[i], r[(i+1) % len(r)]); st = g.n @ front > .9; back = g.n @ front < -.9; quad(g, B(15, 8, gl, fh, 2.2, base, top+.3), 0, g.L, 0, 0, base, top)
        if back or g.L < 6: continue
        o = dp - .02; m = max(3, round(g.L / 7.2)); bs = g.L / m; a0, a1 = -dp*.9, g.L + dp*.9; pos = [a0+.25] + [bs*k for k in range(1, m)] + [a1-.25]
        for s in pos: box(g, tm, s-.24, s+.24, o-.5, o, base+.05, top+.1, skip='bt')          # glulam posts
        for lv in range(1, F+1): y = base + lv*fh; box(g, tm2, a0, a1, o-.42, o-.08, y-.62, y-.12, skip=''); box(g, T((.80, .79, .75), .7), a0+.1, a1-.1, -.02, o-.42, y-.3, y-.1, skip='klr')
        for k in range(m):                                                    # big diagonal braces over two floors, zig-zag
            if not st and k % 2: continue
            a, b = pos[k], pos[k+1]; seq = [(0, 2), (2, 4)] if k % 2 == 0 else [(2, 0), (4, 2)]
            for za, zb in seq: beam(g.P(a, o-.25, base + za*fh + (.1 if za == 0 else -.35)), g.P(b, o-.25, base + zb*fh + (.1 if zb == 0 else -.35)), .34, .44, tm, side=g.V(0, 1))
        for k in range(m*3): s = (k+.5)*g.L/(m*3); box(g, tm2, s-.06, s+.06, -.0, .28, base+4*fh+.1, top-.62, near=True, skip='kbt')
    # broad thin timber roof with rafters
    R = np.asarray(d.poly.simplify(4.5).exterior.coords)[:-1]; R = R if sh.Polygon(R).exterior.is_ccw else R[::-1]; ov = sh.Polygon(R).buffer(1.0, join_style='mitre').intersection(d.poly.buffer(1.12, join_style='mitre')); q = np.asarray(ov.simplify(.3).exterior.coords)[:-1]; q = q if sh.Polygon(q).exterior.is_ccw else q[::-1]; sweep(q, [(-1.6, top+.12), (0, top+.45), (0, top+.85), (-.2, top+.9)], tm); cap(ov.buffer(-1.55, join_style='mitre'), top+.12, tm2, up=False); cap(ov.buffer(-.15, join_style='mitre'), top+.88, T((.33, .42, .24), .95))
    f = d.F(3); c = f.sub(-16); box(c, B(15, 8, gl, 3.4, 2.2, top+.9, top+9), 10, 32, -8, 0, top+.9, min(d.h*1.25-.35, top+4.0), skip='bk'); quad(Fr(c.P(32, -8, 0), c.P(10, -8, 0)), B(15, 8, gl, 3.4, 2.2, top+.9, top+9), 0, 22, 0, 0, top+.9, min(d.h*1.25-.35, top+4.)); box(c, tm, 9, 33, -9, 1, min(d.h*1.25-.35, top+4.), min(d.h*1.25-.02, top+4.35), skip='')
    return d, name, 'timber office'


# =================================================================== 11. row of coloured wooden houses, Pacific Street
def houses():
    P = [((.86, .70, .36), (.93, .90, .82), (.55, .20, .18)), ((.36, .52, .58), (.93, .92, .88), (.78, .52, .18)), ((.62, .25, .22), (.90, .84, .70), (.18, .30, .28)), ((.52, .62, .46), (.93, .91, .83), (.40, .18, .22)), ((.80, .55, .50), (.94, .92, .88), (.22, .34, .42)), ((.30, .38, .54), (.90, .88, .82), (.80, .60, .22)), ((.84, .80, .68), (.33, .42, .36), (.62, .26, .18))]
    first = None
    for i, b in enumerate((711, 708, 1953, 709, 710, 728, 1954)):
        d = Bd(b); body, tr, door = P[i]; row(d, tint=body, trim=tr, glass=(.28, .34, .36), wall=11, win=10, type=3); DROP.append(b); first = first or d; w = min(d.kits) if d.kits else d.x['street_sides'][0]; f = d.F(w); t = T(tr, .6); sd = B(11, -1, body, 3, 3, 3, 40); shade = T((.10, .095, .09), .85); rf = T((.27, .27, .29) if i % 2 else (.33, .25, .22), .9)
        fl = 3.95; ringwalls(d, -5, fl, B(11, 10, body, 2.9, 2.8, 3.95, 40), only=[k for k in range(len(d.ring)) if k != w]); quad(f, sd, 0, f.L, 0, 0, -5, fl); L = f.L; F_ = f; lim = d.poly.buffer(.12)
        # upper body: 1.5 m back from the front, so the porch roof has room on the plot itself
        so = 1.5; dep = 6.
        while lim.covers(sh.Polygon([f.P(.05, -so, 0)[:2], f.P(L-.05, -so, 0)[:2], f.P(L-.05, -dep-.25, 0)[:2], f.P(.05, -dep-.25, 0)[:2]]).buffer(-.35)) and dep < 14: dep += .25
        a0, a1 = .05, L-.05; cap(d.poly, fl, rf); H = d.h*1.25-.12; ev = min(7.15, H-3.4) if i != 4 else 6.7; hp = (a1-a0)/2; ridge = min(H, ev + hp*1.12); fu = f.sub(-so); D = dep - so
        for (p, q) in (((a0, 0), (a1, 0)), ((a1, 0), (a1, -D)), ((a1, -D), (a0, -D)), ((a0, -D), (a0, 0))): g = Fr(fu.P(*p, 0)[:2], fu.P(*q, 0)[:2]); quad(g, B(11, 10, body, ev-fl, 2.6, fl, ev+.6), 0, g.L, 0, 0, fl if q == (a1, 0) else 5.7, ev)
        back = d.poly.intersection(sh.Polygon([f.P(x, o, 0)[:2] for x, o in ((-9, -so), (L+9, -so), (L+9, -30), (-9, -30))])); back = back if back.geom_type == 'Polygon' else max(sh.get_parts(back), key=lambda x: x.area); r = np.asarray(back.exterior.coords)[:-1]; r = r if sh.Polygon(r).exterior.is_ccw else r[::-1]      # the ground rises 2 m behind, so the full outline goes on higher there
        for q in range(len(r)): g = Fr(r[q], r[(q+1) % len(r)]); quad(g, B(11, -1, body, 3, 3, 3, 40), 0, g.L, 0, 0, fl, 5.75)
        cap(back, 5.75, rf)
        mid = (a0+a1)/2; hip = i in (2, 5); gb = B(11, -1, tuple(np.array(tr)*.55 + np.array(body)*.45) if i % 3 == 0 else body, 3, 3, 3, 40)
        r0, r1 = (.0, -D) if not hip else (-hp*.75, -D+hp*.75); o0, o1 = .45, -D-.2; e = .28; sl = (ridge-ev)/hp                       # main roof: gable or hip
        for sg in (-1, 1): x = mid + sg*(hp+e); zl = ev - e*sl; G.face('UTrim', [fu.P(x, o0, zl), fu.P(mid, r0+(o0 if not hip else 0), ridge), fu.P(mid, r1+(-.2 if not hip else 0), ridge), fu.P(x, o1, zl)], fu.V(sg*sl, 0, 1), [(0, 0), (0, 5), (9, 5), (9, 0)], rf); G.face('UTrim', [fu.P(x, o0, zl), fu.P(x, o1, zl), fu.P(x, o1, zl-.18), fu.P(x, o0, zl-.18)], fu.V(sg, 0), [(0, 0), (9, 0), (9, .2), (0, .2)], t); G.face('UTrim', [fu.P(x, o0, zl-.18), fu.P(x, o1, zl-.18), fu.P(mid+sg*hp, o1, ev-.1), fu.P(mid+sg*hp, o0, ev-.1)], DOWN, [(0, 0), (9, 0), (9, .3), (0, .3)], t)
        for oo, rr, sg in ((o0, r0, 1), (o1, r1, -1)):
            if hip: zl = ev - e*sl; G.face('UTrim', [fu.P(mid-hp-e, oo, zl), fu.P(mid, rr, ridge), fu.P(mid+hp+e, oo, zl)], fu.V(0, sg*(ridge-ev), abs(rr-oo)), [(0, 0), (5, 5), (9, 0)], rf); box(fu, t, mid-hp-e, mid+hp+e, *sorted((oo-sg*.05, oo)), zl-.18, zl, skip='')
            else:
                y = 0 if sg > 0 else -D; G.face('UBld', [fu.P(a0, y, ev), fu.P(mid, y, ridge), fu.P(a1, y, ev)], fu.V(0, sg), [(0, ev), (hp, ridge), (2*hp, ev)], gb)
                for q in (-1, 1):
                    zl = ev - e*sl; p0, p1 = (mid+q*(hp+e), zl), (mid, ridge); m = .30; G.face('UTrim', [fu.P(p0[0], oo, p0[1]-m), fu.P(p0[0], oo, p0[1]), fu.P(p1[0], oo, p1[1]), fu.P(p1[0], oo, p1[1]-m*1.25)], fu.V(0, sg), [(0, 0), (0, .3), (5, .3), (5, 0)], t); G.face('UTrim', [fu.P(p0[0], oo, p0[1]-m), fu.P(p1[0], oo, p1[1]-m*1.25), fu.P(p1[0], y, p1[1]-m*1.25), fu.P(p0[0], y, p0[1]-m)], fu.V(-q*sl, 0, -1), [(0, 0), (5, 0), (5, .4), (0, .4)], t)
        if not hip: zz = ev+.35; box(fu, t, mid-.75, mid+.75, 0, .08, zz, zz+1.75); G.face('UBld', [fu.P(mid-.6, .1, zz+.12), fu.P(mid-.6, .1, zz+1.62), fu.P(mid+.6, .1, zz+1.62), fu.P(mid+.6, .1, zz+.12)], fu.V(0, 1), [(0, zz+.12), (0, zz+1.62), (1.2, zz+1.62), (1.2, zz+.12)], B(11, 1, body, 1.5, 1.2, zz+.12, zz+4)); box(fu, t, a0, a1, 0, .1, ev-.12, ev+.1)
        else:                                                                  # hip roof with a front dormer
            z0 = ev+.25; zc = z0+1.35; y0 = -.35; bk = -2.4; quad(fu, B(11, 10, body, 1.4, 1.7, z0, z0+2.5), mid-1.0, mid+1.0, y0, y0, z0-.3, zc)
            for q in (-1, 1): G.face('UBld', [fu.P(mid+q*1.0, y0, z0-.3), fu.P(mid+q*1.0, y0, zc), fu.P(mid+q*1.0, bk, zc), fu.P(mid+q*1.0, bk, z0-.3)], fu.V(q, 0), [(0, 0), (0, 1), (2, 1), (2, 0)], sd); G.face('UTrim', [fu.P(mid+q*1.25, y0+.25, zc-.05), fu.P(mid, y0+.25, zc+1.0), fu.P(mid, bk-.6, zc+1.0), fu.P(mid+q*1.25, bk-.3, zc-.05)], fu.V(q*1.05, 0, 1.25), [(0, 0), (1, 0), (1, 2), (0, 2)], rf)
            G.face('UTrim', [fu.P(mid-1.1, y0+.02, zc), fu.P(mid, y0+.02, zc+.9), fu.P(mid+1.1, y0+.02, zc)], fu.V(0, 1), [(0, 0), (1, 1), (2, 0)], t)
        if i in (0, 3, 6):                                                     # bay window over the porch, inside the plot
            c = mid + (1.0 if i == 3 else -1.0); pts = [fu.P(c-1.5, .0, 0)[:2], fu.P(c-.9, .85, 0)[:2], fu.P(c+.9, .85, 0)[:2], fu.P(c+1.5, 0, 0)[:2]]
            for p, q in zip(pts, pts[1:]): g = Fr(p, q); quad(g, B(11, 1, body, ev-fl-.9, 1.5, fl+.6, ev+1), 0, g.L, 0, 0, fl+.4, ev-.15)
            sweep(pts, [(0, ev-.4), (.12, ev-.35), (.12, ev-.12), (0, ev-.05)], t, closed=False); cap(sh.Polygon(pts).buffer(.1), ev-.06, rf); sweep(pts, [(0, fl+.4), (.08, fl+.45), (.08, fl+.72), (0, fl+.75)], t, closed=False)
        # porch: dark recess painted on the solid wall, real posts, rail and roof
        pa, pb = .25, L-.25; G.face('UTrim', [f.P(pa, .03, .75), f.P(pa, .03, 3.45), f.P(pb, .03, 3.45), f.P(pb, .03, .75)], f.V(0, 1), [(0, 0), (0, 3), (8, 3), (8, 0)], shade); box(f, T((.45, .42, .38), .9), pa-.1, pb+.1, 0, .2, -4, .78, skip='kb'); dx = pa+1.3 if i % 2 else pb-1.3; box(f, T(door, .5), dx-.5, dx+.5, .03, .07, .8, 2.95, skip='kb'); box(f, t, dx-.62, dx+.62, .03, .055, .8, 3.07, skip='kb')
        wx0, wx1 = (dx+1.0, pb-.5) if i % 2 else (pa+.5, dx-1.0); box(f, t, wx0-.1, wx1+.1, .03, .055, 1.55, 3.1, skip='k'); box(f, T((.58, .47, .32), .25, 0, .7), wx0, wx1, .055, .065, 1.65, 3.0, skip='k'); [box(f, t, x-.04, x+.04, .06, .085, 1.65, 3.0, skip='k', near=True) for x in np.linspace(wx0, wx1, 4)[1:-1]]
        for x in np.linspace(pa+.08, pb-.08, 4 if L < 8.2 else 5): box(f, t, x-.09, x+.09, .06, .24, .78, 3.62, skip='kbt'); box(f, t, x-.16, x+.16, .05, .245, 3.3, 3.48, near=True)
        gaps = [(pa, dx-.7), (dx+.7, pb)]
        for x0, x1 in gaps:
            if x1-x0 < .5: continue
            box(f, t, x0, x1, .13, .22, 1.62, 1.72); [box(f, t, x-.025, x+.025, .15, .2, .8, 1.62, near=True, skip='kbt') for x in np.arange(x0+.12, x1, .24)]
        box(f, T((.55, .52, .47), .9), dx-.8, dx+.8, .2, .245, -1, .55, skip='kb'); box(f, t, 0, L, 0, .24, 3.5, 3.75, skip='k')
        G.face('UTrim', [f.P(-.0, .245, 3.76), f.P(L, .245, 3.76), f.P(L, -so, 4.75), f.P(0, -so, 4.75)], f.V(0, 1.0, 1.75), [(0, 0), (9, 0), (9, 2), (0, 2)], rf); G.face('UTrim', [f.P(0, .245, 3.72), f.P(L, .245, 3.72), f.P(L, .245, 3.77), f.P(0, .245, 3.77)], f.V(0, 1), [(0, 0), (9, 0), (9, .1), (0, .1)], t)
        for s, q in ((0, -1), (L, 1)): G.face('UTrim', [f.P(s, .245, 3.74), f.P(s, -so, 4.74), f.P(s, -so, 3.74)], f.V(q, 0), [(0, 0), (1, 1), (1, 0)], T(body, .8))
        x = a0+1.5 if i % 2 else a1-1.5; z = ev + (hp-abs(x-mid))*sl; box(fu, B(0, -1, (.62, .38, .32), 3, 3, 3, 40), x-.35, x+.35, -D*.6-.4, -D*.6+.4, z-.8, min(H, max(z+1.3, ridge+.1)), skip='b')
    return first, 'Seven Sisters Row', 'coloured houses'


# =================================================================== 12. office tower lifted on an open grid, Robson and Hornby
def lifted():
    d = Bd(533); name = 'Gridiron House'; con, wh = (.80, .79, .75), (.90, .89, .85); row(d, tint=con, trim=(.30, .31, .32), glass=(.24, .32, .36), wall=7, win=7, type=6); DROP.append(d.b); lo, hi = 4.4, 15.6; fh = 3.6; F = int((d.h*1.12 - hi) / fh); top = hi + F*fh; C = T(wh, .7); R = d.ring; glass = T((.045, .055, .065), .10, .3); gd = 5.2
    for w in range(4):                                                         # street level: dark glass behind a shallow grid, fills the plot
        f = d.F(w); quad(f, B(7, -1, (.20, .21, .22), 3, 3, 3, 90), 0, f.L, 0, 0, -5, lo-.4); m = round(f.L/6.3); st = f.L/m; G.face('UTrim', [f.P(.3, .02, -3), f.P(.3, .02, lo-.45), f.P(f.L-.3, .02, lo-.45), f.P(f.L-.3, .02, -3)], f.V(0, 1), [(0, 0), (0, 4), (9, 4), (9, 0)], glass)
        for i in range(m+1):                                                    # lattice posts, on past the first floor to the tower
            s = min(max(i*st, .45), f.L-.45); box(f, C, s-.42, s+.42, 0, .24, -5, lo-.4, skip='kbt'); box(f, C, s-.42, s+.42, -.7, .24, lo, hi-.5, skip='bt')
            if i < m:
                for k in (1, 2): x = i*st + k*st/3; box(f, T((.30, .31, .32), .4, .5), x-.05, x+.05, .02, .10, 0, lo-.45, near=True, skip='kbt')
        box(f, C, 0, f.L, -1.2, .245, lo-.4, lo, skip='k'); zm = (lo+hi)/2; box(f, C, 0, f.L, -.6, .2, zm-.3, zm+.3, skip='')
        for i in range(m): c = (i+.5)*st; box(f, C, c-.15, c+.15, -.5, .1, zm+.3, hi-.5, skip='bt'); box(f, C, i*st+.4, (i+1)*st-.4, -.5, .1, (zm+hi)/2-.15, (zm+hi)/2+.15, skip='')
        if w in (1, 2):
            for i in range(m): c = (i+.5)*st; box(f, T((1, .82, .55), .4, 0, .5), c-1.6, c+1.6, .02, .05, 2.9, 3.0, skip='k')
    core = d.poly.buffer(-gd, join_style='mitre'); r = np.asarray(core.exterior.coords)[:-1]; r = r if sh.Polygon(r).exterior.is_ccw else r[::-1]
    for i in range(4): g = Fr(r[i], r[(i+1) % 4]); quad(g, B(12, 8, (.34, .33, .31), 5.4, 3.1, lo, hi+.4), 0, g.L, 0, 0, lo, hi)
    cap(d.poly, lo, T((.40, .40, .38), .8)); cap(d.poly, hi-.5, T((.56, .54, .50), .8), up=False)
    for w in range(4):
        f = d.F(w); n = max(2, round(f.L/6.3)); [box(f, T((1, .85, .60), .5, 0, .9), (i+.5)*f.L/n-1.3, (i+.5)*f.L/n+1.3, -2.9, -2.6, hi-.6, hi-.5, skip='t') for i in range(n)]
        m = round(f.L/3.15); st = f.L/m; quad(f, B(7, 7, con, fh, st, hi, top+.3), 0, f.L, -.45, -.45, hi, top); box(f, C, 0, f.L, -.5, .25, hi-.5, hi+.35, skip='k')
        for i in range(m+1): s = min(max(i*st, .22), f.L-.22); box(f, T(con, .8), s-.2, s+.2, -.45, .12, hi+.35, top+3.3, skip='kb')       # the same grid runs up the tower and stands free at the top
        for k in range(1, F+1, 1 if w in (1, 2) else 2): y = hi + k*fh; box(f, T(con, .8), 0, f.L, -.45, .02, y-.18, y+.18, skip='klr')
        box(f, C, 0, f.L, -.6, .22, top+2.7, top+3.4, skip='')
    cap(d.poly.buffer(-.45, join_style='mitre'), top, ROOF(.46)); q = d.poly.buffer(-6, join_style='mitre'); r = np.asarray(q.exterior.coords)[:-1]; r = r if sh.Polygon(r).exterior.is_ccw else r[::-1]
    for i in range(4): g = Fr(r[i], r[(i+1) % 4]); quad(g, B(13, -1, (.50, .51, .52), 3, 3, 3, 90), 0, g.L, 0, 0, top, top+3.2)
    cap(q, top+3.2, ROOF(.4)); return d, name, 'lifted office'


MAKE = [wedge, hotel, wave, facet, treetop, curve, chinatown, bank, theatre, timber, houses, lifted]
done = []
for m in MAKE: d, name, idea = m(); done.append((m.__name__, d, name, idea)); say('made', m.__name__, name)

# =================================================================== output and checks
POLY = [sh.Polygon(s['outline']).buffer(0) for s in SH]; TREE = sh.STRtree(POLY); ROOFZ = np.array([s['roof'] for s in SH])
from street_ground12 import RoadSurface
ext = load(DT / 'district.json')['meshes']; RS = RoadSurface(ext['Road']); lanes = [np.asarray(r['pts'], float) / 100 for r in load(DT / 'routes.json')]; lp = np.vstack([np.c_[tuple(np.interp(np.arange(0, len(p)-1, .1), range(len(p)), p[:, k]) for k in range(3))] for p in lanes]); LT = cKDTree(lp[:, :2])
out = {}; tri = defaultdict(Counter); bad = Counter(); WORLD = {}
for (ro, b), r in G.r.items():
    g = BB[b]['ground']; V = np.array(r['v']); N = np.array(r['n']); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; UV = np.array(r['uv']); t = np.array(r['t']); q = V[t]; c = np.cross(q[:, 2]-q[:, 0], q[:, 1]-q[:, 0]); bad['winding'] += int(((c * N[t].mean(1)).sum(1) <= 0).sum()); bad['nan'] += int(~np.isfinite(V).all() or ~np.isfinite(N).all())
    ring = np.asarray(SH[b]['outline'], float); ring = ring[:-1] if np.allclose(ring[0], ring[-1]) else ring; po = sh.Polygon(ring); e = np.maximum(sh.distance(sh.points(V[:, :2]), po), 0); loc = V[:, 2] + g - RS.z_at(V[:, :2]); far_ = ~sh.covers(po.buffer(1.21, join_style='mitre', mitre_limit=2), sh.points(V[:, :2]))      # square corners of a 1.2 m ledge count as 1.2 m
    why = {'low': (loc < 3.5) & (e > .255), 'mid': (loc >= 3.5) & (loc < 5) & (e > .255), 'out': far_, 'high': V[:, 2] > BB[b]['height']*1.25 + .06}; [print('   ', b, ro, k_, int(m_.sum()), 'worst out', round(float(e[m_].max()), 2), 'z', V[m_, 2].min().round(2), V[m_, 2].max().round(2)) for k_, m_ in why.items() if m_.any()]; bad['low and out more than 25 cm'] += int(((loc < 3.5) & (e > .255)).sum()); bad['out more than 1.2 m'] += int(far_.sum()); bad['3.5 to 5 m and out more than 25 cm'] += int(((loc >= 3.5) & (loc < 5) & (e > .255)).sum()); bad['too high'] += int((V[:, 2] > BB[b]['height']*1.25 + .06).sum()); bad['nearest lane'] = min(bad.get('nearest lane') or 99, round(float(LT.query(V[:, :2])[0].min()), 1))
    A = r['a']; W = V + [0, 0, g]; BL = ro == 'UBld'; seed, n = BB[b]['seed'], len(V)
    if BL: x = np.array([a[1:] for a in A], float); L = dict(uv1=x[:, :2], uv2=x[:, 2:4], uv3=np.c_[np.full(n, seed), x[:, 4]], uv4=np.c_[x[:, 5], np.full(n, b)], col=x[:, 6:10])
    else: x = np.array([a[1:] for a in A], float); L = dict(uv1=x[:, :2], uv2=np.c_[x[:, 2], np.full(n, b)], col=x[:, 3:7])
    key = np.floor(((W[t]*100).mean(1)[:, :2] + [300000, 480000]) / CH).astype(int); tri[b][ro] += len(t); WORLD[ro, b] = (W, N, UV, t, L)
    for k in np.unique(key, axis=0):
        T_ = t[(key == k).all(1)]; u, inv = np.unique(T_, return_inverse=True); o = out.setdefault(f'{ro}_{k[0]}_{k[1]}', defaultdict(list)); base = len(o['v']); o['v'] += (W[u]*100).round(1).tolist(); o['t'] += (inv.reshape(-1, 3) + base).tolist(); o['n'] += N[u].round(3).tolist(); o['uv'] += UV[u].round(3).tolist(); [o[k_].extend(v[u].round(4).tolist()) for k_, v in L.items()]
def solid(b):
    """Largest gap between the plot line and the first visible surface, up to 3.5 m. A ray starts 1 m outside and goes in."""
    d = Bd(b); Q = np.vstack([W[t] for (ro, q), (W, N, UV, t, L) in WORLD.items() if q == b]); O, D = [], []
    for w in range(len(d.ring)):
        f = d.F(w)
        for s in np.arange(.4, f.L-.3, 1.1):
            gz = RS.z_at(np.array(f.P(s, .5, 0)[:2]))
            for z in (.5, 1.6, 3.2):
                O.append(f.P(s, 1, max(gz, d.g) + z)); D.append(f.V(0, -1))
    O, D = np.array(O), np.array(D); near = np.full(len(O), 9.); a, e1, e2 = Q[:, 0], Q[:, 1]-Q[:, 0], Q[:, 2]-Q[:, 0]
    for i in range(len(O)): h = np.cross(D[i], e2); det = (e1*h).sum(1); ok = np.abs(det) > 1e-9; iv = 1/np.where(ok, det, 1); s = O[i]-a; u = (s*h).sum(1)*iv; q = np.cross(s, e1); v = (q @ D[i])*iv; t = (e2*q).sum(1)*iv; t = t[ok & (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1+1e-6) & (t > 0)]; near[i] = t.min() if len(t) else 9
    return near.max() - 1, 1 - near.min()
gap = {b: solid(b) for b in REPL}; say('deepest gap behind the plot line up to 3.5 m', {b: round(float(x[0]), 2) for b, x in gap.items()}); bad['walk-in gap'] = sum(x[0] > .25 for x in gap.values())

def sight(p, d, skip):
    """Share of the building's upper points that can be seen from p over the other plots."""
    s = 0; R = d.ring; T_ = [(x, z) for x in np.vstack([R[::max(1, len(R)//6)], d.c]) for z in (.12, .5, .92)]
    for x, zf in T_:
        z = d.g + d.h*zf; x = x + unit(p[:2]-x)*.3; L = sh.LineString([p[:2], x]); vis = True
        for j in TREE.query(L, predicate='intersects'):
            if j in skip: continue
            a = L.intersection(POLY[j]); m = max(a.distance(sh.Point(x)), 0); D = L.length; far = max(np.hypot(*(np.array(c)-p[:2])) for g_ in sh.get_parts(a) for c in g_.coords) if not a.is_empty else 0
            if p[2] + (z-p[2])*far/D < ROOFZ[j]: vis = False; break
        s += vis
    return s / len(T_)
CAMS = {}
for key, d, name, idea in done:
    skip = {711, 708, 1953, 709, 710, 728, 1954} if key == 'houses' else {d.b}; hh = d.h if key != 'houses' else 15; dist = np.hypot(*(lp[:, :2]-d.c).T); rad = np.sqrt(d.poly.area); lo_, hi_ = rad*.55 + hh*.7, rad*1.5 + hh*2.2; ix = np.flatnonzero((dist > (max(lo_, 20) if key != 'lifted' else 48)) & (dist < hi_)); ix = ix[::max(1, len(ix)//140)]; ideal = rad*.7 + hh*(1.35 if key != 'lifted' else .75); sc = []
    fronts = [d.F(w).n for w in range(len(d.ring)) if w in d.kits and d.F(w).L > 7]; wn = dict(theatre=(3,), timber=(3,), bank=(1, 2), chinatown=(2, 3), wedge=(1, 3), hotel=(13, 14), lifted=(1, 2)).get(key); main = [sum(d.F(w).n for w in wn)] if wn else {'houses': [np.array([-.7, .72])], 'curve': [np.array([.7, -.71])]}.get(key, fronts)
    for i in ix: p = lp[i] + [0, 0, 1.7]; v = unit(p[:2]-d.c); sc.append(sight(p, d, skip) + .9*max(unit(n) @ v for n in main) - .35*abs(dist[i]-ideal)/ideal)
    sc = np.array(sc); a = int(np.argmax(sc)); va = np.array([unit(lp[i, :2]-d.c) for i in ix]); sc2 = sc - 2*np.clip(va @ va[a] - .75, 0, 1)*3 + (3*(va @ unit(d.ring[0]-d.c)) if key == 'wedge' else 0);      # the wedge is also seen from its 30 degree tip
    b_ = int(np.argmax(sc2)); CAMS[key] = []
    for j in (a, b_):
        p = lp[ix[j]] + [0, 0, 1.7]; c = d.c if key != 'houses' else np.mean([POLY[x].centroid.coords[0] for x in skip], 0); v = c - p[:2]; tz = d.g + (d.h*.5 if key != 'houses' else 4); CAMS[key].append((p, math.degrees(math.atan2(v[1], v[0])), math.degrees(math.atan2(tz-p[2], np.hypot(*v)))))
    v = lambda c: ' '.join(f'{x:.0f}' for x in [*(c[0]*100), c[1]]); PLACES.append(dict(name=name, idea=idea, b=d.b, centre_cm=[round(float(x)*100) for x in (*d.c, d.g + d.h/2)], view=v(CAMS[key][0]), pitch=round(CAMS[key][0][2], 1), view2=v(CAMS[key][1]), pitch2=round(CAMS[key][1][2], 1), seen=round(float(sc[a]), 2)))
(HERE / 'geo_unique.json').write_text(json.dumps(dict(meshes=out, replace=REPL, drop_kits=DROP, rows=ROWS, places=PLACES), separators=(',', ':'), allow_nan=False), encoding='utf8')
for key, d, name, idea in done: bs = ([711, 708, 1953, 709, 710, 728, 1954] if key == 'houses' else [d.b]); c = sum((tri[b] for b in bs), Counter()); say(f'{key:10s} {name:22s} b={bs} box {d.h:.0f} m, top {max(W[:, 2].max() for (r_, q), (W, *_) in WORLD.items() if q in bs) - d.g:.1f} m', dict(c), 'sum', sum(c.values()))
tot = sum((c for c in tri.values()), Counter()); say('triangles', dict(tot), 'all', sum(tot.values()), 'meshes', len(out)); say('checks (all must be 0, except nearest lane in m)', dict(bad))
assert sum(tot.values()) <= 60000
if '--render' in sys.argv: exec((HERE / 'geo_unique_view.py').read_text(encoding='utf8'))
