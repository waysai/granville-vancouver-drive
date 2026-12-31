"""Round 2, step 7: joins the street-level kits to the building they stand on.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_street.py [--render]
Reads corridors34/35/37/38/39.json, geo45/geo46 (current versions of swapped meshes), shells.json, buildings47.json, excluded.json.
Writes geo_street.json (meshes, swap, drop, add, material, stats) and kit_top.json (walls: [b, ring edge, metres above that building's ground]).

swap      actor label -> mesh key. material[key] says "tint" (shared tintable material) or "original" (the actor keeps its material).
add       mesh key -> {"like": label}: new actor, same settings and ORIGINAL material as that label (pieces that must not change: Mainland, Hamilton,
          inner Yaletown, Granville Island, Coal Harbour shelters). {"like": null}: new actor with the tintable material (StreetNew_*).
tint mesh uv = kit tiles (about 2 m per unit, v runs down), uv1 = (roughness, metallic), uv2 = (0, b), uv3 = (wall MATERIAL 0-15 or -1 = plain paint/metal, 0), col = sRGB + alpha 1
"""
import itertools, json, math, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent; GFX = HERE.parent; DT = GFX.parent / 'Downtown'; ROOT = GFX.parents[1]; sys.path.insert(0, str(DT))
t0 = time.time(); load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time()-t0:5.1f}s', *a, flush=True)
STONE = {'Brick4K', 'BridgeConcrete', 'Sandstone', 'Limestone', 'TerrazzoCream', 'GraniteDark'}; WOOD = {'CedarTimber'}
METAL = {'CastIron', 'BrushedSteel', 'ChampagneBrass', 'ArtDecoBronze', 'ChinatownEmerald', 'CopperPatina', 'MidCenturyTeal'}
is_canopy = lambda r: r.startswith('Canopy'); tintable = lambda r: r in STONE or r in WOOD or r in METAL or is_canopy(r)
shells = load(DT / 'shells.json'); B = load(HERE / 'buildings47.json')['buildings']; assert len(B) == len(shells)
g46 = load(GFX / 'geo46.json'); g45 = load(GFX / 'geo45.json')['meshes']; F = ('34', '35', '37', '38', '39')

