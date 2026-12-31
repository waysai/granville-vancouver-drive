"""Step 6 of BUILDING_VARIETY_PLAN.md: relief on the walls, plus a new, varied set of balconies that replaces balconies11.json. Visual only.
  uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_depth.py [table.json] [out.json]
Needs geo_roofs.json (for buildings to leave alone). Uses kit_top.json when it exists: {"walls": [[b, wall, top_m]]}, metres above the building's ground.
Roles: Bld_* (piers, bay windows, turrets), TrimFar_* (ledges, fins, frames), TrimNear_* (hoods, brackets, fire escapes),
BalcSlab_* (Trim layout, building colour), BalcGlass_* (Trim layout, colour = glass tint; needs a two-sided see-through material).
Everything follows the window grid of the building material: floors start at ground_h, window cells are the wall length / round(length / bay_w)."""
import math, random, sys
from collections import Counter, defaultdict
import numpy as np, shapely as sh
from scipy.spatial import cKDTree
import geo_roofs as G
from geo_roofs import HERE, DT, UP, DOWN, STEEL, COPPER, WHITE, CARRIAGEWAY, Mesh, City, wall_quad, trim, shade, bld, taller, edges, load, say, R3
sys.path.insert(0, str(DT)); from street_ground12 import RoadSurface
BALCONY_LIMIT, DETAIL_LIMIT = 149000, 172000
# Window opening inside one cell for each window style, as in kit.py: left, right, bottom, top (parts of the cell)
OPEN = {0: (.14, .86, .20, .86), 1: (.27, .73, .20, .86), 2: (.09, .91, .18, .86), 3: (.24, .76, .30, .82), 4: (0, 1, .33, .80), 5: (.10, .90, .26, .82), 6: (.10, .90, .03, .84), 7: (.09, .91, .13, .87), 8: (0, 1, .25, 1), 9: (.33, .67, .05, .95), 10: (.27, .73, .28, .80), 11: (.03, .97, .34, .84)}
RAILS = {'clear': (.80, .84, .85), 'pale green': (.66, .80, .72), 'grey': (.44, .48, .51), 'bronze': (.47, .38, .28), 'white': (.93, .94, .92)}
PATTERNS = {4: ('single', 'paired', 'inset'), 5: ('ribbon', 'single', 'paired', 'corner', 'stagger', 'inset'), 8: ('single', 'corner', 'paired', 'stagger', 'inset', 'wrap'), 9: ('inset', 'stagger', 'corner', 'paired', 'single', 'wrap'), 11: ('single', 'stagger')}


class Wall:
    """One wall with its window grid. at(s, d) = point s metres along and d metres out."""
    def __init__(w, r, i, a, b, u, n, L):
        w.r, w.i, w.a, w.b, w.u, w.n, w.L = r, i, a, b, u, n, L; w.g = r['ground']; w.roof = r['roof']; w.bays = max(1, round(L / r['bay_w'])); w.bw = L / w.bays; w.fh = max(2.2, r['floor_h']); w.gh = max(2.4, r['ground_h'])
        w.floors = max(0, int((r['height'] - .1 - w.gh) / w.fh)); w.low = 0.; w.o = OPEN.get(r['win'], OPEN[3])
    def at(w, s, d=0.): return w.a[0]+w.u[0]*s+w.n[0]*d, w.a[1]+w.u[1]*s+w.n[1]*d
    def level(w, k): return w.g + w.gh + k * w.fh
    def quad(w, s0, s1, d0, d1): return sh.Polygon([w.at(s0, d0), w.at(s1, d0), w.at(s1, d1), w.at(s0, d1)])


