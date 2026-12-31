"""Step 10 of BUILDING_VARIETY_PLAN.md: murals, faded wall signs, scaffolds, cranes, ivy, laundry, rooftop signs and light strings. Visual only.
  uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_extras.py
Reads buildings47.json, shells.json, murals47.json, excluded.json and, when they exist, geo_unique.json, geo_depth.json, geo_roofs.json and kit_top.json. Run it last.
Writes geo_extras.json: meshes, places [{name, b, centre_cm, camera}], blank [[b, wall]] = walls that must lose their windows, and previews extras_*.jpg.
Roles: Mural_* (uv0 atlas, uv1 metres, uv2 = (0, b)), UTrim_* and UTrimNear_* (Trim layout of CONTRACT.md). Work is in metres, the file in centimetres."""
import json, math, random, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, shapely as sh
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
sys.dont_write_bytecode = True
import geo_roofs as G; sys.path.insert(0, str(G.DT))
from geo_roofs import HERE, DT, ROOT, UP, DOWN, STEEL, DARK, WHITE, TIMBER, Mesh, City, wall_quad, trim, shade, edges, load, say, box, tube
from street_ground12 import RoadSurface
MAIN = {'Robson St', 'Granville St', 'Water St', 'Davie St', 'Denman St', 'W Georgia St', 'Burrard St', 'W Hastings St', 'W Pender St', 'E Pender St', 'W Cordova St', 'Cambie St', 'Carrall St', 'Powell St', 'Alexander St', 'Seymour St', 'Richards St', 'Howe St', 'Hornby St', 'Homer St', 'Beatty St', 'Abbott St', 'Columbia St', 'Keefer St', 'E Hastings St', 'Expo Boulevard', 'Pacific St', 'Pacific Boulevard', 'Beach Av', 'Dunsmuir St', 'Nelson St', 'Smithe St', 'Thurlow St'}
BRICK = {0, 1, 2, 3}
read = lambda n: load(HERE / n) if (HERE / n).exists() else {}


