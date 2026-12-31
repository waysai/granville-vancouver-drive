"""Round 1 skin: every wall and roof of the 1,985 generated buildings again, same shape, carrying its building identity.
Also filters the old repeated windows (Front_Rooms, Front_Trim, Gfx45 Facade/FarFacade) so only those on inner Yaletown stay.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/geo_skin.py
Writes geo_skin.json and Textures/T_Bld47.png (one column per building: tint, trim, glass, type data)."""
import json, sys, time
from pathlib import Path
import numpy as np, shapely as sh
from PIL import Image
from scipy.spatial import cKDTree
import os; R3 = (lambda v: '49' if v == '1' else v)(os.environ.get('VAR_R3', ''))      # round 3 inputs come from round3.py
HERE = Path(__file__).resolve().parent; GFX = HERE.parent; DT = GFX.parent / 'Downtown'
t0 = time.time(); load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); say = lambda *a: print(f'{time.time()-t0:5.1f}s', *a, flush=True)
shells = load(DT / 'shells.json'); B = load(HERE / f"buildings{R3 or '47'}.json")['buildings']; assert len(B) == len(shells) == 1985
district = load(DT / 'district.json'); kit = {}
if (HERE / f'kit_top{R3}.json').exists():
    for b, w, top in load(HERE / f'kit_top{R3}.json')['walls']: kit[b, w] = max(top, kit.get((b, w), 0))
FULL = {(b, w): (n, z) for b, w, n, z in load(HERE / f'kit_top{R3}.json').get('full', [])} if R3 else {}; say('kit walls', len(kit))
# ---- wall bottoms come from the old boxes, so the new skin covers them exactly
low = {}
for k in ('Stone', 'Slate'):
    v = np.asarray(district['extension'][k]['v'], 'f8')
    for x, y, z in v:
        q = (round(x), round(y)); low[q] = min(low.get(q, 1e9), z)
lk = np.array(list(low)); lz = np.array(list(low.values())); near = cKDTree(lk)
CH = 48000.0; out = {}; BLANK = {tuple(x) for x in load(HERE / 'blank49.json')} if R3 else set(); GONE = set(load(HERE / f'excluded{R3}.json'))
OFFICE = {2, 6, 7, 12}
bufs = dict(v=[], t=[], n=[], uv=[], uv1=[], uv2=[], uv3=[], uv4=[], col=[]); stats = dict(walls=0, party=0, roofs=0, skipped=0); segs = []; seg_n = []; seg_b = []


def add(P, tris, n, uv, wall, win, fh, bw, b, h, gh, tint, alpha):
    o = len(bufs['v']); k = len(P); bufs['v'] += P; bufs['t'] += [[o + i for i in t] for t in tris]; bufs['n'] += [n] * k; bufs['uv'] += uv
    bufs['uv1'] += [[wall, win]] * k; bufs['uv2'] += [[fh, bw]] * k; bufs['uv3'] += [[b['seed'], h]] * k; bufs['uv4'] += [[gh, b['b']]] * k; bufs['col'] += [[*tint, alpha]] * k


for i, (s, b) in enumerate(zip(shells, B)):
    if i in GONE: continue      # a landmark model stands here instead of the box
    ring = np.asarray(s['outline'], 'f8') * 100
    if np.allclose(ring[0], ring[-1]): ring = ring[:-1]
    if sh.Polygon(ring).exterior.is_ccw is False: ring = ring[::-1]
    d, j = near.query(np.round(ring)); assert d.max() < 3, (i, d.max())
    floor = lz[j].min(); roof = s['roof'] * 100; g = b['ground'] * 100; H = (roof - g) / 100; tint = b['tint']; gh = b['ground_h']; party = set(b['party'])
    for w in range(len(ring)):
        a, c = ring[w], ring[(w + 1) % len(ring)]; L = np.hypot(*(c - a))
        if L < 5: stats['skipped'] += 1; continue
        u = (c - a) / L; n = [u[1], -u[0], 0.]; m = L / 100; bays = max(1, round(m / b['bay_w'])); stats['walls'] += 1; segs.append((a, c)); seg_n.append(n[:2]); seg_b.append(i)
        win = b['win'] if (i, w) not in BLANK and w not in party and m > 2.4 and H > 4 else -1; stats['party'] += w in party
        top = kit.get((i, w), 0)
        # bands: under the ground line, behind a shopfront kit (windows only from far away, coded -(win + 2)), free wall
        z0 = floor; cuts = []; full = FULL.get((i, w))
        if win >= 0 and full:      # Building Kit windows stand here: painted ones only from far away (coded -(win + 22)), at the same spacing
            zt = min(roof, g + full[1] * 100); cuts = [(floor, zt, -(win + 2)), (zt, roof, -(win + 22))]; bays = full[0]
        elif win >= 0 and top > 0: zt = min(roof, g + top * 100); cuts = [(floor, zt, -(win + 2)), (zt, roof, win)]
        else: cuts = [(floor, roof, win)]
        for lo, hi, wn in cuts:
            if hi - lo < 1: continue
            P = [[*a, lo], [*a, hi], [*c, hi], [*c, lo]]; uv = [[0, (lo - g) / 100], [0, (hi - g) / 100], [m, (hi - g) / 100], [m, (lo - g) / 100]]
            add(P, [[0, 1, 2], [0, 2, 3]], n, uv, b['wall'], wn, b['floor_h'], m / bays, b, H, gh, tint, 1)
    poly = sh.Polygon(ring); stats['roofs'] += 1
    if not poly.is_valid: poly = sh.make_valid(poly)
    pts = []; tri = []
    for part in sh.get_parts(poly):
        if part.geom_type != 'Polygon': continue
        for t in sh.get_parts(sh.constrained_delaunay_triangles(part)):
            q = np.asarray(sh.orient_polygons(t, exterior_cw=True).exterior.coords)[:3]; k = len(pts); pts += [[x, y, roof] for x, y in q]; tri.append([k, k + 1, k + 2])
    grey = 0.34 + .30 * ((b['seed'] * 7.13) % 1); warm = .04 * ((b['seed'] * 3.7) % 1) - .01
    add(pts, tri, [0., 0., 1.], [[p[0] / 100, p[1] / 100] for p in pts], 8, -1, 3, 3, b, H, gh, [grey + warm, grey, grey - warm], 0)