class Depth:
    def __init__(s, city):
        s.c = city; s.M = Mesh(); s.n = Counter(); s.ground = RoadSurface(load(DT / 'district.json')['meshes']['Road']); s.kit = {}; s.style = {}; s.used_turret = set()
        if (HERE / f'kit_top{R3}.json').exists():
            for b, w, top in load(HERE / f'kit_top{R3}.json')['walls']: s.kit[b, w] = max(top, s.kit.get((b, w), 0))
        old = np.vstack([np.array(m['v'], float) for k, m in load(DT / 'fronts09.json')['meshes'].items() if k.startswith(('Shop', 'Dining')) and m['v']]) / 100; s.shop = cKDTree(old[:, :2])      # flat shop pictures that stay on walls without a kit
        say('kit walls', len(s.kit)); s.skip = {int(b): w for b, w in load(HERE / f'geo_roofs{R3}.json')['skipped'].items() if 'HeroCrown' not in w}; pts = []
        for f, ks in (('street_ground12', ('OuterPole', 'OuterLamp', 'OuterSignal')), ('street_detail11', ('TrolleyWire',)), ('foliage43', ('Trunk', 'Leaf')), ('civic_skytrain24', ('SkyTrain', 'Civic')), ('landmarks11', ('GranvilleBridge', 'CambieBridge', 'VancouverHouse'))):
            for k, m in load(DT / f'{f}.json')['meshes'].items():
                if any(q in k for q in ks) and m.get('v'):
                    v = np.array(m['v'], float) / 100; pts.append(v); e = v[np.array(m['t'])]; e = e[np.maximum(np.linalg.norm(e[:, 1]-e[:, 0], axis=1), np.linalg.norm(e[:, 2]-e[:, 1], axis=1)) > 1.5]
                    for q in np.linspace(.1, .9, 9): pts += [e[:, 0]*(1-q)+e[:, 1]*q, e[:, 1]*(1-q)+e[:, 2]*q]      # long wires and poles also count between their ends
        s.stuff = np.vstack(pts); s.stuff_t = cKDTree(s.stuff[:, :2]); say('obstacle points', len(s.stuff))

    def clear(s, w, s0, s1, d, z0, z1, own=True):
        """Room for something from s0 to s1 reaching d metres out, between two heights."""
        C = s.c; q = w.quad(s0, s1, .06, d); p = [w.at(k, d+.05) for k in np.linspace(s0, s1, 2 + int(s1-s0))]
        if C.road.query(p)[0].min() < CARRIAGEWAY + .35: return False
        for j in C.tree.query(q, predicate='intersects'):
            if (j == w.r['b'] and own and C.poly[j].intersection(q).area > .03) or (j != w.r['b'] and C.roof[j] > z0 - .4 and C.poly[j].intersection(q).area > .003): return False
        near = s.stuff_t.query_ball_point(w.at((s0+s1)/2, d/2), (s1-s0)/2 + d + .5)
        if near: e = s.stuff[near]; r = e[:, :2] - w.a; x, y = r @ w.u, r @ w.n; return not ((x > s0-.2) & (x < s1+.2) & (y > .02) & (y < d+.3) & (e[:, 2] > z0-.3) & (e[:, 2] < z1+.3)).any()
        return True

    # -- one wall box: front, ends, and by default its underside and top
    def bar(s, w, role, s0, s1, d, z0, z1, attr, faces='flrtu', tag=None, back=0.):
        M = s.M; A, B, a, b = w.at(s0, d), w.at(s1, d), w.at(s0, back), w.at(s1, back); g = w.g
        if s1 - s0 < .02 or z1 - z0 < .005: return
        if 'f' in faces: M.face(role, [(*A, z0), (*A, z1), (*B, z1), (*B, z0)], (*w.n, 0.), [(s0, z0-g), (s0, z1-g), (s1, z1-g), (s1, z0-g)], attr, tag)
        for f, p, q, k in (('l', a, A, -1), ('r', B, b, 1)):
            if f in faces: M.face(role, [(*p, z0), (*p, z1), (*q, z1), (*q, z0)], (w.u[0]*k, w.u[1]*k, 0.), [(0, z0-g), (0, z1-g), (d, z1-g), (d, z0-g)], attr, tag)
        for f, z, k in (('t', z1, UP), ('u', z0, DOWN)):
            if f in faces: M.face(role, [(*a, z), (*b, z), (*B, z), (*A, z)], k, [(s0, 0), (s1, 0), (s1, d), (s0, d)], attr, tag)

    # -- relief by type
    def piers(s, w, d, every=1, width=None, cap=False, z1=None):
        r = w.r; free = 2 * w.o[0] * w.bw; wd = min(width or .62, max(.22, free*.92)); z1 = z1 or w.roof - .3; at = bld(r)
        if z1 - w.low < 1 or not s.clear(w, 0, w.L, d, w.low, z1): return
        F = [w.level(k)-.34 for k in range(w.floors) if w.level(k) - .34 >= w.low]; lo = w.low
        if not w.kit: lo = w.g - .6 if d <= .25 and not w.shop else F[0] if F else w.low      # down to the pavement, or standing on the course above the ground floor
        for i in range(0, w.bays+1, every):
            x = min(max(i*w.bw, wd/2), w.L-wd/2); s.bar(w, 'Bld', x-wd/2, x+wd/2, d, lo, z1, at, 'flr' if lo < w.g or w.kit else 'flru', 'pier')
            if cap and s.c.drive_d[r['b']] < 60:
                s.bar(w, 'TrimFar', x-wd/2-.06, x+wd/2+.06, d+.07, z1-.55, z1-.12, trim(r['trim'], .7, b=r['b']), 'flru', 'pier cap')
                if w.low < w.g+w.gh+.3: s.bar(w, 'TrimFar', x-wd/2-.05, x+wd/2+.05, d+.06, w.low, w.low+.4, trim(r['trim'], .7, b=r['b']), 'flrt', 'pier cap')
        s.n['walls with piers'] += 1
    def course(s, w, z, h=.24, d=.14, col=None, tag='string course'):
        if z < w.low or z + h > w.roof - .05 or not s.clear(w, 0, w.L, d+.02, z, z+h): return False
        s.bar(w, 'TrimFar', 0, w.L, d, z, z+h, trim(col or w.r['trim'], .75, b=w.r['b']), 'fu' + ('t' if z - w.g < 9 else '') + ('lr' if s.c.drive_d[w.r['b']] < 60 or d > .25 else ''), tag); return True
    def hoods(s, w, style, far):
        """Heads over windows, flat or pointed."""
        r = w.r; at = trim(r['trim'], .7, b=r['b']); hw = (w.o[1]-w.o[0])*w.bw/2 + .14
        if not s.clear(w, 0, w.L, .3, w.low, w.roof-.5): return
        for k in range(w.floors):
            z = w.level(k) + w.o[3]*w.fh + .03
            if z < w.low or z + .5 > w.roof - .4 or (far and k > 3): continue
            for i in range(w.bays):
                x = (i+.5)*w.bw
                if style == 0: s.bar(w, 'TrimNear', x-hw, x+hw, .2, z, z+.16, at, 'flru', 'window hood'); continue
                A, B, T, p, q, t = w.at(x-hw, .22), w.at(x+hw, .22), w.at(x, .22), w.at(x-hw), w.at(x+hw), w.at(x); s.M.face('TrimNear', [(*A, z), (*T, z+.42), (*B, z)], (*w.n, 0), [(0, 0), (hw, .42), (2*hw, 0)], at, 'window hood'); s.M.face('TrimNear', [(*A, z), (*B, z), (*q, z), (*p, z)], DOWN, [(0, 0), (1, 0), (1, .2), (0, .2)], at, 'window hood')
                for e, f, sg in ((A, p, -1), (B, q, 1)): s.M.face('TrimNear', [(*e, z), (*T, z+.42), (*t, z+.42), (*f, z)], (w.u[0]*sg*.42, w.u[1]*sg*.42, hw), [(0, 0), (hw, 0), (hw, .2), (0, .2)], at, 'window hood')
        s.n['walls with hoods'] += 1
    def bay_window(s, w, i, k0, k1, d=.8, box_=False):
        """Projecting window stack on bay i from floor k0 up to and including k1."""
        r = w.r; x0, x1 = i*w.bw + .12, (i+1)*w.bw - .12; c = .04 if box_ else min(.62, (x1-x0)*.24); z0, z1 = w.level(k0) - .1, w.level(k1) + w.fh*.97; M = s.M; T = 'bay window'
        if x1 - x0 < 1.7 or z0 - .75 < w.low - 1 or z0 < w.low or z1 > w.roof - .15 or not s.clear(w, x0, x1, d, z0-.5, z1+.3): return False
        P = [w.at(x0), w.at(x0+c, d), w.at(x1-c, d), w.at(x1)]; win = r['win'] if r['win'] in (0, 1, 3, 10) else 1; at_t = trim(r['trim'], .65, b=r['b']); painted = r['wall'] in (10, 11) or r['seed'] > .45; tint = tuple(.35*a+.65*b for a, b in zip(r['tint'], r['trim'])) if painted else r['tint']; wall = 11 if painted else r['wall']
        for j in range(3):
            a, b = P[j], P[j+1]; L = math.dist(a, b); n = ((b[1]-a[1])/L, -(b[0]-a[0])/L)
            wall_quad(M, 'Bld', a, b, z0, z1, n, bld(r, wall=wall, win=win if L > .75 else None, bay=L, tint=tint), w.g, tag=T); o = [(p[0]+n[0]*.06, p[1]+n[1]*.06) for p in (a, b)]
            for za, zb in [(z0-.02, z0+.2), (z1-.22, z1+.04)] + ([(w.level(k)-.08, w.level(k)+.08) for k in range(k0+1, k1+1)] if s.c.drive_d[r['b']] < 60 and j == 1 else []): wall_quad(M, 'TrimFar', *o, za, zb, n, at_t, w.g, tag=T)
        cor = w.at((x0+x1)/2, .02); roof = trim(COPPER if r['seed'] < .3 else (.27, .28, .30), .7, .1, b=r['b']); zt = z1 + (.6 if z1+.7 < w.roof else .06)
        for a, b in zip(P, P[1:]):
            e = ((a[0]+b[0])/2-cor[0], (a[1]+b[1])/2-cor[1]); M.face('TrimFar', [(*a, z0), (*b, z0), (*cor, z0-.75)], (e[0], e[1], -1.), [(0, 0), (1, 0), (.5, 1)], at_t, T); M.face('TrimFar', [(*a, z1+.03), (*b, z1+.03), (*cor, zt)], (e[0], e[1], 1.5), [(0, 0), (1, 0), (.5, 1)], roof, T)
        s.n['bay windows'] += 1; return True
    def frame(s, w, i0, i1, k0, k1, d, t, attr):
        """Raised picture frame round a group of windows."""
        z0, z1, x0, x1 = w.level(k0), w.level(k1+1), i0*w.bw+t*.5+.02, i1*w.bw-t*.5-.02
        if z0-t/2 < w.low or z1+t/2 > w.roof - .1 or not s.clear(w, x0-t/2, x1+t/2, d, z0-t/2, z1+t/2): return False
        for z in (z0, z1): s.bar(w, 'TrimFar', x0-t/2, x1+t/2, d, z-t/2, z+t/2, attr, 'flru', 'frame')
        for x in (x0, x1): s.bar(w, 'TrimFar', x-t/2, x+t/2, d, z0+t/2, z1-t/2, attr, 'flr', 'frame')
        s.n['frames'] += 1; return True
    def fire_escape(s, w):
        """Iron landings, rails and stairs on a side or rear wall."""
        r = w.r; M = s.M; T = 'fire escape'; k0 = next((k for k in range(w.floors) if w.level(k) - .15 > w.low), None)
        if k0 is None or w.floors - k0 < 2 or w.L < 4.6: return False
        k1 = min(w.floors-1, k0+4); width = 3.6; d = 1.0; i = max(0, min(w.bays-1, round((.25+.5*r['seed'])*w.bays))); x0 = min(max((i+.5)*w.bw-width/2, .2), w.L-width-.2)
        if not s.clear(w, x0, x0+width, d, w.level(k0)-.2, w.level(k1)+1.2): return False
        iron = trim((.14, .13, .13) if r['seed'] < .7 else (.33, .17, .13), .6, .5, b=r['b'])
        for k in range(k0, k1+1):
            z = w.level(k); s.bar(w, 'TrimNear', x0, x0+width, d, z-.08, z, iron, 'flrtu', T)
            for y in (.5, 1.0): s.bar(w, 'TrimNear', x0, x0+width, d, z+y-.03, z+y+.03, iron, 'f', T)
            for x in (x0, x0+width-.05): s.bar(w, 'TrimNear', x, x+.05, d, z+.95, z+1.0, iron, 'lr', T)
            for j in range(3): x = x0+.03+j*(width-.09)/2; s.bar(w, 'TrimNear', x, x+.05, d, z, z+1., iron, 'flr', T, back=d-.05)
            if k == k1: continue
            a, b = (x0+.35, x0+width-.5) if (k-k0) % 2 == 0 else (x0+width-.35, x0+.5); z2 = w.level(k+1); sg = 1 if b > a else -1; P = [w.at(a, .42), w.at(a, .86), w.at(b, .86), w.at(b, .42)]      # stair to the next landing, alternate directions
            for y in (.42, .86):
                p, q = w.at(a, y), w.at(b, y)
                for e in (1, -1): M.face('TrimNear', [(*p, z), (*p, z+.2), (*q, z2+.02), (*q, z2-.18)], (w.n[0]*e, w.n[1]*e, 0), [(0, 0), (0, .2), (3, .2), (3, 0)], iron, T)
            for e in (1, -1): M.face('TrimNear', [(*P[0], z+.1), (*P[1], z+.1), (*P[2], z2-.08), (*P[3], z2-.08)], (-w.u[0]*sg*e, -w.u[1]*sg*e, e*.9), [(0, 0), (.4, 0), (.4, 3), (0, 3)], iron, T)
        s.n['fire escapes'] += 1; return True
    def turret(s, r, w0, w1):
        """Eight-sided turret on the street corner between wall w0 and the next one."""
        C, M, b = s.c, s.M, r['b']; R = 1.55; T = 'turret'; p = w0.b; m = (w0.n[0]+w1.n[0], w0.n[1]+w1.n[1]); l = math.hypot(*m); k0 = next((k for k in range(w0.floors) if w0.level(k)-.9 > max(w0.low, w1.low)), None)
        if k0 is None or l < 1.1: return False
        c = (p[0]-m[0]/l*.55, p[1]-m[1]/l*.55); z0, z1, zr = w0.level(k0)-.1, r['roof']+1.5, r['roof']; D = [(math.cos(math.pi*(i+.5)/4), math.sin(math.pi*(i+.5)/4)) for i in range(8)]; ring = [(c[0]+x*R, c[1]+y*R) for x, y in D]; q = sh.Polygon(ring)
        if C.road.query(ring)[0].min() < CARRIAGEWAY+.4 or any(j != b and C.roof[j] > z0-1 and C.poly[j].intersects(q) for j in C.tree.query(q)): return False
        e = s.stuff[s.stuff_t.query_ball_point(c, R+.4)]
        if len(e) and ((e[:, 2] > z0-1.2) & (e[:, 2] < z1+3)).any(): return False
        at = bld(r, win=r['win'] if r['win'] in (0, 1, 3) else 1, bay=2*R*math.sin(math.pi/8)); tr = trim(r['trim'], .65, b=b); cap = trim(COPPER if r['seed'] < .5 else r['trim'] if sum(r['trim']) < 1.5 else (.30, .24, .22), .6, .1, b=b); out = lambda p, k: (c[0]+(p[0]-c[0])*k, c[1]+(p[1]-c[1])*k)
        for i in range(8):
            a, f = ring[i], ring[(i+1) % 8]; n = (D[i][0]+D[(i+1) % 8][0], D[i][1]+D[(i+1) % 8][1]); h = math.hypot(*n); n = (n[0]/h, n[1]/h); inside = C.poly[b].contains(sh.LineString([a, f])); wall_quad(M, 'Bld', a, f, zr if inside else z0, z1, n, at, w0.g, tag=T)
            for za, zb in ((z0-.05, z0+.25), (zr-.25, zr+.1), (z1-.3, z1+.05)):
                if not inside or za > zr: wall_quad(M, 'TrimFar', out(a, 1.05), out(f, 1.05), za, zb, n, tr, w0.g, tag=T)
            if not inside: M.face('TrimFar', [(*a, z0), (*f, z0), (*p, z0-1.1)], (n[0], n[1], -1), [(0, 0), (1, 0), (.5, 1)], tr, T)
            M.face('TrimFar', [(*out(a, 1.14), z1), (*out(f, 1.14), z1), (*c, z1+2.7)], (n[0], n[1], .6), [(0, 0), (1, 0), (.5, 2)], cap, T); M.face('TrimFar', [(*out(a, 1.14), z1), (*out(f, 1.14), z1), (*f, z1), (*a, z1)], DOWN, [(0, 0)]*4, tr, T)
        G.tube(M, 'TrimFar', c, .06, z1+2.6, z1+3.7, tr, 4, r1=.02, tag=T); s.n['turrets'] += 1; return True

    def relief(s, w, near):
        """Everything that is not a balcony on one street wall. near = beside a main drive."""
        r = w.r; ty = r['type']; b = r['b']; tr = r['trim']; F = [k for k in range(w.floors) if w.level(k) - .3 > w.low]; pick = r['seed']
        if ty in (0, 11):
            if w.L > 4: s.piers(w, .22, 1 if w.bw > 3.1 or near else 2, .62, cap=pick > .5 and near)
            if F: s.course(w, w.level(F[0]) - .34, .26, .28)
            if len(F) > 2 and ty == 11 and pick > .4: s.course(w, w.level(F[-1]) - .3, .22, .16)
        elif ty in (1, 4):
            if F: s.course(w, w.level(F[0]) - .30, .24, .18)
            if len(F) > 2: s.course(w, w.level(F[-1]) - .06*w.fh, .2, .13)
            if F and (pick < .62 if ty == 1 else .55 < pick < .75) and w.L > 5 and w.bw > 2.0:
                top = F[-1] if pick < .4 or len(F) < 3 else F[-2]
                for i in range(int(pick*97) % 2, w.bays, 2 if w.bays < 9 else 3):
                    if w.bays > 1: s.bay_window(w, i, F[0], top)
            elif ty == 1 and w.L > 5: s.piers(w, .16, 2, .5, cap=near)
            if r['win'] in (1, 3) and near: s.hoods(w, 1 if ty == 1 and pick > .5 else 0, False)
        elif ty == 2:
            if w.L > 4: s.piers(w, .24, 1, .75, cap=True, z1=w.roof-.6)
            if F: s.course(w, w.level(F[0]) - .36, .34, .30)
        elif ty == 3:
            if F and w.L > 3.4 and pick < .7: s.bay_window(w, min(w.bays-1, int(pick*7) % w.bays), F[0], F[0], .7, box_=pick < .3)
            if near and F: s.hoods(w, 0, True)
        elif ty == 5:
            for k in F[::1 if near or len(F) < 8 else 2]: s.course(w, w.level(k) - .14, .2, .22 if pick < .5 else .34, shade(r['tint'], 1.12) if pick < .6 else tr, tag='ledge')
        elif ty == 6:
            deep = r['win'] == 7; d = .5 if deep else .3; grid = shade(r['tint'], 1.06)
            if deep or r['win'] == 9: s.piers(w, d, 1 if w.bw > 2.6 or near else 2, .55)
            for k in F[::1 if deep or near else 2]: s.course(w, w.level(k) - .16, .30, d - .04 if deep else .32, grid, tag='ledge')
        elif ty == 7:
            if pick < .6 and s.clear(w, 0, w.L, .35, w.low, w.roof):
                e = 1 if pick < .2 or near else 2
                for i in range(e, w.bays, e): s.bar(w, 'TrimFar', i*w.bw-.05, i*w.bw+.05, .2+.2*pick, next((w.level(k)-.1 for k in F), w.low), w.roof-.1, trim(tr if sum(tr) > 1.6 else STEEL, .35, .7, b=b), 'flr', 'fin')
                s.n['walls with fins'] += 1
            for k in F[3::6 if pick < .5 else 9]: s.course(w, w.level(k) - .1, .42, .14, (.22, .25, .27), tag='ledge')
        elif ty == 8:
            for k in F[::3 if pick < .5 else 2]: s.course(w, w.level(k) - .1, .22, .2, tr if sum(tr) > 1.6 else WHITE, tag='ledge')
            if w.L > 7 and pick > .35 and s.clear(w, 0, w.L, .4, w.low, w.roof):
                for x in ((0., .5), (w.L-.5, w.L)): s.bar(w, 'TrimFar', *x, .32, next((w.level(k)-.1 for k in F), w.low), w.roof-.05, trim(tr if sum(tr) > 1.4 else WHITE, .6, b=b), 'flru', 'fin')
        elif ty == 9:
            at = trim(WHITE if pick < .45 else (.22, .22, .23) if pick < .75 else tr, .5, .1, b=b); g = 2 if w.bays < 7 else 3; h = 3 if len(F) > 6 else 2; n = 0
            for i in range(0, w.bays-g+1, g+1):
                for k in F[(i//(g+1)) % 2 * (h-1)::h+1]:
                    if k + h - 1 <= F[-1]: n += s.frame(w, i, i+g, k, k+h-1, .34, .3, at)
            if not n:
                for k in F[::2]: s.course(w, w.level(k)-.12, .24, .26, at[2][:3], tag='ledge')
        elif ty == 10:
            z = w.roof - .9
            if z > w.low and w.L > 3 and s.clear(w, 0, w.L, .2, z, z+.7): s.bar(w, 'TrimFar', .0, w.L, .2, z, z+.7, trim(tr if pick < .5 else shade(r['tint'], .6), .6, b=b), 'flrtu', 'fascia')
            if w.roof - w.low > 3 and pick > .4: s.piers(w, .16, 2 if w.bw < 3.4 else 1, .4, z1=z)
        elif ty == 12:
            s.piers(w, .35, 1 if w.bw > 2.6 else 2, .6, cap=pick > .5)
            if F: s.course(w, w.level(F[0])-.3, .3, .4)
        elif ty == 13:
            for k in F: s.course(w, w.level(k) - .12*w.fh, .42*w.fh, .24, shade(r['tint'], 1.08 if k % 2 else .96), tag='ledge')

    # -- balconies
    def slab(s, w, s0, s1, z, d, look, thrift):
        """One balcony: floor slab with a glass rail or a solid front."""
        col, rail, solid, h = look; b = w.r['b']; T = 'balcony'; at = trim(col, .75, b=b); y = z - w.g; low = y < 10 and thrift < 2; ends = y < (99, 24, 0, 0)[thrift]; s.bar(w, 'BalcSlab', s0, s1, d, z-.2, z + (h if solid else 0), at, 'fu' + ('lr' if ends else '') + ('t' if low and not solid else ''), T)
        if solid:
            if low: s.bar(w, 'BalcSlab', s0, s1, d, z+h-.01, z+h, at, 't', T, back=d-.14)
            return
        gl = trim(RAILS[rail], .12, b=b); M = s.M; A, B = w.at(s0+.04, d-.05), w.at(s1-.04, d-.05); M.face('BalcGlass', [(*A, z), (*A, z+h), (*B, z+h), (*B, z)], (*w.n, 0), [(s0, 0), (s0, h), (s1, h), (s1, 0)], gl, T)
        if ends and y < 45:
            for p, x, k in ((A, s0+.04, -1), (B, s1-.04, 1)): M.face('BalcGlass', [(*w.at(x), z), (*w.at(x), z+h), (*p, z+h), (*p, z)], (w.u[0]*k, w.u[1]*k, 0), [(0, 0), (0, h), (d, h), (d, 0)], gl, T)
    def plan(s, r, W, pat, look, d, start, thrift):
        """All balcony stacks of a building: (wall, from, to, floors, side fins), and their cost in triangles."""
        out = []; solid = look[2]
        if thrift > 1: W = sorted(W, key=lambda w: (not w.street, w.road))[:4-thrift]
        for wi, w in enumerate(W):
            F = [k for k in range(w.floors) if w.level(k) - .25 > max(w.low, w.g + start) and w.level(k) + 2.1 < w.roof]
            dw = min(d, float(s.c.road.query([w.at(x) for x in np.linspace(0, w.L, 2+int(w.L))])[0].min()) - CARRIAGEWAY - .42)      # shallow balconies where the road is close
            if not F or w.L < 3.2 or dw < .5: continue
            m = .06*w.bw; cols = []; one = lambda i: (i*w.bw+m, (i+1)*w.bw-m)
            if pat in ('single', 'inset'): cols = [(*one(i), F) for i in range(w.bays) if w.bays < 3 or (i % 2 == (1 if w.bays % 2 else wi % 2) if w.bays < 9 else i % 3 == 1)]
            elif pat == 'paired': g = 3; cols = [(i*w.bw+m, (i+2)*w.bw-m, F) for i in range((w.bays % g) // 2 if w.bays % g != 2 else 0, w.bays-1, g)] or [(m, w.L-m, F)]
            elif pat == 'stagger': g = 1 if w.bays < 6 else 2; cols = [(*one(i), [k for k in F if (k + i//g) % 2 == 0]) for i in range(0, w.bays, g)]
            elif pat == 'corner':
                q = min(w.L*.42, max(1.5*w.bw, 2.6)); cols = [(0., q, F), (w.L-q, w.L, F)] if w.L > 6 else [(0., w.L, F)]
                if w.bays > 7: cols += [((i*w.bw)+m, (i+2)*w.bw-m, F) for i in range(4, w.bays-4, 4)]
            else: e = .25 if pat == 'ribbon' else 0.; cols = [(e, w.L-e, F if pat == 'ribbon' or w.floors < 12 else [k for k in F if k % 5 != 3])]
            if thrift > 1 and len(cols) > 3: cols = cols[::3 if pat == 'stagger' else 2]      # keeps both rows of a staggered front
            for s0, s1, fl in cols:
                if s1-s0 < 1.2 or not fl: continue
                z0, z1 = w.level(fl[0])-.2, w.level(fl[-1])+1.1; turn = pat in ('corner', 'wrap') and s0 == 0. and w.convex[0] and any(q.i == (w.i-1) % w.m for q in W)
                if turn and s.clear(w, s0-dw, s1, dw, z0, z1, own=False): out.append((w, s0-dw, s1, fl, dw))      # this wall also carries the piece round the corner
                elif s.clear(w, s0, s1, dw, z0, z1): out.append((w, s0, s1, fl, dw))
                elif pat in ('ribbon', 'wrap', 'corner'): out += [(w, *one(i), fl, dw) for i in range(round(s0/w.bw), round(s1/w.bw), 2) if s.clear(w, *one(i), dw, z0, z1)]      # something is in the way: single bays that do fit
        keep = []; polys = []
        for w, s0, s1, fl, dw in out:            # two walls that meet in an inner corner must not both build there
            q = w.quad(s0+.05, s1-.05, .05, dw)
            if not any(q.intersection(o).area > .05 for o in polys): polys.append(q); keep.append((w, s0, s1, fl, pat == 'inset', dw))
        return keep, sum(sum(4 + (0 if solid else 2) + 4*(e := w.gh+k*w.fh < (99, 24, 0, 0)[thrift]) + (0 if solid or w.gh+k*w.fh > 45 else 4*e) + 2*(w.gh+k*w.fh < 10 and thrift < 2) for k in fl) + 12*fin for w, _, _, fl, fin, _ in keep)
    def balconies(s, picks):
        C = s.c; used = 0; have = set()
        for b in picks:
            r, W, pat, look, d, start = s.style[b]; cap = 950 if C.drive_d[b] < 40 else 580 if C.drive_d[b] < 120 else 430
            for thrift in range(4):
                keep, cost = s.plan(r, W, pat, look, d, start, thrift)
                if cost <= cap: break
            if not keep: continue
            if used + cost > BALCONY_LIMIT: s.n['balcony buildings left out'] += 1; continue
            for w, s0, s1, fl, fins, d in keep:
                for k in fl: s.slab(w, s0, s1, w.level(k), d, look, thrift)
                if fins:
                    for x in (s0-.14, s1): s.bar(w, 'BalcSlab', x, x+.14, d+.1, w.level(fl[0])-.2, min(w.level(fl[-1])+w.fh*.9, w.roof), trim(shade(look[0], .94), .75, b=b), 'flr', 'balcony fin')
                s.n['balconies'] += len(fl); s.n[f'stacks at thrift {thrift}'] += 1
            s.n['pattern: ' + pat] += 1; s.n['rail: ' + ('solid' if look[2] else look[1])] += 1; used += cost; have.add(b)
        return have

    def run(s):
        C = s.c; prot = 0; walls = {}
        for b, r in enumerate(C.rows):
            if b in s.skip: continue
            E = {e[0]: e for e in edges(C.ring[b])}; m = len(C.ring[b])-1; L = {}
            for i, a, q, u, n, l in E.values():
                if l < 2.4 or i in r['party']: continue
                mid = ((a[0]+q[0])/2, (a[1]+q[1])/2); w = Wall(r, i, a, q, u, n, l); w.m = m; w.road, j = C.road.query(mid); w.street = i in r['street_sides']; w.protected = w.road < 40 and C.street[j].startswith(('Hamilton', 'Mainland')); prot += w.protected and w.street
                gz = float(s.ground.z_at(np.array([a, mid, q]) + np.array(n)*2).max()) ; gz = max(gz, r['ground']); top = s.kit.get((b, i)); w.kit = top is not None; w.shop = bool(s.shop.query_ball_point(mid, max(1, l/2-.3), return_length=True)) if not w.kit else False; w.low = max(gz + 3.7, r['ground'] + top + .05) if top else gz + 4.8
                p, x = E.get((i-1) % m), E.get((i+1) % m); w.convex = [bool(p and p[3][0]*u[1]-p[3][1]*u[0] > .8), bool(x and u[0]*x[3][1]-u[1]*x[3][0] > .8)]; L[i] = w
            if L: walls[b] = L
        say('walls ready;', prot, 'street walls on Mainland and Hamilton left alone')
        # balcony style per building: avoid the pattern and rail of the buildings next door
        mid = np.array([p.centroid.coords[0] for p in C.poly]); tree = cKDTree(mid); use = Counter()
        for b in sorted(walls, key=lambda b: C.drive_d[b]):
            r = C.rows[b]; ty = r['type']; rng = random.Random(b*101+9); lot = (r['seed']*13.7) % 1; o = rng.random
            if ty not in PATTERNS or r['height'] < 8 or C.poly[b].area > 6000 or (ty == 4 and lot > .45) or (ty == 11 and lot > .3): continue
            W = [w for w in walls[b].values() if w.street and not w.protected]
            if r['height'] > 26: W += sorted((w for w in walls[b].values() if not w.street and not w.protected and w.L > 7), key=lambda w: -w.L)[:max(0, 3-len(W))]
            if not W: continue
            near = [s.style[j] for j in tree.query_ball_point(mid[b], 95) if j in s.style]; rails = {5: ('solid', 'solid', 'clear', 'bronze', 'white'), 4: ('solid', 'bronze', 'clear'), 8: ('pale green', 'clear', 'grey', 'white', 'bronze'), 9: ('clear', 'grey', 'white', 'bronze'), 11: ('bronze', 'grey')}[ty]
            pat = min(('corner', 'wrap', 'ribbon') if r['win'] == 8 else PATTERNS[ty], key=lambda p: 3*sum(p == q[2] for q in near) + use[p]*.03 + (2 if p in ('wrap', 'ribbon') and r['height'] > 55 else 0) + o()*.8); rail = min(rails, key=lambda p: 2*sum(p == (q[3][1] if not q[3][2] else 'solid') for q in near) + use[p]*.02 + o()*.8); use[pat] += 1; use[rail] += 1
            cols = [(.90, .89, .85), (.86, .82, .73), (.93, .93, .92)] if ty == 5 else [(.90, .90, .89), (.72, .73, .73), r['trim'], (.84, .82, .78)] if ty in (8, 9) else [r['trim'], (.80, .77, .70), (.35, .34, .33)]
            s.style[b] = (r, W, pat, (tuple(rng.choice(cols)), rail, rail == 'solid', 1.05), min({5: 1.35, 4: 1.1, 11: 1.15}.get(ty, 1.5) + o()*.25, 1.75), rng.choice((4.8, 4.8, 7.5) if ty in (4, 5, 11) else (4.8, 8.0, 11.0)))
        have = s.balconies(sorted(s.style, key=lambda b: (C.drive_d[b] // 60, -C.rows[b]['height']))); say('balcony buildings', len(have))
        # relief, nearest the main drives first so that the limit only ever drops distant walls
        for b in sorted(walls, key=lambda b: C.drive_d[b]):
            r = C.rows[b]; near = C.drive_d[b] < 45; own = [w for w in walls[b].values() if w.street and not w.protected and w.L >= 3 and w.roof - w.low > 1.2]
            if sum(v for k, v in s.M.count.items() if 'balcony' not in k) > DETAIL_LIMIT: s.n['buildings over the limit'] += 1; continue
            busy = {w.i for w in s.style[b][1]} if b in have else set()
            for w in own:
                if w.i not in busy: s.relief(w, near)
                elif r['type'] in (4, 11):
                    k = next((k for k in range(w.floors) if w.level(k)-.3 > w.low), None)
                    if k is not None: s.course(w, w.level(k)-.5, .22, .14)
            if r['type'] in (1, 2, 11) and r['area'] in ('gastown', 'chinatown', 'granville', 'robson') and r['height'] < 26 and not any(t in s.used_turret for t in r['neighbours']) and (r['seed']*7.7) % 1 < (.9 if r['area'] == 'chinatown' else .5):
                for w in own:
                    x = next((q for q in own if q.i == (w.i+1) % w.m), None)
                    if x and w.convex[1] and w.L > 6 and x.L > 6 and s.turret(r, w, x): s.used_turret.add(b); break
            if r['type'] in (0, 1, 4, 11) and 9 < r['height'] < 30 and C.drive_d[b] < 260 and s.n['fire escapes'] < 130:
                for w in sorted((w for w in walls[b].values() if not w.street and not w.protected and w.road < 70), key=lambda w: w.road):
                    if s.fire_escape(w): break
        return have


if __name__ == '__main__':
    args = sys.argv[1:]; table = args[0] if args else HERE / f"buildings{R3 or '47'}.json"; out = args[1] if len(args) > 1 else HERE / f'geo_depth{R3}.json'
    city = City(table); D = Depth(city); have = D.run(); say('built'); meshes = D.M.save(out, balconies=sorted(have), styles={str(b): [D.style[b][2], D.style[b][3][1]] for b in sorted(have)}, replaces=['BalconySlab', 'BalconyGlass']); say('saved', len(meshes), 'chunks')
    role = G.role_count(meshes); balc = role['BalcSlab'] + role['BalcGlass']; say('triangles', sum(role.values()), dict(role), '; balconies', balc, 'relief', sum(role.values())-balc); say(dict(D.M.count)); say(dict(D.n)); bad = G.checks(city, meshes); low = 0; far = Counter(); worst = []; polys = np.array(city.poly, object)
    for k, m in meshes.items():
        v = np.array(m['v'])/100; b = np.array(m['uv4'] if k.startswith('Bld') else m['uv2'])[:, 1].astype(int); p = sh.points(v[:, :2]); d = sh.distance(p, polys[b]); low += int(((d > .26) & (v[:, 2] < D.ground.z_at(v[:, :2]) + 3.5)).sum()); far['over 1.9 m out'] += int((d > 1.95).sum())
        i, j = city.tree.query(p, predicate='within'); hit = (b[i] != j) & (city.roof[j] > v[i, 2] + .3); hit[hit] = sh.distance(p[i[hit]], sh.boundary(polys[j[hit]])) > .06; far['inside another building'] += int(hit.sum()); worst += [(int(b[a]), int(c), k) for a, c in list(zip(i[hit], j[hit]))[:2]]
    say('corners below 3.5 m and over 25 cm out:', low, dict(far), worst[:6]); st = D.style; mid = np.array([p.centroid.coords[0] for p in city.poly]); H = sorted(have); pr = cKDTree(mid[H]).query_pairs(60); say('balcony neighbours within 60 m with the same pattern and rail', sum(st[H[i]][2] == st[H[j]][2] and st[H[i]][3][1] == st[H[j]][3][1] for i, j in pr), 'of', len(pr))
    assert not low and not bad['not finite'] and not bad['wound against normal'] and not bad['over a road'] and balc <= 150000