class Sight:
    """City as height pictures, half a metre per cell, for line of sight from the road."""
    X0, Y0, S, W, H = -1520., -2120., .5, 6000, 5300
    def __init__(s, c):
        im = Image.new('F', (s.W, s.H), -99.); d = ImageDraw.Draw(im); solids = [(p.exterior.coords, r+1.2) for p, r in zip(c.poly, c.roof)]      # 1.2 m for the parapet
        s.core = [(b['rings'][0], b['base_z_m'] + b['height_m']) for b in load(ROOT / 'Tools/Yaletown/buildings.json')['buildings'] if b['height_m']]; solids += s.core
        for r, z in sorted(solids, key=lambda q: q[1]): d.polygon([((x-s.X0)/s.S, (y-s.Y0)/s.S) for x, y in r], fill=float(z))
        s.top = np.array(im); lo, hi = np.full((s.H//2, s.W//2), 999., 'f4'), np.full((s.H//2, s.W//2), -99., 'f4'); s.crown = lo, hi
        trees = [(k, m) for k, m in load(HERE.parent / 'geo45.json')['meshes'].items() if k.startswith(('Leaf', 'Frond', 'WestLeaf'))] + [(k, m) for k, m in load(DT / 'street_ground12.json')['meshes'].items() if k.startswith('WaterfrontFoliage')]
        for _, m in trees:
            v = np.array(m['v'], float) / 100; v = np.vstack([v, v[np.array(m['t'])].mean(1)]); i, j = ((v[:, 1]-s.Y0)).astype(int), ((v[:, 0]-s.X0)).astype(int); ok = (i >= 0) & (j >= 0) & (i < s.H//2) & (j < s.W//2); np.minimum.at(lo, (i[ok], j[ok]), v[ok, 2]); np.maximum.at(hi, (i[ok], j[ok]), v[ok, 2])
    def rays(s, eye, target, short=1.2):
        """(open past buildings, open past trees too) for pairs of points."""
        eye, target = np.atleast_2d(eye), np.atleast_2d(target); d = target - eye; L = np.hypot(d[:, 0], d[:, 1]); n = int(L.max()/.45) + 2; clear = np.ones(len(d), bool); leaf = clear.copy()
        for k in range(1, n):
            t = k*.45/np.maximum(L, .1); on = k*.45 < L - short
            if not on.any(): break
            p = eye + d*t[:, None]; i = np.clip(((p[:, 1]-s.Y0)/s.S).astype(int), 0, s.H-1); j = np.clip(((p[:, 0]-s.X0)/s.S).astype(int), 0, s.W-1)
            clear &= ~on | (s.top[i, j] < p[:, 2]); a, b = s.crown[0][i//2, j//2], s.crown[1][i//2, j//2]; leaf &= ~on | (p[:, 2] < a) | (p[:, 2] > b)
        return clear, clear & leaf


class Extras:
    def __init__(s, city):
        s.c = city; s.M = Mesh(); s.n = Counter(); s.places = []; s.blank = set(); s.sight = Sight(city); say('height picture'); s.ground = RoadSurface(load(DT / 'district.json')['meshes']['Road'])
        u = read('geo_unique.json'); rep = u.get('replace', []); s.unique = {int(b) for b in (rep if isinstance(rep, (list, dict)) else [])}; s.skip = set(load(HERE / 'excluded.json')) | s.unique; s.kit = {(b, w): t for b, w, t in read('kit_top.json').get('walls', [])}; say('replaced buildings avoided', len(s.unique), 'kit walls', len(s.kit))
        box_ = sh.box(-175, -285, 255, 85); s.prot = {b for b in range(len(city.rows)) if city.protected(b) or box_.contains(city.poly[b].centroid)}; s.routes(); s.obstacles(); s.used = defaultdict(list); s.marks = []; s.pool = {}

    def routes(s):
        """Eye points with a driving direction: the loop, the tour, then the main streets both ways."""
        down = load(ROOT / 'Content/Yaletown/Data/downtown.json'); P, D, K, NM, AT = [], [], [], [], []
        def add(q, kind, name):
            q = np.asarray(q, float); l = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]; x = np.arange(0, l[-1], 5.)
            if len(x) < 2: return
            p = np.stack([np.interp(x, l, q[:, i]) for i in range(3)], 1); a = np.stack([np.interp(x+4, l, q[:, i]) - np.interp(x-4, l, q[:, i]) for i in (0, 1)], 1); a /= np.maximum(np.hypot(*a.T), 1e-6)[:, None]
            P.append(p); D.append(a); K.extend([kind]*len(p)); NM.extend([name]*len(p) if isinstance(name, str) else [name[i] for i in np.clip(np.searchsorted(l, x), 0, len(name)-1)]); AT.extend(x)
        for kind, k in enumerate(('loop_route', 'tour_route')): add(np.array([p['pos'] for p in down[k]])/100, kind, [p['street'] for p in down[k]])
        for r in load(DT / 'routes.json'):
            if r['street'] in MAIN: q = np.array(r['pts'])/100; add(q, 2, r['street']); add(q[::-1], 2, r['street'])
        s.P, s.D, s.K, s.street, s.along = np.vstack(P) + [0, 0, 1.5], np.vstack(D), np.array(K), np.array(NM), np.array(AT); s.T = cKDTree(s.P[:, :2]); say('eye points', Counter(K))
    def obstacles(s):
        """Points of everything that already hangs on walls, thinned to a 20 cm grid. Each source file is cached in Saved/Gfx/variety/extras_cache."""
        cache = ROOT / 'Saved/Gfx/variety/extras_cache'; cache.mkdir(parents=True, exist_ok=True); pts = []
        def take(path, starts=('',)):
            path = Path(path); key = cache / f'{path.stem}.npz'; at = path.stat().st_mtime
            if key.exists():
                z = np.load(key)
                if float(z['at']) == at: pts.append(z['p'].astype('f4')*.2); return
            got = []
            for k, m in load(path).get('meshes', {}).items():
                if not k.startswith(starts) or not m.get('v'): continue
                v = np.array(m['v'], 'f4')/100; t = np.array(m['t']); q = v[t]; L = np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1); w = [v, q.mean(1)]
                for lo, hi, c in ((.4, 1.5, 2), (1.5, 4, 6), (4, 12, 12), (12, 1e9, 30)):
                    e = q[(L > lo) & (L <= hi)]
                    for i in range(c+1):
                        for j in range(c+1-i): w.append((e*np.array([i/c, j/c, 1-(i+j)/c], 'f4')[None, :, None]).sum(1))
                got.append(thin(np.vstack(w)))
            p = thin(np.vstack(got)*.2) if got else np.zeros((0, 3), 'i4'); np.savez(key, p=p, at=at); pts.append(p.astype('f4')*.2)
        def thin(p): k = np.round(p*5).astype('i8') + [100000, 100000, 1000]; k = np.unique(k[:, 0]*(1 << 38) + k[:, 1]*(1 << 18) + k[:, 2]); return (np.stack([k >> 38, (k >> 18) & 0xFFFFF, k & 0x3FFFF], 1) - [100000, 100000, 1000]).astype('i4')
        s.have_depth = (HERE / 'geo_depth.json').exists()
        for n in ('geo_depth.json', 'geo_roofs.json', 'geo_unique.json', 'geo_street.json', 'geo_crowns.json'):
            if (HERE / n).exists(): take(HERE / n)
        for f in ('34', '35', '37', '38', '39') if not (HERE / 'geo_street.json').exists() else (): take(DT / f'corridors{f}.json')
        for f, ks in (('districts13', ('Marquee', 'Neon', 'RobsonGlow', 'Steam')), ('landmarks11', ('',)), ('civic_skytrain24', ('',)), ('skyline15', ('Canada', 'Harbour'))): take(DT / f'{f}.json', ks)
        s.stuff = np.vstack(pts); s.stuff_t = cKDTree(s.stuff[:, :2], balanced_tree=False, compact_nodes=False); say('obstacle points', len(s.stuff), 'with geo_depth', s.have_depth)

    # ---- blank rectangles
    def quiet(s, x, y, reach=40):
        """Beside Mainland or Hamilton Street, which stay as they are (the same rule as geo_depth.py)."""
        d, j = s.c.road.query((x, y)); return d < reach and s.c.street[j].startswith(('Hamilton', 'Mainland'))
    def walls(s, least=5.):
        for b, r in enumerate(s.c.rows):
            if b in s.skip or b in s.prot: continue
            for i, a, q, u, n, L in edges(s.c.ring[b]):
                if L >= least and not s.quiet((a[0]+q[0])/2, (a[1]+q[1])/2): yield r, i, np.array(a), np.array(u), np.array(n), L
    def profile(s, b, a, u, n, L):
        """Lowest free height along a wall, at half-metre steps: above whatever stands within 3 m of it."""
        x = np.arange(.25, L, .5); lo = np.full(len(x), -99.)
        for d in (.35, 1.2, 2.2, 3.2):
            i, j = s.c.tree.query(sh.points(a + u*x[:, None] + n*d), predicate='within')
            for p, k in zip(i, j):
                if k != b: lo[p] = max(lo[p], s.c.roof[k] + 1.35)
        return x, lo
    def things(s, a, u, n, L, out=2.5):
        """Existing pieces on one wall as (metres along, height, metres out)."""
        m = a + u*L/2; q = s.stuff[s.stuff_t.query_ball_point(m, L/2 + out)]; r = q[:, :2] - a; x, o = r @ u, r @ n; ok = (x > -.1) & (x < L+.1) & (o > -.03) & (o < out); return np.c_[x[ok], q[ok, 2], o[ok]]
    def rects(s, x, lo, zmin, zmax, T, aspects, maxw, minw, edge=.45):
        """Largest free rectangles for a set of (low, ideal, high) width / height ratios."""
        best = {}; m = len(x); lo = np.maximum(lo, zmin)
        hi = np.full(m, zmax)
        if len(T):                                       # things on the wall: low ones push the rectangle up, high ones push it down
            T = T[(T[:, 1] > zmin-.5) & (T[:, 1] < zmax+.1)]; k = np.clip((T[:, 0]/.5).astype(int), 0, m-1); up = T[:, 1] < zmin + (zmax-zmin)*.55
            for e in (-1, 0, 1): q = np.clip(k+e, 0, m-1); np.maximum.at(lo, q[up], T[up, 1] + .2); np.minimum.at(hi, q[~up], T[~up, 1] - .2)
        e = int(round(edge/.5)); 
        for i in range(e, m-e):
            z, y = -99., 999.
            for j in range(i, m-e):
                z = max(z, lo[j]); y = min(y, hi[j]); w = (j-i+1)*.5
                if y - z < 2: break
                if w < minw: continue
                for key, (a0, ideal, a1) in aspects.items():
                    ww = min(w, maxw, (y-z)*ideal); h = min(y-z, ww/a0 if ww < w*.999 else ww/ideal); h = min(h, ww/ideal)
                    if ww < minw: continue
                    area = ww*h
                    if area > best.get(key, (0,))[0] + .05: c = (x[i]+x[j])/2; best[key] = (area, c-ww/2, c+ww/2, z + min(1.2, (y-z-h)*.5), z + min(1.2, (y-z-h)*.5) + h)
        return best
    def views(s, a, u, n, x0, x1, z0, z1, reach=125, head=.62, least=4., short=1.2, steep=38):
        """Eye points from which the rectangle is plainly visible: (indexes, apparent width in degrees, distance)."""
        c = a + u*(x0+x1)/2 + n*.1; w = x1-x0; k = np.array(s.T.query_ball_point(c, reach), int)
        if not len(k): return k, k, k
        v = c - s.P[k, :2]; d = np.hypot(*v.T); v = v/np.maximum(d, .1)[:, None]; face = -(v @ n); fwd = (v*s.D[k]).sum(1); size = np.degrees(w*face/np.maximum(d, 1)); rise = np.degrees(np.arctan2((z0+z1)/2 - s.P[k, 2], d)); ok = (face > .3) & (fwd > head) & (size > least) & (rise < steep) & (d > 7); k, d, size = k[ok], d[ok], size[ok]
        if not len(k): return k, size, d
        tg = [(*(a + u*(x0 + w*f) + n*.15), z0 + (z1-z0)*g) for f in (.08, .5, .92) for g in (.1, .5, .9)]; E = np.repeat(s.P[k], 9, 0); solid, leaf = s.sight.rays(E, np.tile(tg, (len(k), 1)), short); a_, b_ = solid.reshape(-1, 9).mean(1), leaf.reshape(-1, 9).mean(1); ok = (a_ > .85) & (b_ > .6); return k[ok], size[ok], d[ok]
    def candidates(s):
        out = []; walls = Counter(); MUR = {'square': (.87, 1., 1.14), 'tall': (.62, .703, .8)}; SG = {'sign': (1.42, 1.6, 1.8)}
        for r, i, a, u, n, L in s.walls(4.2):
            b = r['b']; g, roof = r['ground'], r['roof']; mid = a + u*L/2 + n*3
            if s.T.query(mid)[0] > 120 or r['height'] < 5 or r['type'] == 3: continue
            x, lo = s.profile(b, a, u, n, L); party = i in r['party']; street = i in r['street_sides']; walls['seen'] += 1
            if street and ((b, i) in s.kit or r['type'] in (7, 8, 9, 2)): continue
            if r['wall'] in (14, 15): continue
            T = s.things(a, u, n, L); gz = max(g, float(s.ground.z_at(mid))) if s.c.road.query(mid)[0] < 40 else g
            for kind, asp, zmin, maxw, minw in (('mural', MUR, gz + 1.0, 17., 5.), ('sign', SG, gz + 3.6, 13., 4.2)):
                if kind == 'sign' and r['wall'] not in BRICK | {5, 7, 10}: continue
                for key, (area, x0, x1, z0, z1) in s.rects(x, lo.copy(), zmin, roof - .5, T, asp, maxw, minw).items():
                    if area < (30 if kind == 'mural' else 9): continue
                    k, size, d = s.views(a, u, n, x0, x1, z0, z1)
                    if not len(k): continue
                    walls[kind] += 1; out.append(dict(b=b, i=i, a=a, u=u, n=n, L=L, x0=x0, x1=x1, z0=z0, z1=z1, kind=kind, key=key, area=area, k=k, size=size, d=d, party=party, street=street, area_name=r['area'], brick=r['wall'] in BRICK))
        say('walls', dict(walls)); return out


    def fast(s, make):
        """With --fast the last list of blank rectangles is used again (only for trying things out)."""
        import pickle; f = ROOT / 'Saved/Gfx/variety/extras_cache/rects.pkl'
        if '--fast' in sys.argv and f.exists(): return pickle.loads(f.read_bytes())
        C = make(); f.write_bytes(pickle.dumps(C)); return C

    # ---- choosing
    def bins(s, k, kind=1): return np.unique((s.along[k[s.K[k] == kind]]/5).astype(int))
    def saw(s, k):
        x = s.bins(k)
        for e in range(-12, 13): s.seen[np.clip(x+e, 0, 1699)] = True      # 60 m before and after count as served too, which spreads things out
        i = np.flatnonzero(s.seen); s.need = 1 + np.minimum(cKDTree(i[:, None]).query(np.arange(1700)[:, None])[0]/12, 5) if len(i) else np.ones(1700)      # the middle of a long empty stretch counts more
    def mark(s, kind, name, b, i, c, k, size, d, ideal=42):
        """Remembers a finished feature, with the road position that sees it best."""
        s.marks.append(dict(kind=kind, name=name, b=b, i=i, c=np.asarray(c, float), k=k, size=size, d=d)); s.used[b].append(i); s.n[kind] += 1
        if not len(k): return
        on = s.K[k]; good = np.minimum(size, 24) + np.where(on == 0, 6, np.where(on == 1, 5, 0)) - np.abs(d-ideal)*.12; j = k[good.argmax()]; e = s.P[j]; yaw = math.degrees(math.atan2(c[1]-e[1], c[0]-e[0]))
        s.places.append(dict(name=f'{kind}: {name}', b=int(b), centre_cm=[round(x*100) for x in c], camera=f'{e[0]*100:.0f} {e[1]*100:.0f} {e[2]*100:.0f} {yaw:.1f}', street=str(s.street[j]), distance_m=round(float(d[good.argmax()]))))
    def gain(s, q, seen, kinds, near=170., full=320.):
        """Metres of road that newly get something to look at. The loop and the tour count most."""
        k, w = q['k'], np.clip(q['size']/11, .35, 1.); on = s.K[k]; v = 0.
        if (on == 0).any(): v += 5*w[on == 0].sum()*60
        t = on == 1
        if t.any(): x = (s.along[k[t]]/5).astype(int); v += (w[t]*np.where(seen[x], .04, s.need[x])).sum()*5*7.0
        v += w[on == 2].sum()*5*.28; c = q['a'] + q['u']*(q['x0']+q['x1'])/2; m = [math.dist(c, o['c'][:2]) for o in s.marks if o['kind'] in kinds]; m = min(m) if m else 999; return v*(.05 if m < near*.45 else .4 if m < near else .75 if m < full else 1)
    def art(s, C, n_mural=24, n_sign=24):
        items = load(HERE / 'murals47.json')['items']; mur, sig = [q for q in items if q['kind'] == 'mural'], [q for q in items if q['kind'] == 'sign']; s.seen = seen = np.zeros(1700, bool); s.need = np.ones(1700); s.quads = []; count = Counter(); areas = Counter()
        for kind, total, pool in (('mural', n_mural, mur), ('sign', n_sign, sig)):
            cand = [q for q in C if q['kind'] == kind and q['size'].max() >= 9]
            if kind == 'sign': cand = [q for q in cand if q['area_name'] in ('gastown', 'chinatown', 'granville', 'yaletown', 'core', 'other') and q['brick']]
            for _ in range(total):
                best = None
                for q in cand:
                    if q['b'] in s.used: continue
                    v = s.gain(q, seen, {'mural', 'sign'} if kind == 'mural' else {'sign', 'mural'}, *((170, 320) if kind == 'mural' else (90, 170))); v *= (.62 if areas[kind, q['area_name']] >= (5 if kind == 'mural' else 7) else 1) * (1.15 if q['party'] else 1) * (.8 if q['street'] else 1) * min(1.2, .8+q['area']/300)
                    if kind == 'sign': v *= {'gastown': 2.4, 'chinatown': 2.2, 'granville': 1.5, 'yaletown': 1.4}.get(q['area_name'], .7)
                    if best is None or v > best[0]: best = (v, q)
                if best is None or best[0] < 3: break
                q = best[1]; c = q['a'] + q['u']*(q['x0']+q['x1'])/2; r_ = s.c.rows[q['b']]; same = {j: min([math.dist(c, m['c'][:2]) for m in s.marks if m['name'] == pool[j]['name']] or [3000]) for j in range(len(pool))}; most = 2 if kind == 'mural' else 3
                j = min((j for j in range(len(pool)) if count[kind, j] < most), key=lambda j: (pool[j]['name'] in ('HALYARD', "WINDLE'S") and np.dot(r_['tint'], (.3, .6, .1)) > .5, count[kind, j] > 0 and same[j] < 500, count[kind, j], (j*7 + len(s.marks)*5) % 11)); count[kind, j] += 1; it = pool[j]; areas[kind, q['area_name']] += 1; s.saw(q['k'])
                b, i = q['b'], q['i']; r = s.c.rows[b]; uv = it['uv_tall'] if q['key'] == 'tall' else it['uv']; asp = it['aspect_tall'] if q['key'] == 'tall' else it['aspect']; w, h = q['x1']-q['x0'], q['z1']-q['z0']; assert abs(w/h/asp-1) < .1501, (w/h, asp)
                P = lambda x, z: [*(q['a'] + q['u']*x + q['n']*.04), z]; g = r['ground']; x0, x1, z0, z1 = (q[k] for k in ('x0', 'x1', 'z0', 'z1'))
                s.quads.append(dict(b=b, n=q['n'], v=[P(x0, z0), P(x0, z1), P(x1, z1), P(x1, z0)], uv=[[uv[2], uv[3]], [uv[2], uv[1]], [uv[0], uv[1]], [uv[0], uv[3]]], m=[[x0, z0-g], [x0, z1-g], [x1, z1-g], [x1, z0-g]]))      # seen from outside, the start of a wall is on the right
                if not q['party'] and r['win'] >= 0: s.blank.add((b, i))
                s.mark(kind, it['name'], b, i, (*c, (z0+z1)/2), q['k'], q['size'], q['d']); s.marks[-1].update(w=w, h=h, tall=q['key'] == 'tall', area=q['area_name'], face=(b, i))

    # ---- thin parts
    def bar(s, role, p, q, w, at, tag, flat_=False):
        """Square bar between two points in space, w wide. flat_ = one strip seen from both sides."""
        p, q = np.asarray(p, float), np.asarray(q, float); d = q-p; L = np.linalg.norm(d); d /= L; a = np.cross(d, UP if abs(d[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); e = np.cross(d, a); h = w/2
        for m, o in ((a, e), (e, -a), (-a, -e), (-e, a))[:1 if flat_ else 4]:
            f = m*h if not flat_ else 0*m; Q = [tuple(p+f-o*h), tuple(q+f-o*h), tuple(q+f+o*h), tuple(p+f+o*h)]; s.M.face(role, Q, tuple(m), [(0, 0), (0, L), (w, L), (w, 0)], at, tag)
            if flat_: s.M.face(role, Q, tuple(-m), [(0, 0), (0, L), (w, L), (w, 0)], at, tag)
    def leafy(s, a, u, n, x0, x1, z0, z1, out):
        """Is there a tree crown or another building in this space beside a wall?"""
        x = np.arange(x0, x1+.5, 1.); lo, hi = s.sight.crown
        for d in (out*.5, out+.3):
            p = a + u*x[:, None] + n*d; i, j = np.clip((p[:, 1]-s.sight.Y0).astype(int), 0, lo.shape[0]-1), np.clip((p[:, 0]-s.sight.X0).astype(int), 0, lo.shape[1]-1)
            if ((lo[i, j] < z1) & (hi[i, j] > z0)).any(): return True
        return False

    # ---- a building in scaffolding
    def scaffolds(s, want=4):
        C = []
        for r, i, a, u, n, L in s.walls(9.):
            b = r['b']; mid = a + u*L/2
            if i not in r['street_sides'] or i in r['party'] or not 9 < r['height'] < 32 or L > 42 or r['type'] in (7, 8, 13) or b in s.used or s.T.query(mid)[0] > 40: continue
            top = r['roof'] + .5; road = s.c.road.query(a + n*1.5 + u*np.linspace(0, L, 9)[:, None])[0].min()
            if road < 7.2: continue                      # wide sidewalks only
            gz = float(s.ground.z_at(np.array([a, mid, a+u*L]) + n*2).max()); low_ = max(gz + 3.65, r['ground'] + s.kit.get((b, i), 0) + .15); T = s.things(a, u, n, L, 3.2); T = T[T[:, 1] > low_]
            if top - low_ < 5.5 or (len(T) and (T[:, 2] > 1.0).any()) or s.leafy(a, u, n, 0, L, low_, top, 1.6): continue
            q = sh.LineString([a + n*.8, a + u*L + n*.8]).buffer(.9, cap_style='flat')
            if any(j != b and s.c.roof[j] > low_ and s.c.poly[j].intersection(q).area > .05 for j in s.c.tree.query(q)): continue
            k, size, d = s.views(a, u, n, 0, L, low_, top, least=6)
            if len(k): C.append(dict(b=b, i=i, a=a, u=u, n=n, L=L, x0=0, x1=L, z0=low_, z1=top, k=k, size=size, d=d, r=r, out=float(T[:, 2].max()) if len(T) else 0.))
        s.say('scaffold walls', len(C)); s.pool['scaffold walls'] = C
        for v in range(want):
            pick = max((q for q in C if q['b'] not in s.used), key=lambda q: s.gain(q, s.seen, {'scaffold'}, 500, 900) * (1.5 if q['r']['type'] in (0, 1, 4, 11) else 1) * min(1, (q['z1']-q['z0'])/10), default=None)
            if pick is None: break
            for q in [pick] + [q for q in C if q['b'] == pick['b'] and q is not pick][:1]: s.scaffold(q, v)
            s.saw(pick['k']); s.mark('scaffold', f"{pick['r']['area']} front {pick['L']:.0f} m", pick['b'], pick['i'], (*(pick['a']+pick['u']*pick['L']/2), (pick['z0']+pick['z1'])/2), pick['k'], pick['size'], pick['d'])
    def scaffold(s, q, v):
        r, a, u, n, L, b = q['r'], q['a'], q['u'], q['n'], q['L'], q['b']; rng = random.Random(b*31+v); M = s.M; F, N = 'UTrim', 'UTrimNear'; T = 'scaffold'; P = lambda x, d, z: (*(a + u*x + n*d), z)
        d0 = max(.3, q['out']+.08); d1 = d0 + 1.05; zb = q['z0'] + .8; lifts = max(2, round((q['z1']-zb)/2.0)); h = (q['z1']-zb)/lifts; bays = max(3, round(L/2.4)); w = L/bays; pipe = trim((.62, .60, .55), .5, .5, b=b); plank = trim((.58, .44, .28), .9, b=b); net = [((.16, .40, .30), (.20, .46, .35)), ((.82, .83, .80), (.74, .77, .76)), ((.17, .33, .52), (.22, .40, .60)), ((.80, .42, .14), (.74, .36, .12))][v % 4]; m = (a + u*L/2)
        for i in range(bays+1):
            x = min(max(i*w, .05), L-.05)
            for d in (d0, d1): s.bar(F if d == d1 else N, P(x, d, zb), P(x, d, q['z1']+(.9 if d == d1 else 0)), .08, pipe, T)
            s.bar(F, P(x, .06, q['z0']+.02), P(x, d1, zb), .10, pipe, T)          # bracket from the wall, so that the sidewalk stays free
            for k in range(lifts+1): s.bar(N, P(x, .02, zb+k*h), P(x, d1, zb+k*h), .06, pipe, T, True)
        for k in range(lifts+1):
            z = zb + k*h; box(M, F, tuple(a + u*L/2 + n*(d0+d1)/2), tuple(u), L, d1-d0+.14, z-.03, z+.05, plank, faces='fbslu' if k else 'fbslu', tag=T, top=plank)
            M.face(F, [P(0, d1+.07, z+.05), P(L, d1+.07, z+.05), P(L, d0-.07, z+.05), P(0, d0-.07, z+.05)], UP, [(0, 0), (L, 0), (L, 1), (0, 1)], plank, T)
            for y in (.5, 1.0): s.bar(N, P(0, d1, z+y), P(L, d1, z+y), .05, pipe, T)
        hoard = trim([(.20, .34, .52), (.62, .50, .34), (.24, .40, .30), (.55, .20, .16)][v % 4], .8, b=b); box(M, F, tuple(m + n*(d1+.12)), tuple(u), L+.1, .05, zb-.35, zb+1.05, hoard, faces='fbslt', tag=T, top=hoard)      # solid boards round the first deck
        for i in range(bays):                                                    # netting, bay by bay, some sheets missing or lifted
            for k in range(lifts):
                if (k == 0 and rng.random() < .9) or rng.random() < (.16 if i % 5 else .5): continue
                if rng.random() < .12: s.bar(N, P(i*w, d1, zb+k*h), P((i+1)*w, d1, zb+(k+1)*h), .05, pipe, T, True); continue
                z0, z1 = zb+k*h+.02, zb+(k+1)*h-.02; dz = rng.choice((0, 0, 0, .35, .8)); c = trim(shade(rng.choice(net), rng.uniform(.88, 1.1)), .95, b=b); o0, o1, sag = d1+.07, d1+.07+rng.uniform(0, .05), rng.uniform(.04, .16); xm = (i+.5)*w; X = (i*w+.03, xm, (i+1)*w-.03)
                for x0, x1, e0, e1 in ((X[0], X[1], 0, sag), (X[1], X[2], sag, 0)):
                    Q = [P(x0, o0+e0*.6, z0+dz), P(x0, o1+e0*.2, z1), P(x1, o1+e1*.2, z1), P(x1, o0+e1*.6, z0+dz)]; nn = np.cross(np.subtract(Q[2], Q[0]), np.subtract(Q[3], Q[1])); nn /= np.linalg.norm(nn); nn *= np.sign(nn[:2] @ n)
                    M.face(F, Q, tuple(nn), [(x0, z0), (x0, z1), (x1, z1), (x1, z0)], c, T); M.face(N, Q, tuple(-nn), [(x0, z0), (x0, z1), (x1, z1), (x1, z0)], c, T)

    # ---- tower crane on a roof
    def cranes(s, want=2):
        C = []; mid = np.array([p.centroid.coords[0] for p in s.c.poly]); no = s.topped
        for b, r in enumerate(s.c.rows):
            if b in s.skip | s.prot | no or b in s.used or s.quiet(*mid[b]) or not 12 < r['height'] < 62 or s.c.poly[b].area < 260 or s.T.query(mid[b])[0] > 130: continue
            q = G.shrink(s.c.poly[b], 2.2)
            if q is None or q.area < 20: continue
            pts = s.stuff[s.stuff_t.query_ball_point(mid[b], 40)]; pts = pts[pts[:, 2] > r['roof']+.35]; t = cKDTree(pts[:, :2]) if len(pts) else None; g = np.array([(x, y) for x in np.arange(q.bounds[0], q.bounds[2], 1.) for y in np.arange(q.bounds[1], q.bounds[3], 1.)]); g = g[sh.contains_xy(q, *g.T)]
            if t is not None and len(g): g = g[t.query(g)[0] > 1.7]
            if not len(g): continue
            c = g[np.hypot(*(g-mid[b]).T).argmin()]; z = r['roof']; H = 22. if r['height'] < 30 else 26.; zt = z + H; k = np.array(s.T.query_ball_point(c, 420), int); v = c - s.P[k, :2]; d = np.hypot(*v.T); ok = ((v*s.D[k]).sum(1)/np.maximum(d, 1) > .7) & (d > 35) & (np.degrees(np.arctan2(zt-s.P[k, 2], d)) < 32); k, d = k[ok], d[ok]
            if not len(k): continue
            vis = np.mean([s.sight.rays(s.P[k], np.tile((*c, z+H*f), (len(k), 1)), 6.)[1] for f in (.55, 1.)], 0) > .9; k, d = k[vis], d[vis]
            if len(k): C.append(dict(b=b, c=c, H=H, k=k, d=d, size=np.degrees(40/d), a=c, u=np.zeros(2), x0=0, x1=0, r=r))
        s.say('crane roofs', len(C)); s.pool['crane roofs'] = C
        for v in range(want):
            for q in sorted((q for q in C if q['b'] not in s.used), key=lambda q: -s.gain(q, s.seen, {'crane'}, 1100, 1500)):
                if s.crane(q, v): s.saw(q['k']); s.mark('crane', f"roof crane, {q['r']['area']}", q['b'], -1, (*q['c'], q['r']['roof']+q['H']*.8), q['k'], np.minimum(q['size'], 20), q['d'], 130); break
    def crane(s, q, v):
        c, z, H = q['c'], q['r']['roof'], q['H']; b = q['b']; J, K = 34., 11.; zj = z + H; best = None
        for ang in np.arange(0, 2*math.pi, math.pi/12):          # the jib swings where no tower stands
            e = np.array([math.cos(ang), math.sin(ang)]); o = np.array([-e[1], e[0]]); arm = sh.LineString([c - e*(K+2), c + e*(J+2)]).buffer(2.5)
            tall = max((s.c.roof[j] for j in s.c.tree.query(arm, predicate='intersects')), default=-9) + 9
            if tall > zj - 2: continue
            f = np.abs(s.D[q['k']] @ o).mean(); best = max(best or (0,), (f, ang))
        if not best: return False
        e = np.array([math.cos(best[1]), math.sin(best[1])]); o = np.array([-e[1], e[0]]); yel = trim([(.92, .70, .12), (.88, .88, .86)][v % 2], .5, .2, b=b); T, F = 'crane', 'UTrim'; W = .8; P = lambda x, y, zz: (*(c + e*x + o*y), zz); grey = trim((.55, .55, .53), .9, b=b); red = trim((1., .12, .08), .4, glow=3., b=b)
        box(s.M, F, tuple(c), tuple(e), 3.2, 3.2, z, z+.6, grey, tag=T); cor = [(W, W), (-W, W), (-W, -W), (W, -W)]
        for x, y in cor: s.bar(F, P(x, y, z+.6), P(x, y, zj), .16, yel, T)
        n = round((H-.6)/2.2); hh = (H-.6)/n
        for k in range(n):
            for j in range(4): (x0, y0), (x1, y1) = (cor[j], cor[(j+1) % 4])[::1 if k % 2 else -1]; s.bar(F, P(x0, y0, z+.6+k*hh), P(x1, y1, z+.6+(k+1)*hh), .09, yel, T, True)
        box(s.M, F, tuple(c), tuple(e), 2.2, 2.2, zj, zj+.7, trim(DARK, .6, .4, b=b), tag=T); cab = c + o*1.9 + e*.6; box(s.M, F, tuple(cab), tuple(e), 1.9, 1.5, zj-1.4, zj+.7, trim((.90, .90, .88), .4, b=b), tag=T); box(s.M, F, tuple(cab + e*.97), tuple(e), .06, 1.3, zj-.9, zj+.3, trim((.14, .20, .24), .1, b=b), faces='fbslt', tag=T)
        zc, ap = zj+.7, zj+7.2; m = 14; st = J/m
        for y in (-.65, .65): s.bar(F, P(-K, y, zc), P(J, y, zc), .13, yel, T)
        s.bar(F, P(1., 0, zc+1.25), P(J-1, 0, zc+1.25), .13, yel, T)
        for k in range(m):
            x = 1 + k*(J-2)/m; x1 = x + (J-2)/m; xm = (x+x1)/2
            for y in (-.65, .65): s.bar(F, P(x, y, zc), P(xm, 0, zc+1.25), .07, yel, T, True); s.bar(F, P(xm, 0, zc+1.25), P(x1, y, zc), .07, yel, T, True)
            s.bar(F, P(x, -.65 if k % 2 else .65, zc), P(x1, .65 if k % 2 else -.65, zc), .07, yel, T, True)
        for y in (-.7, .7):
            for x in (-.7, .7): s.bar(F, P(x, y, zc), P(0, 0, ap), .12, yel, T)
        for x in (-K+.6, J*.42, J*.82): s.bar(F, P(0, 0, ap), P(x, 0, zc+(1.25 if x > 0 else .1)), .06, trim(DARK, .5, .5, b=b), T, True)
        for x in (-K+1, -K+2.3, -K+3.6): box(s.M, F, tuple(c + e*x), tuple(e), 1.1, 1.7, zc-1.6, zc+.9, grey, tag=T)
        hx = next((x for x in np.arange(J*.72, 5, -1.5) if s.c.road.query(c + e*x)[0] > G.CARRIAGEWAY+2), None) or J*.62; loaded = s.c.road.query(c + e*hx)[0] > G.CARRIAGEWAY+2; box(s.M, F, tuple(c+e*hx), tuple(e), 1.2, 1.2, zc-.35, zc-.05, trim(DARK, .5, .5, b=b), tag=T); hz = zc - H*(.42 if loaded else .1); s.bar(F, P(hx, 0, zc-.3), P(hx, 0, hz), .05, trim(DARK, .5, .5, b=b), T); box(s.M, F, tuple(c+e*hx), tuple(e), .4, .3, hz-.7, hz, red[:1] + ((0., float(b)), (.85, .55, .1, 1.)), tag=T)
        for x, zz in ((0, ap), (J-.3, zc+.1), (-K+.3, zc+.1), (J*.5, zc+1.3)): box(s.M, F, tuple(c+e*x), tuple(e), .34, .34, zz, zz+.36, red, tag=T)
        s.jib = getattr(s, 'jib', []) + [(b, round(math.degrees(best[1])))]; return True

    # ---- ivy
    WINDOW = {0: (.14, .86, .20, .86), 1: (.27, .73, .20, .86), 2: (.09, .91, .18, .86), 3: (.24, .76, .30, .82), 4: (0, 1, .33, .80), 5: (.10, .90, .26, .82), 6: (.10, .90, .03, .84), 7: (.09, .91, .13, .87), 8: (0, 1, .25, 1), 9: (.33, .67, .05, .95), 10: (.27, .73, .28, .80), 11: (.03, .97, .34, .84)}
    def ivy(s, C, want=17, budget=27000):
        pool = {}
        for q in C:
            r = s.c.rows[q['b']]
            if q['kind'] != 'mural' or q['b'] in s.used or r['height'] > 24 or r['type'] in (7, 8, 9, 13) or r['wall'] > 11 or q['L'] > 30: continue
            if q['z0'] > r['ground'] + 5 and not q['party']: continue
            if (q['b'], q['i']) not in pool or q['area'] > pool[q['b'], q['i']]['area']: pool[q['b'], q['i']] = q
        cols = [((.20, .33, .13), (.27, .41, .16), (.34, .47, .19)), ((.24, .36, .14), (.45, .42, .13), (.62, .36, .12)), ((.55, .17, .10), (.68, .26, .10), (.42, .12, .10)), ((.17, .29, .15), (.22, .36, .20), (.29, .42, .24))]; got = 0
        for v in range(want):
            free = [q for q in pool.values() if q['b'] not in s.used]
            if not free or s.M.count['ivy'] > budget - 1400: break
            q = max(free, key=lambda q: s.gain(q, s.seen, {'ivy', 'mural', 'sign'}, 120, 260) * {'westend': 1.3, 'gastown': 1.4, 'yaletown': 1.3}.get(q['area_name'], 1)); rng = random.Random(q['b']*7+v); r = s.c.rows[q['b']]; a, u, n, L = q['a'], q['u'], q['n'], q['L']; b = q['b']; g = max(r['ground'], q['z0']-1.); top = min(r['roof']-.4, q['z1']+.3); pal = cols[v % 4]; H = top - g; win = -1; bays = max(1, round(L/r['bay_w'])); bw = L/bays; o = s.WINDOW.get(win)
            x, lo = s.profile(b, a, u, n, L); things = s.things(a, u, n, L, .5); tt = cKDTree(things[:, :2]) if len(things) else None; W = min(L-.4, rng.uniform(.75, 1.15)*H, 13.); side = rng.random() < .5; ph = [rng.uniform(0, 6.3) for _ in range(5)]; cells = 0; A = 0; Q = []
            stems = [rng.uniform(.04, .96) for _ in range(3)]
            def tall(f): return H*(.98 - .72*f**1.25)*(.74 + .16*math.sin(f*9+ph[0]) + .12*math.sin(f*23+ph[1]) + .07*math.sin(f*51+ph[2]))       # height of growth, falling away from its corner
            step = max(.24, math.sqrt(W*H*.5/640))
            for ix in range(int(W/step)):
                for iz in range(int(H/step)+1):
                    f = (ix + rng.uniform(-.1, 1.1))*step/W; zz = (iz + rng.uniform(-.1, 1.1))*step; f = min(.999, max(.001, f)); h = tall(f)
                    edge = 1 - zz/max(.1, h)
                    if zz > h + rng.uniform(-.3, .5) or zz < .05 or (edge > .15 and math.sin(f*W*1.7+ph[3])*math.sin(zz*1.3+ph[4]) > .82): continue
                    xx = .2 + f*W if side else L - .2 - f*W; z = g + zz
                    if not .1 < xx < L-.1 or z > top or z < lo[min(len(lo)-1, int(xx/.5))] - .8: continue
                    if o:
                        wx, y = (xx % bw)/bw, z - r['ground']; gh, fh = r['ground_h'], r['floor_h']; p = y/gh if y < gh else ((y-gh) % fh)/fh; w = o if y >= gh else (min(o[0], .12), max(o[1], .88), .2, .8)
                        if w[0]-.03 < wx < w[1]+.03 and w[2]-.04 < p < w[3]+.04: continue
                    if tt is not None and tt.query((xx, z))[0] < .3: continue
                    Q.append((xx, z, edge, zz))
            if len(Q) < 200: s.used[b].append(-9); continue
            if q['i'] not in r['party'] and r['win'] >= 0: s.blank.add((b, q['i']))
            for xx, z, edge, zz in Q:
                deep = rng.random() < .35; z1 = step*(rng.uniform(1.75, 2.1) if deep else rng.uniform(1.15, 1.65)); tl, tt_ = rng.uniform(-.5, .5), rng.uniform(.1, .75); d = .045 if deep else min(.18, .09 + .08*max(0, math.sin(xx*2.1+ph[3])*math.sin(z*1.7+ph[2])) + rng.uniform(0, .04)); rot = rng.uniform(-.5, .5); ca, sa = math.cos(rot)*z1, math.sin(rot)*z1; kk = .07/max(.07, z1)      # a leaf cluster: a kite that leans out and to one side
                pts = [(0, -.72), (-.58, .06), (0, .62), (.58, .06)]; D = lambda px, py: max(.03, min(.245, d + (px*tl - py*tt_)*(.05 if deep else .2))); V = [(px*ca - py*sa, px*sa + py*ca, D(px, py)) for px, py in pts]; V = [(*(a + u*min(L-.02, max(.02, xx+px)) + n*dd), z+py) for px, py, dd in V]; col = trim(shade(rng.choices(pal, (4, 3, 1.2 + 2*(zz/H)))[0], rng.uniform(.78, 1.18)*(.62 if deep else 1)), .85, b=b)
                for tri in ((0, 1, 2), (0, 2, 3)):
                    p = [V[t] for t in tri]; nn = np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0])); l = np.linalg.norm(nn)
                    if l < 1e-4: continue
                    nn = nn/l; nn *= np.sign(nn[:2] @ n) or 1; s.M.face('UTrimNear', p, tuple(nn), [(0, 0), (.3, 0), (.3, .3)], col, 'ivy')
            xs = [p[0] for p in Q]; zs = [p[1] for p in Q]; k, size, d = s.views(a, u, n, min(xs), max(xs), min(zs)+.5, max(zs), 90, least=3); got += 1; s.saw(k); s.mark('ivy', ('green', 'turning', 'autumn red', 'dark green')[v % 4], b, q['i'], (*(a+u*(min(xs)+max(xs))/2), (min(zs)+max(zs))/2), k if len(k) else q['k'], size if len(k) else q['size'], d if len(k) else q['d'])

    # ---- washing and plants on real balconies
    def balconies(s, want=26, budget=8500):
        depth = read('geo_depth.json'); own = defaultdict(list); s.n['balcony buildings read'] = len(depth.get('balconies', []))
        for k, m in depth.get('meshes', {}).items():
            if not k.startswith('BalcSlab'): continue
            v = np.array(m['v'], float)/100; t = np.array(m['t']); nn = np.array(m['n']); b = np.array(m['uv2'])[:, 1]; q = np.arange(len(v)); f = t[:-1][(t[:-1, 0] == t[1:, 0])]
            for i in f:
                j = np.unique(np.r_[i, t[np.flatnonzero((t[:, 0] == i[0]))].ravel()]); p = v[j]; h = np.ptp(p[:, 2])
                if len(j) == 4 and abs(nn[i[0], 2]) < .1 and (.18 < h < .23 or 1.2 < h < 1.3): own[int(b[i[0]])].append((p, nn[i[0], :2], h > 1))
        C = []
        for b, L in own.items():
            r = s.c.rows[b]
            if b in s.skip or b in s.prot or r['area'] not in ('westend', 'robson', 'coal', 'yaletown') or b in s.used: continue
            E = {e[0]: e for e in edges(s.c.ring[b])}
            for i, e in E.items():
                if s.quiet((e[1][0]+e[2][0])/2, (e[1][1]+e[2][1])/2): continue
                a, u, n = np.array(e[1]), np.array(e[3]), np.array(e[4]); mine = [(p, solid) for p, nb, solid in L if nb @ n > .99 and np.ptp(p[:, :2] @ u) > 1.1 and .3 < (p[0, :2] - a) @ n < 2.4 and -2 < (p[:, :2].mean(0)-a) @ u < e[5]+2 and p[:, 2].max() < r['ground'] + 26]
                if len(mine) < 2: continue
                z = [p[:, 2].max() for p, _ in mine]; k, size, d = s.views(a, u, n, 0, e[5], min(z), max(z), 80, least=8)
                if len(k): C.append(dict(b=b, i=i, a=a, u=u, n=n, x0=0, x1=e[5], k=k, size=size, d=d, mine=mine, r=r, L=e[5]))
        s.say('balcony walls near roads', len(C)); s.pool['balcony walls near roads'] = C; cloth = [(.85, .85, .82), (.72, .22, .20), (.22, .38, .60), (.90, .74, .30), (.30, .55, .48), (.80, .52, .56), (.35, .34, .38), (.60, .72, .80)]; start = s.M.count['washing']
        for _ in range(want):
            free = [q for q in C if q['b'] not in s.used]
            if not free or s.M.count['washing'] - start > budget - 500: break
            q = max(free, key=lambda q: s.gain(q, s.seen, {'washing'}, 90, 200)); rng = random.Random(q['b']*3+1); a, u, n, b = q['a'], q['u'], q['n'], q['b']; mine = list(q['mine']); rng.shuffle(mine); mine.sort(key=lambda p: p[0][:, 2].max() + rng.uniform(0, 8)); P = lambda x, d, z: (*(a + u*x + n*d), z); done = 0
            for p, solid in mine[:9]:
                x = np.sort((p[:, :2]-a) @ u)[[0, -1]]; D = (p[0, :2]-a) @ n; z = p[:, 2].max() if solid else p[:, 2].max(); rail = z if solid else z + 1.05; x0, x1 = x[0]+.12, x[1]-.12; what = rng.random()
                if what < .5:                            # washing over the rail
                    y = x0 + rng.uniform(0, .3)
                    many = 0
                    while y < x1 - .4 and many < 6:
                        many += 1
                        w = min(x1-y, rng.uniform(.45, 1.1)); h = rng.uniform(.55, .95); c = trim(rng.choice(cloth), .95, b=b); o = D + .035; Q = [P(y, o, rail-h), P(y, o, rail+.04), P(y+w, o, rail+.04), P(y+w, o, rail-h+rng.uniform(-.06, .06))]; s.M.face('UTrimNear', Q, (*n, 0.), [(0, 0), (0, h), (w, h), (w, 0)], c, 'washing')
                        s.M.face('UTrimNear', [P(y, o, rail+.04), P(y, D-.12, rail+.04), P(y+w, D-.12, rail+.04), P(y+w, o, rail+.04)], UP, [(0, 0)]*4, c, 'washing'); y += w + rng.uniform(.05, .3)
                else:                                    # planter boxes with green on the rail
                    w = min(x1-x0, rng.uniform(1.2, 2.8)); y = rng.uniform(x0, x1-w); c = a + u*(y+w/2) + n*(D+.13); box(s.M, 'UTrimNear', tuple(c), tuple(u), w, .2, rail-.28, rail-.03, trim(rng.choice(((.50, .28, .18), (.30, .31, .32), (.78, .76, .70))), .85, b=b), faces='fbslu', tag='washing', top=None); green = [(.24, .38, .16), (.32, .46, .20), (.62, .20, .26), (.80, .52, .16)]
                    for j in range(max(2, round(w/.42))):
                        t = (j+.5)/max(2, round(w/.42)); g = c + u*(t-.5)*w; R = rng.uniform(.2, .32); col = trim(shade(rng.choices(green, (4, 4, 1, 1))[0], rng.uniform(.85, 1.15)), .9, b=b); turn = rng.uniform(0, 1.5); tier = [[(*(g + u*R*e*math.cos(k) + n*R*.75*e*math.sin(k)), rail-.04+R*y_) for k in np.arange(4)*math.pi/2+turn] for e, y_ in ((.7, 0), (1.05, .75), (.45, 1.5))]
                        for lo_, hi_ in zip(tier, tier[1:]):
                            for k in range(4): F4 = [lo_[k], hi_[k], hi_[(k+1) % 4], lo_[(k+1) % 4]]; o = np.mean([p_[:2] for p_ in F4], 0)-g; nn = np.cross(np.subtract(F4[2], F4[0]), np.subtract(F4[3], F4[1])); nn /= np.linalg.norm(nn); nn *= np.sign(nn[:2] @ o); s.M.face('UTrimNear', F4, tuple(nn), [(0, 0), (0, .3), (.3, .3), (.3, 0)], col, 'washing')
                        s.M.face('UTrimNear', tier[2], UP, [(0, 0)]*4, col, 'washing')
                done += 1
            zs = [p[:, 2].max() for p, _ in mine]; s.mark('washing', f'{done} balconies', b, q['i'], (*(a+u*q['L']/2), float(np.mean(sorted(zs)[:9]))+.6), q['k'], q['size'], q['d'])

    # ---- rooftop signs
    GLYPH = dict(A=[[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)], [(0, 2.6), (4, 2.6)]], B=[[(0, 0), (0, 6), (3, 6), (4, 5.2), (4, 4), (3.2, 3.2), (0, 3.2)], [(3.2, 3.2), (4, 2.4), (4, .8), (3.2, 0), (0, 0)]], C=[[(4, 4.8), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1.2)]], D=[[(0, 0), (0, 6), (2.8, 6), (4, 4.8), (4, 1.2), (2.8, 0), (0, 0)]], E=[[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3.1), (3.2, 3.1)]], F=[[(4, 6), (0, 6), (0, 0)], [(0, 3.1), (3.2, 3.1)]], G=[[(4, 4.8), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.8), (2.4, 2.8)]], H=[[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]], I=[[(0, 0), (0, 6)]],
        K=[[(0, 0), (0, 6)], [(4, 6), (.4, 2.8)], [(1.5, 3.7), (4, 0)]], L=[[(0, 6), (0, 0), (3.8, 0)]], M=[[(0, 0), (0, 6), (2.4, 2.4), (4.8, 6), (4.8, 0)]], N=[[(0, 0), (0, 6), (4, 0), (4, 6)]], O=[[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]], P=[[(0, 0), (0, 6), (3, 6), (4, 5.1), (4, 3.7), (3, 2.8), (0, 2.8)]], R=[[(0, 0), (0, 6), (3, 6), (4, 5.1), (4, 3.8), (3, 2.9), (0, 2.9)], [(1.9, 2.9), (4, 0)]], S=[[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3.2), (3, 2.8), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]], T=[[(0, 6), (4, 6)], [(2, 6), (2, 0)]], U=[[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]], W=[[(0, 6), (1.2, 0), (2.5, 4.2), (3.8, 0), (5, 6)]], Y=[[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]])
    GLYPH["'"] = [[(0, 6), (0, 4.6)]]; GLYPH['&'] = [[(4, 0), (.7, 4.4), (.7, 5.4), (1.4, 6), (2.3, 6), (2.9, 5.3), (2.9, 4.5), (0, 2), (0, .8), (.9, 0), (2.4, 0), (4, 2.2)]]
    @classmethod
    def word(c, text, h):
        """Letter outlines as polygons, h metres high, with their left ends at x = 0. Drawn from strokes defined here, so no font is used."""
        t = 1.05; x = 0; out = []; gap = False
        for ch in text:
            if ch == ' ': x += 3; gap = False; continue
            g = sh.union_all([sh.LineString(l).buffer(t/2, cap_style='square', join_style='mitre', mitre_limit=1.6) for l in c.GLYPH[ch]]); g = sh.intersection(g, sh.box(-9, -t/2, 99, 6+t/2)); g = sh.transform(g, lambda p: p + [x-g.bounds[0], t/2])
            if out and gap:                              # pull letters such as L and Y together until they are equally far apart
                while g.distance(out[-1]) > .95 and g.bounds[0] > out[-1].bounds[2] - 1.3: g = sh.transform(g, lambda p: p - [.05, 0])
            out.append(g); gap = True; x = g.bounds[2] + .85
        return [sh.transform(g, lambda p: p*h/(6+t)) for g in out], (x-.85)*h/(6+t)
    def signs(s, want=10):
        C = []; names = [('HALYARD', 0), ('DRIFTWOOD HOTEL', 1), ('KESTREL & SONS', 2), ('NORTHLIGHT', 3), ('TAMARACK', 4), ('PACIFIC MOON', 0), ('GREYLOCK', 2), ("FINCH'S", 5), ('OTTERBURN', 1), ("WINDLE'S", 3)]; colour = [(1., .80, .52), (.98, .30, .20), (.96, .95, .88), (.42, .84, 1.), (1., .62, .18), (1., .42, .58)]
        for r, i, a, u, n, L in s.walls(9.):
            b = r['b']; mid = a + u*L/2
            if i not in r['street_sides'] or b in s.used or b in s.topped or not 7 < r['height'] < 46 or r['type'] in (3, 5) or (r['height'] > 26 and r['type'] in (8, 9)) or s.T.query(mid)[0] > 60: continue
            z = r['roof'] + 2.0; T = s.things(a - n*3.2, u, n, L, 3.15); T = T[(T[:, 1] > r['roof']+1.32)]; x = np.arange(.25, L, .5); busy = np.zeros(len(x), bool); busy[np.clip((T[:, 0]/.5).astype(int), 0, len(x)-1)] = True; run = best = 0; end = 0
            for j, q in enumerate(busy):
                run = 0 if q else run+1
                if run > best: best, end = run, j+1
            W = min(best*.5 - 1, 24.)
            if W < 6.5: continue
            xc = min(max(L/2, (end-best)*.5 + W/2 + .5), end*.5 - W/2 - .5); k, size, d = s.views(a - n*1.0, u, n, xc-W*.45, xc+W*.45, z, z+2.6, 190, .7, 3., 3., 24)
            if len(k): C.append(dict(b=b, i=i, a=a, u=u, n=n, x0=xc-W/2, x1=xc+W/2, W=W, z=z, k=k, size=size, d=d, r=r, L=L))
        s.say('roof sign walls', len(C)); s.pool['roof sign walls'] = C
        for v in range(want):
            free = [q for q in C if q['b'] not in s.used and all(math.dist(q['a'], m['c'][:2]) > 140 for m in s.marks if m['kind'] == 'roof sign')]
            if not free: break
            q = max(free, key=lambda q: s.gain(q, s.seen, {'roof sign'}, 260, 500) * {'gastown': 1.5, 'chinatown': 1.5, 'granville': 1.6}.get(q['r']['area'], 1)); name, ci = min(names, key=lambda m: abs(len(m[0]) - q['W']/1.45)); names.remove((name, ci)); r, a, u, n, b = q['r'], q['a'], q['u'], q['n'], q['b']; h = 2.6 if r['height'] < 22 else 3.4; G_, w = s.word(name, h)
            if w > q['W']: G_, w = s.word(name, h*q['W']/w); h *= q['W']/w if 0 else 1; h = max(g.bounds[3] for g in G_)
            xr = (q['x0']+q['x1'])/2 + w/2; F = 'UTrim'; T = 'roof sign'; face = trim(colour[ci], .5, glow=1.5, b=b); side = trim(shade(colour[ci], .3), .6, .3, b=b); iron = trim(DARK, .6, .5, b=b); z = q['z']; dep = .22; d = -.6; P = lambda x, y, o: (*(a + u*(xr - x) + n*(d+o)), z + y)
            for g in G_:
                g = sh.orient_polygons(g.simplify(.01))
                for t in sh.get_parts(sh.constrained_delaunay_triangles(g)):
                    c = t.exterior.coords[:3]; s.M.face(F, [P(x, y, dep) for x, y in c], (*n, 0.), [tuple(p) for p in c], face, T); s.M.face(F, [P(x, y, 0) for x, y in c], (-n[0], -n[1], 0.), [tuple(p) for p in c], side, T)
                for poly in sh.get_parts(g):
                    for ring in (poly.exterior, *poly.interiors):
                        c = list(ring.coords)
                        for p0, p1 in zip(c, c[1:]):
                            dx, dy = p1[0]-p0[0], p1[1]-p0[1]; l = math.hypot(dx, dy)
                            if l < .01: continue
                            nx, nz = dy/l, -dx/l; s.M.face(F, [P(*p0, 0), P(*p1, 0), P(*p1, dep), P(*p0, dep)], (-u[0]*nx, -u[1]*nx, nz), [(0, 0), (l, 0), (l, dep), (0, dep)], side, T)
            for y in (-.12, h*.5, h+.02): s.bar(F, P(-.3, y, -.1), P(w+.3, y, -.1), .1, iron, T)
            m = max(2, round(w/2.6))
            for j in range(m+1):
                x = j*w/m; base = r['roof']-z; s.bar(F, P(x, base, -.1), P(x, h, -.1), .1, iron, T); 
                if G.shrink(s.c.poly[b], .3) is not None and sh.contains_xy(s.c.poly[b], *P(x, 0, -1.7)[:2]): s.bar(F, P(x, base, -1.7), P(x, h*.7, -.12), .08, iron, T)
            s.saw(q['k']); s.mark('roof sign', name, b, q['i'], (*(a + u*(xr-w/2) + n*d), z+h/2), q['k'], q['size'], q['d'])

    # ---- light strings under cornices
    def lights(s, want=10):
        C = []
        for r, i, a, u, n, L in s.walls(7.):
            b = r['b']; mid = a + u*L/2
            if i not in r['street_sides'] or i in r['party'] or r['area'] not in ('gastown', 'yaletown', 'chinatown', 'granville', 'robson') or not 7 < r['height'] < 27 or L > 48 or r['type'] in (3, 7, 8) or s.T.query(mid)[0] > 40 or b in s.used: continue
            T = s.things(a, u, n, L, 1.6); top = r['roof']; z1 = top - 1.35; T = T[(T[:, 1] > z1-1.25) & (T[:, 1] < top+.3)]; out = max(.12, (float(np.percentile(T[T[:, 1] < z1+.1][:, 2], 99.5)) if (T[:, 1] < z1+.1).sum() > 5 else 0) + .07)
            if out > .75 or z1 - 1 < r['ground'] + 4.2 or z1 - 1 < r['ground'] + s.kit.get((b, i), 0) or s.leafy(a, u, n, 0, L, z1-.8, top, out): continue
            k, size, d = s.views(a, u, n, 0, L, z1-.6, top-.3, 90, least=6)
            if len(k): C.append(dict(b=b, i=i, a=a, u=u, n=n, L=L, x0=0, x1=L, z=z1, out=out, k=k, size=size, d=d, r=r))
        s.say('light string walls', len(C)); s.pool['light string walls'] = C; warm = [(1., .74, .40)]*3; sets = [warm, [(1., .72, .38), (1., .16, .10), (.16, .85, .28)], warm, [(1., .74, .4), (.35, .62, 1.), (1., .3, .55)]]
        for v in range(want):
            free = [q for q in C if q['b'] not in s.used]
            if not free: break
            q = max(free, key=lambda q: s.gain(q, s.seen, {'lights'}, 60, 130) * {'gastown': 2., 'yaletown': 1.6}.get(q['r']['area'], 1)); a, u, n, L, b = q['a'], q['u'], q['n'], q['L'], q['b']; m = max(2, round(L/3.4)); sw = L/m; wire = trim((.05, .05, .05), .7, b=b); cs = sets[v % 4]; e = 0
            for j in range(m):
                sag = min(.75, sw*.2); f = lambda t: q['z'] - sag*4*t*(1-t); P = lambda t: (*(a + u*(j+t)*sw + n*q['out']), f(t)); N_ = max(4, round(sw/.52))
                for k in range(4): p0, p1 = P(k/4), P((k+1)/4); s.M.face('UTrimNear', [p0, (*p0[:2], p0[2]+.025), (*p1[:2], p1[2]+.025), p1], (*n, 0.), [(0, 0), (0, .02), (1, .02), (1, 0)], wire, 'lights')
                for k in range(N_):
                    p = P((k+.5)/N_); R = .085; z = p[2]-.07; at = trim(cs[e % len(cs)], .4, glow=2.6, b=b); e += 1; ring = [(p[0]+u[0]*R*x+n[0]*min(R, q['out']*.6)*y, p[1]+u[1]*R*x+n[1]*min(R, q['out']*.6)*y, z) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1))]
                    for g in range(3):
                        A, B = ring[g if g < 2 else 0], ring[g+1 if g < 2 else 2]
                        if g < 2:
                            for tip in ((p[0], p[1], z+R*1.1), (p[0], p[1], z-R*1.3)): nn = np.cross(np.subtract(B, A), np.subtract(tip, A)); nn /= np.linalg.norm(nn); nn *= np.sign(nn[:2] @ n); s.M.face('UTrimNear', [A, B, tip], tuple(nn), [(0, 0), (.1, 0), (0, .1)], at, 'lights')
            s.saw(q['k']); s.mark('lights', ('warm white', 'red, green and gold', 'warm white', 'mixed colours')[v % 4], b, q['i'], (*(a+u*L/2+n*q['out']), q['z']), q['k'], q['size'], q['d'])

    say = staticmethod(say)
    def save(s):
        path = HERE / 'geo_extras.json'; meshes = s.M.save(path); by = defaultdict(list)
        for q in s.quads: c = np.mean(q['v'], 0)[:2]*100; by['Mural_%d_%d' % tuple(np.floor((c + [300000, 480000])/G.CH).astype(int))].append(q)
        for k, L in by.items():
            d = dict(v=[], t=[], n=[], uv=[], uv1=[], uv2=[], col=[])
            for q in L:
                o = len(d['v']); v = np.array(q['v'])*100; f = [[0, 1, 2], [0, 2, 3]]; f = f if np.cross(v[2]-v[0], v[1]-v[0])[:2] @ q['n'] > 0 else [x[::-1] for x in f]; d['v'] += v.round(1).tolist(); d['t'] += [[o+i for i in x] for x in f]; d['n'] += [[*np.round(q['n'], 4).tolist(), 0.]]*4; d['uv'] += q['uv']; d['uv1'] += np.round(q['m'], 3).tolist(); d['uv2'] += [[0., float(q['b'])]]*4; d['col'] += [[1., 1., 1., 1.]]*4
            meshes[k] = d
        path.write_text(json.dumps(dict(meshes=meshes, places=s.places, blank=sorted([int(b), int(i)] for b, i in s.blank)), separators=(',', ':'), allow_nan=False), encoding='utf8'); return meshes

    # ---- self-checks
    def check(s, meshes):
        role = Counter(); bad = Counter({'beside Mainland or Hamilton': sum(m['i'] >= 0 and s.quiet(*np.mean(s.c.ring[m['b']][m['i']:m['i']+2], 0)) for m in s.marks)})
        for k, m in meshes.items():
            v = np.array(m['v'])/100; t = np.array(m['t']); n = np.array(m['n']); p = v[t]; role[k.split('_')[0]] += len(t); c = np.cross(p[:, 2]-p[:, 0], p[:, 1]-p[:, 0]); bad['wound against the normal'] += int((np.einsum('ij,ij->i', c, n[t[:, 0]]) <= 0).sum()); bad['not finite'] += int((~np.isfinite(v)).sum()); b = np.array(m['uv2'])[:, 1].astype(int); d = sh.distance(sh.points(v[:, :2]), np.array(s.c.poly, object)[b]); bad['on a skipped building'] += int(np.isin(b, list(s.skip | s.prot)).sum())
            near = s.c.road.query(v[:, :2])[0]; g = s.ground.z_at(v[:, :2]); g = np.where(near < 40, g, [s.c.rows[i]['ground'] for i in b]); bad['below 3.5 m and over 25 cm out'] += int(((v[:, 2] < g+3.5) & (d > .255)).sum()); o = (near < G.CARRIAGEWAY) & (v[:, 2] < g + 15) & (d > .05); bad['over a road'] += int(o.sum()); o.any() and say('over a road', k, v[o][:3].round(1).tolist(), b[o][:3])
        far = [sh.distance(sh.Point(q['v'][j][:2]), s.c.poly[q['b']]) for q in s.quads for j in (0, 2)]
        say('triangles', sum(role.values()), dict(role)); say('by part', dict(s.M.count)); say('checks', dict(bad), 'picture distance from wall', round(min(far), 3), round(max(far), 3)); say('features', dict(s.n))
        for kind, title in ((0, 'Core Loop'), (1, 'tour')):
            top = int(s.along[s.K == kind].max()/5)+1; seen = np.zeros(top, bool); art = seen.copy(); safe = np.zeros(top, bool)
            for m in s.marks: seen[s.bins(m['k'], kind)] = True; art[s.bins(m['k'], kind)] |= m['kind'] in ('mural', 'sign')
            x = (s.along[s.K == kind]/5).astype(int); safe[x[[str(q).startswith(('Mainland', 'Hamilton')) for q in s.street[s.K == kind]]]] = True
            def gaps(y):
                out = []; run = 0
                for i, q in enumerate(list(y)+[True]):
                    if q: out += [(run*5, (i-run)*5)] if run else []; run = 0
                    else: run += 1
                return sorted(out, reverse=True)[:5]
            say(title, 'road with something in view: %.0f%%' % (100*seen.mean()), 'murals or signs %.0f%%' % (100*art.mean()), 'longest gaps (metres, from)', gaps(seen), 'outside Mainland and Hamilton', gaps(seen | safe))
        assert not bad['wound against the normal'] and not bad['not finite'] and not bad['below 3.5 m and over 25 cm out'] and not bad['over a road'] and not bad['on a skipped building'] and not bad['beside Mainland or Hamilton'] and sum(role.values()) <= 60000, dict(bad)