A = {k: np.asarray(v) for k, v in bufs.items()}; say(stats, 'triangles', len(A['t']))
# visible side is where cross(p2-p0, p1-p0) points
p = A['v'][A['t']]; c = np.cross(p[:, 2] - p[:, 0], p[:, 1] - p[:, 0]); flip = (c * A['n'][A['t'][:, 0]]).sum(1) < 0; say('flipped', int(flip.sum())); A['t'][flip] = A['t'][flip][:, ::-1]
key = np.floor((p.mean(1)[:, :2] + [300000, 480000]) / CH).astype(int)
for k in np.unique(key, axis=0):
    t = A['t'][(key == k).all(1)]; used, inv = np.unique(t, return_inverse=True); d = {'t': inv.reshape(-1, 3).tolist()}
    for f, r in (('v', 1), ('n', 4), ('uv', 3), ('uv1', 0), ('uv2', 4), ('uv3', 4), ('uv4', 2), ('col', 3)): d[f] = np.round(A[f][used], r).tolist()
    out[f'Skin_{k[0]}_{k[1]}'] = d
say('chunks', len(out), 'largest', max(len(d['t']) for d in out.values()))
# ---- old windows: keep only what is not on a generated building
S = np.array(segs); N = np.array(seg_n); tree = sh.STRtree([sh.LineString(x) for x in S])


def on_shell(C, n):
    """True for quads lying within 45 cm of a generated wall that faces the same way."""
    pt = sh.points(C); r = tree.query(pt, predicate='dwithin', distance=45); hit = np.zeros(len(C), bool); same = np.abs((n[r[0]] * N[r[1]]).sum(1)) > .97; hit[r[0][same]] = True; return hit


keep = {}; count = {}
def filt(name, d, hasn=False):
    v = np.asarray(d['v'], 'f8'); t = np.asarray(d['t'])
    q = v[t]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, :2]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    hit = on_shell(q.mean(1)[:, :2], n); k = t[~hit]; r = name.split('_')[0]; c = count.setdefault(r, [0, 0]); c[0] += len(t); c[1] += len(k)
    if not len(k): return
    used, inv = np.unique(k, return_inverse=True); e = {'t': inv.reshape(-1, 3).tolist()}
    for f in ('v', 'uv', 'uv1', 'n'):
        if f in d: e[f] = np.asarray(d[f])[used].tolist()
    keep[name] = e
for k, d in load(DT / 'fronts09.json')['meshes'].items():
    if k.split('_')[0] in ('Rooms',) and d['v']: filt(k, d)
for k, d in load(GFX / 'geo45.json')['meshes'].items():
    if k.startswith(('Facade_', 'FarFacade_')): filt(k, d)
say('old windows, triangles before and kept', count)
# ---- per-building colours: columns = buildings. rows: tint, trim, glass, (type / 15, office, how many lights, how warm)
img = np.zeros((4, 2048, 4), 'u1'); img[..., 3] = 255
for i, b in enumerate(B):
    for r, f in enumerate(('tint', 'trim', 'glass')): img[r, i, :3] = np.clip(np.array(b[f]) * 255, 0, 255)
    s = b['seed']; off = b['type'] in OFFICE; img[3, i] = [round(b['type'] * 255 / 15), 255 * off, int(255 * ((.14 + .36 * (s * 5.7 % 1)) if off else (.28 + .26 * (s * 5.7 % 1)))), int(255 * (.05 + .3 * (s * 9.1 % 1) if off else .55 + .45 * (s * 9.1 % 1)))]
Image.fromarray(img, 'RGBA').save(GFX / 'Textures/T_Bld47.png')
(HERE / f'geo_skin{R3}.json').write_text(json.dumps(dict(meshes=out, keep=keep), separators=(',', ':'), allow_nan=False)); say('written', (HERE / f'geo_skin{R3}.json').stat().st_size // 1000000, 'MB')
