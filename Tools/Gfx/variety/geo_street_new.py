"""Part of geo_street.py (executed inside it): new ground floors on plain street walls that have no kit.
Garden walls and front doors for homes (types 3, 4, 5), loading doors for warehouses (0), entrances for parkades (13) and some slabs (5).
Nothing stands more than 25 cm off the wall. Roles StreetNew_Garden, StreetNew_Loading, StreetNew_Parkade."""
from street_ground12 import RoadSurface
RS = RoadSurface(load(DT / 'district.json')['meshes']['Road']); g12 = load(DT / 'street_ground12.json')['meshes']; walk = np.vstack([np.array(m['v'], float) for k, m in g12.items() if k.startswith('OuterSidewalk')]) / 100; walk_t = cKDTree(walk[:, :2])
def floor_at(p):
    z = float(np.asarray(RS.z_at(np.asarray(p, float))).ravel()[0]); d, j = walk_t.query(p, k=6); return max([walk[a, 2] for x, a in zip(d, j) if x < 3.5 and abs(walk[a, 2] - z) < .45] + [z])
old = np.vstack([np.array(m['v'], float).reshape(-1, 4, 3).mean(1) for k, m in load(DT / 'fronts09.json')['meshes'].items() if k.startswith('Shop_') and m['v']]) / 100; old_t = cKDTree(old[:, :2])
other = [np.array(m['v'], float) for f in ('landmarks11', 'civic_skytrain24', 'districts13', 'street_detail11') for m in (lambda d: d.get('meshes', d))(load(DT / f'{f}.json')).values() if isinstance(m, dict) and m.get('v')]; other += [np.array(m['v'], float) for k, m in g12.items() if k.startswith(('OuterPole', 'OuterSignal')) and m.get('v')]; other = np.vstack(other) / 100; other_t = cKDTree(other[:, :2])
kitted = set(zip(WB.tolist(), WE.tolist())); excluded = set(load(HERE / 'excluded.json')) if (HERE / 'excluded.json').exists() else set(); skip = Counter(); made = Counter(); NEWW = []
class Front:
    def __init__(s, b, a, u, L): s.b, s.a, s.u, s.n, s.L = b, a, u, np.array([u[1], -u[0]]), L; s.g = np.array([floor_at(a + u * x + s.n * .4) for x in np.linspace(0, L, max(2, int(L / 2) + 1))])
    def z(s, x): return float(np.interp(x, np.linspace(0, s.L, len(s.g)), s.g))
    def box(s, role, part, s0, s1, d0, d1, z0, z1, under=False):
        f = [([(s0, d1, z0), (s1, d1, z0), (s1, d1, z1), (s0, d1, z1)], (0, 1, 0), s1 - s0, z1 - z0), ([(s0, d0, z0), (s0, d1, z0), (s0, d1, z1), (s0, d0, z1)], (-1, 0, 0), d1 - d0, z1 - z0), ([(s1, d1, z0), (s1, d0, z0), (s1, d0, z1), (s1, d1, z1)], (1, 0, 0), d1 - d0, z1 - z0), ([(s0, d0, z1), (s1, d0, z1), (s1, d1, z1), (s0, d1, z1)], (0, 0, 1), s1 - s0, d1 - d0)]
        if under: f.append(([(s0, d1, z0), (s1, d1, z0), (s1, d0, z0), (s0, d0, z0)], (0, 0, -1), s1 - s0, d1 - d0))
        assert d1 <= .2501 and d0 >= 0
        for p, n, w, h in f:
            p = np.array(p); xy = s.a + p[:, :1] * s.u + p[:, 1:2] * s.n; m = np.r_[n[0] * s.u + n[1] * s.n, n[2]]; w, h = w / 2, h / 2; new['StreetNew_' + role].append((np.c_[xy, p[:, 2]], m, np.array([(0, h), (w, h), (w, 0), (0, 0)]), s.b, part))
    def door(s, c, lit):
        z = max(s.z(c - .9), s.z(c + .9)); q = lambda *a, **k: s.box('Garden', *a, **k); q('accent', c - 1.0, c + 1.0, 0, .25, z - .6, z + .15); q('trim', c - .72, c - .56, 0, .17, z + .15, z + 2.42); q('trim', c + .56, c + .72, 0, .17, z + .15, z + 2.42); q('trim', c - .72, c + .72, 0, .19, z + 2.42, z + 2.58, under=True)
        q('door', c - .56, c + .56, 0, .11, z + .15, z + 2.42); q('glass', c - .30, c + .30, .10, .125, z + 1.35, z + 2.2); q('metal', c + .40, c + .46, .10, .15, z + 1.05, z + 1.30); q('trim', c - .95, c + .95, 0, .25, z + 2.72, z + 2.82, under=True); q('white', c + .80, c + 1.02, 0, .10, z + 1.6, z + 1.76, under=True); made['front doors'] += 1
    def garden(s, s0, s1, r):
        if s1 - s0 < 1.2: return
        n = max(1, round((s1 - s0) / 3.1)); st = (s1 - s0) / n; h = .5 + .35 * r[0]; mat_ = 'main' if r[1] < .55 else 'accent'; rail = r[2] < .5; pt = min(.36, st * .2)
        for i in range(n + 1):
            x = min(max(s0 + i * st, s0 + pt / 2), s1 - pt / 2); z = s.z(x); s.box('Garden', mat_, x - pt / 2, x + pt / 2, 0, .23, z - .6, z + h + .28); s.box('Garden', 'accent' if mat_ == 'main' else 'trim', x - pt / 2 - .03, x + pt / 2 + .03, 0, .25, z + h + .28, z + h + .36)
            if i == n: break
            a_, b_ = s0 + i * st + pt / 2, s0 + (i + 1) * st - pt / 2; zz = max(s.z(a_), s.z(b_)); s.box('Garden', mat_, a_, b_, 0, .16, min(s.z(a_), s.z(b_)) - .6, zz + h); s.box('Garden', 'accent' if mat_ == 'main' else 'trim', a_, b_, 0, .20, zz + h, zz + h + .07)
            if rail: s.box('Garden', 'metal', a_, b_, .10, .14, zz + h + .22, zz + h + .26, under=True)
        made['garden wall m'] += int(s1 - s0)
    def loading(s, c, r):
        z = max(s.z(c - 1.7), s.z(c + 1.7)); q = lambda *a, **k: s.box('Loading', *a, **k); w = 1.55; top = z + 3.15; leaf = ('metal', 'door', 'trim')[int(r[0] * 3)]
        q('dark', c - w - .2, c + w + .2, 0, .12, z - .6, z + .10); q('metal', c - w - .18, c - w, 0, .20, z - .3, top + .20); q('metal', c + w, c + w + .18, 0, .20, z - .3, top + .20); q('metal', c - w, c + w, 0, .22, top, top + .20, under=True); q(leaf, c - w, c + w, 0, .10, z + .10, top)
        for k in range(6): q(leaf, c - w, c + w, .09, .125, z + .55 + k * .44, z + .61 + k * .44, under=True)
        for x in (c - w + .28, c + w - .28): q('dark', x - .13, x + .13, .10, .24, z + .45, z + .95, under=True)
        for x in (c - w - .42, c + w + .42):
            if .12 < x < s.L - .12: q('yellow', x - .08, x + .08, .07, .23, z - .5, z + 1.0); q('dark', x - .083, x + .083, .067, .233, z + .62, z + .76)
        q('white', c - .5, c + .5, .0, .10, top + .28, top + .56, under=True); made['loading doors'] += 1
    def parkade(s, c):
        q = lambda *a, **k: s.box('Parkade', *a, **k); w = 2.75; z = max(s.z(c - w), s.z(c + w)); zl = min(s.z(c - w), s.z(c + w)) - .5; top = z + 2.45
        q('dark', c - w, c + w, 0, .095, zl, top)
        for x in (c - w - .18, c + w + .18, c): q('accent', x - .17, x + .17, 0, .23, zl, top); q('yellow', x - .175, x + .175, 0, .24, z + .35, z + .60, under=True); q('yellow', x - .175, x + .175, 0, .24, z + .85, z + 1.10, under=True)
        q('accent', c - w - .36, c + w + .36, 0, .24, top, top + .55, under=True)
        for k in range(10): x = c - w + .1 + k * (w - .3) / 5 + (.1 if k > 4 else 0); q('yellow' if k % 2 else 'dark', x, x + (w - .3) / 5, .13, .19, top - .20, top - .08, under=True)
        for k in range(9): x = c + .35 + k * (w - .5) / 8; q('metal', x - .015, x + .015, .10, .125, z + .05, top - .22)
        x0 = c - w - .1; q('blue', x0, x0 + .78, .0, .245, top + .02, top + .53, under=True); g = lambda a_, b_, c_, d_: q('white', x0 + .52 - b_, x0 + .52 - a_, .24, .25, top + .08 + c_, top + .08 + d_, under=True); g(0, .08, 0, .39); g(.08, .26, .32, .39); g(.08, .26, .14, .21); g(.19, .26, .21, .32)
        made['parkade entrances'] += 1
    def vents(s, s0, s1):
        n = int((s1 - s0) / 3.4)
        if s1 - s0 > .8: x = np.linspace(s0, s1, max(2, int((s1 - s0) / 4) + 1)); [s.box('Parkade', 'accent', a_, b_, 0, .14, min(s.z(a_), s.z(b_)) - .6, max(s.z(a_), s.z(b_)) + .45) for a_, b_ in zip(x, x[1:])]
        for k in range(n):
            c = s0 + (k + .5) * (s1 - s0) / n; z = s.z(c) + 1.35; s.box('Parkade', 'dark', c - 1.1, c + 1.1, 0, .09, z, z + .8, under=True); [s.box('Parkade', 'metal', c - 1.15, c + 1.15, .08, .15, z + j * .2, z + j * .2 + .05, under=True) for j in range(5)]