if __name__ == '__main__':
    city = City(HERE / 'buildings47.json'); X = Extras(city); X.topped = set(city.modelled_tops()); C = X.fast(X.candidates); X.art(C); say('murals and signs'); X.scaffolds(); X.cranes(); X.signs(); X.lights(); X.ivy(C); X.balconies(); say('built'); M = X.save()
    for m in X.marks: print(f"  {m['kind']:9} {m['name']:24} b={m['b']:<5}{m['i']:<3} {city.rows[m['b']]['area']:9} loop {5*len(X.bins(m['k'], 0)):>3} m  tour {5*len(X.bins(m['k'], 1)):>3} m  main {5*int((X.K[m['k']] == 2).sum()):>4} m" + (f"  {m['w']:.1f} x {m['h']:.1f} m" if 'w' in m else ''))
    if '--pools' in sys.argv:
        X.pool['murals'] = [q for q in C if q['kind'] == 'mural']; X.pool['signs'] = [q for q in C if q['kind'] == 'sign']
        for kind in (0, 1):
            for n, L in X.pool.items():
                y = np.zeros(int(X.along[X.K == kind].max()/50)+1, int)
                for q in L: y[np.unique(X.bins(q['k'], kind)//10)] += 1
                print(f'{kind} {n:28}', ''.join('.' if v == 0 else str(min(9, v)) for v in y))
    X.check(M)