# ---- every quad of every kit mesh, as it is in the current map (metres)
labels, roles, fs, Q, UV, TR, N, XT = [], [], [], [], [], [], [], []; walls = []; gone46 = set(g46['drop'])
for f in F:
    d = load(DT / f'corridors{f}.json'); walls += [[int(f)] + w for w in d['trim_walls']]
    for k, m in d['meshes'].items():
        label = f'Corridor{f}_{k}'; role = k.split('_')[0]; x = m
        if label in gone46:
            if 'Swap_' + label not in g46['meshes']: continue
            x = g46['meshes']['Swap_' + label]
        elif 'Shop_' + label in g45: x = g45['Shop_' + label]
        q = np.array(x['v'], float).reshape(-1, 4, 3) / 100; t = np.array(x['t'])[::2]; assert len(t) == len(q) and (t[:, 0] // 4 == np.arange(len(q))).all(), label
        a, b, c = (np.take_along_axis(q, (t[:, i] % 4)[:, None, None], 1)[:, 0] for i in range(3)); n = np.cross(c - a, b - a); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        i = len(labels); labels.append(label); roles.append(role); fs.append(int(f)); Q.append(q); UV.append(np.array(x['uv'], float).reshape(-1, 4, 2)); N.append(n); TR.append(np.full(len(q), i)); XT.append(np.array(x.get('uv1', [[0, 0]] * len(q) * 4), float).reshape(-1, 4, 2))
Q, UV, N, LB, U1 = np.vstack(Q), np.vstack(UV), np.vstack(N), np.concatenate(TR), np.vstack(XT); Q0 = Q.copy(); NQ = len(Q); role_of = np.array(roles)[LB]; say('quads', NQ, 'meshes', len(labels), 'triangles', 2 * NQ)

# ---- walls: kit wall -> shell edge
W = np.array(walls); WF, WM, WU, WH, WN = W[:, 0], W[:, 1:3], W[:, 3:5], W[:, 5] - .6, W[:, 6:8]; NW = len(W)
ed = []
for b, s in enumerate(shells):
    r = np.array(s['outline'], float); r = r[:-1] if np.allclose(r[0], r[-1]) else r
    if ((r[:, 0] * np.roll(r[:, 1], -1)) - np.roll(r[:, 0], -1) * r[:, 1]).sum() < 0: r = r[::-1]
    for i in range(len(r)): ed.append((b, i, *r[i], *r[(i + 1) % len(r)], s['roof']))
ed = np.array(ed); em = (ed[:, 2:4] + ed[:, 4:6]) / 2; el = np.hypot(*(ed[:, 4:6] - ed[:, 2:4]).T); eu = (ed[:, 4:6] - ed[:, 2:4]) / np.maximum(el, 1e-6)[:, None]; et = cKDTree(em); WB = np.full(NW, -1); WE = np.full(NW, -1)
for i, js in enumerate(et.query_ball_point(WM, .06)):
    js = [j for j in js if eu[j] @ WU[i] > .999 and abs(el[j] / 2 - WH[i]) < .06]
    if js: j = min(js, key=lambda j: np.hypot(*(em[j] - WM[i]))); WB[i], WE[i] = ed[j, 0], ed[j, 1]
roads = [(r['street'], np.asarray(r['pts'], float)[:, :2] / 100) for r in load(ROOT / 'Content/Yaletown/Data/downtown.json')['lanes']]
prof = ROOT / 'Tools/Yaletown/profiles.json'; roads += [(p['street'], np.asarray(p['xyz'], float)[:, :2]) for p in load(prof)['profiles']] if prof.exists() else []
def dense(p): s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; x = np.arange(0, s[-1] + 2, 2.); return np.c_[np.interp(x, s, p[:, 0]), np.interp(x, s, p[:, 1])]
quiet = cKDTree(np.vstack([dense(p) for s, p in roads if s.split()[0] in ('Mainland', 'Hamilton')])); lanes = cKDTree(np.vstack([dense(p) for s, p in roads])); say('Mainland/Hamilton points', len(quiet.data), 'profiles', prof.exists())
def protected(m, n):
    d, j = quiet.query(m); box = (-175 <= m[0] <= 255) and (-285 <= m[1] <= 85); return box or (d < 34 and (quiet.data[j] - m) @ n > .3 * d)
PROT = np.array([WB[i] < 0 or protected(WM[i], WN[i]) for i in range(NW)]); say('kit walls', NW, 'on shells', int((WB >= 0).sum()), 'on inner Yaletown boxes', int((WB < 0).sum()), 'left alone', int(PROT.sum()))

# ---- quads -> solid pieces. A box is 5 quads: front, left, right, top, bottom. Boxes on a chunk line are split over two meshes, joined here by shared corners
el_id = np.full(NQ, -1); ne = 0; lefts = defaultdict(list)
for L in range(len(labels)):
    ix = np.flatnonzero(LB == L); r = roles[L]
    if is_canopy(r) and r != 'CanopyCrimson' or r.startswith(('Signs', 'Interior', 'Rainbow')): el_id[ix] = ne + np.arange(len(ix)); ne += len(ix); continue
    nz = N[ix, 2]; k = len(ix); ok = np.zeros(k, bool)
    if k >= 5: j = np.arange(k - 4); ok[j] = (np.abs(nz[j]) < .1) & (np.abs(nz[j + 1]) < .1) & (np.abs(nz[j + 2]) < .1) & (nz[j + 3] > .9) & (nz[j + 4] < -.9) & (np.linalg.norm(Q[ix[j], 0] - Q[ix[j + 1], 1], axis=1) < .003)
    i = 0
    while i < k:
        if ok[i]: el_id[ix[i:i + 5]] = ne; ne += 1; i += 5
        elif r == 'CanopyCrimson': el_id[ix[i]] = ne; ne += 1; i += 1
        else: lefts[fs[L], r].append(ix[i]); i += 1
split = odd = 0
for ix in lefts.values():
    ix = np.array(ix); v = np.round(Q[ix].reshape(-1, 3) * 1000).astype(int); _, inv = np.unique(v, axis=0, return_inverse=True); n = len(ix); a = sp.coo_matrix((np.ones(4 * n), (np.repeat(np.arange(n), 4), inv.ravel())), shape=(n, inv.max() + 1)).tocsr(); _, lab = connected_components(a @ a.T); inv = inv.reshape(n, 4)
    for c in np.unique(lab):
        q = list(np.flatnonzero(lab == c))
        while q:
            pick = q if len(q) == 5 else next(([q[0], *o] for o in itertools.combinations(q[1:], 4) if len(np.unique(inv[[q[0], *o]])) == 8), None)
            if pick is None: odd += 1; pick = [q[0]]
            el_id[ix[pick]] = ne; ne += 1; split += 1; q = [x for x in q if x not in pick]
assert (el_id >= 0).all(); say('pieces', ne, 'joined over chunk lines', split, 'unmatched', odd)
order = np.argsort(el_id, kind='stable'); start = np.searchsorted(el_id[order], np.arange(ne)); cnt = np.bincount(el_id, minlength=ne); erole = role_of[order[start]]; ef = np.array(fs)[LB[order[start]]]
centre = np.add.reduceat(Q[order].mean(1), start) / cnt[:, None]; first = order[start]; five = cnt == 5

# ---- pieces -> wall. Sample points along the walls, then test the nearest ones
sm = np.concatenate([np.full(int(2 * WH[i]) + 2, i) for i in range(NW)]); st = np.concatenate([np.linspace(-WH[i], WH[i], int(2 * WH[i]) + 2) for i in range(NW)]); wt = cKDTree(WM[sm] + st[:, None] * WU[sm])
def match(corners, f=None):
    """corners (n,k,3) -> wall"""
    n = len(corners); c = corners.mean(1)[:, :2]; best = np.full(n, 1e9); w_ = np.full(n, -1); jj = wt.query(c, k=48)[1]
    for k in range(48):
        w = sm[jj[:, k]]; r = corners[..., :2] - WM[w][:, None]; s = (r * WU[w][:, None]).sum(2); o = (r * WN[w][:, None]).sum(2); s0, s1, o0, o1 = s.min(1), s.max(1), o.min(1), o.max(1); over = np.maximum(np.maximum(s1, -s0) - WH[w], 0)
        # a real piece is square to its wall: its corners share s and distance values
        skew = np.minimum(np.abs(s - s0[:, None]), np.abs(s - s1[:, None])).max(1) + np.minimum(np.abs(o - o0[:, None]), np.abs(o - o1[:, None])).max(1)
        ok = (skew < .012) & (o0 > -.03) & (o1 < 3.2) & (over < .13) & ((WF[w] == f) if f is not None else True); sc = np.where(ok, o0 + 20 * over + 5 * skew, 1e9); u = sc < best - 1e-6; best[u] = sc[u]; w_[u] = w[u]
    return w_
def frame(corners, w): r = corners[..., :2] - WM[w][:, None]; s = (r * WU[w][:, None]).sum(2) + WH[w][:, None]; o = (r * WN[w][:, None]).sum(2); return np.c_[s.min(1), s.max(1), o.min(1), o.max(1), corners[..., 2].min(1), corners[..., 2].max(1)]
idx5 = order[start[five][:, None] + np.arange(5)]; allq = Q[idx5].reshape(-1, 20, 3); EW = np.full(ne, -1); R = np.zeros((ne, 6)); m5 = match(allq, ef[five]); EW[five] = m5; m1 = match(Q[first[~five]], ef[~five]); EW[~five] = m1
ok5, ok1 = np.flatnonzero(five)[m5 >= 0], np.flatnonzero(~five)[m1 >= 0]; R[ok5] = frame(allq[m5 >= 0], EW[ok5]); R[ok1] = frame(Q[first[ok1]], EW[ok1]); say('pieces without a wall (kept as they are)', dict(Counter(erole[EW < 0])))
S0, S1, D0, D1, Z0, Z1 = R.T; near = lambda a, b, t=.012: np.abs(a - b) < t; on = EW >= 0

# ---- bays: the ground-floor posts give local ground and fascia height
post = on & five & near(D0, 0) & near(D1, .22) & (Z1 - Z0 > 3.55) & np.isin(erole, list(STONE | WOOD)); bays = {}; BI = np.full(ne, -1); GZ = np.full(ne, np.nan); TG = np.full(ne, np.nan); pw = defaultdict(list)
for e in np.flatnonzero(post): pw[EW[e]].append(e)
fixed = 0; by_wall = defaultdict(list); [by_wall[w].append(e) for e, w in enumerate(EW) if w >= 0]
for w, es in by_wall.items():
    es = np.array(es); p = sorted(pw.get(w, []), key=lambda e: S0[e])
    if not p: continue
    n = max(1, len(p) - 1); step = 2 * WH[w] / n
    if len(p) != n + 1 or not all(near(S0[p[i]], i * step, .03) for i in range(n)):      # two walls that overlap: a post may sit on the other one
        n, step = 1, 2 * WH[w]; p = [e for e in p if S0[e] < .03 or S1[e] > step - .03]; fixed += 1; assert p, w
        p = [p[0], p[-1]]
    gz = np.array([Z0[e] + .35 for e in p[:n]]); tg = np.array([Z1[e] - .18 for e in p[:n]]); bays[w] = (n, step, gz, tg); i = np.clip(((S0[es] + S1[es]) / 2 / step).astype(int), 0, n - 1); BI[es] = i; GZ[es] = gz[i]; TG[es] = tg[i]
say('walls with bays', len(bays), 'without', len(set(by_wall) - set(bays)), 'overlapping', fixed)
live = on & ~PROT[EW] & (BI >= 0); H = Z1 - Z0; A = S1 - S0

# ---- what each piece is
kind = np.full(ne, '', object); sign_q = np.char.startswith(erole.astype(str), 'Signs'); canq = np.array([is_canopy(r) for r in erole]) & ~five
blade = live & (D1 > 1.2) & (H > 1.55) & (Z0 > TG + .2) & (A < .2); kind[blade] = 'blade'
upper = live & ~blade & ~sign_q & (Z0 > TG + .15); kind[upper] = 'upper'
head = live & near(D1, .42) & near(H, .5, .02) & five & (Z0 > TG - .2); kind[head] = 'portal head'
ppost = live & near(D1, .36) & near(D0, 0) & five & (H > 3); kind[ppost] = 'portal post'
extra = {}
for e in np.flatnonzero(head): extra[EW[e], BI[e]] = Z0[e] + .16 - TG[e]
can = {}; CP = {}; twin = 0
for e in np.flatnonzero(canq & live): can.setdefault((EW[e], BI[e]), []).append(e)
for k, es in can.items():
    n_, step_ = bays[k[0]][:2]; es = sorted([e for e in es if near(S0[e], k[1] * step_ + .06, .02) and near(S1[e], (k[1] + 1) * step_ - .06, .02)], key=lambda e: -Z1[e])
    if len(es) != 2: twin += 1; continue                                        # overlapping walls: left in shape, coloured only
    a = es[0]; q = Q[first[a]]; r = (q[:, :2] - WM[k[0]]) @ WN[k[0]]; CP[k] = dict(top=es[0], bot=es[1], s0=S0[a], s1=S1[a], cd=D1[a] - .2, zw=q[r < .3, 2].mean(), zt=q[r > .3, 2].mean(), parts=defaultdict(list)); kind[es] = 'canopy'
GLOW = lambda r: not tintable(r) and not r.startswith(('Signs', 'Interior', 'Shrub', 'Bloom', 'Market', 'Rainbow', 'HeaterGlow'))
for e in np.flatnonzero(live & (kind == '') & five):
    c = CP.get((EW[e], BI[e])); part = None
    if not c: continue
    cd = c['cd']
    if GLOW(erole[e]):
        if near(D0[e], .2 + .45 * cd, .02) and near(D1[e], .2 + .65 * cd, .02) and A[e] > 1: part = 'hem'
        elif near(D0[e], .14 + cd, .02) and near(A[e], .11, .02) and Z1[e] < c['zt']: part = 'bulb'
    elif tintable(erole[e]):
        if near(D0[e], .12 + cd, .02) and near(D1[e], .23 + cd, .02) and near(S0[e], c['s0'], .02): part = 'lip'
        elif near(D1[e], .2 + .85 * cd, .02) and near(A[e], .05): part = 'rod'
        elif near(D1[e], .36 + cd, .02) and near(D0[e], .22, .02) and near(A[e], .06): part = 'rafter'
        elif near(D1[e], .24 + cd, .02) and near(D0[e], .18 + cd, .02): part = 'plaque'
    if part: kind[e] = part; c['parts'][part].append(e)
say('canopies', len(CP), 'on overlapping walls, not reshaped', twin, dict(Counter(kind[live]))); assert all(len(c['parts']['lip']) == 1 for c in CP.values())

# ---- what hangs on each canopy: signs, cloth bands, long boards
def centres(k): m = g46['meshes'][k]; return np.array(m['v'], float)[np.array(m['t'])].mean(1) / 100
att = {n: np.vstack([centres(k) for k in g46['meshes'] if k.startswith(n + '_')]) for n in ('Valance', 'ShopSign', 'Marquee')}; att['KitSign'] = centre[sign_q]; atp = np.vstack(list(att.values())); atn = np.concatenate([[k] * len(v) for k, v in att.items()]); at = cKDTree(atp[:, :2]); hang = Counter()
for (w, i), c in CP.items():
    m = WM[w] + WU[w] * ((c['s0'] + c['s1']) / 2 - WH[w]) + WN[w] * (.2 + c['cd']); c['att'] = set(); half = (c['s1'] - c['s0']) / 2; c['span'] = [9e9, -9e9]
    for j in at.query_ball_point(m, half + 5):
        d = atp[j, :2] - m; s, o, z = d @ WU[w], d @ WN[w], atp[j, 2] - c['zt']; far = atn[j] == 'Marquee'
        if abs(s) < half + (4.1 if far else .05) and -.12 < o < (.6 if far else .12) and abs(z) < .95:
            c['att'].add(atn[j])
            if not far: c['span'] = [min(c['span'][0], s), max(c['span'][1], s)]
    c['fix'] = bool(c['att']) or bool(c['parts']['plaque']); hang.update(c['att'] or ['nothing'])
say('canopies carrying', dict(hang), 'free', sum(not c['fix'] for c in CP.values()))

# ---- choices per building
fract = lambda b, k: (B[b]['seed'] * k * 97.13 + b * .6180339) % 1; mix = lambda a, b, t: [x + (y - x) * t for x, y in zip(a, b)]; lum = lambda c: .3 * c[0] + .59 * c[1] + .11 * c[2]
CLOTH = {'wine': (.42, .13, .16), 'forest': (.13, .29, .21), 'navy': (.13, .20, .33), 'cream': (.80, .75, .63), 'charcoal': (.19, .20, .21), 'rust': (.60, .29, .16), 'teal': (.12, .36, .37), 'mustard': (.72, .54, .21), 'sage': (.47, .54, .42), 'plum': (.33, .19, .31), 'slate': (.36, .42, .47), 'brick': (.52, .21, .17)}
kb = sorted({int(WB[w]) for w in bays if not PROT[w]}); wends = np.vstack([WM - WU * WH[:, None], WM + WU * WH[:, None]]); wtree = cKDTree(wends); adj = defaultdict(set); edge = {}
for w in range(NW):
    for end in (0, 1):
        for j in wtree.query_ball_point(wends[w + end * NW], 1.2):
            v = j % NW
            if WB[v] != WB[w] and WU[v] @ WU[w] > .9 and (j // NW) != end: edge[w, end] = v; adj[int(WB[w])].add(int(WB[v])); adj[int(WB[v])].add(int(WB[w]))
for b in kb: adj[b] |= set(B[b]['neighbours'])
MODE, CLO, FIN = {}, {}, {}; perb = defaultdict(list); [perb[int(WB[k[0]])].append(k) for k in CP]
for b in [*kb, *sorted(set(range(len(B))) - set(kb))]:
    y = B[b]['type']; soft = y in (0, 1, 3, 4, 10, 11); free = perb[b] and not any(CP[k]['fix'] for k in perb[b])
    wt_ = dict(flat=.18, awning=.27, barrel=.15, alternate=.20, stagger=.10, step=.10) if soft else dict(flat=.34, awning=.10, barrel=.04, alternate=.26, stagger=.13, step=.13)
    if free: wt_ = dict(flat=.15, short=.2, high=.15, low=.15, none=.35)
    R_ = np.random.default_rng(int(B[b]['seed'] * 1e6) + b); MODE[b] = min(wt_, key=lambda m: -math.log(R_.random()) / wt_[m] * (3 if any(MODE.get(a) == m for a in adj[b]) else 1))
    CLO[b] = max(CLOTH, key=lambda c: R_.random() - sum(CLO.get(a) == c for a in adj[b])); FIN[b] = int(R_.integers(4))
def look(b):
    r = B[b]; tint, trim, wall = r['tint'], r['trim'], r['wall']; d = {}
    if wall in (14, 15): wall = 7; tint = mix(trim, (.62, .62, .60), .55)                      # glass towers stand on a concrete base
    stone = wall <= 6; paint = wall == 11
    d['main'] = (tint, wall, .4 if wall in (6, 12, 13) else .82, .35 if wall in (12, 13) else 0)
    a = mix(trim, (.66, .63, .57), .45) if stone else mix(trim, (.60, .60, .58), .35); a = mix(a, tint, .12)
    if abs(lum(a) - lum(tint)) < .10: a = mix(a, (.86, .84, .78) if lum(tint) < .55 else (.24, .24, .24), .35)
    d['accent'] = (a, -1 if paint else 4 if stone else 7, .75, 0)
    f = FIN[b]; base = [(.11, .115, .12), (.24, .18, .13), (.56, .58, .60), trim][f]; d['metal'] = (mix(base, trim, .22), -1, (.42, .38, .34, .5)[f], (.6, .75, .8, .05)[f])
    c = CLOTH[CLO[b]]; soft = MODE.get(b) in ('awning', 'barrel'); d['cloth'] = (mix(c, trim, .18), -1, .85 if soft else .45, 0 if soft else .25); d['wood'] = (mix((.46, .31, .19), trim, .12), -1, .7, 0)
    d['dark'] = ((.045, .047, .05), -1, .6, 0); d['glass'] = (mix(r['glass'], (.05, .06, .07), .85), -1, .12, .3); d['white'] = ((.86, .85, .80), -1, .5, 0); d['trim'] = (trim, -1, .5, 0); d['yellow'] = ((.80, .60, .10), -1, .55, 0); d['blue'] = ((.10, .24, .52), -1, .45, 0); d['door'] = (mix(c, trim, .30), -1, .45, 0); return d

# ---- edits
keep = np.ones(NQ, bool); why = np.full(NQ, '', object); new = defaultdict(list); quads = lambda e: order[start[e]:start[e] + cnt[e]]
def kill(e, r): keep[quads(e)] = False; why[quads(e)] = r
def remap(e, s=None, d=None, z=None):
    """Moves a box: each argument is (low, high). UVs keep their scale."""
    w = EW[e]; q = quads(e); p = Q[q]; r = p[..., :2] - WM[w]; S, O, Zv = r @ WU[w] + WH[w], r @ WN[w], p[..., 2]
    f = lambda x, a, b, t: x if t is None else np.where(np.abs(x - a) <= np.abs(x - b), t[0], t[1]); S2, O2, Z2 = f(S, S0[e], S1[e], s), f(O, D0[e], D1[e], d), f(Zv, Z0[e], Z1[e], z)
    for k, qi in enumerate(q):
        for ax, (old, nw) in enumerate(((S[k], S2[k]), (O[k], O2[k]), (Zv[k], Z2[k]))):
            a, b = np.ptp(old), np.ptp(nw)
            if a > .004 and abs(a - b) > .002: UV[qi][:, 1 if ax == 2 or (ax == 1 and abs(N[qi][2]) > .5) else 0] *= b / a
    Q[q, :, :2] = WM[w] + (S2 - WH[w])[..., None] * WU[w] + O2[..., None] * WN[w]; Q[q, :, 2] = Z2; why[q] = 'changed'
for e in np.flatnonzero(kind == 'upper'): kill(e, 'upper storey')
# tall neon blades on Granville: the first of each building stays, Chinatown keeps all
tall = live & sign_q & (H > 1.55) & (Z0 > TG + .2); seen = {}; tallb = 0
for e in sorted(np.flatnonzero((blade | tall) & (ef == 34)), key=lambda e: (EW[e], BI[e])):
    k = (EW[e], BI[e])
    if seen.setdefault(WB[EW[e]], k) != k: kill(e, 'extra neon blade'); tallb += 1
for e in np.flatnonzero(kind == 'portal head'): (extra[EW[e], BI[e]] > .03) and remap(e, z=(TG[e] - .16, TG[e] + .34))
for e in np.flatnonzero(kind == 'portal post'): (extra.get((EW[e], BI[e]), 0) > .03) and remap(e, z=(Z0[e], TG[e] + .28))
crop = {k: bays[k[0]][3][k[1]] - .48 for k, x in extra.items() if x > .03}
def cut_top(q, uv, zt):
    """Lowers the top of a window panel and cuts its picture instead of squashing it."""
    lo, hi = q[:, 2].min(), q[:, 2].max(); top = q[:, 2] > (lo + hi) / 2; uv[top, 1] += (uv[~top, 1].mean() - uv[top, 1].mean()) * (hi - zt) / (hi - lo)
    q[top, 2] = zt
for e in np.flatnonzero(live & np.char.startswith(erole.astype(str), 'Interior')):
    zt = crop.get((EW[e], BI[e]))
    if zt is not None and Z1[e] > zt + .02: cut_top(Q[first[e]], UV[first[e]], zt); why[first[e]] = 'changed'
rooms = {}; nroom = 0
for key, m in g46['meshes'].items():
    if not key.startswith('ShopRoom'): continue
    # a window on a chunk line has one triangle in each of two meshes, so windows are found by shared corners
    v, uv, t = np.array(m['v'], float) / 100, np.array(m['uv'], float), np.array(m['t']); lab = connected_components(sp.coo_matrix((np.ones(2 * len(t)), (np.r_[t[:, 0], t[:, 0]], np.r_[t[:, 1], t[:, 2]])), shape=(len(v),) * 2))[1]; groups = [np.flatnonzero(lab == c) for c in range(lab.max() + 1)]; q = np.array([v[[*g, g[-1]][:4]] for g in groups]); w = match(q); r = frame(q, np.maximum(w, 0)); hit = 0
    for i, g in enumerate(groups):
        if w[i] < 0 or w[i] not in bays: continue
        n, step, _, _ = bays[w[i]]; zt = crop.get((w[i], int(np.clip((r[i, 0] + r[i, 1]) / 2 / step, 0, n - 1))))
        if zt is not None and r[i, 5] > zt + .02: x, y = v[g], uv[g]; cut_top(x, y, zt); v[g], uv[g] = x, y; hit += 1
    if hit: rooms[key] = dict(m, v=(v * 100).round(1).tolist(), uv=uv.round(4).tolist()); nroom += hit
say('double-height entrances lowered', len(crop), 'geo46 rooms cropped', nroom, 'extra neon blade pieces', tallb)

UVQ = [(0, 0), (1, 0), (1, 1), (0, 1)]
def put(lab, b, part, w, pts, n, uv=UVQ):
    """Quad in wall frame (s, d, z), facing n = (s, d, z)."""
    p = np.array(pts, float); xy = WM[w] + (p[:, :1] - WH[w]) * WU[w] + p[:, 1:2] * WN[w]; m = np.r_[n[0] * WU[w] + n[1] * WN[w], n[2]]; new[lab].append((np.c_[xy, p[:, 2]], m / np.linalg.norm(m), np.array(uv, float), b, part))
cut_at = set()
def runs():
    """Continuous canopy runs: slabs whose ends nearly touch and line up in height."""
    ks = [k for k in CP if not CP[k].get('off')]; P = []; own = []
    for k in ks:
        c = CP[k]; w = k[0]
        for s in (c['s0'], c['s1']): P.append([*(WM[w] + WU[w] * (s - WH[w]) + WN[w] * (.2 + c['cd'])), c['zt']]); own.append(k)
    P = np.array(P); par = {k: k for k in ks}
    def find(k):
        while par[k] != k: k = par[k]
        return k
    for i, j in cKDTree(P[:, :2]).query_pairs(.20):
        a, b = own[i], own[j]
        if a != b and i % 2 != j % 2 and WU[a[0]] @ WU[b[0]] > .95 and abs(P[i, 2] - P[j, 2]) < .20: par[find(a)] = find(b)
        if a != b and i % 2 != j % 2 and WB[a[0]] != WB[b[0]]: cut_at.update(((a, i % 2), (b, j % 2)))
    g = defaultdict(set); [g[find(k)].add(int(WB[k[0]])) for k in ks]; return Counter(len(x) for x in g.values())
before = runs(); modes = Counter()
for k, c in CP.items():
    w, i = k; b = int(WB[w]); n, step, gz, tg = bays[w]; m = MODE[b]; top, bot = c['top'], c['bot']; lab = labels[LB[first[top]]]; P = c['parts']; cd, zw, zt = c['cd'], c['zw'], c['zt']; s0, s1 = c['s0'], c['s1']; dz = 0
    if m == 'none' or (m == 'alternate' and not c['fix'] and n > 1):
        for e in [top, bot] + P['lip'] + P['hem'] + P['bulb'] + P['rod'] + P['rafter']: kill(e, 'canopy removed')
        c['off'] = True; modes['removed'] += 1
for k, c in CP.items():
    if c.get('off'): continue
    w, i = k; b = int(WB[w]); n, step, gz, tg = bays[w]; m = MODE[b]; top, bot = c['top'], c['bot']; lab = labels[LB[first[top]]]; P = c['parts']; cd, zw, zt = c['cd'], c['zw'], c['zt']; s0, s1 = c['s0'], c['s1']; dz = 0
    shape = m if m in ('awning', 'barrel') else 'flat'; modes[m] += 1; e0, e1 = (k, 0) in cut_at or (i == 0 and (w, 0) in edge), (k, 1) in cut_at or (i == n - 1 and (w, 1) in edge); joined = lambda j: (w, j) in CP and not CP[w, j].get('off')
    if m == 'flat':                                                             # one long slab per building ...
        if joined(i - 1): s0 = i * step
        if joined(i + 1): s1 = (i + 1) * step
    if not c['fix']: m = dict(stagger='short', step='high').get(m, m)            # unloaded bays step back or up
    a_, b_ = c['s0'], c['s1']; mid = (a_ + b_) / 2; lo_, hi_ = (mid + c['span'][0], mid + c['span'][1]) if c['fix'] and c['span'][1] > -9 else (9e9, -9e9)
    if e0: s0 = min(i * step + .125, max(a_, lo_ + .05))                        # ... that stops short of the next one
    if e1: s1 = max((i + 1) * step - .125, min(b_, hi_ - .05))
    if m == 'short': cd = max(.62, cd * .62)
    if m in ('high', 'low'): dz = .15 if m == 'high' else -.12 if zt - .24 - .12 - gz[i] > 2.65 else 0
    zw += dz; zt += dz; tip = .2 + cd; c.update(s0=s0, s1=s1, cd=cd, zw=zw, zt=zt); remap(P['lip'][0], s=(s0, s1), d=(tip - .08, tip + .03), z=(zt - .24, zt + .04)); kill(top, 'canopy reshaped'); kill(bot, 'canopy reshaped')
    if shape == 'flat': prof = [(.2, zw), (tip, zt)]; thick = .08
    elif shape == 'awning': prof = [(.2, max(zw, min(zw + .30, tg[i] - .02))), (tip, zt + .03)]; thick = .03
    else: hz = max(.2, min(zw + .32, tg[i]) - zt); prof = [(.2 + cd * math.sin(a), zt + hz * math.cos(a)) for a in np.linspace(0, math.pi / 2, 5)]; thick = .03
    L_ = (s1 - s0) / 2; back = thick if shape == 'barrel' else 0; uvs = [(0, 0), (L_, 0), (L_, .5), (0, .5)]
    for (da, za), (db, zb) in zip(prof, prof[1:]):
        nr = (0, za - zb, db - da); put(lab, b, 'cloth', w, [(s0, da, za), (s1, da, za), (s1, db, zb), (s0, db, zb)], nr, uvs); ua, ub = max(.2, da - back), db - back
        put(lab, b, 'cloth', w, [(s0, ub, zb - thick), (s1, ub, zb - thick), (s1, ua, za - thick), (s0, ua, za - thick)], [-x for x in nr], uvs)
        for s, sg in ((s0, -1), (s1, 1)):                                       # closed ends, seen from both sides
            if shape == 'flat' and joined(i + sg): continue
            la, lb = (za - thick, zb - thick) if shape == 'flat' else (zt - .20,) * 2
            for g in (1, -1): x = s if g > 0 else s - .004 * sg; put(lab, b, 'cloth', w, [(x, da, la), (x, db, lb), (x, db, zb), (x, da, za)], (g * sg, 0, 0), [(0, .3), (.7, .3), (.7, 0), (0, 0)])
    for e in P['hem']:
        a, d_ = .2 + cd * .45, .2 + cd * .65; und = np.interp(d_, [p[0] for p in prof], [p[1] for p in prof]) - thick
        if shape != 'flat' or dz or m == 'short': remap(e, d=(a, d_), z=(und - .09, und - .01) if shape != 'flat' else (Z0[e] + dz, Z1[e] + dz))
    for e in P['bulb']: (dz or m == 'short') and remap(e, d=(tip - .06, tip + .05), z=(Z0[e] + dz, Z1[e] + dz))
    for e in P['rafter']: kill(e, 'canopy reshaped') if shape != 'flat' else (dz or m == 'short') and remap(e, d=(.22, .22 + cd + .14), z=(Z0[e] + dz, Z1[e] + dz))
    for e in P['rod']:
        if shape != 'flat': kill(e, 'canopy reshaped'); continue
        # stays run from the wall down to the front edge instead of floating level
        q = quads(e); o = (Q[q][..., :2] - WM[w]) @ WN[w]; t = np.clip((o - .2) / (D1[e] - .2), 0, 1); up = np.abs(Q[q][..., 2] - Z1[e]) < .02; za, zb = max(zw + .16, min(tg[i] + .10, zw + .44)), zt + .05
        Q[q, :, :2] += (.2 + t * cd * .92 - o)[..., None] * WN[w]; Q[q, :, 2] = za + (zb - za) * t + np.where(up, .025, -.025); why[q] = 'changed'
after = runs(); say('canopy result', dict(modes)); say('continuous canopies by number of buildings: before', dict(sorted(before.items())), 'after', dict(sorted(after.items())))
# every sign, band or board that had a canopy edge still has it, in the same place
lost = 0
for k, c in CP.items():
    if not c['fix']: continue
    o = c['top']; mid = (S0[o] + S1[o]) / 2; lost += bool(c.get('off')) or abs(c['cd'] - (D1[o] - .2)) > .001 or abs(c['zt'] - Q0[first[o]][:, 2].min()) > .001 or (c['span'][1] > -9 and (mid + c['span'][0] < c['s0'] - .06 or mid + c['span'][1] > c['s1'] + .06))
assert lost == 0, lost

# ---- new ground floors for plain walls without a kit: garden walls and front doors, loading doors, parkade entrances
exec((HERE / 'geo_street_new.py').read_text(encoding='utf8')) if (HERE / 'geo_street_new.py').exists() else None

# ---- colours and output
LOOK = {b: look(b) for b in {*kb, *(x[3] for v in new.values() for x in v)}}
out, swap, drop, add, mat = {}, {}, [], {}, {}; EB = np.where(live, WB[EW], -1); part = np.full(ne, 'metal', object); top_band = live & near(D1, .24) & near(D0, 0) & near(H, .34, .02)
for e in np.flatnonzero(live): r = erole[e]; part[e] = 'main' if post[e] or top_band[e] else 'wood' if r in WOOD else 'accent' if r in STONE else 'cloth' if is_canopy(r) else 'metal'
STATS = Counter(); tris = [0, 0, 0]
def pack(V, NN, U):
    V = np.asarray(V); g = np.cross(V[:, 2] - V[:, 0], V[:, 1] - V[:, 0]); flip = (g * NN).sum(1) < 0; t = np.arange(len(V))[:, None, None] * 4 + np.where(flip[:, None, None], [[0, 2, 1], [0, 3, 2]], [[0, 1, 2], [0, 2, 3]])
    return dict(v=(V.reshape(-1, 3) * 100).round(1).tolist(), t=t.reshape(-1, 3).tolist(), n=np.repeat(NN, 4, 0).round(3).tolist(), uv=U.reshape(-1, 2).round(4).tolist())
def dress(d, bs, parts):
    c, w, r, m = zip(*(LOOK[int(b)][p] for b, p in zip(bs, parts))); n = len(bs); rep = lambda x: np.repeat(np.array(x, float).round(3), 4, 0).tolist()
    d.update(uv1=rep(np.c_[r, m]), uv2=rep(np.c_[np.zeros(n), bs]), uv3=rep(np.c_[w, np.zeros(n)]), col=rep(np.c_[np.array(c), np.ones(n)])); return d
def arr(nw): return np.array([x[0] for x in nw]).reshape(-1, 4, 3), np.array([x[1] for x in nw]).reshape(-1, 3), np.array([x[2] for x in nw]).reshape(-1, 4, 2)
qlive = live[el_id]; edited = why != ''
for L, label in enumerate(labels):
    ix = np.flatnonzero(LB == L); r = roles[L]; tris[0] += 2 * len(ix); k = ix[keep[ix]]; nn = N[k].copy(); e_ = why[k] == 'changed'
    g = np.cross(Q[k, 2] - Q[k, 0], Q[k, 1] - Q[k, 0]); g /= np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]; nn[e_] = (g * np.where((g * nn).sum(1) < 0, -1, 1)[:, None])[e_]      # normals follow any edit
    if tintable(r):
        q, h = qlive[k], ~qlive[k]; V, NN, U = arr(new.get(label, [])); nw = new.get(label, [])
        if not qlive[ix].any(): tris[1] += 2 * len(k); STATS['mesh untouched'] += 1; continue
        if q.any() or nw:
            key = f'Street_{label}'; out[key] = dress(pack(np.concatenate([Q[k[q]], V]), np.concatenate([nn[q], NN]), np.concatenate([UV[k[q]], U])), [*EB[el_id[k[q]]], *(x[3] for x in nw)], [*part[el_id[k[q]]], *(x[4] for x in nw)]); swap[label] = key; mat[key] = 'tint'; tris[1] += 2 * (q.sum() + len(nw))
        else: drop.append(label)
        if h.any(): kk = f'StreetKeep_{label}'; out[kk] = pack(Q[k[h]], nn[h], UV[k[h]]); add[kk] = dict(like=label); mat[kk] = 'original'; tris[1] += 2 * h.sum()
        continue
    tris[1] += 2 * len(k)
    if not edited[ix].any(): STATS['mesh untouched'] += 1; continue
    if not len(k): drop.append(label); continue
    key = f'Street_{label}'; out[key] = pack(Q[k], nn, UV[k]); swap[label] = key; mat[key] = 'original'
    if r.startswith('Interior'): out[key]['uv1'] = U1[k].reshape(-1, 2).tolist()
for key, m in rooms.items(): out['Street_Gfx46_' + key] = m; swap['Gfx46_' + key] = 'Street_Gfx46_' + key; mat['Street_Gfx46_' + key] = 'original'
for role in [x for x in new if x.startswith('StreetNew_')]:
    V, NN, U = arr(new[role]); ck = np.floor((V.mean(1)[:, :2] + [3000, 4800]) / 960).astype(int); tris[2] += 2 * len(V)
    for c in np.unique(ck, axis=0): k = np.flatnonzero((ck == c).all(1)); key = f'{role}_{c[0]}_{c[1]}'; out[key] = dress(pack(V[k], NN[k], U[k]), [new[role][i][3] for i in k], [new[role][i][4] for i in k]); add[key] = dict(like=None); mat[key] = 'tint'

# ---- how high the kit still stands on each wall
KT = {}
for e in np.flatnonzero(on & (WB[EW] >= 0) & ~sign_q & (D0 < .15)):
    q = quads(e); q = q[keep[q]]
    if len(q) and kind[e] != 'blade': k = (int(WB[EW[e]]), int(WE[EW[e]])); KT[k] = max(KT.get(k, -99), float(Q[q][..., 2].max()) - B[k[0]]['ground'])
(HERE / 'kit_top.json').write_text(json.dumps(dict(walls=[[b, e, round(h, 2)] for (b, e), h in sorted(KT.items())])))
pk = {(int(WB[w]), int(WE[w])) for w in range(NW) if PROT[w]}; free_t = [h for k, h in KT.items() if k not in pk]; say('kit_top walls', len(KT), 'height 5/50/95/100 % without the protected ones', np.percentile(free_t, [5, 50, 95, 100]).round(2).tolist())
loc = {(int(WB[w]), int(WE[w])): KT[int(WB[w]), int(WE[w])] + B[WB[w]]['ground'] - np.max(b_[2]) for w, b_ in bays.items() if not PROT[w] and (int(WB[w]), int(WE[w])) in KT}; say('the same above the highest pavement along the wall, 50/95/100 %', np.percentile(list(loc.values()), [50, 95, 100]).round(2).tolist(), 'walls whose pavement is over 2 m above the building ground', sum(np.max(b_[2]) - B[WB[w]]['ground'] > 2 for w, b_ in bays.items() if WB[w] >= 0))

# ---- self-checks
rs = Counter(why[~keep]); say('original triangles', tris[0], '= kept', 2 * int((keep & ~edited).sum()), '+ changed', 2 * int((keep & edited).sum()), '+ removed', {k: 2 * v for k, v in rs.items()}); assert NQ == keep.sum() + sum(rs.values())
bad = 0; zero = 0; unit = 0
for key, d in out.items():
    v, t, n = np.array(d['v']), np.array(d['t']), np.array(d['n']); g = np.cross(v[t[:, 2]] - v[t[:, 0]], v[t[:, 1]] - v[t[:, 0]]); a = np.linalg.norm(g, axis=1); dot = (g * n[t[:, 0]]).sum(1); zero += (a < .5).sum(); bad += ((dot < .7 * a) & (a > .5)).sum(); unit += (abs(np.linalg.norm(n, axis=1) - 1) > .01).sum(); assert t.max() < len(v) and all(len(d[x]) == len(v) for x in ('n', 'uv', 'uv1', 'uv2', 'uv3', 'col') if x in d), key
assert set(swap.values()) | set(add) == set(out) and not set(swap) & set(drop)
prot_ok = all(keep[quads(e)].all() and (why[quads(e)] == '').all() for e in np.flatnonzero(on & PROT[EW])); say('winding against normals', int(bad), 'thin triangles', int(zero), 'bad normals', int(unit), 'protected pieces untouched', prot_ok); assert bad == 0 and unit == 0 and prot_ok
say('triangles before', tris[0], 'after', tris[1], '+ new', tris[2], f'= {100 * (tris[1] + tris[2]) / tris[0] - 100:+.1f} %'); say('swap', len(swap), 'drop', drop, 'add', len(add), dict(STATS), 'tint meshes', sum(x == 'tint' for x in mat.values()))
txt = json.dumps(dict(meshes=out, swap=swap, drop=drop, add=add, material=mat, stats=dict(before=int(tris[0]), after=int(tris[1]), new=int(tris[2]), canopy_runs_before=dict(before), canopy_runs_after=dict(after), modes=dict(modes))), separators=(',', ':')).replace('.0,', ',').replace('.0]', ']'); (HERE / 'geo_street.json').write_text(txt); say('file', round(len(txt) / 1e6), 'MB'); say('done')
if '--render' in sys.argv: __import__('subprocess').run([sys.executable, str(HERE / 'geo_street_view.py')])