for j, (b, i, x0, y0, x1, y1, roof) in enumerate(ed):
    b, i = int(b), int(i); y = B[b]['type']
    if y not in (13, 0, 3, 4, 5) or i not in B[b]['street_sides']: continue
    if (b, i) in kitted: skip['has kit'] += 1; continue
    a, u, L = np.array([x0, y0]), eu[j], el[j]; n = np.array([u[1], -u[0]]); m = em[j]
    if b in excluded: skip['landmark'] += 1; continue
    if protected(m, n): skip['Mainland/Hamilton'] += 1; continue
    if L < 3.6: skip['short'] += 1; continue
    if lanes.query(m)[0] > 30: skip['far from road'] += 1; continue
    def inside(t, P, r, lo, hi):
        k = t.query_ball_point(m, L / 2 + 1); q = P[k]; d = q[:, :2] - a; s_, o_ = d @ u, d @ n; return ((s_ > .1) & (s_ < L - .1) & (o_ > lo) & (o_ < hi) & (q[:, 2] < floor_at(m + n * .4) + r)).sum()
    if inside(old_t, old, 4, -.2, .4): skip['old painted shopfront'] += 1; continue
    if inside(other_t, other, 3, -.1, .6): skip['something stands there'] += 1; continue
    fr = Front(b, a, u, L)
    if roof - fr.g.max() < (4.0 if y == 0 else 3.6 if y == 13 else 3.1): skip['too low'] += 1; continue
    if fr.g.max() - fr.g.min() > .16 * L + .3 or abs(fr.g.min() - B[b]['ground']) > 4: skip['too steep'] += 1; continue
    r = np.random.default_rng(b * 100 + i).random(8); NEWW.append((b, i)); tops = 0
    if y == 0:
        k = min(3, max(1, int(L / 6.5)))
        if L < 4.6: fr.garden(.1, L - .1, r)
        else: [fr.loading(L * (q + .5) / k, r) for q in range(k)]
    elif y == 13 or (y == 5 and L > 15 and r[3] < .35):
        c = 3.4 if r[4] < .5 else L - 3.4
        if L < 7: fr.vents(.1, L - .1); 
        else:
            fr.parkade(c); lo_, hi_ = (6.6, L - .15) if c < L / 2 else (.15, L - 6.6)
            if y == 13: fr.vents(lo_, hi_)
            else: fr.garden(lo_, (lo_ + hi_) / 2 - 1.15, r); fr.door((lo_ + hi_) / 2, 0); fr.garden((lo_ + hi_) / 2 + 1.15, hi_, r)
    else:
        k = 1 if y == 3 or L < 18 else int(L / 13); cs = [L * (q + .5) / k + (r[5] - .5) * min(2, max(0, L / k - 5)) for q in range(k)]; x = .12
        for c in cs: fr.garden(x, c - 1.12, r); fr.door(c, 0); x = c + 1.12
        fr.garden(x, L - .12, r)
say('new ground floors on', len(NEWW), 'walls', dict(made), 'skipped', dict(skip)); assert not set(NEWW) & kitted
zz = [max(p[2] for p in x[0]) for k, v in new.items() if k.startswith('StreetNew_') for x in v]; say('new pieces', len(zz) * 2, 'triangles')
