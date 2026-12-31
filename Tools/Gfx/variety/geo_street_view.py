"""Offline before/after pictures of the street kits: numpy z-buffer, flat light. python geo_street_view.py [name ...]  -> Saved/Gfx/variety/street_*.png"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent; GFX = HERE.parent; DT = GFX.parent / 'Downtown'; OUT = GFX.parents[1] / 'Saved/Gfx/variety'; OUT.mkdir(parents=True, exist_ok=True)
load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); G = load(HERE / 'geo_street.json'); B = load(HERE / 'buildings47.json')['buildings']; shells = load(DT / 'shells.json'); g46 = load(GFX / 'geo46.json'); g45 = load(GFX / 'geo45.json')['meshes']
CAM = {'robson': (-38453, -130906, 3130, -135), 'robson2': (-12078, -104735, 2510, -135), 'water': (94254, -109689, 90, -164), 'davie': (-58424, -57798, 3050, -135), 'china': (102940, -73660, 180, 16), 'westend': (-42952, -73437, 3230, -135), 'granville': (51467, -110823, 1510, 134)}
RGB = dict(Brick4K=(.50, .27, .20), BridgeConcrete=(.60, .59, .56), Sandstone=(.66, .57, .42), Limestone=(.72, .69, .61), TerrazzoCream=(.80, .77, .73), GraniteDark=(.25, .26, .27), CedarTimber=(.45, .30, .18), CastIron=(.17, .18, .19), BrushedSteel=(.52, .54, .57), ChampagneBrass=(.85, .76, .60), ArtDecoBronze=(.45, .37, .28), CopperPatina=(.38, .62, .55), ChinatownEmerald=(.13, .47, .37), MidCenturyTeal=(.32, .60, .62), Shrub=(.16, .36, .18), CanopyWine=(.45, .15, .17), CanopyTeal=(.15, .43, .43), CanopySage=(.35, .49, .40), CanopyTerracotta=(.66, .38, .29), CanopyCrimson=(.68, .18, .2), CanopyGlass=(.30, .39, .44), CanopyDarkSteel=(.19, .20, .23), CanopyCedar=(.47, .33, .22), CanopyChampagne=(.37, .34, .3))
def colour(r): return RGB.get(r) or ((.20, .19, .20) if r.startswith('Interior') else (.12, .20, .30) if r.startswith('Signs') else (.95, .80, .50))
def soup(m, c): v, t = np.array(m['v'], float), np.array(m['t']); return v[t], (np.array(m['col'])[t[:, 0], :3] if 'col' in m else np.tile(c, (len(t), 1)))
base = []; old, new = [], []; gone = set(g46['drop'])
for f in ('34', '35', '37', '38', '39'):
    for k, m in load(DT / f'corridors{f}.json')['meshes'].items():
        lab = f'Corridor{f}_{k}'; c = colour(k.split('_')[0]); x = m if lab not in gone else g46['meshes'].get('Swap_' + lab); x = g45['Shop_' + lab] if lab not in gone and 'Shop_' + lab in g45 else x
        if x: old.append(soup(x, c))
        if lab in G['swap']: new.append(soup(G['meshes'][G['swap'][lab]], c))
        elif lab not in G['drop'] and x: new.append(soup(x, c))
for k, a in G['add'].items(): new.append(soup(G['meshes'][k], colour(a['like'].split('_')[1]) if a['like'] else (0, 0, 0)))
for k, m in g46['meshes'].items():
    r = k.split('_')[0]
    if r in ('Swap', 'Prop'): continue
    c = dict(ShopRoom=(.36, .30, .22), ShopSign=(.12, .35, .28), Valance=(.8, .5, .2), Marquee=(.9, .88, .8)).get(r, (.6, .3, .3)); s = soup(m, c); old.append(s); lab = 'Gfx46_' + k; new.append(soup(G['meshes'][G['swap'][lab]], c) if lab in G['swap'] else s)
d = load(DT / 'district.json')['meshes']['Road']; road = soup(d, (.33, .33, .34)); g12 = load(DT / 'street_ground12.json')['meshes']; base = [road] + [soup(m, (.55, .54, .52)) for k, m in g12.items() if k.startswith('OuterSidewalk')]; d13 = load(DT / 'districts13.json')['meshes']; base += [soup(m, (.15, .16, .18)) for k, m in d13.items() if k.startswith('MarqueeFrame')]
def boxes(tint):
    P, C = [], []
    for s, b in zip(shells, B):
        r = np.array(s['outline'], float) * 100; a, c = r[:-1], r[1:]; k = len(a); lo = np.full((k, 1), b['ground'] * 100 - 500); hi = np.full((k, 1), s['roof'] * 100); q = [np.hstack([a, lo]), np.hstack([a, hi]), np.hstack([c, hi]), np.hstack([c, lo])]
        P += [np.stack([q[0], q[1], q[2]], 1), np.stack([q[0], q[2], q[3]], 1)]; C.append(np.tile(b['tint'] if tint else (.72, .69, .62), (2 * k, 1)))
    return np.vstack(P), np.vstack(C)
def merge(l): return np.vstack([x[0] for x in l]), np.vstack([x[1] for x in l])
SC = [merge(base + [boxes(0)] + old), merge(base + [boxes(1)] + new)]; print('triangles', len(SC[0][0]), len(SC[1][0]))
def shot(P, C, cam, w=1400, h=790, fov=78):
    x, y, z, yaw = cam; a = math.radians(yaw); f = np.array([math.cos(a), math.sin(a), 0]); r = np.array([-f[1], f[0], 0]); eye = np.array([x, y, z + 210.]) - f * 350; look = np.array([x, y, z]) + f * 3000 + [0, 0, 560] - eye; look /= np.linalg.norm(look); up = np.cross(look, r); up = up if up[2] > 0 else -up; M = np.stack([r, up, look], 1)
    k = np.hypot(*(P.mean(1) - eye)[:, :2].T) < 26000; P, C = P[k], C[k]; q = (P - eye) @ M; n = np.cross(P[:, 2] - P[:, 0], P[:, 1] - P[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; sees = ((eye - P[:, 0]) * n).sum(1) > 0; near = q[..., 2].min(1) < 30; keep = sees & ~near; tri, col, nn = [q[keep]], [C[keep]], [n[keep]]
    for t, c, m in zip(q[sees & near & (q[..., 2].max(1) > 30)], C[sees & near & (q[..., 2].max(1) > 30)], n[sees & near & (q[..., 2].max(1) > 30)]):
        o = []
        for i in range(3):
            a_, b_ = t[i], t[(i + 1) % 3]
            if a_[2] >= 30: o.append(a_)
            if (a_[2] >= 30) != (b_[2] >= 30): o.append(a_ + (b_ - a_) * (30 - a_[2]) / (b_[2] - a_[2]))
        for i in range(1, len(o) - 1): tri.append(np.array([[o[0], o[i], o[i + 1]]])); col.append(c[None]); nn.append(m[None])
    q, C, n = np.vstack(tri), np.vstack(col), np.vstack(nn); F = w / 2 / math.tan(math.radians(fov / 2)); X = q[..., 0] / q[..., 2] * F + w / 2; Y = h / 2 - q[..., 1] / q[..., 2] * F; iz = 1 / q[..., 2]; light = .52 + .48 * np.clip(n @ (np.array([.35, -.55, .75]) / 1.0), 0, 1) + .10 * n[:, 2]; col = np.clip(C * light[:, None], 0, 1); zb = np.zeros((h, w)); im = np.ones((h, w, 3)) * (.62, .74, .86)
    x0, x1, y0, y1 = np.clip(np.ceil(X.min(1) - .5), 0, w).astype(int), np.clip(np.floor(X.max(1) + .5), 0, w).astype(int), np.clip(np.ceil(Y.min(1) - .5), 0, h).astype(int), np.clip(np.floor(Y.max(1) + .5), 0, h).astype(int); area = (X[:, 1] - X[:, 0]) * (Y[:, 2] - Y[:, 0]) - (X[:, 2] - X[:, 0]) * (Y[:, 1] - Y[:, 0])
    for i in np.flatnonzero((x1 > x0) & (y1 > y0) & (np.abs(area) > .02)):
        gx, gy = np.arange(x0[i], x1[i]) + .5, (np.arange(y0[i], y1[i]) + .5)[:, None]; w1 = ((gx - X[i, 0]) * (Y[i, 2] - Y[i, 0]) - (X[i, 2] - X[i, 0]) * (gy - Y[i, 0])) / area[i]; w2 = ((X[i, 1] - X[i, 0]) * (gy - Y[i, 0]) - (gx - X[i, 0]) * (Y[i, 1] - Y[i, 0])) / area[i]; m = (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
        if not m.any(): continue
        z_ = iz[i, 0] + w1 * (iz[i, 1] - iz[i, 0]) + w2 * (iz[i, 2] - iz[i, 0]); s = np.s_[y0[i]:y1[i], x0[i]:x1[i]]; m &= z_ > zb[s]; zb[s][m] = z_[m]; im[s][m] = col[i]
    return Image.fromarray((im * 255).astype(np.uint8))
extra = load(HERE / 'geo_street_cams.json') if (HERE / 'geo_street_cams.json').exists() else {}; CAM.update(extra)
for name in [a for a in sys.argv[1:] if a in CAM] or list(CAM):
    a, b = (shot(*s, CAM[name]) for s in SC); im = Image.new('RGB', (a.width, a.height * 2 + 8)); im.paste(a, (0, 0)); im.paste(b, (0, a.height + 8)); im.save(OUT / f'street_{name}.png'); print(name, flush=True)
